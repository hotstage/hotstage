"""Feature detection: which features in corpus/features.yaml a job uses.

Heuristics over a job's definition, its steps and the steps of the
composite actions it uses. They suggest features; the reader confirms
them for every selected workflow (docs/research/corpus-v1.md).
"""

import json
import re

import rules

EXPR = re.compile(r"\$\{\{(.*?)\}\}", re.S)
_PREFIXES = {}


def commands(scripts):
    """The first two words of each command in run scripts.

    Splits on the shell's command separators, and skips words such as
    sudo and variable assignments that come before the command itself.
    """
    found = []
    for part in rules.COMMAND_SPLIT.split(scripts):
        words = part.split()
        while words and (words[0] in rules.COMMAND_PREFIXES or (
                "=" in words[0] and not words[0].startswith("-"))):
            words.pop(0)
        if words:
            found.append(words[:2])
    return found


def action_names(uses):
    """Lower-case owner/repo[/path] of a uses value, without the ref."""
    return uses.split("@")[0].lower().strip()


def match_prefix(name, prefixes):
    """Whether name starts with one of prefixes, case-insensitively."""
    key = id(prefixes)
    if key not in _PREFIXES:
        _PREFIXES[key] = tuple(p.lower() for p in prefixes)
    return name.startswith(_PREFIXES[key])


