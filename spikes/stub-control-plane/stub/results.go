package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"time"
)

// The Results service: Twirp JSON calls, signed blob URLs that point back
// at the stub, the blob sink, and the live-log WebSocket.

type resultsIDs struct {
	Run  string `json:"workflow_run_backend_id"`
	Job  string `json:"workflow_job_run_backend_id"`
	Step string `json:"step_backend_id"`
}

func (s *Server) stepsUpdate(w http.ResponseWriter, r *http.Request) {
	j := s.authJob(w, r)
	if j == nil {
		return
	}
	raw, err := io.ReadAll(io.LimitReader(r.Body, 4<<20))
	if err != nil {
		http.Error(w, "read error", http.StatusBadRequest)
		return
	}
	var req struct {
		resultsIDs
		ChangeOrder int `json:"change_order"`
		Steps       []struct {
			Number    int     `json:"number"`
			Status    int     `json:"status"`
			StartedAt *string `json:"started_at"`
		} `json:"steps"`
	}
	if err := json.Unmarshal(raw, &req); err != nil || req.Job != j.ID || req.Run != j.PlanID {
		http.Error(w, "ids do not match the token", http.StatusBadRequest)
		return
	}
	j.mark("first_steps_update")
	j.mu.Lock()
	j.steps = append(j.steps, json.RawMessage(raw))
	for _, st := range req.Steps {
		// Step 2 is the job's first own step (step 1 is "Set up job").
		if st.Number == 2 && st.StartedAt != nil {
			if t, err := time.Parse(time.RFC3339Nano, *st.StartedAt); err == nil {
				if _, ok := j.times["step2_started_runner_clock"]; !ok {
					j.times["step2_started_runner_clock"] = float64(t.UnixMicro()) / 1e6
					j.times["step2_reported"] = now()
				}
			}
		}
	}
	j.mu.Unlock()
	writeJSON(w, 200, map[string]any{"ok": true})
}

// receiver handles results.services.receiver.Receiver/*.
func (s *Server) receiver(w http.ResponseWriter, r *http.Request) {
	j := s.authJob(w, r)
	if j == nil {
		return
	}
	var req resultsIDs
	if err := readJSON(r, &req); err != nil || req.Job != j.ID || req.Run != j.PlanID {
		http.Error(w, "ids do not match the token", http.StatusBadRequest)
		return
	}
	method := r.PathValue("method")
	switch method {
	case "GetStepLogsSignedBlobURL":
		writeJSON(w, 200, map[string]any{"logs_url": s.blobURL(j, "step-"+req.Step+".log"),
			"soft_size_limit": "1048576", "blob_storage_type": "BLOB_STORAGE_TYPE_UNSPECIFIED"})
	case "GetJobLogsSignedBlobURL":
		writeJSON(w, 200, map[string]any{"logs_url": s.blobURL(j, "job.log"),
			"blob_storage_type": "BLOB_STORAGE_TYPE_UNSPECIFIED"})
	case "GetStepSummarySignedBlobURL":
		writeJSON(w, 200, map[string]any{"summary_url": s.blobURL(j, "summary-"+req.Step+".md"),
			"soft_size_limit": "1048576", "blob_storage_type": "BLOB_STORAGE_TYPE_UNSPECIFIED"})
	case "GetJobDiagLogsSignedBlobURL":
		writeJSON(w, 200, map[string]any{"diag_logs_url": s.blobURL(j, "diag.zip"),
			"blob_storage_type": "BLOB_STORAGE_TYPE_UNSPECIFIED"})
	case "CreateStepLogsMetadata", "CreateJobLogsMetadata", "CreateStepSummaryMetadata":
		writeJSON(w, 200, map[string]any{"ok": true})
	default:
		markUnknown(r)
		http.NotFound(w, r)
	}
}

// blobURL is a URL on the stub, signed with HMAC over the path and expiry,
// standing in for an Azure SAS. The runner PUTs to it with no header auth.
func (s *Server) blobURL(j *Job, name string) string {
	p := "/_blob/" + j.ID + "/" + name
	exp := strconv.FormatInt(time.Now().Add(time.Hour).Unix(), 10)
	return Base + p + "?se=" + exp + "&sig=" + url.QueryEscape(s.blobSig(p, exp))
}

func (s *Server) blobSig(path, exp string) string {
	m := hmac.New(sha256.New, s.secret)
	m.Write([]byte("blob\n" + path + "\n" + exp))
	return b64u.EncodeToString(m.Sum(nil))
}

var blobName = regexp.MustCompile(`^(step-[0-9a-f-]{36}\.log|job\.log|summary-[0-9a-f-]{36}\.md|diag\.zip)$`)

func (s *Server) blobPut(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	exp, err := strconv.ParseInt(q.Get("se"), 10, 64)
	want := s.blobSig(r.URL.Path, q.Get("se"))
	if err != nil || time.Now().Unix() > exp || !hmac.Equal([]byte(q.Get("sig")), []byte(want)) {
		deny(w, r, fmt.Errorf("bad or expired blob signature"))
		return
	}
	j := s.job(r.PathValue("job"))
	name := r.PathValue("name")
	if j == nil || !blobName.MatchString(name) {
		http.NotFound(w, r)
		return
	}
	setAuth(r, "signed-url", j.ID)
	f, err := os.OpenFile(filepath.Join(j.dir, "blobs", name), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		// If-None-Match: * semantics: a blob is written once.
		w.WriteHeader(http.StatusConflict)
		return
	}
	_, err = io.Copy(f, io.LimitReader(r.Body, 16<<20))
	f.Close()
	if err != nil {
		http.Error(w, "write failed", http.StatusInternalServerError)
		return
	}
	w.WriteHeader(http.StatusCreated)
}

// ingestSock stores the live-log frames, one JSON line each, with the
// stub's receive time.
func (s *Server) ingestSock(w http.ResponseWriter, r *http.Request) {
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
	j.mark("ingest_ws_open")
	f, err := os.OpenFile(filepath.Join(j.dir, "ingest.jsonl"), os.O_WRONLY|os.O_CREATE|os.O_APPEND, 0o600)
	if err != nil {
		return
	}
	defer f.Close()
	n := 0
	for {
		msg, code, err := ws.ReadMessage(8 << 20)
		if err != nil {
			setNote(r, fmt.Sprintf("closed after %d messages, code %d", n, code))
			return
		}
		n++
		var frame any = json.RawMessage(msg)
		if !json.Valid(msg) {
			frame = string(msg)
		}
		line, _ := json.Marshal(map[string]any{"t": now(), "frame": frame})
		_, _ = f.Write(append(line, '\n'))
		j.mu.Lock()
		j.frames++
		j.mu.Unlock()
	}
}
