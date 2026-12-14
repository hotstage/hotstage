package main

// Finding and replacing credentials. Every credential becomes a typed
// placeholder that keeps its shape, numbered per kind so that a fixture
// still shows where the same token is used twice: <OAUTH-TOKEN#3>,
// <JWT#2:{header}.{claims}.signature-removed>, <SAS-SIG#7>.

import (
	"encoding/base64"
	"encoding/json"
	"fmt"
	"net/url"
	"regexp"
	"sort"
	"strings"
)

var (
	jwtRe = regexp.MustCompile(`eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{16,}`)
	// GitHub tokens: ghp_, gho_, ghu_, ghs_, ghr_ and fine-grained PATs.
	ghTokenRe = regexp.MustCompile(`\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b`)
	// Query parameters that carry a credential, in URLs inside any string.
	queryCredRe = regexp.MustCompile(`(?i)([?&](?:sig|signature|token|access_token|code|jwt)=)([^&"'\s<>]+)`)
)

// Keys whose string values are always credentials (compared
// case-insensitively, also as the "k" of a k/v pair).
var credentialKeys = map[string]string{
	"token":                 "TOKEN",
	"accesstoken":           "OAUTH-TOKEN",
	"access_token":          "OAUTH-TOKEN",
	"refresh_token":         "REFRESH-TOKEN",
	"id_token":              "ID-TOKEN",
	"client_assertion":      "CLIENT-ASSERTION",
	"password":              "PASSWORD",
	"jitconfig":             "JIT-CONFIG",
	"encoded_jit_config":    "JIT-CONFIG",
	"sig":                   "SAS-SIG",
	"signature":             "SIGNATURE",
	"runtime_token":         "RUNTIME-TOKEN",
	"actions_runtime_token": "RUNTIME-TOKEN",
	"github_token":          "GITHUB-TOKEN",
}

// RSA parameters in the .NET RSAParameters shape the runner stores.
var rsaKeys = map[string]bool{"d": true, "dp": true, "dq": true, "inverseq": true, "p": true, "q": true, "modulus": true, "exponent": true}

// JWT claims whose values are dropped even though they are not
// credentials by themselves: unique ids that make a token traceable.
var droppedClaims = map[string]bool{"jti": true}

// Secrets holds every credential found, its placeholder and its kind.
type Secrets struct {
	place  map[string]string // raw value -> placeholder
	kind   map[string]string // raw value -> kind
	counts map[string]int
	// extra values that must never appear in the output but have no
	// placeholder of their own (for the known-value check).
	extra map[string]string
}

func NewSecrets() *Secrets {
	return &Secrets{place: map[string]string{}, kind: map[string]string{}, counts: map[string]int{}, extra: map[string]string{}}
}

// Add records a credential of the given kind and returns its placeholder.
func (s *Secrets) Add(kind, value string) string {
	if p, ok := s.place[value]; ok {
		return p
	}
	if value == "" || strings.HasPrefix(value, "<") && strings.HasSuffix(value, ">") {
		return value
	}
	if jwtRe.MatchString(value) && jwtRe.FindString(value) == value {
		kind = "JWT"
	}
	s.counts[kind]++
	n := s.counts[kind]
	var p string
	if kind == "JWT" {
		p = fmt.Sprintf("<JWT#%d:%s>", n, describeJWT(value))
	} else if m := ghTokenRe.FindString(value); m == value {
		p = fmt.Sprintf("<%s#%d:%s_>", kind, n, value[:3])
	} else {
		p = fmt.Sprintf("<%s#%d>", kind, n)
	}
	s.place[value] = p
	s.kind[value] = kind
	return p
}

// AddExtra records a value for the known-value check only.
func (s *Secrets) AddExtra(kind, value string) {
	if len(value) >= 8 {
		s.extra[value] = kind
	}
}

