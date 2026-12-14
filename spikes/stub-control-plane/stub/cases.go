package main

import (
	"fmt"
	"strings"
)

// JobSpec is a control-API request for one job.
type JobSpec struct {
	Runner         int      `json:"runner"`
	Case           string   `json:"case"`
	TimeoutMinutes float64  `json:"timeout_minutes"`  // enforced by the stub, never sent
	FailRenew      int      `json:"fail_renew"`       // answer renewal number N with a 500 ...
	FailRenewCount int      `json:"fail_renew_count"` // ... and this many after it (default 1)
	SleepSeconds   int      `json:"sleep_seconds"`    // for the "sleep" case
	Drop           []string `json:"drop"`             // fields to remove (minimum-fields test)
}

// Case is a hand-written job: the steps a parser would produce for it.
type Case struct {
	Steps   func(JobSpec) []any
	Outputs any // jobOutputs template token, or nil
}

// The actions/checkout commit P1-01 captured; the tarball for it is
// fetched before any run and served locally.
const checkoutSHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"

func scriptStep(name, display, script, cond string) map[string]any {
	return map[string]any{
		"type":             "action",
		"reference":        map[string]any{"type": "script"},
		"id":               newUUID(),
		"contextName":      name,
		"name":             name,
		"displayNameToken": lit(display),
		"condition":        cond,
		"continueOnError":  nil,
		"timeoutInMinutes": nil,
		"inputs": map[string]any{"type": 2, "map": []any{
			map[string]any{"Key": lit("script"), "Value": lit(script)},
		}},
	}
}

func checkoutStep() map[string]any {
	return map[string]any{
		"type": "action",
		"reference": map[string]any{"type": "repository", "name": "actions/checkout",
			"ref": checkoutSHA, "repositoryType": "GitHub"},
		"id":               newUUID(),
		"contextName":      "__actions_checkout",
		"name":             "__actions_checkout",
		"displayNameToken": lit("Check out the test repository"),
		"condition":        "success()",
		"continueOnError":  nil,
		"timeoutInMinutes": nil,
	}
}

func lines(l ...string) string { return strings.Join(l, "\n") + "\n" }

var cases = map[string]Case{
	// Brief §4 step 1.
	"hello": {Steps: func(JobSpec) []any {
		return []any{scriptStep("__run", "Say hello", lines(`echo "hello from hotstage"`, "uname -sr",
			`for v in GITHUB_SERVER_URL GITHUB_API_URL GITHUB_GRAPHQL_URL RUNNER_ENVIRONMENT; do echo "$v=${!v-unset}"; done`), "success()")}
	}},
	// Step 2: checkout, then list what it fetched.
	"checkout": {Steps: func(JobSpec) []any {
		return []any{
			checkoutStep(),
			scriptStep("__run", "List the checked-out files",
				lines("ls -la", "git log -1 --format='%H %s'", "cat hello.txt"), "success()"),
		}
	}},
	// Step 4: a failing step; the second step must be skipped by success().
	"fail": {Steps: func(JobSpec) []any {
		return []any{
			scriptStep("__run", "Fail on purpose", lines(`echo "about to fail"`, "exit 1"), "success()"),
			scriptStep("__run_2", "Skipped after the failure", lines(`echo "should not run"`), "success()"),
			scriptStep("__run_3", "Runs on failure", lines(`echo "failure() is true"`), "failure()"),
		}
	}},
	// Step 5: a step output that becomes a job output, and a warning.
	"outputs": {
		Steps: func(JobSpec) []any {
			return []any{scriptStep("out", "Set an output and a warning", lines(
				`echo "greeting=hello-from-hotstage" >> "$GITHUB_OUTPUT"`,
				`echo "::warning file=README.md,line=1,title=Spike warning::A warning annotation"`,
			), "success()")}
		},
		Outputs: map[string]any{"type": 2, "map": []any{
			map[string]any{"Key": lit("greeting"), "Value": expr("steps.out.outputs.greeting")},
		}},
	},
	// Steps 6, 7 and 9: a long step, then cancelled() and always() steps.
	"sleep": {Steps: func(sp JobSpec) []any {
		n := sp.SleepSeconds
		if n <= 0 {
			n = 300
		}
		return []any{
			scriptStep("__run", "Sleep", lines(fmt.Sprintf(`echo "sleeping %d s"`, n), fmt.Sprintf("sleep %d", n), `echo "woke up"`), "success()"),
			scriptStep("__run_2", "Runs only when cancelled", lines(`echo "cancelled() is true"`), "cancelled()"),
			scriptStep("__run_3", "Runs always", lines(`echo "always() runs"`), "always()"),
		}
	}},
}
