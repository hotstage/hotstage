package main

// Reading the raw capture: flows-<port>.jsonl written by
// tools/capture_addon.py, and runners.jsonl written by tools/capture.py.

import (
	"bufio"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
)

// Header is one header line, in order.
type Header [2]string

// Body is a captured body: text, base64, or omitted with a size and hash.
type Body struct {
	Text    *string `json:"text,omitempty"`
	Base64  *string `json:"base64,omitempty"`
	Omitted string  `json:"omitted,omitempty"`
	Size    int     `json:"size,omitempty"`
	SHA256  string  `json:"sha256,omitempty"`
}

type Request struct {
	Method      string   `json:"method"`
	URL         string   `json:"url"`
	HTTPVersion string   `json:"http_version"`
	Headers     []Header `json:"headers"`
	Body        *Body    `json:"body"`
}

type Response struct {
	Status      int      `json:"status"`
	Reason      string   `json:"reason"`
	HTTPVersion string   `json:"http_version"`
	Headers     []Header `json:"headers"`
	Body        *Body    `json:"body"`
	TStart      float64  `json:"t_start"`
	TEnd        float64  `json:"t_end"`
}

// Record is one line of a flows file: an HTTP exchange, a WebSocket
// message or the end of a WebSocket.
type Record struct {
	Kind        string          `json:"kind"`
	Seq         int             `json:"seq"`
	ID          string          `json:"id"`
	TRequest    float64         `json:"t_request"`
	TEnd        float64         `json:"t_end"`
	Request     *Request        `json:"request"`
	Response    *Response       `json:"response"`
	Error       string          `json:"error"`
	WebSocket   bool            `json:"websocket"`
	URL         string          `json:"url"`
	FromClient  bool            `json:"from_client"`
	T           float64         `json:"t"`
	Payload     *Body           `json:"payload"`
	CloseCode   *int            `json:"close_code"`
	CloseReason *string         `json:"close_reason"`
	Messages    int             `json:"messages"`
	Extra       json.RawMessage `json:"-"`
	Port        int             `json:"-"`
}

// Time is when the record happened: the request start for HTTP, the
// message time for WebSocket records.
func (r *Record) Time() float64 {
	if r.Kind == "http" || r.Kind == "http-error" {
		return r.TRequest
	}
	return r.T
}

// Runner is one runner instance: one JIT registration in one slot.
type Runner struct {
	Name     string
	ID       int
	Slot     int
	Port     int
	Start    float64
	Exit     float64
	ExitCode int
	Flows    []*Record
}

func readLines(path string, fn func([]byte) error) error {
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 1<<20), 64<<20)
	n := 0
	for sc.Scan() {
		n++
		if err := fn(sc.Bytes()); err != nil {
			// Never quote the line: it may hold a credential.
			return fmt.Errorf("%s line %d: %v", filepath.Base(path), n, err)
		}
	}
	return sc.Err()
}

// LoadRunners reads runners.jsonl into runner instances, by name.
func LoadRunners(raw string) ([]*Runner, error) {
	byName := map[string]*Runner{}
	var order []*Runner
	err := readLines(filepath.Join(raw, "runners.jsonl"), func(b []byte) error {
		var e struct {
			Event    string  `json:"event"`
			Slot     int     `json:"slot"`
			Port     int     `json:"port"`
			RunnerID int     `json:"runner_id"`
			Name     string  `json:"name"`
			RC       int     `json:"rc"`
			T        float64 `json:"t"`
		}
		if err := json.Unmarshal(b, &e); err != nil {
			return err
		}
		switch e.Event {
		case "start":
			r := &Runner{Name: e.Name, ID: e.RunnerID, Slot: e.Slot, Port: e.Port, Start: e.T, Exit: math.Inf(1)}
			byName[e.Name] = r
			order = append(order, r)
		case "exit":
			if r := byName[e.Name]; r != nil {
				r.Exit, r.ExitCode = e.T, e.RC
			}
		}
		return nil
	})
	return order, err
}

// LoadFlows reads every flows-<port>.jsonl and assigns each record to the
// runner that held that port at that time. Records outside every runner's
// lifetime (the driver's own connectivity check) are dropped.
func LoadFlows(raw string, runners []*Runner) (all []*Record, err error) {
	files, _ := filepath.Glob(filepath.Join(raw, "flows-*.jsonl"))
	sort.Strings(files)
	for _, f := range files {
		port, err := strconv.Atoi(strings.TrimSuffix(strings.TrimPrefix(filepath.Base(f), "flows-"), ".jsonl"))
		if err != nil {
			return nil, fmt.Errorf("%s: bad name", filepath.Base(f))
		}
		err = readLines(f, func(b []byte) error {
			r := &Record{}
			if err := json.Unmarshal(b, r); err != nil {
				return err
			}
			r.Port = port
			all = append(all, r)
			return nil
		})
		if err != nil {
			return nil, err
		}
	}
	sort.Slice(all, func(i, j int) bool { return all[i].Seq < all[j].Seq })
	// WebSocket messages go with the runner that opened the connection.
	owner := map[string]*Runner{}
	for _, r := range all {
		var run *Runner
		if o, ok := owner[r.ID]; ok && r.Kind != "http" && r.Kind != "http-error" {
			run = o
		} else {
			t := r.Time()
			// The latest runner on this port that had started by then.
			// Its last requests can finish just after its exit is logged,
			// and a slot's next runner starts about two seconds later.
			for _, x := range runners {
				if x.Port == r.Port && t >= x.Start-1 && t <= x.Exit+5 && (run == nil || x.Start > run.Start) {
					run = x
				}
			}
		}
		if run == nil {
			continue
		}
		owner[r.ID] = run
		run.Flows = append(run.Flows, r)
	}
	return all, nil
}
