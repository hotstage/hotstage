#!/usr/bin/env python3
"""Screen every candidate workflow against the corpus v1 criteria.

Applies the criteria in docs/research/corpus-v1.md that can be checked
automatically: licence, activity, trigger, standard runners, safety,
size and number of jobs. Unsafe jobs, jobs on other runners, and the
jobs that need them are left out; a workflow with no job left is
excluded. Writes:

- data/corpus-harvest/workflows.csv: one row per workflow, with its
  decision and reasons, its platforms, features and flags for the reader;
- screen.json in the cache: the full analysis, for select.py, show.py
  and entries.py.

Needs fetch.py to have run. Takes under a minute.
"""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from common import (DATA, REPO, cache_dir, load_config, load_json,
                    parse_yaml_texts, save_json, sha1, write_csv)
from detect import Context, analyse

WORKFLOW_FIELDS = [
    "repo_id", "workflow", "lines", "trigger", "jobs", "covered_jobs",
    "job_runs", "os", "arm64", "features", "secrets", "variables", "flags",
    "decision", "reasons",
]
FILTER_KEYS = ("branches", "branches-ignore", "tags", "tags-ignore", "paths",
                "paths-ignore", "types")


def osi_licences():
    schema = json.loads((REPO / "corpus/schema/osi-licences.schema.json")
                        .read_text())
    return set(schema["enum"])


def repo_reasons(repo, config, licences):
    reasons = []
    if not repo["licence"] or repo["licence"] in ("NOASSERTION", "OTHER"):
        reasons.append("licence-not-detected")
    elif repo["licence"] not in licences:
        reasons.append("licence-not-osi")
    for flag in ("private", "archived", "fork", "disabled", "mirror"):
        if repo[flag]:
            reasons.append(f"repository-{flag}")
    if not repo["commit"] or repo["committed"][:10] < config["active_since"]:
        reasons.append("inactive")
    return reasons


def covered_jobs(jobs):
    """Jobs that are safe, on standard runners, and need only such jobs."""
    bad = {j: (sorted(i["unsafe"])[0].split(":")[0] if i["unsafe"]
                else i["reason"])
            for j, i in jobs.items() if i["unsafe"] or i["reason"]}
    changed = True
    while changed:
        changed = False
        for job_id, info in jobs.items():
            if job_id not in bad and any(n in bad for n in info["needs"]):
                bad[job_id] = "needs-excluded-job"
                changed = True
    return [j for j in jobs if j not in bad], bad


def entry_features(result, covered, doc):
    feats = set()
    for job_id in covered:
        feats |= result["jobs"][job_id]["features"]
    trigger = result["trigger"]
    if any(k in trigger["spec"] for k in FILTER_KEYS):
        feats.add("event-filters")
    text = json.dumps({j: doc["jobs"][j] for j in covered})
    if trigger["event"] == "workflow_dispatch" and trigger["spec"].get("inputs") \
            and ("inputs." in text):
        feats.add("dispatch-inputs")
    for job_id in covered:
        outputs = (doc["jobs"][job_id] or {}).get("outputs")
        if outputs and f"needs.{job_id}.outputs" in text:
            feats.add("job-outputs")
    return feats


def screen_workflow(repo, path, text, doc, ctx, config):
    row = {"repo_id": repo["repo_id"], "workflow": path,
            "lines": text.count("\n") + 1}
    detail = {"key": f"{repo['repo_id']}:{path}", **row}
    if doc is None:
        return row, detail, ["yaml-unparseable"]
    result = analyse(doc, ctx)
    if result["reason"] == "not-a-workflow":
        return row, detail, ["not-a-workflow"]
    if not result["trigger"]:
        return row, detail, [result["reason"]]
    covered, bad = covered_jobs(result["jobs"])
    jobs = result["jobs"]
    lines = row["lines"] + sum(jobs[j]["lines"] for j in covered)
    platforms = sorted({p for j in covered for p in jobs[j]["platforms"]})
    runs = sum(jobs[j]["count"] for j in covered)
    feats = entry_features(result, covered, doc)
    secrets = sorted({s for j in covered for s in jobs[j]["secrets"]})
    variables = sorted({v for j in covered for v in jobs[j]["variables"]})
    flags = sorted({f for j in covered for f in jobs[j]["review"]})
    oses = sorted({p[1] for p in platforms})
    arm = sorted({p[1] for p in platforms if p[2] == "arm64"})
    row.update(lines=lines, trigger=result["trigger"]["event"],
                jobs=len(jobs), covered_jobs=len(covered), job_runs=runs,
                os=";".join(oses), arm64=";".join(arm),
                features=";".join(sorted(feats)), secrets=len(secrets),
                variables=len(variables), flags=";".join(flags))
    trigger = {k: v for k, v in result["trigger"].items() if k != "spec"}
    trigger["path_filters"] = any(k in result["trigger"]["spec"]
                                  for k in ("paths", "paths-ignore"))
    detail.update(row, trigger=trigger, covered=covered, left_out=bad,
                  platforms=platforms, features=sorted(feats),
                  secret_names=secrets, variable_names=variables,
                  flag_list=flags, job_flags={
                      j: sorted(i["review"]) for j, i in jobs.items()},
                  unsafe={j: sorted(i["unsafe"]) for j, i in jobs.items()
                          if i["unsafe"]})
    reasons = []
    if not covered:
        reasons += sorted({f"no-safe-job:{r}" for r in bad.values()})
    if lines > config["max_workflow_lines"]:
        reasons.append("too-long")
    if runs > config["max_jobs"]:
        reasons.append("too-many-jobs")
    return row, detail, reasons


