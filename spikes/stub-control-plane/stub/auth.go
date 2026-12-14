package main

import (
	"crypto"
	"crypto/hmac"
	"crypto/rand"
	"crypto/rsa"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"
)

var b64u = base64.RawURLEncoding

// Token kinds the stub issues. A token of one kind is refused where the
// other is expected, as GitHub's scopes would refuse it (P1-01 report §1).
const (
	kindRunner = "runner" // from the token exchange: broker and acquirejob
	kindJob    = "job"    // SystemVssConnection: run service, launch, Results
)

type claims struct {
	Iss   string `json:"iss"`
	Sub   string `json:"sub"`
	Aud   string `json:"aud,omitempty"`
	Kind  string `json:"kind,omitempty"`
	Exp   int64  `json:"exp"`
	Nbf   int64  `json:"nbf"`
	Iat   int64  `json:"iat,omitempty"`
	Jti   string `json:"jti,omitempty"`
	OrcID string `json:"orch_id,omitempty"`
}

func randHex(n int) string {
	b := make([]byte, n)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	return hex.EncodeToString(b)
}

func newUUID() string {
	b := make([]byte, 16)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	b[6] = b[6]&0x0f | 0x40
	b[8] = b[8]&0x3f | 0x80
	h := hex.EncodeToString(b)
	return h[0:8] + "-" + h[8:12] + "-" + h[12:16] + "-" + h[16:20] + "-" + h[20:]
}

// issue signs an HS256 JWT with the stub's own secret. The runner parses
// the job token's claims (JobDispatcher reads orch_id), so tokens are JWTs.
func (s *Server) issue(kind, sub, orch string, ttl time.Duration) string {
	now := time.Now()
	c := claims{Iss: "hotstage-stub", Sub: sub, Kind: kind, Iat: now.Unix(), Nbf: now.Add(-time.Minute).Unix(),
		Exp: now.Add(ttl).Unix(), Jti: newUUID(), OrcID: orch}
	h, _ := json.Marshal(map[string]string{"alg": "HS256", "typ": "JWT"})
	p, _ := json.Marshal(c)
	in := b64u.EncodeToString(h) + "." + b64u.EncodeToString(p)
	m := hmac.New(sha256.New, s.secret)
	m.Write([]byte(in))
	return in + "." + b64u.EncodeToString(m.Sum(nil))
}

// verifyOwn checks a token the stub issued: signature, kind and lifetime.
func (s *Server) verifyOwn(tok, kind string) (*claims, error) {
	parts := strings.Split(tok, ".")
	if len(parts) != 3 {
		return nil, errors.New("malformed token")
	}
	m := hmac.New(sha256.New, s.secret)
	m.Write([]byte(parts[0] + "." + parts[1]))
	sig, err := b64u.DecodeString(parts[2])
	if err != nil || !hmac.Equal(sig, m.Sum(nil)) {
		return nil, errors.New("bad signature")
	}
	var c claims
	if err := decodePart(parts[1], &c); err != nil {
		return nil, err
	}
	now := time.Now().Unix()
	if c.Kind != kind {
		return nil, fmt.Errorf("token kind %q where %q is required", c.Kind, kind)
	}
	if now >= c.Exp || now < c.Nbf {
		return nil, errors.New("token expired or not yet valid")
	}
	return &c, nil
}

func decodePart(part string, v any) error {
	raw, err := b64u.DecodeString(part)
	if err != nil {
		return errors.New("bad base64url")
	}
	return json.Unmarshal(raw, v)
}

// bearer returns the token in "Authorization: Bearer ...", or "".
func bearer(r *http.Request) string {
	a := r.Header.Get("Authorization")
	if len(a) > 7 && strings.EqualFold(a[:7], "bearer ") {
		return strings.TrimSpace(a[7:])
	}
	return ""
}

// authRunner checks a runner token and returns its runner.
func (s *Server) authRunner(w http.ResponseWriter, r *http.Request) *Runner {
	c, err := s.verifyOwn(bearer(r), kindRunner)
	if err == nil {
		s.mu.Lock()
		rn := s.runnersByClient[c.Sub]
		s.mu.Unlock()
		if rn != nil && !rn.gone {
			setAuth(r, "runner", "")
			return rn
		}
		err = errors.New("unknown or removed runner")
	}
	deny(w, r, err)
	return nil
}

