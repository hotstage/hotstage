package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// loadConnectionData takes P1-01's captured connectionData answer and
// points every URL in it at the stub. The runner only needs it to build
// the V1 pipelines connection (BrokerMessageListener.cs:126-132).
func loadConnectionData(fixtures string) ([]byte, error) {
	matches, err := filepath.Glob(filepath.Join(fixtures, "shared", "pipelines-apis-connection-data-*.json"))
	if err != nil || len(matches) != 1 {
		return nil, fmt.Errorf("expected one shared connectionData fixture, found %d", len(matches))
	}
	raw, err := os.ReadFile(matches[0])
	if err != nil {
		return nil, err
	}
	var wrap struct {
		JSON json.RawMessage `json:"json"`
	}
	if err := json.Unmarshal(raw, &wrap); err != nil {
		return nil, err
	}
	var v any
	if err := json.Unmarshal(wrap.JSON, &v); err != nil {
		return nil, err
	}
	v = rewriteURLs(v)
	return json.Marshal(v)
}

// rewriteURLs replaces every https URL with the stub's pipelines base,
// keeping the path after the collection segment.
func rewriteURLs(v any) any {
	switch t := v.(type) {
	case map[string]any:
		for k, x := range t {
			t[k] = rewriteURLs(x)
		}
	case []any:
		for i, x := range t {
			t[i] = rewriteURLs(x)
		}
	case string:
		if strings.HasPrefix(t, "https://") {
			return Base + "/_pipelines/"
		}
	}
	return v
}

func (s *Server) connectionData(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	_, _ = w.Write(s.connData)
}

func (s *Server) sessionCreate(w http.ResponseWriter, r *http.Request) {
	rn := s.authRunner(w, r)
	if rn == nil {
		return
	}
	var req struct {
		OwnerName string `json:"ownerName"`
		Agent     struct {
			ID      int    `json:"id"`
			Name    string `json:"name"`
			Version string `json:"version"`
		} `json:"agent"`
		BrokerSession bool `json:"brokerSession"`
	}
	if err := readJSON(r, &req); err != nil {
		http.Error(w, "bad session body", http.StatusBadRequest)
		return
	}
	if req.Agent.ID != rn.ID {
		setNote(r, fmt.Sprintf("agent id %d is not this runner's %d", req.Agent.ID, rn.ID))
		http.Error(w, "agent mismatch", http.StatusForbidden)
		return
	}
	s.mu.Lock()
	rn.session = newUUID()
	sid := rn.session
	s.mu.Unlock()
	setNote(r, fmt.Sprintf("runner %d (%s) version %s", rn.ID, req.Agent.Name, req.Agent.Version))
	writeJSON(w, http.StatusCreated, map[string]any{
		"sessionId": sid, "ownerName": req.OwnerName, "assignmentQueued": false, "brokerSession": true,
	})
}

func (s *Server) checkSession(w http.ResponseWriter, r *http.Request, rn *Runner) bool {
	s.mu.Lock()
	ok := rn.session != "" && r.URL.Query().Get("sessionId") == rn.session
	s.mu.Unlock()
	if !ok {
		setNote(r, "unknown session")
		http.Error(w, "unknown session", http.StatusNotFound)
	}
	return ok
}

func (s *Server) sessionDelete(w http.ResponseWriter, r *http.Request) {
	rn := s.authRunner(w, r)
	if rn == nil || !s.checkSession(w, r, rn) {
		return
	}
	s.mu.Lock()
	rn.session = ""
	s.mu.Unlock()
	w.WriteHeader(http.StatusNoContent)
}

// message is the broker long poll: a waiting message, or 202 after the hold.
func (s *Server) message(w http.ResponseWriter, r *http.Request) {
	rn := s.authRunner(w, r)
	if rn == nil || !s.checkSession(w, r, rn) {
		return
	}
	t := time.NewTimer(s.o.PollHold)
	defer t.Stop()
	select {
	case m := <-rn.msgs:
		s.mu.Lock()
		s.nextMsg++
		id := s.nextMsg
		s.mu.Unlock()
		setNote(r, "delivered "+m.Type)
		if m.Type == "RunnerJobRequest" {
			if j := s.jobByRunner(rn); j != nil {
				j.mark("job_request_delivered")
			}
		}
		writeJSON(w, 200, map[string]any{"messageId": id, "messageType": m.Type, "body": m.Body})
	case <-t.C:
		w.WriteHeader(http.StatusAccepted)
	case <-r.Context().Done():
		setNote(r, "client went away")
	}
}

func (s *Server) jobByRunner(rn *Runner) *Job {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, j := range s.jobs {
		if j.Runner == rn {
			return j
		}
	}
	return nil
}

func (s *Server) acknowledge(w http.ResponseWriter, r *http.Request) {
	rn := s.authRunner(w, r)
	if rn == nil || !s.checkSession(w, r, rn) {
		return
	}
	var req struct {
		RunnerRequestID string `json:"runnerRequestId"`
	}
	if err := readJSON(r, &req); err != nil {
		http.Error(w, "bad body", http.StatusBadRequest)
		return
	}
	if j := s.job(req.RunnerRequestID); j != nil && j.Runner == rn {
		j.mark("acknowledged")
	} else {
		setNote(r, "acknowledge for a job this runner doesn't hold")
	}
	w.WriteHeader(http.StatusOK)
}

func (s *Server) job(id string) *Job {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.jobs[id]
}

// pingSock is the worker's broker WebSocket probe (variable
// system.runner.brokerwebsocketprobeurl). P1-01 saw no frames on it.
func (s *Server) pingSock(w http.ResponseWriter, r *http.Request) {
	j := s.authJob(w, r)
	if j == nil {
		return
	}
	ws, err := wsAccept(w, r)
	if err != nil {
		setNote(r, "upgrade failed")
		return
	}
	defer ws.Close()
	j.mark("ping_ws_open")
	n := 0
	for {
		msg, code, err := ws.ReadMessage(1 << 20)
		if err != nil {
			setNote(r, fmt.Sprintf("closed after %d messages, code %d", n, code))
			j.note("ping.sock closed, code %d, %d messages", code, n)
			return
		}
		n++
		_ = msg
	}
}

// jsonBytes pretty-prints for the per-job record files.
func jsonBytes(v any) []byte {
	var b bytes.Buffer
	enc := json.NewEncoder(&b)
	enc.SetIndent("", " ")
	_ = enc.Encode(v)
	return b.Bytes()
}