// describeJWT keeps the header and the claims (names and non-secret
// values) and drops the signature.
func describeJWT(tok string) string {
	parts := strings.Split(tok, ".")
	dec := func(seg string) string {
		b, err := base64.RawURLEncoding.DecodeString(strings.TrimRight(seg, "="))
		if err != nil {
			return "undecodable"
		}
		v, err := ParseJSON(b)
		if err != nil {
			return "undecodable"
		}
		if o, ok := v.(*Obj); ok {
			for i, k := range o.Keys {
				if droppedClaims[k] {
					o.Vals[i] = "<dropped>"
				}
			}
		}
		return string(EncodeJSON(v, false))
	}
	return dec(parts[0]) + "." + dec(parts[1]) + ".signature-removed"
}

// HarvestTree finds credentials in a parsed JSON tree, by key and by shape.
// Nested JSON documents inside strings are parsed and searched too.
func (s *Secrets) HarvestTree(v any) {
	switch t := v.(type) {
	case *Obj:
		if t.GetFold("modulus") != nil {
			for i, k := range t.Keys {
				if str, ok := t.Vals[i].(string); ok && rsaKeys[strings.ToLower(k)] {
					s.Add("RSA-"+strings.ToUpper(k), str)
				}
			}
		}
		if sec, ok := t.GetFold("isSecret").(bool); ok && sec {
			if str, ok := t.GetFold("value").(string); ok {
				s.Add("SECRET-VARIABLE", str)
			}
		}
		pairKey := ""
		if k, ok := t.Get("k").(string); ok {
			pairKey = k
		}
		for i, k := range t.Keys {
			key := k
			if k == "v" && pairKey != "" {
				key = pairKey
			}
			if str, ok := t.Vals[i].(string); ok {
				if kind, ok := credentialKeys[strings.ToLower(key)]; ok {
					s.Add(kind, str)
				}
			}
			s.HarvestTree(t.Vals[i])
		}
		if mask, ok := t.Get("mask").([]any); ok {
			for _, m := range mask {
				if mo, ok := m.(*Obj); ok {
					if str, ok := mo.Get("value").(string); ok {
						s.Add("MASK-HINT", str)
					}
				}
			}
		}
	case []any:
		for _, x := range t {
			s.HarvestTree(x)
		}
	case string:
		s.HarvestString(t)
	}
}

// HarvestString finds credentials in free text: JWTs, GitHub tokens,
// credential query parameters, and nested JSON or form documents.
func (s *Secrets) HarvestString(str string) {
	for _, m := range jwtRe.FindAllString(str, -1) {
		s.Add("JWT", m)
	}
	for _, m := range ghTokenRe.FindAllString(str, -1) {
		s.Add("GITHUB-TOKEN", m)
	}
	for _, m := range queryCredRe.FindAllStringSubmatch(str, -1) {
		name := strings.ToLower(strings.Trim(m[1], "?&="))
		kind := "URL-CREDENTIAL"
		if name == "sig" {
			kind = "SAS-SIG"
		}
		s.Add(kind, m[2])
		if dec, err := url.QueryUnescape(m[2]); err == nil && dec != m[2] {
			s.Add(kind, dec)
		}
	}
	trimmed := strings.TrimSpace(str)
	if len(trimmed) > 1 && (trimmed[0] == '{' || trimmed[0] == '[') {
		if v, err := ParseJSON([]byte(trimmed)); err == nil {
			s.HarvestTree(v)
		}
	}
}

// HarvestHeader handles Authorization, Cookie and Set-Cookie values.
func (s *Secrets) HarvestHeader(name, value string) {
	switch strings.ToLower(name) {
	case "authorization", "proxy-authorization":
		scheme, cred, found := strings.Cut(value, " ")
		if !found {
			s.Add("AUTHORIZATION", value)
			return
		}
		if strings.EqualFold(scheme, "basic") {
			s.Add("BASIC-CREDENTIALS", cred)
			if raw, err := base64.StdEncoding.DecodeString(cred); err == nil {
				if _, pass, ok := strings.Cut(string(raw), ":"); ok {
					s.Add("BASIC-PASSWORD", pass)
				}
			}
			return
		}
		s.Add("BEARER", cred)
	case "cookie":
		for _, c := range strings.Split(value, ";") {
			if _, v, ok := strings.Cut(strings.TrimSpace(c), "="); ok {
				s.Add("COOKIE", v)
			}
		}
	case "set-cookie":
		first, _, _ := strings.Cut(value, ";")
		if _, v, ok := strings.Cut(first, "="); ok {
			s.Add("COOKIE", v)
		}
	default:
		s.HarvestString(value)
	}
}

