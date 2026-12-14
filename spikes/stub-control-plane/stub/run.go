package main

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"time"
)

// The run service (run_service_url). acquirejob uses the runner's token;
// renewjob and completejob use the job token (P1-01 report §1).

func (s *Server) acquireJob(w http.ResponseWriter, r *http.Request) {
	rn := s.authRunner(w, r)
	if rn == nil {
		return
	}
	var req struct {
		JobMessageID string `json:"jobMessageId"`
		RunnerOS     string `json:"runnerOS"`
	}
	if err := readJSON(r, &req); err != nil {
		http.Error(w, "bad body", http.StatusBadRequest)
		return
	}
	j := s.job(req.JobMessageID)
	if j == nil || j.Runner != rn {
		setNote(r, "no such job for this runner")
		writeJSON(w, http.StatusNotFound, map[string]any{"message": "job message not found"})
		return
	}
	j.mu.Lock()
	st := j.state
	if st == "queued" {
		j.state = "acquired"
	}
	j.mu.Unlock()
	if st != "queued" {
		writeJSON(w, http.StatusConflict, map[string]any{"message": "job already acquired"})
		return
	}
	setAuth(r, "runner", j.ID)
	j.mark("acquired")
	if m := j.Spec.TimeoutMinutes; m > 0 {
		// Server-side timeout-minutes, as GitHub enforces it: the runner never
		// sees the value. The clock starts at acquisition here.
		d := time.Duration(m * float64(time.Minute))
		j.mu.Lock()
		j.timer = time.AfterFunc(d, func() { s.Cancel(j, fmt.Sprintf("timeout-minutes %.2f expired", m)) })
		j.mu.Unlock()
	}
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	_, _ = w.Write(j.Message)
}

type planJob struct {
	PlanID string `json:"planId"`
	JobID  string `json:"jobId"`
}

func (s *Server) renewJob(w http.ResponseWriter, r *http.Request) {
	j := s.authJob(w, r)
	if j == nil {
		return
	}
	var req planJob
	if err := readJSON(r, &req); err != nil || req.JobID != j.ID || req.PlanID != j.PlanID {
		http.Error(w, "plan or job does not match the token", http.StatusBadRequest)
		return
	}
	j.mu.Lock()
	j.renewals++
	n := j.renewals
	j.mu.Unlock()
	j.mark(fmt.Sprintf("renew_%d", n))
	if f, c := j.Spec.FailRenew, max(j.Spec.FailRenewCount, 1); f > 0 && n >= f && n < f+c {
		// Fault injection for the renew-path test (brief §4 step 9): one
		// non-404 error after the first successful renewal.
		j.note("renewjob %d answered 500 on purpose", n)
		setNote(r, "injected 500")
		writeJSON(w, http.StatusInternalServerError, map[string]any{"message": "injected failure (P1-02 renew-path test)"})
		return
	}
	writeJSON(w, 200, map[string]any{"lockedUntil": time.Now().UTC().Add(10 * time.Minute).Format(time.RFC3339Nano)})
}

func (s *Server) completeJob(w http.ResponseWriter, r *http.Request) {
	j := s.authJob(w, r)
	if j == nil {
		return
	}
	raw, err := io.ReadAll(io.LimitReader(r.Body, 8<<20))
	if err != nil {
		http.Error(w, "read error", http.StatusBadRequest)
		return
	}
	var req struct {
		planJob
		Conclusion string `json:"conclusion"`
	}
	if err := json.Unmarshal(raw, &req); err != nil || req.JobID != j.ID || req.PlanID != j.PlanID {
		http.Error(w, "plan or job does not match the token", http.StatusBadRequest)
		return
	}
	setNote(r, "conclusion "+req.Conclusion)
	_ = os.WriteFile(filepath.Join(j.dir, "completejob.json"), raw, 0o600)
	j.mu.Lock()
	j.complete = json.RawMessage(raw)
	j.state = "completed"
	if j.timer != nil {
		j.timer.Stop()
	}
	if _, ok := j.times["completed"]; !ok {
		j.times["completed"] = now()
	}
	j.mu.Unlock()
	close(j.done)
	w.WriteHeader(http.StatusNoContent)
}