def job_features(job, state, wf_doc, platforms):
    """Feature ids a job exercises, from its definition and its steps."""
    feats = set(state["features"])
    text = json.dumps(job) + json.dumps(state["steps"])
    scripts = "\n".join(s for _, s in state["runs"])
    cmds = commands(scripts)
    conditions = [str(s.get("if")) for s in state["steps"] if "if" in s]
    if "if" in job:
        conditions.append(str(job["if"]))
    exprs = expression_text(job, state["steps"])
    strategy = job.get("strategy") if isinstance(job.get("strategy"), dict) else {}
    matrix = strategy.get("matrix")
    checks = {
        "job-dependencies": bool(job.get("needs")),
        "matrix": matrix is not None,
        "matrix-include-exclude": isinstance(matrix, dict) and (
            "include" in matrix or "exclude" in matrix),
        "dynamic-matrix": matrix is not None and (
            not isinstance(matrix, dict) or "${{" in json.dumps(matrix)),
        "matrix-controls": "fail-fast" in strategy or "max-parallel" in strategy,
        "conditionals": bool(conditions),
        "status-functions": any(rules.STATUS_FUNCTIONS.search(c) for c in conditions),
        "continue-on-error": "continue-on-error" in job or any(
            "continue-on-error" in s for s in state["steps"]),
        "timeouts": "timeout-minutes" in job or any(
            "timeout-minutes" in s for s in state["steps"]),
        "concurrency": "concurrency" in job or "concurrency" in wf_doc,
        "permissions": "permissions" in job or "permissions" in wf_doc,
        "environments": "environment" in job,
        "run-defaults": "defaults" in job or "defaults" in wf_doc,
        "workflow-commands": bool(rules.WORKFLOW_COMMANDS.search(scripts)),
        "step-outputs": "GITHUB_OUTPUT" in scripts or bool(
            re.search(r"steps\.[\w-]+\.outputs", text)),
        "github-env": "GITHUB_ENV" in scripts,
        "github-path": "GITHUB_PATH" in scripts,
        "step-summary": "GITHUB_STEP_SUMMARY" in scripts,
        "expression-functions": bool(rules.EXPRESSION_FUNCTIONS.search(exprs)),
        "hash-files": bool(re.search(r"hashFiles\s*\(", exprs, re.I)),
        "event-payload": "github.event." in exprs or "github.event[" in exprs,
        "local-run-guard": bool(rules.LOCAL_RUN_GUARD.search(text)),
        "secrets": bool(secret_names(exprs)),
        "variables": bool(variable_names(exprs)),
        "github-token-api": "secrets.GITHUB_TOKEN" in text or "github.token" in text
        or any(w[0] == "gh" and w[1:] and w[1] in rules.GH_SUBCOMMANDS
                for w in cmds),
        "oidc": any(isinstance(p, dict) and p.get("id-token") == "write"
                    for p in (wf_doc.get("permissions"), job.get("permissions"))),
        "services": bool(job.get("services")),
        "container-job": bool(job.get("container")),
        "docker-in-job": bool(rules.DOCKER_RUN.search(scripts)) or any(
            match_prefix(n, rules.DOCKER_ACTIONS) for n in state["uses"]),
        "system-packages": bool(rules.SYSTEM_PACKAGES.search(scripts)),
        "artifacts": any(n.startswith(("actions/upload-artifact",
                                        "actions/download-artifact"))
                          for n in state["uses"]),
    }
    feats.update(f for f, on in checks.items() if on)
    # Checkout options and git commands.
    for step in state["steps"]:
        name = action_names(str(step.get("uses", "")))
        with_ = step.get("with") if isinstance(step.get("with"), dict) else {}
        if name.startswith("actions/checkout"):
            if str(with_.get("fetch-depth", "1")) == "0" or \
                    str(with_.get("fetch-tags", "")).lower() == "true":
                feats.add("git-history")
            if str(with_.get("submodules", "false")).lower() in ("true", "recursive"):
                feats.add("git-submodules")
            if str(with_.get("lfs", "false")).lower() == "true":
                feats.add("git-lfs")
        if rules.SETUP_ACTION.search(name) and not name.startswith("./"):
            feats.update({"setup-toolchain", "github-path"})
        if match_prefix(name, rules.CACHE_ACTIONS) and not (
                name.startswith("actions/setup-go") and
                str(with_.get("cache", "true")).lower() == "false"):
            feats.add("cache")
        if any(k in with_ and str(with_[k]).lower() not in ("false", "")
                for k in rules.CACHE_INPUTS) and "cache" not in name:
            feats.add("cache")
    if rules.GIT_HISTORY.search(scripts):
        feats.add("git-history")
    if re.search(r"\bgit\s+submodule\b", scripts):
        feats.add("git-submodules")
    if re.search(r"\bgit\s+lfs\b", scripts):
        feats.add("git-lfs")
    # Shells of run steps, after defaults; the default depends on the OS.
    oses = {p[1] for p in platforms or []}
    defaults = [((job.get("defaults") or {}).get("run") or {}).get("shell"),
                ((wf_doc.get("defaults") or {}).get("run") or {}).get("shell")]
    for step, _ in state["runs"]:
        shell = step.get("shell") or next((d for d in defaults if d), None)
        shells = [str(shell)] if shell else (["pwsh"] if "windows" in oses else [])
        for value in shells:
            feats.update(shell_features(value))
    # Tools the runner image provides, used without a setup action.
    uses = " ".join(state["uses"])
    first = {w[0] for w in cmds}
    for words, providers in rules.TOOL_FAMILIES.values():
        if first & words and not any(p in uses for p in providers):
            feats.add("preinstalled-tools")
            break
    return feats


def shell_features(shell):
    shell = shell.strip()
    if "{0}" in shell:
        return {"custom-shell"}
    return {"pwsh": {"shell-pwsh"}, "powershell": {"shell-powershell"},
            "cmd": {"shell-cmd"}, "python": {"shell-python"},
            "sh": {"shell-sh"}}.get(shell.split()[0] if shell else "", set())


def expression_text(job, steps):
    """The ${{ }} expressions and if conditions of a job and its steps.

    Contexts such as secrets and vars only mean something here: a file
    named secrets.dart in a script is not a secret.
    """
    text = json.dumps(job) + json.dumps(steps)
    conditions = [str(s.get("if")) for s in steps if "if" in s]
    if "if" in job:
        conditions.append(str(job["if"]))
    return " ".join(EXPR.findall(text) + conditions)


def secret_names(exprs):
    return {n for n in re.findall(r"(?<![\w.-])secrets\.([A-Za-z_][A-Za-z0-9_]*)", exprs)
            if n != "GITHUB_TOKEN"}


def variable_names(exprs):
    return set(re.findall(r"(?<![\w.-])vars\.([A-Za-z_]\w*)", exprs))
