package main

// An order-preserving JSON tree. The fixtures are an oracle for GitHub's own
// parser (unit P1-16), so they keep the key order and the exact number text
// that the service sent; encoding/json's maps would lose both.

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strings"
)

// Obj is a JSON object with its keys in document order.
type Obj struct {
	Keys []string
	Vals []any
}

// Get returns the value of key k, or nil.
func (o *Obj) Get(k string) any {
	for i, key := range o.Keys {
		if key == k {
			return o.Vals[i]
		}
	}
	return nil
}

// GetFold returns the value of key k compared case-insensitively, or nil.
func (o *Obj) GetFold(k string) any {
	for i, key := range o.Keys {
		if strings.EqualFold(key, k) {
			return o.Vals[i]
		}
	}
	return nil
}

// ParseJSON parses one JSON document into Obj, []any, string, json.Number,
// bool or nil. Trailing data is an error.
func ParseJSON(data []byte) (any, error) {
	dec := json.NewDecoder(bytes.NewReader(data))
	dec.UseNumber()
	v, err := parseValue(dec)
	if err != nil {
		return nil, err
	}
	if _, err := dec.Token(); err != io.EOF {
		return nil, errors.New("trailing data after JSON value")
	}
	return v, nil
}

func parseValue(dec *json.Decoder) (any, error) {
	tok, err := dec.Token()
	if err != nil {
		return nil, err
	}
	switch t := tok.(type) {
	case json.Delim:
		switch t {
		case '{':
			o := &Obj{}
			for dec.More() {
				kt, err := dec.Token()
				if err != nil {
					return nil, err
				}
				k, ok := kt.(string)
				if !ok {
					return nil, fmt.Errorf("object key is %T", kt)
				}
				v, err := parseValue(dec)
				if err != nil {
					return nil, err
				}
				o.Keys = append(o.Keys, k)
				o.Vals = append(o.Vals, v)
			}
			_, err := dec.Token() // }
			return o, err
		case '[':
			arr := []any{}
			for dec.More() {
				v, err := parseValue(dec)
				if err != nil {
					return nil, err
				}
				arr = append(arr, v)
			}
			_, err := dec.Token() // ]
			return arr, err
		}
		return nil, fmt.Errorf("unexpected delimiter %v", t)
	default:
		return t, nil // string, json.Number, bool or nil
	}
}

// EncodeJSON writes v with two-space indentation (indent true) or compactly.
func EncodeJSON(v any, indent bool) []byte {
	var b bytes.Buffer
	encode(&b, v, indent, 0)
	if indent {
		b.WriteByte('\n')
	}
	return b.Bytes()
}

func encodeString(b *bytes.Buffer, s string) {
	var tmp bytes.Buffer
	enc := json.NewEncoder(&tmp)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(s)
	b.Write(bytes.TrimRight(tmp.Bytes(), "\n"))
}

func newline(b *bytes.Buffer, indent bool, depth int) {
	if indent {
		b.WriteByte('\n')
		b.WriteString(strings.Repeat("  ", depth))
	}
}

func encode(b *bytes.Buffer, v any, indent bool, depth int) {
	switch t := v.(type) {
	case *Obj:
		if len(t.Keys) == 0 {
			b.WriteString("{}")
			return
		}
		b.WriteByte('{')
		for i, k := range t.Keys {
			if i > 0 {
				b.WriteByte(',')
			}
			newline(b, indent, depth+1)
			encodeString(b, k)
			b.WriteByte(':')
			if indent {
				b.WriteByte(' ')
			}
			encode(b, t.Vals[i], indent, depth+1)
		}
		newline(b, indent, depth)
		b.WriteByte('}')
	case []any:
		if len(t) == 0 {
			b.WriteString("[]")
			return
		}
		b.WriteByte('[')
		for i, x := range t {
			if i > 0 {
				b.WriteByte(',')
			}
			newline(b, indent, depth+1)
			encode(b, x, indent, depth+1)
		}
		newline(b, indent, depth)
		b.WriteByte(']')
	case string:
		encodeString(b, t)
	case json.Number:
		b.WriteString(t.String())
	case bool:
		if t {
			b.WriteString("true")
		} else {
			b.WriteString("false")
		}
	case nil:
		b.WriteString("null")
	default:
		panic(fmt.Sprintf("EncodeJSON: unexpected %T", v))
	}
}

// Walk calls fn on every string leaf (keyed by its parent key, "" for array
// items and the root) and replaces it with fn's result. Object keys in
// "k"/"v" pairs (the runner's PipelineContextData dictionaries) are passed
// as the key of their "v" value.
func Walk(v any, key string, fn func(key, s string) string) any {
	switch t := v.(type) {
	case *Obj:
		pairKey := ""
		if k, ok := t.Get("k").(string); ok && t.Get("v") != nil {
			pairKey = k
		}
		for i, k := range t.Keys {
			childKey := k
			if k == "v" && pairKey != "" {
				childKey = pairKey
			}
			t.Vals[i] = Walk(t.Vals[i], childKey, fn)
		}
		return t
	case []any:
		for i := range t {
			t[i] = Walk(t[i], key, fn)
		}
		return t
	case string:
		return fn(key, t)
	default:
		return v
	}
}
