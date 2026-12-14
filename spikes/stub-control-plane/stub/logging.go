package main

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"net/url"
	"sort"
	"strings"
	"sync"
	"time"
)

// The request log: one JSON line per request the runner (or git) makes.
// It records method, path, query parameter names (values only for the few
// harmless ones), status, timing and body sizes, which credential kind was
// used and for which job. It never records a header value or a token.

type reqInfo struct {
	mu      sync.Mutex
	auth    string
	job     string
	note    string
	unknown bool
}

type ctxKey struct{}

func info(r *http.Request) *reqInfo {
	if ri, ok := r.Context().Value(ctxKey{}).(*reqInfo); ok {
		return ri
	}
	return &reqInfo{}
}

func setAuth(r *http.Request, kind, job string) {
	ri := info(r)
	ri.mu.Lock()
	ri.auth, ri.job = kind, job
	ri.mu.Unlock()
}

func setNote(r *http.Request, note string) {
	ri := info(r)
	ri.mu.Lock()
	if ri.note != "" {
		ri.note += "; "
	}
	ri.note += note
	ri.mu.Unlock()
}

func markUnknown(r *http.Request) {
	ri := info(r)
	ri.mu.Lock()
	ri.unknown = true
	ri.mu.Unlock()
}

// Query values safe to log. Everything else is logged by name only: blob
// URLs carry a signature, and nothing else is needed for the report.
var loggableQuery = map[string]bool{
	"status": true, "runnerVersion": true, "os": true, "architecture": true,
	"disableUpdate": true, "service": true, "connectOptions": true,
	"lastChangeId": true, "lastChangeId64": true,
}

func redactQuery(q url.Values) string {
	keys := make([]string, 0, len(q))
	for k := range q {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	var b strings.Builder
	for i, k := range keys {
		if i > 0 {
			b.WriteByte('&')
		}
		b.WriteString(url.QueryEscape(k))
		if loggableQuery[k] {
			b.WriteByte('=')
			b.WriteString(url.QueryEscape(q.Get(k)))
		} else {
			b.WriteString("=…")
		}
	}
	return b.String()
}

type countingBody struct {
	io.ReadCloser
	n int64
}

func (c *countingBody) Read(p []byte) (int, error) {
	n, err := c.ReadCloser.Read(p)
	c.n += int64(n)
	return n, err
}

type recorder struct {
	http.ResponseWriter
	status int
	n      int64
}

func (rw *recorder) WriteHeader(code int) {
	if rw.status == 0 {
		rw.status = code
	}
	rw.ResponseWriter.WriteHeader(code)
}

func (rw *recorder) Write(p []byte) (int, error) {
	if rw.status == 0 {
		rw.status = 200
	}
	n, err := rw.ResponseWriter.Write(p)
	rw.n += int64(n)
	return n, err
}

func (rw *recorder) Flush() {
	if f, ok := rw.ResponseWriter.(http.Flusher); ok {
		f.Flush()
	}
}

// Hijack lets the WebSocket handlers take the connection over.
func (rw *recorder) Hijack() (net.Conn, *bufio.ReadWriter, error) {
	h, ok := rw.ResponseWriter.(http.Hijacker)
	if !ok {
		return nil, nil, errors.New("not hijackable")
	}
	rw.status = http.StatusSwitchingProtocols
	return h.Hijack()
}

// logged wraps the guest handler with the request log.
func (s *Server) logged(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		ri := &reqInfo{}
		r = r.WithContext(context.WithValue(r.Context(), ctxKey{}, ri))
		body := &countingBody{ReadCloser: r.Body}
		r.Body = body
		rec := &recorder{ResponseWriter: w}
		h.ServeHTTP(rec, r)
		ri.mu.Lock()
		e := map[string]any{
			"t":         float64(start.UnixMicro()) / 1e6,
			"ms":        float64(time.Since(start).Microseconds()) / 1000,
			"method":    r.Method,
			"path":      r.URL.Path,
			"status":    rec.status,
			"req_bytes": body.n,
			"res_bytes": rec.n,
			"auth":      ri.auth,
		}
		if r.URL.RawQuery != "" {
			e["query"] = redactQuery(r.URL.Query())
		}
		if ri.job != "" {
			e["job"] = ri.job
		}
		if ri.note != "" {
			e["note"] = ri.note
		}
		if ri.unknown {
			e["unknown"] = true
		}
		if r.Header.Get("X-Is-Retry") != "" {
			e["retry"] = true
		}
		if ws := r.Header.Get("Upgrade"); ws != "" {
			e["upgrade"] = ws
		}
		ri.mu.Unlock()
		s.writeLog(e)
	})
}

func (s *Server) writeLog(e map[string]any) {
	line, _ := json.Marshal(e)
	s.logMu.Lock()
	defer s.logMu.Unlock()
	_, _ = s.logf.Write(append(line, '\n'))
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

// readJSON decodes a request body of at most 4 MiB.
func readJSON(r *http.Request, v any) error {
	return json.NewDecoder(io.LimitReader(r.Body, 4<<20)).Decode(v)
}
