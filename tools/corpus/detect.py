"""Analyse one workflow: trigger, runners, features and safety flags.

analyse() takes a parsed workflow and what fetch.py cached about its
repository and the actions it uses, and returns what screen.py needs to
apply the criteria in docs/research/corpus-v1.md. The tables it relies on
are in rules.py.
"""

import itertools
import json
import re

import rules
from features import (action_names, expression_text, job_features, match_prefix,
                      secret_names, variable_names)
from fetch import action_key

MATRIX_REF = re.compile(r"\$\{\{\s*matrix\.([\w-]+)(?:\.([\w-]+))?\s*\}\}")
INPUT_REF = re.compile(r"\$\{\{\s*inputs\.([\w-]+)\s*\}\}")


def glob_regex(pattern):
    """GitHub filter pattern to a regex: * stops at /, ** doesn't."""
    out, i = "", 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif c == "*":
            out, i = out + "[^/]*", i + 1
        elif c in "?+":
            out, i = out + ("." if c == "?" else "+"), i + 1
        elif c == "[":
            end = pattern.find("]", i)
            out, i = out + pattern[i:end + 1], end + 1
        else:
            out, i = out + re.escape(c), i + 1
    return re.compile(out + r"\Z")


def filters_allow(spec, key, value):
    """Whether branch filters in spec let value through."""
    include, ignore = spec.get(key), spec.get(f"{key}-ignore")
    if ignore is not None:
        return not any(glob_regex(str(p)).match(value) for p in ignore or [])
    if include is None:
        return True
    allowed = False
    for pattern in include or []:
        pattern = str(pattern)
        negate = pattern.startswith("!")
        if glob_regex(pattern.lstrip("!")).match(value):
            allowed = not negate
    return allowed


def triggers(doc):
    on = doc.get("on", doc.get(True))
    if isinstance(on, str):
        return {on: {}}
    if isinstance(on, list):
        return {str(e): {} for e in on}
    if isinstance(on, dict):
        return {str(k): (v if isinstance(v, dict) else {}) for k, v in on.items()}
    return {}


def choose_trigger(doc, branch):
    """The event an entry simulates, or (None, reason)."""
    on = triggers(doc)
    push = on.get("push")
    if push is not None:
        has_branch_filter = any(k in push for k in ("branches", "branches-ignore"))
        tags_only = not has_branch_filter and any(
            k in push for k in ("tags", "tags-ignore"))
        if not tags_only and filters_allow(push, "branches", branch):
            return {"event": "push", "ref": f"refs/heads/{branch}",
                    "spec": push}, None
    pull = on.get("pull_request")
    if pull is not None:
        types = pull.get("types") or ["opened"]
        types = [types] if isinstance(types, str) else types
        usable = [t for t in ("opened", "synchronize", "reopened") if t in types]
        if usable and filters_allow(pull, "branches", branch):
            return {"event": "pull_request", "ref": "refs/pull/1/merge",
                    "activity-type": usable[0], "spec": pull}, None
    dispatch = on.get("workflow_dispatch")
    if dispatch is not None:
        inputs, missing = {}, []
        for name, spec in (dispatch.get("inputs") or {}).items():
            spec = spec if isinstance(spec, dict) else {}
            if not spec.get("required") or "default" in spec:
                continue
            if spec.get("type") == "choice" and spec.get("options"):
                inputs[name] = spec["options"][0]
            elif spec.get("type") == "boolean":
                inputs[name] = False
            else:
                missing.append(name)
        if missing:
            return None, "dispatch-input-without-default"
        trigger = {"event": "workflow_dispatch", "ref": f"refs/heads/{branch}",
                    "spec": dispatch}
        if inputs:
            trigger["inputs"] = inputs
        return trigger, None
    if not on:
        return None, "no-trigger"
    return None, "no-usable-trigger"


def expand_matrix(strategy):
    """Matrix combinations, or None when the matrix is built at run time."""
    if strategy is not None and not isinstance(strategy, dict):
        return None
    matrix = (strategy or {}).get("matrix")
    if matrix is None:
        return [{}]
    if not isinstance(matrix, dict):
        return None
    base_keys = [k for k in matrix if k not in ("include", "exclude")]
    values = []
    for key in base_keys:
        if not isinstance(matrix[key], list):
            return None
        values.append(matrix[key])
    combos = [dict(zip(base_keys, c)) for c in itertools.product(*values)] \
        if base_keys else []
    for rule in matrix.get("exclude") or []:
        if isinstance(rule, dict):
            combos = [c for c in combos
                      if not all(c.get(k) == v for k, v in rule.items())]
    include = matrix.get("include") or []
    if not isinstance(include, list):
        return None
    originals = len(combos)
    for item in include:
        if not isinstance(item, dict):
            return None
        matched = False
        for combo in combos[:originals]:
            if all(k not in base_keys or combo.get(k) == v
                    for k, v in item.items()):
                combo.update({k: v for k, v in item.items() if k not in base_keys})
                matched = True
        if not matched:
            combos.append(dict(item))
    return combos or [{}]


