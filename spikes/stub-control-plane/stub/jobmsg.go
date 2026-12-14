package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"strconv"
	"strings"
)

// The job message is P1-01's captured hello-world message (fixture
// f02-run/job-message.json) with GitHub's URLs, IDs and tokens replaced by
// the stub's, and the steps replaced by the case's. There is no workflow
// parser here (that is P1-16).

func loadTemplate(path string) (map[string]any, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var m map[string]any
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	if err := d.Decode(&m); err != nil {
		return nil, err
	}
	if m["messageType"] != "RunnerJobRequest" {
		return nil, fmt.Errorf("%s is not a RunnerJobRequest", path)
	}
	return m, nil
}

// clone deep-copies the template through JSON.
func clone(m map[string]any) map[string]any {
	raw, _ := json.Marshal(m)
	var out map[string]any
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	_ = d.Decode(&out)
	return out
}

// Template tokens, as the runner's TemplateToken JSON: type 0 is a string
// literal, 2 a mapping, 3 an expression.
func lit(s string) map[string]any  { return map[string]any{"type": 0, "lit": s} }
func expr(s string) map[string]any { return map[string]any{"type": 3, "expr": s} }

// Context data, as the runner's PipelineContextData JSON: a bare string,
// bool or number, or {"t": 2, "d": [{"k": ..., "v": ...}]} for a dictionary.
type kv = [2]any

func dict(pairs ...kv) map[string]any {
	d := make([]any, 0, len(pairs))
	for _, p := range pairs {
		d = append(d, map[string]any{"k": p[0], "v": p[1]})
	}
	return map[string]any{"t": 2, "d": d}
}

