// Command sanitise turns the raw capture of unit P1-01 into fixtures.
//
//	sanitise -raw ~/hotstage-spike/protocol/raw -out spikes/protocol/fixtures
//	sanitise -raw ~/hotstage-spike/protocol/raw -out spikes/protocol/fixtures -check-only
//
// It reads the flows written by tools/capture_addon.py and the runner log
// written by tools/capture.py, finds every credential (by header, by JSON
// key, by shape, plus the dummy test secret and every JIT config from
// raw/secrets), and writes one folder per job with the credentials
// replaced by typed placeholders. It then checks that no known credential
// appears in any output file, and exits 1 if one does.
//
// It never prints a credential: errors and findings carry file names,
// kinds and hash prefixes only.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
)

func jsonNumber(s string) json.Number { return json.Number(s) }

var caseIDRe = regexp.MustCompile(`^([fo][0-9]{2})-`)

func fail(format string, a ...any) {
	fmt.Fprintf(os.Stderr, "sanitise: "+format+"\n", a...)
	os.Exit(2)
}

// jobInfo reads the job's display name, run id, attempt and workflow from
// a raw acquirejob response.
func jobInfo(run *Runner) (name, workflow, runID string, attempt int) {
	for _, r := range run.Flows {
		if r.Kind != "http" || EndpointName(r.Request.Method, r.Request.URL) != "run-acquirejob" ||
			r.Response == nil || r.Response.Body == nil || r.Response.Body.Text == nil {
			continue
		}
		v, err := ParseJSON([]byte(*r.Response.Body.Text))
		if err != nil {
			continue
		}
		o, ok := v.(*Obj)
		if !ok {
			continue
		}
		name, _ = o.Get("jobDisplayName").(string)
		attempt = 1
		if cd, ok := o.Get("contextData").(*Obj); ok {
			if gh, ok := cd.Get("github").(*Obj); ok {
				if d, ok := gh.Get("d").([]any); ok {
					for _, p := range d {
						po, ok := p.(*Obj)
						if !ok {
							continue
						}
						k, _ := po.Get("k").(string)
						val := fmt.Sprint(po.Get("v"))
						switch k {
						case "run_attempt":
							fmt.Sscan(val, &attempt)
						case "run_id":
							runID = val
						case "workflow":
							workflow = val
						}
					}
				}
			}
		}
		return
	}
	return "", "", "", 0
}

// conclusion reads the job result the runner reported in completejob.
func conclusion(run *Runner) string {
	for _, r := range run.Flows {
		if r.Kind == "http" && EndpointName(r.Request.Method, r.Request.URL) == "run-completejob" &&
			r.Request.Body != nil && r.Request.Body.Text != nil {
			var b struct {
				Conclusion string `json:"conclusion"`
				Result     any    `json:"result"`
			}
			if json.Unmarshal([]byte(*r.Request.Body.Text), &b) == nil {
				if b.Conclusion != "" {
					return b.Conclusion
				}
				if b.Result != nil {
					return fmt.Sprint(b.Result)
				}
			}
		}
	}
	return ""
}

