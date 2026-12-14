package main

import (
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// The control API, on control.sock only (never reachable from the guest).
// The host driver uses it to register runners, queue jobs, cancel them and
// read what happened. JIT configs leave only through POST /runners.

func (s *Server) controlMux() *http.ServeMux {
	m := http.NewServeMux()
	m.HandleFunc("POST /runners", func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Name      string `json:"name"`
			ServerURL string `json:"server_url"` // different, same or empty
		}
		if err := readJSON(r, &req); err != nil || !repoPart.MatchString(req.Name) {
			http.Error(w, "name: lower-case letters, digits and dashes", http.StatusBadRequest)
			return
		}
		rn, jit, err := s.NewRunner(req.Name, req.ServerURL)
		if err != nil {
			http.Error(w, err.Error(), http.StatusInternalServerError)
			return
		}
		writeJSON(w, 201, map[string]any{"id": rn.ID, "name": rn.Name, "jitconfig": jit})
	})
	m.HandleFunc("DELETE /runners/{id}", func(w http.ResponseWriter, r *http.Request) {
		id, _ := strconv.Atoi(r.PathValue("id"))
		s.mu.Lock()
		rn := s.runners[id]
		if rn != nil {
			rn.gone = true
		}
		s.mu.Unlock()
		if rn == nil {
			http.NotFound(w, r)
			return
		}
		w.WriteHeader(http.StatusNoContent)
	})
	m.HandleFunc("POST /jobs", func(w http.ResponseWriter, r *http.Request) {
		var spec JobSpec
		if err := readJSON(r, &spec); err != nil {
			http.Error(w, "bad job spec", http.StatusBadRequest)
			return
		}
		j, err := s.NewJob(spec)
		if err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		writeJSON(w, 201, map[string]any{"id": j.ID})
	})
	m.HandleFunc("POST /jobs/{id}/cancel", func(w http.ResponseWriter, r *http.Request) {
		j := s.job(r.PathValue("id"))
		if j == nil {
			http.NotFound(w, r)
			return
		}
		s.Cancel(j, "cancel requested through the control API")
		w.WriteHeader(http.StatusAccepted)
	})
	// GET /jobs/{id}?wait=SECONDS waits for completejob, up to the limit.
	m.HandleFunc("GET /jobs/{id}", func(w http.ResponseWriter, r *http.Request) {
		j := s.job(r.PathValue("id"))
		if j == nil {
			http.NotFound(w, r)
			return
		}
		if sec, err := strconv.Atoi(r.URL.Query().Get("wait")); err == nil && sec > 0 {
			select {
			case <-j.done:
			case <-time.After(time.Duration(sec) * time.Second):
			case <-r.Context().Done():
				return
			}
		}
		sum := j.Summary()
		_ = os.WriteFile(filepath.Join(j.dir, "summary.json"), jsonBytes(sum), 0o600)
		writeJSON(w, 200, sum)
	})
	m.HandleFunc("GET /message/{id}", func(w http.ResponseWriter, r *http.Request) {
		// The job message as sent, with both tokens replaced, for the report.
		j := s.job(r.PathValue("id"))
		if j == nil {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write(redactTokens(j))
	})
	m.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		http.Error(w, fmt.Sprintf("no control route %s %s", r.Method, r.URL.Path), http.StatusNotFound)
	})
	return m
}

func redactTokens(j *Job) []byte {
	out := strings.ReplaceAll(string(j.Message), j.JobToken, "<JOB-TOKEN>")
	return []byte(strings.ReplaceAll(out, j.GitToken, "<GITHUB-TOKEN>"))
}