def resolve(value, combo, inputs):
    """Substitute matrix and input references in a runs-on value."""
    def matrix_sub(m):
        v = combo.get(m.group(1))
        if m.group(2):
            v = v.get(m.group(2)) if isinstance(v, dict) else None
        return json.dumps(v) if isinstance(v, (list, dict)) else (
            "\0" if v is None else str(v))
    if isinstance(value, str):
        value = MATRIX_REF.sub(matrix_sub, value)
        value = INPUT_REF.sub(lambda m: str(inputs.get(m.group(1), "\0")), value)
        if value.startswith("["):
            try:
                value = json.loads(value)
            except ValueError:
                pass
    return value


def platform_of(runs_on):
    """(labels, os, arch, runner-type), or (None, reason)."""
    if isinstance(runs_on, dict):
        return None, "runner-group"
    labels = runs_on if isinstance(runs_on, list) else [runs_on]
    labels = [str(l) for l in labels]
    if any("\0" in l or "${{" in l for l in labels):
        return None, "runs-on-unresolved"
    if any(l.lower() == "self-hosted" for l in labels):
        return None, "self-hosted"
    # Labels are case-insensitive: macOS-latest is macos-latest.
    known = [l for l in labels if l.lower() in rules.STANDARD_LABELS]
    if len(labels) == 1 and known:
        os_, arch = rules.STANDARD_LABELS[known[0].lower()]
        return (tuple(labels), os_, arch, "standard"), None
    if any(rules.RETIRED_LABEL.match(l) for l in labels):
        return None, "retired-label"
    return None, "non-standard-label"


class Context:
    """What analyse() needs beyond the workflow itself."""

    def __init__(self, repo, actions, parsed_texts):
        self.repo = repo
        self.actions = actions          # key -> fetch.py action record
        self.parsed = parsed_texts      # text sha1 -> parsed YAML

    def action(self, uses):
        key = action_key(uses, self.repo)
        return key, (self.actions.get(key) if key else None)

    def doc_for(self, record):
        return self.parsed.get(record["text"]) if record and record["text"] else None


def scan_steps(steps, ctx, state, depth=0):
    """Walk steps, following composite actions, and record what they do."""
    for step in steps or []:
        if not isinstance(step, dict):
            continue
        state["steps"].append(step)
        if "run" in step:
            state["runs"].append((step, str(step["run"])))
        for key in ("background", "parallel", "wait", "wait-all", "cancel"):
            if key in step:
                state["features"].add("background-steps")
        uses = step.get("uses")
        if not isinstance(uses, str):
            continue
        name = action_names(uses)
        state["uses"].append(name)
        if uses.startswith("docker://"):
            state["features"].add("docker-action")
            continue
        if uses.startswith("./"):
            state["features"].add("local-action")
        key, record = ctx.action(uses)
        if record is None or not record["found"]:
            state["review"].add(f"action-metadata-missing:{name}")
            continue
        using = record["using"]
        if using.startswith("node"):
            state["features"].add("javascript-action")
        elif using == "docker":
            state["features"].add("docker-action")
        elif using == "composite":
            state["features"].add("composite-action")
            doc = ctx.doc_for(record)
            if isinstance(doc, dict) and depth < 3:
                scan_steps((doc.get("runs") or {}).get("steps"), ctx, state,
                            depth + 1)
        if uses.startswith("./"):
            state["local_lines"] += record.get("lines", 0)


def job_platforms(job, inputs=None):
    """Platforms of a job after matrix expansion, or (None, reason)."""
    combos = expand_matrix(job.get("strategy"))
    if combos is None:
        if "${{" not in json.dumps(job.get("runs-on")):
            combos = [{}]
        else:
            return None, "runs-on-dynamic-matrix", 0
    platforms = []
    for combo in combos:
        platform, reason = platform_of(resolve(job.get("runs-on"), combo,
                                                inputs or {}))
        if reason:
            return None, reason, 0
        platforms.append(platform)
    return platforms, None, len(combos)


UNSAFE_RUN = {category: re.compile("|".join(f"(?:{p})" for p in patterns),
                                    re.I | re.M)
              for category, patterns in rules.UNSAFE_RUN.items()}


def new_state():
    return {"steps": [], "runs": [], "uses": [], "features": set(),
            "review": set(), "local_lines": 0}