func (s *Server) buildMessage(j *Job) ([]byte, error) {
	c, ok := cases[j.Spec.Case]
	if !ok {
		return nil, fmt.Errorf("unknown case %q", j.Spec.Case)
	}
	m := clone(s.tpl)
	orch := j.PlanID + "." + j.Case + ".__default"
	wfRef := "hotstage/hello/.github/workflows/hotstage-spike.yml@refs/heads/main"

	m["plan"] = map[string]any{"planType": "actions", "version": 0, "planId": j.PlanID, "artifactUri": "", "artifactLocation": ""}
	m["timeline"] = map[string]any{"id": j.PlanID, "changeId": 0, "location": nil}
	m["jobId"] = j.ID
	m["jobDisplayName"] = j.Case
	m["jobName"] = "__default"
	m["fileTable"] = []any{".github/workflows/hotstage-spike.yml"}
	m["mask"] = []any{}
	m["billingOwnerId"] = "hotstage"
	m["steps"] = c.Steps(j.Spec)
	m["jobOutputs"] = c.Outputs

	vars := m["variables"].(map[string]any)
	secret := map[string]any{"value": j.GitToken, "isSecret": true}
	for k, v := range map[string]any{
		"github_token":                          secret,
		"system.github.token":                   secret,
		"system.github.job":                     map[string]any{"value": j.Case},
		"system.phaseDisplayName":               map[string]any{"value": j.Case},
		"system.github.launch_endpoint":         map[string]any{"value": Base},
		"system.github.results_endpoint":        map[string]any{"value": Base + "/_results/"},
		"system.orchestrationId":                map[string]any{"value": orch},
		"system.runner.brokerwebsocketprobeurl": map[string]any{"value": "wss://" + Host + "/_broker/_ws/ping.sock"},
	} {
		if _, ok := vars[k]; !ok {
			return nil, fmt.Errorf("template has no variable %q", k)
		}
		vars[k] = v
	}

	checks, _ := json.Marshal([]string{Base + "/_broker/health", Base + "/_token/ready", Base + "/_run/health"})
	m["resources"] = map[string]any{"endpoints": []any{map[string]any{
		"data": map[string]any{
			"ServerId": "", "ServerName": "", "CacheServerUrl": "",
			"FeedStreamUrl":       "wss://" + Host + "/_results/_ws/ingest.sock",
			"ResultsServiceUrl":   Base + "/_results/",
			"PipelinesServiceUrl": Base + "/_pipelines/",
			"GenerateIdTokenUrl":  "", "ConnectivityChecks": string(checks), "ConnectivityAndDNSChecks": "",
		},
		"name": "SystemVssConnection", "url": Base + "/_run/",
		"authorization": map[string]any{"parameters": map[string]any{"AccessToken": j.JobToken}, "scheme": "OAuth"},
		"isShared":      false, "isReady": true,
	}}}

	ctx := m["contextData"].(map[string]any)
	ctx["github"] = dict(
		kv{"ref", "refs/heads/main"}, kv{"sha", s.repoSHA}, kv{"repository", "hotstage/hello"},
		kv{"repository_owner", "hotstage"}, kv{"repository_owner_id", "1"},
		kv{"repositoryUrl", "git://" + Host + "/hotstage/hello.git"}, kv{"run_id", "1"},
		kv{"run_number", "1"}, kv{"retention_days", "90"}, kv{"run_attempt", "1"},
		kv{"artifact_cache_size_limit", "10"}, kv{"repository_visibility", "private"},
		kv{"actor_id", "1"}, kv{"actor", "hotstage"}, kv{"workflow", "hotstage-spike"},
		kv{"head_ref", ""}, kv{"base_ref", ""}, kv{"event_name", "workflow_dispatch"},
		// Sent explicitly (brief §3.6): with them empty the runner would
		// fill in GitHubUrl-based values itself (JobExtension.cs:225-235).
		kv{"server_url", Base}, kv{"api_url", Base + "/api/v3"}, kv{"graphql_url", Base + "/api/graphql"},
		kv{"ref_name", "main"}, kv{"ref_protected", false}, kv{"ref_type", "branch"},
		kv{"secret_source", "Actions"},
		kv{"event", dict(kv{"inputs", nil}, kv{"ref", "refs/heads/main"},
			kv{"repository", dict(kv{"name", "hello"}, kv{"full_name", "hotstage/hello"},
				kv{"owner", dict(kv{"login", "hotstage"})})})},
		kv{"workflow_ref", wfRef}, kv{"workflow_sha", s.repoSHA}, kv{"repository_id", "1"},
		kv{"triggering_actor", "hotstage"},
	)
	ctx["job"] = dict(kv{"check_run_id", 1}, kv{"workflow_ref", wfRef}, kv{"workflow_sha", s.repoSHA},
		kv{"workflow_repository", "hotstage/hello"}, kv{"workflow_file_path", ".github/workflows/hotstage-spike.yml"})

	for _, p := range j.Spec.Drop {
		if err := drop(m, p); err != nil {
			return nil, err
		}
	}
	return json.Marshal(m)
}

// drop removes one field for the minimum-fields test. A path is split on
// "/"; a number indexes a list, and a name inside a context dictionary
// ({"t": 2, "d": [...]}) matches its "k".
func drop(m map[string]any, path string) error {
	parts := strings.Split(path, "/")
	var cur any = m
parts:
	for i, p := range parts {
		last := i == len(parts)-1
		switch t := cur.(type) {
		case map[string]any:
			if d, ok := t["d"].([]any); ok && t["t"] != nil {
				for k, e := range d {
					if em, ok := e.(map[string]any); ok && em["k"] == p {
						if last {
							t["d"] = append(d[:k:k], d[k+1:]...)
							return nil
						}
						cur = em["v"]
						continue parts
					}
				}
				return fmt.Errorf("drop %s: no key %q", path, p)
			}
			v, ok := t[p]
			if !ok {
				return fmt.Errorf("drop %s: no field %q", path, p)
			}
			if last {
				delete(t, p)
				return nil
			}
			cur = v
		case []any:
			n, err := strconv.Atoi(p)
			if err != nil || n < 0 || n >= len(t) {
				return fmt.Errorf("drop %s: bad index %q", path, p)
			}
			if last {
				return fmt.Errorf("drop %s: dropping a list item is not supported", path)
			}
			cur = t[n]
		default:
			return fmt.Errorf("drop %s: cannot descend into %q", path, p)
		}
	}
	return nil
}
