package main

// Turning one runner's flows into a fixture folder: one file per HTTP
// exchange, named by endpoint, one frames file per WebSocket, and the
// job message (AgentJobRequestMessage) on its own.

import (
	"crypto/sha256"
	"encoding/base64"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

var (
	guidRe  = regexp.MustCompile(`(?i)^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`)
	numRe   = regexp.MustCompile(`^[0-9]+$`)
	slugRe  = regexp.MustCompile(`[^a-z0-9]+`)
	camelRe = regexp.MustCompile(`([a-z0-9])([A-Z])`)
)

func slug(s string) string {
	s = camelRe.ReplaceAllString(s, "$1-$2")
	return strings.Trim(slugRe.ReplaceAllString(strings.ToLower(s), "-"), "-")
}

// EndpointName names an exchange after the service and endpoint, for
// example broker-session-create, run-acquirejob,
// results-receiver-get-step-logs-signed-blob-url, blob-upload.
func EndpointName(method, rawURL string) string {
	u, err := url.Parse(rawURL)
	if err != nil {
		return "unparsable-url"
	}
	host := u.Hostname()
	segs := []string{}
	for _, p := range strings.Split(strings.Trim(u.Path, "/"), "/") {
		if p == "" || guidRe.MatchString(p) || numRe.MatchString(p) || len(p) > 40 {
			continue
		}
		segs = append(segs, p)
	}
	last := ""
	if len(segs) > 0 {
		last = segs[len(segs)-1]
	}
	// The runner's connectivity and DNS checks (ConnectivityAndDNSChecks).
	if last == "_dns" {
		return slug(strings.Split(host, ".")[0]) + "-dns-check"
	}
	verb := map[string]string{"POST": "create", "DELETE": "delete", "PUT": "put", "PATCH": "update", "GET": "get"}[method]
	switch {
	case host == "broker.actions.githubusercontent.com":
		if strings.HasSuffix(u.Path, ".sock") {
			return "broker-ws-" + slug(strings.TrimSuffix(last, ".sock"))
		}
		if last == "session" {
			return "broker-session-" + verb
		}
		return "broker-" + slug(last)
	case strings.HasPrefix(host, "run-actions-") || host == "run.actions.githubusercontent.com":
		return "run-" + slug(strings.Join(segs, "-"))
	case strings.HasPrefix(host, "results-receiver."):
		if len(segs) >= 3 && segs[0] == "twirp" {
			svc := segs[1][strings.LastIndex(segs[1], ".")+1:]
			return "results-" + slug(svc) + "-" + slug(segs[2])
		}
		if strings.HasSuffix(u.Path, ".sock") {
			return "results-ws-" + slug(strings.TrimSuffix(last, ".sock"))
		}
		return "results-" + slug(strings.Join(segs, "-"))
	case strings.HasSuffix(host, ".blob.core.windows.net"):
		return "blob-" + strings.ToLower(method)
	case strings.HasPrefix(host, "pipelines") && strings.HasSuffix(host, ".actions.githubusercontent.com"):
		return "pipelines-" + slug(strings.Join(segs, "-"))
	case host == "token.actions.githubusercontent.com":
		return "token-" + slug(strings.Join(segs, "-"))
	case host == "api.github.com":
		if len(segs) >= 4 && segs[0] == "repos" {
			return "api-repos-" + slug(strings.Join(segs[3:], "-"))
		}
		return "api-" + slug(strings.Join(segs, "-"))
	case host == "github.com":
		return "git-" + slug(last)
	case host == "codeload.github.com":
		if strings.Contains(u.Path, "/tar.gz/") {
			return "codeload-tarball"
		}
		return "codeload-" + slug(last)
	}
	first := strings.Split(host, ".")[0]
	return slug(first) + "-" + slug(strings.Join(segs, "-"))
}

func contentType(h []Header) string {
	for _, kv := range h {
		if strings.EqualFold(kv[0], "content-type") {
			return strings.ToLower(kv[1])
		}
	}
	return ""
}

// HarvestRecord finds the credentials in one raw record.
func (s *Secrets) HarvestRecord(r *Record) {
	harvestBody := func(b *Body, ctype string) {
		if b == nil || b.Text == nil {
			return
		}
		if strings.Contains(ctype, "x-www-form-urlencoded") {
			s.HarvestForm(*b.Text)
		}
		s.HarvestString(*b.Text)
	}
	if r.Request != nil {
		s.HarvestString(r.Request.URL)
		for _, h := range r.Request.Headers {
			s.HarvestHeader(h[0], h[1])
		}
		harvestBody(r.Request.Body, contentType(r.Request.Headers))
	}
	if r.Response != nil {
		for _, h := range r.Response.Headers {
			s.HarvestHeader(h[0], h[1])
		}
		harvestBody(r.Response.Body, contentType(r.Response.Headers))
	}
	if r.Payload != nil {
		harvestBody(r.Payload, "")
		if r.Payload.Base64 != nil {
			if raw, err := base64.StdEncoding.DecodeString(*r.Payload.Base64); err == nil {
				s.HarvestString(string(raw))
			}
		}
	}
	s.HarvestString(r.URL)
}

// sanitiseHeaders keeps every header name, and the scheme of an
// Authorization header, and replaces the credentials in every value.
// HarvestHeader has already recorded each credential, so a literal
// replacement covers them.
func (s *Secrets) sanitiseHeaders(h []Header) []any {
	out := []any{}
	for _, kv := range h {
		out = append(out, []any{kv[0], s.ReplaceText(kv[1])})
	}
	return out
}

// sanitiseBody returns a JSON value for a body: parsed JSON under "json",
// a form under "form" (names kept, credential values replaced), text under
// "text", or the size and hash of an omitted body.
func (s *Secrets) sanitiseBody(b *Body, ctype string) any {
	if b == nil {
		return nil
	}
	o := &Obj{}
	switch {
	case b.Omitted != "":
		o.Keys = []string{"omitted", "size", "sha256"}
		o.Vals = []any{b.Omitted, numberOf(b.Size), b.SHA256}
	case b.Text != nil && strings.Contains(ctype, "x-www-form-urlencoded"):
		vals, err := url.ParseQuery(*b.Text)
		if err != nil {
			o.Keys, o.Vals = []string{"text"}, []any{s.ReplaceText(*b.Text)}
			break
		}
		form := &Obj{}
		for _, pair := range strings.Split(*b.Text, "&") {
			k, _, _ := strings.Cut(pair, "=")
			k, _ = url.QueryUnescape(k)
			form.Keys = append(form.Keys, k)
			form.Vals = append(form.Vals, s.Replace(k, vals.Get(k)))
		}
		o.Keys, o.Vals = []string{"form"}, []any{form}
	case b.Text != nil:
		if v, err := ParseJSON([]byte(*b.Text)); err == nil && strings.TrimSpace(*b.Text) != "" {
			o.Keys, o.Vals = []string{"json"}, []any{s.sanitiseTree(v)}
		} else {
			o.Keys, o.Vals = []string{"text"}, []any{s.ReplaceText(*b.Text)}
		}
	case b.Base64 != nil:
		raw, _ := base64.StdEncoding.DecodeString(*b.Base64)
		clean := s.ReplaceText(string(raw))
		o.Keys, o.Vals = []string{"base64"}, []any{base64.StdEncoding.EncodeToString([]byte(clean))}
		if clean != string(raw) {
			o.Keys = append(o.Keys, "note")
			o.Vals = append(o.Vals, "credentials replaced inside binary content; byte offsets changed")
		}
	}
	return o
}

// sanitiseTree replaces credentials in a parsed JSON value. Strings that
// hold a JSON document (the broker message body, for one) are sanitised
// as JSON and re-encoded compactly, keeping their key order.
func (s *Secrets) sanitiseTree(v any) any {
	return Walk(v, "", func(key, str string) string {
		t := strings.TrimSpace(str)
		if len(t) > 1 && (t[0] == '{' || t[0] == '[') {
			if inner, err := ParseJSON([]byte(t)); err == nil {
				return string(EncodeJSON(s.sanitiseTree(inner), false))
			}
		}
		return s.Replace(key, str)
	})
}

func numberOf(n int) any { return jsonNumber(fmt.Sprint(n)) }

// shareLarge moves a body of more than 16 KiB to fixtures/shared/, named by
// endpoint and content hash, and returns a reference to it. Identical
// bodies (the location service's connectionData, sent to every runner)
// are then stored once.
func shareLarge(dir, name string, body any) (any, error) {
	enc := EncodeJSON(body, true)
	if len(enc) <= 16<<10 {
		return body, nil
	}
	sum := sha256.Sum256(enc)
	file := fmt.Sprintf("%s-%x.json", name, sum[:6])
	shared := filepath.Join(filepath.Dir(dir), "shared")
	if err := os.MkdirAll(shared, 0o755); err != nil {
		return nil, err
	}
	path := filepath.Join(shared, file)
	if _, err := os.Stat(path); err != nil {
		if err := os.WriteFile(path, enc, 0o644); err != nil {
			return nil, err
		}
	}
	return &Obj{Keys: []string{"body_in_file"}, Vals: []any{"../shared/" + file}}, nil
}

// WriteRunner writes one runner's fixture folder and returns the parsed,
// sanitised job message (nil if the runner never got a job).
func (s *Secrets) WriteRunner(dir string, run *Runner) (jobMsg any, err error) {
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return nil, err
	}
	n := 0
	wsFile := map[string]*os.File{}
	defer func() {
		for _, f := range wsFile {
			f.Close()
		}
	}()
	for _, r := range run.Flows {
		rel := fmt.Sprintf("%.3f", r.Time()-run.Start)
		switch r.Kind {
		case "http", "http-error":
			n++
			name := EndpointName(r.Request.Method, r.Request.URL)
			o := &Obj{}
			o.Keys = append(o.Keys, "seconds_after_runner_start")
			o.Vals = append(o.Vals, jsonNumber(rel))
			req := &Obj{Keys: []string{"method", "url", "http_version", "headers", "body"}}
			req.Vals = []any{r.Request.Method, s.ReplaceText(r.Request.URL), r.Request.HTTPVersion,
				s.sanitiseHeaders(r.Request.Headers), s.sanitiseBody(r.Request.Body, contentType(r.Request.Headers))}
			o.Keys = append(o.Keys, "request")
			o.Vals = append(o.Vals, req)
			if r.Response != nil {
				resp := &Obj{Keys: []string{"status", "reason", "http_version", "headers", "body", "seconds_to_respond"}}
				body := s.sanitiseBody(r.Response.Body, contentType(r.Response.Headers))
				if name == "run-acquirejob" {
					body = &Obj{Keys: []string{"json_in_file"}, Vals: []any{"job-message.json"}}
				} else if body, err = shareLarge(dir, name, body); err != nil {
					return nil, err
				}
				resp.Vals = []any{numberOf(r.Response.Status), r.Response.Reason, r.Response.HTTPVersion,
					s.sanitiseHeaders(r.Response.Headers), body,
					jsonNumber(fmt.Sprintf("%.3f", r.Response.TEnd-r.TRequest))}
				o.Keys = append(o.Keys, "response")
				o.Vals = append(o.Vals, resp)
			}
			if r.Error != "" {
				o.Keys = append(o.Keys, "error")
				o.Vals = append(o.Vals, s.ReplaceText(r.Error))
			}
			if r.WebSocket {
				o.Keys = append(o.Keys, "websocket_frames_file")
				o.Vals = append(o.Vals, fmt.Sprintf("%03d-%s-frames.jsonl", n, name))
				f, err := os.Create(filepath.Join(dir, fmt.Sprintf("%03d-%s-frames.jsonl", n, name)))
				if err != nil {
					return nil, err
				}
				wsFile[r.ID] = f
			}
			if err := os.WriteFile(filepath.Join(dir, fmt.Sprintf("%03d-%s.json", n, name)), EncodeJSON(o, true), 0o644); err != nil {
				return nil, err
			}
			if name == "run-acquirejob" && r.Response != nil && r.Response.Body != nil && r.Response.Body.Text != nil {
				if v, err := ParseJSON([]byte(*r.Response.Body.Text)); err == nil {
					jobMsg = s.sanitiseTree(v)
					if err := os.WriteFile(filepath.Join(dir, "job-message.json"), EncodeJSON(jobMsg, true), 0o644); err != nil {
						return nil, err
					}
				}
			}
		case "ws-message", "ws-end":
			f := wsFile[r.ID]
			if f == nil {
				continue
			}
			o := &Obj{Keys: []string{"seconds_after_runner_start", "kind"}, Vals: []any{jsonNumber(rel), r.Kind}}
			if r.Kind == "ws-message" {
				o.Keys = append(o.Keys, "from_client", "payload")
				o.Vals = append(o.Vals, r.FromClient, s.sanitiseBody(r.Payload, ""))
			} else {
				code := any(nil)
				if r.CloseCode != nil {
					code = numberOf(*r.CloseCode)
				}
				reason := ""
				if r.CloseReason != nil {
					reason = *r.CloseReason
				}
				o.Keys = append(o.Keys, "close_code", "close_reason", "messages")
				o.Vals = append(o.Vals, code, s.ReplaceText(reason), numberOf(r.Messages))
			}
			if _, err := f.Write(EncodeJSON(o, false)); err != nil {
				return nil, err
			}
			if _, err := f.Write([]byte("\n")); err != nil {
				return nil, err
			}
		}
	}
	return jobMsg, nil
}
