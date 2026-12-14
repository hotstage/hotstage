package main

import (
	"net/http"
	"net/http/cgi"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
)

// Actions resolution (the launch service), the codeload stand-in and the
// git endpoint. Everything is local: the checkout tarball was fetched from
// github.com once, before any run, and its SHA-256 recorded (README.md).

var shaRE = regexp.MustCompile(`^[0-9a-f]{40}$`)

func (s *Server) resolveActions(w http.ResponseWriter, r *http.Request) {
	j := s.authJob(w, r)
	if j == nil {
		return
	}
	if r.PathValue("plan") != j.PlanID || r.PathValue("job") != j.ID {
		http.Error(w, "plan or job does not match the token", http.StatusBadRequest)
		return
	}
	var req struct {
		Actions []struct {
			Action  string `json:"action"`
			Version string `json:"version"`
		} `json:"actions"`
	}
	if err := readJSON(r, &req); err != nil {
		http.Error(w, "bad body", http.StatusBadRequest)
		return
	}
	actions := map[string]any{}
	errs := map[string]any{}
	for _, a := range req.Actions {
		key := a.Action + "@" + a.Version
		if a.Action != "actions/checkout" || a.Version != s.o.CheckoutAt {
			// Only the one pre-fetched action exists offline.
			errs[key] = map[string]any{"message": "not available in the stub: only actions/checkout@" + s.o.CheckoutAt}
			setNote(r, "unresolvable action")
			continue
		}
		actions[key] = map[string]any{
			"repository_id": 1, "name": a.Action, "resolved_name": a.Action, "version": a.Version,
			"resolved_sha": a.Version,
			"tar_url":      Base + "/_codeload/" + a.Action + "/tar.gz/" + a.Version,
			"zip_url":      Base + "/_codeload/" + a.Action + "/zip/" + a.Version,
			// null: the runner falls back to github.token, sent as Basic
			// x-access-token (ActionManager.cs CreateAuthHeader).
			"authentication":  nil,
			"package_details": nil,
		}
	}
	j.mark("actions_resolved")
	writeJSON(w, 200, map[string]any{"actions": actions, "errors": errs})
}

func (s *Server) tarball(w http.ResponseWriter, r *http.Request) {
	j := s.authBasic(w, r)
	if j == nil {
		return
	}
	owner, repo, sha := r.PathValue("owner"), r.PathValue("repo"), r.PathValue("sha")
	if owner != "actions" || repo != "checkout" || !shaRE.MatchString(sha) {
		http.NotFound(w, r)
		return
	}
	p := filepath.Join(s.o.Actions, owner, repo, sha+".tar.gz")
	f, err := os.Open(p)
	if err != nil {
		http.NotFound(w, r)
		return
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		http.Error(w, "stat failed", http.StatusInternalServerError)
		return
	}
	j.mark("tarball_served")
	w.Header().Set("Content-Type", "application/x-gzip")
	http.ServeContent(w, r, sha+".tar.gz", st.ModTime(), f)
}

var repoPart = regexp.MustCompile(`^[a-z0-9][a-z0-9-]{0,38}$`)

// git serves the test repository read-only over smart HTTP through
// "git http-backend" (CGI). No shell is involved: the request reaches git
// only as CGI environment variables, and the path is checked first.
func (s *Server) git(w http.ResponseWriter, r *http.Request) {
	owner, repo := r.PathValue("owner"), r.PathValue("repo")
	if !repoPart.MatchString(owner) || !repoPart.MatchString(repo) {
		http.NotFound(w, r)
		return
	}
	if r.Method == http.MethodGet && r.URL.Query().Get("service") != "git-upload-pack" {
		http.Error(w, "read only", http.StatusForbidden)
		return
	}
	if st, err := os.Stat(filepath.Join(s.o.Repos, owner, repo)); err != nil || !st.IsDir() {
		http.NotFound(w, r)
		return
	}
	j := s.authBasic(w, r)
	if j == nil {
		return
	}
	j.mark("git_" + filepath.Base(r.URL.Path))
	// git needs no credential of its own; don't hand it the header.
	r.Header.Del("Authorization")
	gitBin, err := exec.LookPath("git")
	if err != nil {
		http.Error(w, "git missing", http.StatusInternalServerError)
		return
	}
	h := &cgi.Handler{
		Path: gitBin,
		Args: []string{"http-backend"},
		Env: []string{
			"GIT_PROJECT_ROOT=" + s.o.Repos,
			"GIT_HTTP_EXPORT_ALL=1",
			"GIT_CONFIG_NOSYSTEM=1",
			"HOME=" + s.o.Repos,
		},
		InheritEnv: []string{"PATH"},
	}
	h.ServeHTTP(w, r)
}