SHARED = {}


def screen_files(repo_files):
    """Screen the workflows of some repositories; runs in a worker."""
    config, licences = SHARED["config"], SHARED["licences"]
    actions, parsed = SHARED["actions"], SHARED["parsed"]
    rows, details = [], {}
    for repo_file in repo_files:
        repo = load_json(repo_file)
        if repo["repo_id"] not in SHARED["candidates"]:
            continue
        reasons_repo = repo_reasons(repo, config, licences)
        ctx = Context(repo, actions, parsed)
        for path, text in sorted(repo["workflows"].items()):
            if reasons_repo:
                row = {"repo_id": repo["repo_id"], "workflow": path,
                        "lines": text.count("\n") + 1}
                detail, reasons = dict(row), list(reasons_repo)
            else:
                try:
                    row, detail, reasons = screen_workflow(
                        repo, path, text, parsed.get(sha1(text)), ctx, config)
                except (AttributeError, TypeError, KeyError, ValueError) as err:
                    # A shape the analysis doesn't expect: exclude the
                    # workflow, and say why, rather than stop the harvest.
                    row = {"repo_id": repo["repo_id"], "workflow": path,
                            "lines": text.count("\n") + 1}
                    detail = dict(row)
                    reasons = [f"analysis-error:{type(err).__name__}"]
            row["decision"] = "excluded" if reasons else "eligible"
            row["reasons"] = ";".join(reasons)
            detail.update(decision=row["decision"], reasons=reasons,
                          owner=repo["owner"], name=repo["name"],
                          commit=repo["commit"], branch=repo["branch"],
                          stars=repo["stars"], language=repo["language"],
                          licence=repo["licence"], text=sha1(text))
            rows.append(row)
            details[f"{repo['repo_id']}:{path}"] = detail
    return rows, details


def main():
    config = load_config()
    cache = cache_dir()
    licences = osi_licences()
    actions = load_json(cache / "actions.json", {})
    parsed = load_json(cache / "parsed.json", {})
    texts_dir = cache / "texts"
    missing = {r["text"]: (texts_dir / f"{r['text']}.yml").read_text()
                for r in actions.values()
                if r["text"] and r["text"] not in parsed}
    if missing:
        parsed.update(parse_yaml_texts(missing))
        save_json(cache / "parsed.json", parsed)
    for record in actions.values():
        if record["text"]:
            record["lines"] = (texts_dir / f"{record['text']}.yml") \
                .read_text().count("\n") + 1
    repo_files = sorted(Path(cache / "repos").glob("*.json"))
    candidates = {int(r) for r in
                  (l.split(",")[0] for l in
                    (DATA / "candidates.csv").read_text().splitlines()[1:])}
    # Repositories are screened independently: fork worker processes after
    # loading the cache, so that they share it, and keep CPUs in hand.
    SHARED.update(config=config, licences=licences, actions=actions,
                  parsed=parsed, candidates=candidates)
    chunks = [repo_files[i::64] for i in range(64)]
    workers = max(1, min(16, (os.cpu_count() or 2) - 2))
    rows, details = [], {}
    with ProcessPoolExecutor(workers, mp_context=get_context("fork")) as pool:
        for chunk_rows, chunk_details in pool.map(screen_files, chunks):
            rows += chunk_rows
            details.update(chunk_details)
    rows.sort(key=lambda r: (int(r["repo_id"]), r["workflow"]))
    write_csv(DATA / "workflows.csv", WORKFLOW_FIELDS, rows)
    save_json(cache / "screen.json", details)
    eligible = sum(r["decision"] == "eligible" for r in rows)
    print(f"{len(rows)} workflows, {eligible} eligible", file=sys.stderr)


if __name__ == "__main__":
    main()