// authJob checks a job token against the job it names; the token is only
// good while that job is live and must be the one the stub handed out.
func (s *Server) authJob(w http.ResponseWriter, r *http.Request) *Job {
	tok := bearer(r)
	c, err := s.verifyOwn(tok, kindJob)
	if err == nil {
		s.mu.Lock()
		j := s.jobs[c.Sub]
		s.mu.Unlock()
		switch {
		case j == nil:
			err = errors.New("unknown job")
		case subtle.ConstantTimeCompare([]byte(tok), []byte(j.JobToken)) != 1:
			err = errors.New("not this job's current token")
		case j.revoked():
			err = errors.New("job token revoked: job completed")
		default:
			setAuth(r, "job", j.ID)
			return j
		}
	}
	deny(w, r, err)
	return nil
}

// authBasic checks "Basic x-access-token:<github.token>" (codeload, git).
func (s *Server) authBasic(w http.ResponseWriter, r *http.Request) *Job {
	user, pass, ok := r.BasicAuth()
	if ok && user == "x-access-token" {
		s.mu.Lock()
		defer s.mu.Unlock()
		for _, j := range s.jobs {
			if subtle.ConstantTimeCompare([]byte(pass), []byte(j.GitToken)) == 1 && !j.revoked() {
				setAuth(r, "basic", j.ID)
				return j
			}
		}
	}
	w.Header().Set("WWW-Authenticate", `Basic realm="hotstage"`)
	deny(w, r, errors.New("missing or wrong basic credentials"))
	return nil
}

// deny answers 401. The reason goes to the request log; it never contains
// the token itself.
func deny(w http.ResponseWriter, r *http.Request, err error) {
	setNote(r, "denied: "+err.Error())
	http.Error(w, "unauthorised", http.StatusUnauthorized)
}

// verifyAssertion checks the runner's client assertion (RS256, signed with
// the key in its JIT config), as GitHub's token service would.
func (s *Server) verifyAssertion(assertion, aud string) (*Runner, error) {
	parts := strings.Split(assertion, ".")
	if len(parts) != 3 {
		return nil, errors.New("malformed assertion")
	}
	var hdr struct {
		Alg string `json:"alg"`
	}
	var c claims
	if err := decodePart(parts[0], &hdr); err != nil {
		return nil, err
	}
	if err := decodePart(parts[1], &c); err != nil {
		return nil, err
	}
	if hdr.Alg != "RS256" {
		return nil, fmt.Errorf("alg %q is not RS256", hdr.Alg)
	}
	s.mu.Lock()
	rn := s.runnersByClient[c.Iss]
	s.mu.Unlock()
	if rn == nil || rn.gone {
		return nil, errors.New("unknown client")
	}
	sig, err := b64u.DecodeString(parts[2])
	if err != nil {
		return nil, errors.New("bad signature encoding")
	}
	sum := sha256.Sum256([]byte(parts[0] + "." + parts[1]))
	if err := rsa.VerifyPKCS1v15(rn.Pub, crypto.SHA256, sum[:], sig); err != nil {
		return nil, errors.New("signature does not verify with this runner's key")
	}
	now := time.Now().Unix()
	const skew = 120
	switch {
	case c.Sub != c.Iss:
		return nil, errors.New("sub differs from iss")
	case c.Aud != aud:
		return nil, errors.New("aud is not this token endpoint")
	case now+skew < c.Nbf || now-skew >= c.Exp:
		return nil, errors.New("assertion outside its lifetime")
	case c.Exp-c.Nbf > 600:
		return nil, errors.New("assertion lifetime over 10 minutes")
	case c.Jti == "":
		return nil, errors.New("no jti")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if rn.jtis[c.Jti] {
		return nil, errors.New("assertion replayed")
	}
	rn.jtis[c.Jti] = true
	return rn, nil
}

// token is the OAuth token endpoint (client_credentials, JWT bearer).
func (s *Server) token(w http.ResponseWriter, r *http.Request) {
	if err := r.ParseForm(); err != nil {
		http.Error(w, "bad form", http.StatusBadRequest)
		return
	}
	if r.PostForm.Get("grant_type") != "client_credentials" ||
		r.PostForm.Get("client_assertion_type") != "urn:ietf:params:oauth:client-assertion-type:jwt-bearer" {
		http.Error(w, "unsupported grant", http.StatusBadRequest)
		return
	}
	rn, err := s.verifyAssertion(r.PostForm.Get("client_assertion"), Base+"/_pipelines/_apis/oauth2/token")
	if err != nil {
		deny(w, r, err)
		return
	}
	setAuth(r, "assertion", "")
	writeJSON(w, 200, map[string]any{
		"access_token": s.issue(kindRunner, rn.ClientID, "", 50*time.Minute),
		"expires_in":   2999,
		"token_type":   "JWT",
	})
}