def unsafe_categories(state, job):
    """Side-effect categories a job's steps fall into."""
    found = set()
    for name in state["uses"]:
        for category, prefixes in rules.UNSAFE_ACTIONS.items():
            if match_prefix(name, prefixes):
                found.add(f"{category}:{name}")
    for step in state["steps"]:
        uses = action_names(str(step.get("uses", "")))
        with_ = step.get("with") if isinstance(step.get("with"), dict) else {}
        if uses.startswith(("docker/build-push-action", "docker/bake-action")) \
                and str(with_.get("push", "false")).lower() not in ("false", ""):
            found.add(f"publish:{uses}")
    for _, script in state["runs"]:
        for category, pattern in UNSAFE_RUN.items():
            for match in pattern.finditer(script):
                start = script.rfind("\n", 0, match.start()) + 1
                end = script.find("\n", match.end())
                if not rules.SAFE_FLAG.search(script[start:end if end >= 0 else None]):
                    found.add(f"{category}:run")
                    break
    return found


def review_flags(state, job, wf_doc):
    flags = set(state["review"])
    for name in state["uses"]:
        if match_prefix(name, rules.REVIEW_ACTIONS):
            flags.add(f"action:{name}")
    perms = [wf_doc.get("permissions"), job.get("permissions")]
    for perm in perms:
        if perm == "write-all" or (isinstance(perm, dict) and any(
                str(v) == "write" for v in perm.values())):
            flags.add("write-permission")
    text = json.dumps(job)
    if re.search(r"github\.repository(_owner)?\s*==", text):
        flags.add("repository-guard")
    if re.search(r"secrets:\s*inherit|\"secrets\": \"inherit\"", text):
        flags.add("secrets-inherit")
    return flags


def analyse(doc, ctx):
    """Analyse a parsed workflow. Returns a dict; see screen.py."""
    out = {"trigger": None, "reason": None, "jobs": {}}
    if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict) \
            or not doc["jobs"]:
        out["reason"] = "not-a-workflow"
        return out
    out["trigger"], out["reason"] = choose_trigger(doc, ctx.repo["branch"])
    for job_id, job in doc["jobs"].items():
        job = job if isinstance(job, dict) else {}
        needs = job.get("needs") or []
        info = {"needs": [needs] if isinstance(needs, str) else list(needs),
                "platforms": [], "count": 0, "reason": None, "lines": 0}
        state = new_state()
        if isinstance(job.get("uses"), str):
            info.update(analyse_call(job, ctx, state, info))
        else:
            platforms, reason, count = job_platforms(job)
            info.update(platforms=platforms or [], reason=reason, count=count)
            scan_steps(job.get("steps"), ctx, state)
        info["lines"] += state["local_lines"]
        info["features"] = job_features(job, state, doc, info["platforms"])
        if isinstance(job.get("uses"), str):
            info["features"].add("reusable-workflow")
        exprs = expression_text(job, state["steps"])
        info["secrets"] = secret_names(exprs)
        info["variables"] = variable_names(exprs)
        info["unsafe"] = unsafe_categories(state, job)
        info["review"] = review_flags(state, job, doc)
        if info["secrets"]:
            info["review"].add("secrets")
        out["jobs"][str(job_id)] = info
    return out


def analyse_call(job, ctx, state, info):
    """A job that calls a reusable workflow: analyse the called jobs."""
    key, record = ctx.action(job["uses"])
    callee = ctx.doc_for(record)
    if not isinstance(callee, dict) or not isinstance(callee.get("jobs"), dict):
        return {"reason": "reusable-workflow-unreadable"}
    combos = expand_matrix(job.get("strategy"))
    if combos is None:
        return {"reason": "runs-on-dynamic-matrix"}
    platforms, count = [], 0
    for combo in combos:
        inputs = {}
        defaults = ((callee.get("on") or {}).get("workflow_call") or {}) \
            if isinstance(callee.get("on"), dict) else {}
        for name, spec in (defaults.get("inputs") or {}).items():
            if isinstance(spec, dict) and "default" in spec:
                inputs[name] = spec["default"]
        for name, value in (job.get("with") or {}).items():
            inputs[name] = resolve(value, combo, {}) if isinstance(value, str) else value
        for callee_job in callee["jobs"].values():
            if not isinstance(callee_job, dict):
                continue
            if isinstance(callee_job.get("uses"), str):
                return {"reason": "nested-reusable-workflow"}
            found, reason, n = job_platforms(callee_job, inputs)
            if reason:
                return {"reason": reason}
            platforms += found
            count += n
    for callee_job in callee["jobs"].values():
        if isinstance(callee_job, dict):
            scan_steps(callee_job.get("steps"), ctx, state)
            state["steps"].append({"job": callee_job})
    lines = record.get("lines", 0) if key and key.startswith("local:") else 0
    return {"platforms": sorted(set(platforms)), "count": count, "lines": lines}
