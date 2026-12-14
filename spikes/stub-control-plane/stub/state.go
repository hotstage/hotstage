package main

import (
	"bytes"
	"crypto/rand"
	"crypto/rsa"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"sync"
	"time"
)

// Server holds everything in memory; nothing persists (out of scope).
type Server struct {
	o      Options
	secret []byte // HMAC key for the stub's own tokens and blob URLs

	mu              sync.Mutex
	nextRunner      int
	nextMsg         int64
	runnersByClient map[string]*Runner
	runners         map[int]*Runner
	jobs            map[string]*Job

	tpl      map[string]any // P1-01's hello-world job message, parsed
	connData []byte         // connectionData answer, rewritten for the stub
	repoSHA  string         // HEAD of the local test repository

	logMu sync.Mutex
	logf  *os.File
}

// Runner is one JIT registration: one VM, one job (ephemeral).
type Runner struct {
	ID       int
	Name     string
	ClientID string
	Pub      *rsa.PublicKey
	msgs     chan brokerMsg
	jtis     map[string]bool
	gone     bool
	session  string
}

type brokerMsg struct {
	Type string
	Body string
}

// Job is one dispatched job and everything the stub saw of it.
type Job struct {
	ID, PlanID string
	Case       string
	Spec       JobSpec
	Runner     *Runner
	JobToken   string
	GitToken   string
	Message    []byte
	dir        string

	mu       sync.Mutex
	state    string // queued, acquired, completed
	times    map[string]float64
	renewals int
	notes    []string
	complete json.RawMessage
	steps    []json.RawMessage
	frames   int
	timer    *time.Timer
	done     chan struct{}
}

func now() float64 { return float64(time.Now().UnixMicro()) / 1e6 }

func (j *Job) mark(name string) {
	j.mu.Lock()
	if _, ok := j.times[name]; !ok {
		j.times[name] = now()
	}
	j.mu.Unlock()
}

func (j *Job) note(format string, a ...any) {
	j.mu.Lock()
	j.notes = append(j.notes, fmt.Sprintf("%.3f ", now())+fmt.Sprintf(format, a...))
	j.mu.Unlock()
}

func (j *Job) revoked() bool {
	j.mu.Lock()
	defer j.mu.Unlock()
	return j.state == "completed"
}

func NewServer(o Options) (*Server, error) {
	s := &Server{o: o, secret: make([]byte, 32), runnersByClient: map[string]*Runner{},
		runners: map[int]*Runner{}, jobs: map[string]*Job{}}
	if _, err := rand.Read(s.secret); err != nil {
		return nil, err
	}
	var err error
	if s.tpl, err = loadTemplate(filepath.Join(o.Fixtures, "f02-run", "job-message.json")); err != nil {
		return nil, err
	}
	if s.connData, err = loadConnectionData(o.Fixtures); err != nil {
		return nil, err
	}
	out, err := exec.Command("git", "-C", filepath.Join(o.Repos, "hotstage", "hello"), "rev-parse", "HEAD").Output()
	if err != nil {
		return nil, fmt.Errorf("test repository: %w", err)
	}
	s.repoSHA = string(bytes.TrimSpace(out))
	if err := os.MkdirAll(filepath.Join(o.Dir, "jobs"), 0o700); err != nil {
		return nil, err
	}
	s.logf, err = os.OpenFile(filepath.Join(o.Dir, "requests.jsonl"), os.O_WRONLY|os.O_CREATE|os.O_APPEND, 0o600)
	return s, err
}

func (s *Server) Close() {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, j := range s.jobs {
		j.mu.Lock()
		if j.timer != nil {
			j.timer.Stop()
		}
		j.mu.Unlock()
	}
	s.logf.Close()
}