// HarvestForm handles application/x-www-form-urlencoded bodies.
func (s *Secrets) HarvestForm(body string) {
	vals, err := url.ParseQuery(body)
	if err != nil {
		return
	}
	for k, vs := range vals {
		for _, v := range vs {
			if kind, ok := credentialKeys[strings.ToLower(k)]; ok {
				s.Add(kind, v)
				s.Add(kind, url.QueryEscape(v))
			}
			s.HarvestString(v)
		}
	}
}

// AddJITConfig records the parts of an encoded JIT config that must never
// appear in a fixture: the whole config, its RSA key and its credentials
// file. The .runner file (names, URLs, ids) is not secret.
func (s *Secrets) AddJITConfig(encoded string) error {
	s.Add("JIT-CONFIG", encoded)
	raw, err := base64.StdEncoding.DecodeString(encoded)
	if err != nil {
		return fmt.Errorf("JIT config is not base64")
	}
	var files map[string]string
	if err := json.Unmarshal(raw, &files); err != nil {
		return fmt.Errorf("JIT config is not a JSON object of files")
	}
	for name, b64 := range files {
		if name == ".runner" {
			continue
		}
		s.AddExtra("JIT-FILE"+name, b64)
		content, err := base64.StdEncoding.DecodeString(b64)
		if err != nil {
			continue
		}
		s.AddExtra("JIT-FILE"+name, string(content))
		if name == ".credentials_rsaparams" {
			if v, err := ParseJSON(content); err == nil {
				s.HarvestTree(v)
			}
		}
	}
	return nil
}

// Replace rewrites one string: structural replacement by key first, then
// every known credential, longest first, then the patterns.
func (s *Secrets) Replace(key, str string) string {
	if kind, ok := credentialKeys[strings.ToLower(key)]; ok && str != "" {
		return s.Add(kind, str)
	}
	return s.ReplaceText(str)
}

// ReplaceText rewrites credentials anywhere in free text.
func (s *Secrets) ReplaceText(str string) string {
	for _, v := range s.sortedValues() {
		if strings.Contains(str, v) {
			str = strings.ReplaceAll(str, v, s.place[v])
		}
	}
	str = jwtRe.ReplaceAllStringFunc(str, func(m string) string { return s.Add("JWT", m) })
	str = ghTokenRe.ReplaceAllStringFunc(str, func(m string) string { return s.Add("GITHUB-TOKEN", m) })
	str = queryCredRe.ReplaceAllStringFunc(str, func(m string) string {
		sub := queryCredRe.FindStringSubmatch(m)
		kind := "URL-CREDENTIAL"
		if strings.EqualFold(strings.Trim(sub[1], "?&="), "sig") {
			kind = "SAS-SIG"
		}
		return sub[1] + s.Add(kind, sub[2])
	})
	return str
}

var sortedCache []string
var sortedCacheLen = -1

func (s *Secrets) sortedValues() []string {
	if len(s.place) == sortedCacheLen {
		return sortedCache
	}
	vals := make([]string, 0, len(s.place))
	for v := range s.place {
		// Very short values (a one-character mask hint, say) would
		// replace ordinary text; they are only replaced by key.
		if len(v) >= 6 {
			vals = append(vals, v)
		}
	}
	sort.Slice(vals, func(i, j int) bool { return len(vals[i]) > len(vals[j]) })
	sortedCache, sortedCacheLen = vals, len(s.place)
	return vals
}
