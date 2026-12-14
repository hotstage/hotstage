// Command hsstub is the P1-02 spike's stub control plane: the smallest
// server that GitHub's unmodified runner (v2.339.0) runs a job against.
// It is a throwaway prototype, not Hotstage code.
//
//	hsstub ca    -dir STATE            make the spike CA (refuses to overwrite)
//	hsstub serve -dir STATE [flags]    serve the guest and the control API
//	hsstub pipe  SOCKET                copy stdin/stdout to a Unix socket
//
// serve listens only on two Unix sockets in STATE, never on a network
// address: guest.sock (HTTPS, reached from the guest through QEMU's
// guestfwd and "hsstub pipe") and control.sock (plain HTTP, for the host
// driver). No token, key, JIT config or signed URL is ever logged.
package main

import (
	"bytes"
	"context"
	"crypto/tls"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"sync"
	"syscall"
	"time"
)

// Host is the name the guest uses for the stub (R20, P2-18).
const Host = "hotstage.localhost"

// Base is the stub's origin as the guest sees it.
const Base = "https://" + Host

func main() {
	log.SetFlags(log.LstdFlags | log.Lmicroseconds)
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: hsstub ca|serve|pipe ...")
		os.Exit(2)
	}
	var err error
	switch os.Args[1] {
	case "ca":
		fs := flag.NewFlagSet("ca", flag.ExitOnError)
		dir := fs.String("dir", "", "state directory")
		_ = fs.Parse(os.Args[2:])
		err = MakeCA(*dir)
	case "serve":
		err = serve(os.Args[2:])
	case "pipe":
		if len(os.Args) != 3 {
			err = fmt.Errorf("usage: hsstub pipe SOCKET")
		} else {
			err = pipe(os.Args[2])
		}
	default:
		err = fmt.Errorf("unknown command %q", os.Args[1])
	}
	if err != nil {
		log.Fatal(err)
	}
}

// pipe connects stdin and stdout to a Unix socket. QEMU's user-mode network
// runs it once per guest connection (guestfwd=...-cmd:hsstub pipe SOCK).
func pipe(sock string) error {
	c, err := net.Dial("unix", sock)
	if err != nil {
		return err
	}
	done := make(chan struct{}, 2)
	go func() { _, _ = io.Copy(c, os.Stdin); _ = c.(*net.UnixConn).CloseWrite(); done <- struct{}{} }()
	go func() { _, _ = io.Copy(os.Stdout, c); done <- struct{}{} }()
	<-done
	<-done
	return c.Close()
}

// Options are the serve flags.
type Options struct {
	Dir        string // state directory: CA, sockets, logs, per-job records
	Fixtures   string // P1-01 fixtures folder
	Repos      string // GIT_PROJECT_ROOT for the git endpoint
	Actions    string // folder of action tarballs, <owner>/<repo>/<sha>.tar.gz
	ServerURL  string // .runner ServerUrl: "different", "same" or "empty"
	PollHold   time.Duration
	CheckoutAt string // the actions/checkout commit SHA that may be resolved
}

func serve(args []string) error {
	var o Options
	fs := flag.NewFlagSet("serve", flag.ExitOnError)
	fs.StringVar(&o.Dir, "dir", "", "state directory (holds the CA from 'hsstub ca')")
	fs.StringVar(&o.Fixtures, "fixtures", "", "P1-01 fixtures folder")
	fs.StringVar(&o.Repos, "repos", "", "git project root")
	fs.StringVar(&o.Actions, "actions", "", "action tarball folder")
	fs.StringVar(&o.ServerURL, "server-url", "different", "ServerUrl in .runner: different|same|empty")
	fs.DurationVar(&o.PollHold, "poll-hold", 50*time.Second, "how long GET /message waits before 202")
	fs.StringVar(&o.CheckoutAt, "checkout-sha", "", "actions/checkout commit served from -actions")
	_ = fs.Parse(args)
	for name, v := range map[string]string{"dir": o.Dir, "fixtures": o.Fixtures, "repos": o.Repos, "actions": o.Actions, "checkout-sha": o.CheckoutAt} {
		if v == "" {
			return fmt.Errorf("-%s is required", name)
		}
	}
	cert, err := LeafCert(o.Dir)
	if err != nil {
		return err
	}
	s, err := NewServer(o)
	if err != nil {
		return err
	}
	guestLn, err := listenUnix(filepath.Join(o.Dir, "guest.sock"))
	if err != nil {
		return err
	}
	ctlLn, err := listenUnix(filepath.Join(o.Dir, "control.sock"))
	if err != nil {
		return err
	}
	guest := &http.Server{
		Handler: s.logged(s.guestMux()),
		TLSConfig: &tls.Config{Certificates: []tls.Certificate{cert}, MinVersion: tls.VersionTLS12,
			NextProtos: []string{"http/1.1"}},
		// HTTP/1.1 only, as the runner used against github.com (P1-01), and
		// the WebSocket handlers need to hijack the connection.
		TLSNextProto:      map[string]func(*http.Server, *tls.Conn, http.Handler){},
		ReadHeaderTimeout: 10 * time.Second,
		ErrorLog:          log.New(&tlsErrFilter{}, "", 0),
	}
	ctl := &http.Server{Handler: s.controlMux(), ReadHeaderTimeout: 10 * time.Second}
	var wg sync.WaitGroup
	wg.Add(2)
	go func() { defer wg.Done(); logServe("guest", guest.ServeTLS(guestLn, "", "")) }()
	go func() { defer wg.Done(); logServe("control", ctl.Serve(ctlLn)) }()
	log.Printf("serving %s on %s (ServerUrl mode %s)", Base, guestLn.Addr(), o.ServerURL)

	sig := make(chan os.Signal, 1)
	signal.Notify(sig, syscall.SIGINT, syscall.SIGTERM)
	<-sig
	log.Print("stopping")
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	s.Close()
	_ = guest.Shutdown(ctx)
	_ = ctl.Shutdown(ctx)
	wg.Wait()
	return nil
}