// NewRunner registers a runner and returns its JIT config: base64 of a JSON
// map from file name to base64 file content (Runner.cs, v2.339.0), holding
// .runner, .credentials and .credentials_rsaparams.
func (s *Server) NewRunner(name, mode string) (*Runner, string, error) {
	if mode == "" {
		mode = s.o.ServerURL
	}
	key, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		return nil, "", err
	}
	key.Precompute()
	s.mu.Lock()
	s.nextRunner++
	rn := &Runner{ID: s.nextRunner, Name: name, ClientID: newUUID(), Pub: &key.PublicKey,
		msgs: make(chan brokerMsg, 16), jtis: map[string]bool{}}
	s.runners[rn.ID] = rn
	s.runnersByClient[rn.ClientID] = rn
	s.mu.Unlock()

	serverURL := Base + "/_pipelines/"
	switch mode {
	case "same":
		serverURL = Base + "/_broker/"
	case "empty":
		serverURL = ""
	}
	runner := map[string]string{
		"AgentId": strconv.Itoa(rn.ID), "AgentName": name, "DisableUpdate": "true", "Ephemeral": "true",
		"PoolId": "1", "PoolName": "Default", "WorkFolder": "_work", "GitHubUrl": Base,
		"ServerUrlV2": Base + "/_broker/", "UseV2Flow": "true",
	}
	if serverURL != "" {
		runner["ServerUrl"] = serverURL
	}
	creds := map[string]any{"Scheme": "OAuth", "Data": map[string]string{
		"ClientId": rn.ClientID, "AuthorizationUrl": Base + "/_pipelines/_apis/oauth2/token",
		"RequireFipsCryptography": "False",
	}}
	// .NET RSAParameters: big-endian, D the modulus' length, the CRT parts half.
	k := key.Size()
	fill := func(n int, v interface{ FillBytes([]byte) []byte }) []byte { return v.FillBytes(make([]byte, n)) }
	rsaParams := map[string][]byte{
		"modulus": fill(k, key.N), "exponent": []byte{1, 0, 1}, "d": fill(k, key.D),
		"p": fill(k/2, key.Primes[0]), "q": fill(k/2, key.Primes[1]),
		"dp": fill(k/2, key.Precomputed.Dp), "dq": fill(k/2, key.Precomputed.Dq),
		"inverseQ": fill(k/2, key.Precomputed.Qinv),
	}
	if key.E != 65537 {
		return nil, "", fmt.Errorf("unexpected exponent %d", key.E)
	}
	files := map[string]string{}
	for name, v := range map[string]any{".runner": runner, ".credentials": creds, ".credentials_rsaparams": rsaParams} {
		b, err := json.Marshal(v) // []byte values become base64, as Newtonsoft expects
		if err != nil {
			return nil, "", err
		}
		files[name] = base64.StdEncoding.EncodeToString(b)
	}
	all, _ := json.Marshal(files)
	return rn, base64.StdEncoding.EncodeToString(all), nil
}

// NewJob queues a job for a runner: its RunnerJobRequest is waiting on the
// broker when the runner first polls, as a scheduler would leave it.
func (s *Server) NewJob(spec JobSpec) (*Job, error) {
	s.mu.Lock()
	rn := s.runners[spec.Runner]
	s.mu.Unlock()
	if rn == nil {
		return nil, fmt.Errorf("no runner %d", spec.Runner)
	}
	j := &Job{ID: newUUID(), PlanID: newUUID(), Case: spec.Case, Spec: spec, Runner: rn,
		GitToken: "hsgt_" + randHex(20), state: "queued", times: map[string]float64{}, done: make(chan struct{})}
	j.JobToken = s.issue(kindJob, j.ID, j.PlanID+"."+spec.Case+".__default", 2*time.Hour)
	msg, err := s.buildMessage(j)
	if err != nil {
		return nil, err
	}
	j.Message = msg
	j.dir = filepath.Join(s.o.Dir, "jobs", j.ID)
	if err := os.MkdirAll(filepath.Join(j.dir, "blobs"), 0o700); err != nil {
		return nil, err
	}
	s.mu.Lock()
	s.jobs[j.ID] = j
	s.mu.Unlock()
	j.mark("queued")
	body, _ := json.Marshal(map[string]any{
		"runner_request_id":  j.ID,
		"run_service_url":    Base + "/_run/",
		"billing_owner_id":   "hotstage",
		"should_acknowledge": true,
	})
	rn.msgs <- brokerMsg{Type: "RunnerJobRequest", Body: string(body)}
	return j, nil
}

// Cancel sends JobCancellation on the broker, as GitHub does for both a
// cancel and an expired timeout-minutes (P1-01 report §6).
func (s *Server) Cancel(j *Job, why string) {
	j.mu.Lock()
	st := j.state
	j.mu.Unlock()
	if st == "completed" {
		return
	}
	j.note("JobCancellation sent: %s", why)
	j.mark("cancel_sent")
	body, _ := json.Marshal(map[string]string{"jobId": j.ID, "timeout": "0.00:05:00.0000"})
	j.Runner.msgs <- brokerMsg{Type: "JobCancellation", Body: string(body)}
}

// Summary is what the control API reports for a job. It holds no secret.
func (j *Job) Summary() map[string]any {
	j.mu.Lock()
	defer j.mu.Unlock()
	times := map[string]float64{}
	for k, v := range j.times {
		times[k] = v
	}
	return map[string]any{
		"id": j.ID, "case": j.Case, "runner": j.Runner.ID, "state": j.state, "times": times,
		"renewals": j.renewals, "notes": j.notes, "completejob": j.complete,
		"steps_updates": j.steps, "ingest_frames": j.frames, "dir": j.dir,
	}
}
