package main

// The sanitiser's own check (the first of the two independent scans): no
// credential the sanitiser knows of, raw or in a common encoding, may
// appear in any output file, and no output file may still match a
// credential pattern. Findings name the file, the kind and a SHA-256
// prefix of the value, never the value itself.

import (
	"bytes"
	"crypto/sha256"
	"encoding/base64"
	"fmt"
	"io/fs"
	"net/url"
	"os"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
	"sync"
)

// Finding is one credential found in an output file.
type Finding struct {
	File, Kind, Hash string
}

func hashPrefix(v string) string {
	sum := sha256.Sum256([]byte(v))
	return fmt.Sprintf("sha256:%x", sum[:6])
}

// knownValues lists every value that must not appear, with its kind.
func (s *Secrets) knownValues() map[string]string {
	known := map[string]string{}
	add := func(kind, v string) {
		if len(v) >= 8 && !(strings.HasPrefix(v, "<") && strings.HasSuffix(v, ">")) {
			known[v] = kind
		}
	}
	for v, kind := range s.kind {
		add(kind, v)
		if len(v) >= 12 {
			add(kind+" (base64)", base64.StdEncoding.EncodeToString([]byte(v)))
			add(kind+" (base64url)", base64.RawURLEncoding.EncodeToString([]byte(v)))
			add(kind+" (url-encoded)", url.QueryEscape(v))
		}
	}
	for v, kind := range s.extra {
		add(kind, v)
	}
	return known
}

// Check scans every file under dir. It runs one goroutine per CPU.
func (s *Secrets) Check(dir string) ([]Finding, int, error) {
	known := s.knownValues()
	type kv struct{ v, kind string }
	list := make([]kv, 0, len(known))
	for v, k := range known {
		list = append(list, kv{v, k})
	}
	var files []string
	err := filepath.WalkDir(dir, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if !d.IsDir() {
			files = append(files, p)
		}
		return nil
	})
	if err != nil {
		return nil, 0, err
	}
	var (
		mu       sync.Mutex
		findings []Finding
		wg       sync.WaitGroup
		firstErr error
	)
	work := make(chan string)
	for i := 0; i < runtime.NumCPU(); i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for p := range work {
				data, err := os.ReadFile(p)
				rel, _ := filepath.Rel(dir, p)
				var local []Finding
				if err != nil {
					mu.Lock()
					firstErr = err
					mu.Unlock()
					continue
				}
				for _, x := range list {
					if bytes.Contains(data, []byte(x.v)) {
						local = append(local, Finding{rel, x.kind, hashPrefix(x.v)})
					}
				}
				text := string(data)
				for _, m := range jwtRe.FindAllString(text, -1) {
					local = append(local, Finding{rel, "JWT pattern", hashPrefix(m)})
				}
				for _, m := range ghTokenRe.FindAllString(text, -1) {
					local = append(local, Finding{rel, "GitHub token pattern", hashPrefix(m)})
				}
				for _, m := range queryCredRe.FindAllStringSubmatch(text, -1) {
					if !strings.HasPrefix(m[2], "<") && !strings.HasPrefix(m[2], `<`) {
						local = append(local, Finding{rel, "credential query parameter " + strings.Trim(m[1], "?&="), hashPrefix(m[2])})
					}
				}
				if len(local) > 0 {
					mu.Lock()
					findings = append(findings, local...)
					mu.Unlock()
				}
			}
		}()
	}
	for _, f := range files {
		work <- f
	}
	close(work)
	wg.Wait()
	sort.Slice(findings, func(i, j int) bool {
		if findings[i].File != findings[j].File {
			return findings[i].File < findings[j].File
		}
		return findings[i].Kind < findings[j].Kind
	})
	return findings, len(known), firstErr
}