func main() {
	rawDir := flag.String("raw", "", "raw capture directory (mode 0700, outside the repository)")
	outDir := flag.String("out", "", "fixtures directory to write")
	checkOnly := flag.Bool("check-only", false, "only run the known-value check over -out")
	flag.Parse()
	if *rawDir == "" || *outDir == "" {
		fail("usage: sanitise -raw DIR -out DIR [-check-only]")
	}
	if st, err := os.Stat(*rawDir); err != nil || st.Mode().Perm()&0o077 != 0 {
		fail("%s must exist and be mode 0700", *rawDir)
	}

	runners, err := LoadRunners(*rawDir)
	if err != nil {
		fail("runners: %v", err)
	}
	all, err := LoadFlows(*rawDir, runners)
	if err != nil {
		fail("flows: %v", err)
	}

	s := NewSecrets()
	if b, err := os.ReadFile(filepath.Join(*rawDir, "secrets", "dummy-secret")); err == nil {
		s.Add("TEST-SECRET", strings.TrimSpace(string(b)))
	} else {
		fail("the dummy secret file is missing from raw/secrets")
	}
	jits, _ := filepath.Glob(filepath.Join(*rawDir, "secrets", "jit-*.txt"))
	for _, j := range jits {
		b, err := os.ReadFile(j)
		if err != nil {
			fail("%s: %v", filepath.Base(j), err)
		}
		if err := s.AddJITConfig(strings.TrimSpace(string(b))); err != nil {
			fail("%s: %v", filepath.Base(j), err)
		}
	}
	for _, r := range all {
		s.HarvestRecord(r)
	}

	if !*checkOnly {
		if _, err := os.Stat(*outDir); err == nil {
			fail("%s exists; remove it first (fixtures are generated, never edited)", *outDir)
		}
		writeAll(s, runners, *outDir)
	}

	findings, nKnown, err := s.Check(*outDir)
	if err != nil {
		fail("check: %v", err)
	}
	counts := map[string]int{}
	for _, k := range s.kind {
		counts[k]++
	}
	kinds := make([]string, 0, len(counts))
	for k := range counts {
		kinds = append(kinds, k)
	}
	sort.Strings(kinds)
	fmt.Printf("known credentials: %d distinct (%d values checked with encodings and JIT files)\n", len(s.kind), nKnown)
	for _, k := range kinds {
		fmt.Printf("  %-22s %d\n", k, counts[k])
	}
	if len(findings) > 0 {
		for _, f := range findings {
			fmt.Printf("FOUND %s in %s (%s)\n", f.Kind, f.File, f.Hash)
		}
		fmt.Printf("known-value check: FAILED, %d findings\n", len(findings))
		os.Exit(1)
	}
	fmt.Println("known-value check: clean")
}

func writeAll(s *Secrets, runners []*Runner, out string) {
	type entry struct {
		folder, runner, job, workflow, runID, result string
		attempt, flows                               int
	}
	var index []entry
	used := map[string]bool{}
	idleWritten := false
	for _, run := range runners {
		if len(run.Flows) == 0 {
			continue
		}
		name, workflow, runID, attempt := jobInfo(run)
		folder := slug(name)
		if name == "" {
			if idleWritten {
				continue
			}
			idleWritten, folder = true, "idle-runner"
		} else if attempt > 1 {
			folder = fmt.Sprintf("%s-attempt-%d", folder, attempt)
		}
		for base, i := folder, 2; used[folder]; i++ {
			folder = fmt.Sprintf("%s-%d", base, i)
		}
		used[folder] = true
		if _, err := s.WriteRunner(filepath.Join(out, folder), run); err != nil {
			fail("%s: %v", folder, err)
		}
		index = append(index, entry{folder, run.Name, name, workflow, runID, conclusion(run), attempt, len(run.Flows)})
	}
	sort.Slice(index, func(i, j int) bool { return index[i].folder < index[j].folder })
	list := []any{}
	for _, e := range index {
		o := &Obj{Keys: []string{"folder", "case", "job", "workflow", "run_id", "run_attempt", "result", "runner", "records"}}
		caseID := ""
		if m := caseIDRe.FindStringSubmatch(e.folder); m != nil {
			caseID = strings.ToUpper(m[1])
		}
		o.Vals = []any{e.folder, caseID, e.job, e.workflow, e.runID, jsonNumber(fmt.Sprint(e.attempt)), e.result, e.runner, jsonNumber(fmt.Sprint(e.flows))}
		list = append(list, o)
	}
	if err := os.WriteFile(filepath.Join(out, "index.json"), EncodeJSON(list, true), 0o644); err != nil {
		fail("index: %v", err)
	}
	fmt.Printf("wrote %d folders to %s\n", len(index), out)
}