func logServe(name string, err error) {
	if err != nil && err != http.ErrServerClosed {
		log.Printf("%s server: %v", name, err)
	}
}

// listenUnix listens on a fresh socket readable only by this user.
func listenUnix(path string) (net.Listener, error) {
	if _, err := os.Lstat(path); err == nil {
		return nil, fmt.Errorf("%s exists: is another stub running? remove it first", path)
	}
	old := syscall.Umask(0o077)
	ln, err := net.Listen("unix", path)
	syscall.Umask(old)
	return ln, err
}

// tlsErrFilter keeps the server's error log free of request data: TLS
// handshake errors (which name only the peer and the TLS error) are kept,
// and any other server error is reduced to a fixed line.
type tlsErrFilter struct{}

func (tlsErrFilter) Write(p []byte) (int, error) {
	if bytes.Contains(p, []byte("TLS handshake error")) && len(p) < 300 {
		log.Printf("%s", bytes.TrimSpace(p))
	} else {
		log.Print("http server error (detail withheld: it may contain request data)")
	}
	return len(p), nil
}

// guestMux routes every endpoint the runner calls. Paths follow the URLs
// the stub hands out (see urls.go); anything else is a logged 404.
func (s *Server) guestMux() *http.ServeMux {
	m := http.NewServeMux()
	// Pipelines service (.runner ServerUrl): connectionData and tokens.
	m.HandleFunc("GET /_pipelines/_apis/connectionData", s.connectionData)
	m.HandleFunc("POST /_pipelines/_apis/oauth2/token", s.token)
	// Broker (.runner ServerUrlV2).
	m.HandleFunc("POST /_broker/session", s.sessionCreate)
	m.HandleFunc("DELETE /_broker/session", s.sessionDelete)
	m.HandleFunc("GET /_broker/message", s.message)
	m.HandleFunc("POST /_broker/acknowledge", s.acknowledge)
	m.HandleFunc("GET /_broker/_ws/ping.sock", s.pingSock)
	// Connectivity checks listed in SystemVssConnection.data.
	m.HandleFunc("GET /_broker/health", s.health(200, "ok"))
	m.HandleFunc("GET /_token/ready", s.health(204, ""))
	m.HandleFunc("GET /_run/health", s.health(200, "ok"))
	// Run service (run_service_url).
	m.HandleFunc("POST /_run/acquirejob", s.acquireJob)
	m.HandleFunc("POST /_run/renewjob", s.renewJob)
	m.HandleFunc("POST /_run/completejob", s.completeJob)
	// Results service, its blob sink and the live-log WebSocket.
	m.HandleFunc("POST /_results/twirp/github.actions.results.api.v1.WorkflowStepUpdateService/WorkflowStepsUpdate", s.stepsUpdate)
	m.HandleFunc("POST /_results/twirp/results.services.receiver.Receiver/{method}", s.receiver)
	m.HandleFunc("PUT /_blob/{job}/{name}", s.blobPut)
	m.HandleFunc("GET /_results/_ws/ingest.sock", s.ingestSock)
	// Launch (actions resolution) and the codeload stand-in.
	m.HandleFunc("POST /actions/build/{plan}/jobs/{job}/runnerresolve/actions", s.resolveActions)
	m.HandleFunc("GET /_codeload/{owner}/{repo}/tar.gz/{sha}", s.tarball)
	// git smart HTTP, read only, at github.server_url.
	m.HandleFunc("GET /{owner}/{repo}/info/refs", s.git)
	m.HandleFunc("POST /{owner}/{repo}/git-upload-pack", s.git)
	m.HandleFunc("/", s.unknown)
	return m
}

func (s *Server) health(code int, body string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		w.WriteHeader(code)
		_, _ = io.WriteString(w, body)
	}
}

func (s *Server) unknown(w http.ResponseWriter, r *http.Request) {
	markUnknown(r)
	http.NotFound(w, r)
}
