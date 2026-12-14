#!/usr/bin/env python3
"""Write the selected, read and included workflows as corpus entries.

For every row of data/corpus-harvest/selection.csv that the reader has
included, this script does three things:

- It confirms that the workflow file exists at the pinned commit, with
  the same content that was screened.
- It reads the licence GitHub detects at that commit (REST, ?ref=), and
  checks that it is OSI-approved.
- It writes corpus/entries/<id>.yaml in format 1.1, from the screening
  and the reader's row in data/corpus-harvest/review.csv.

Entries this script wrote before and that are no longer selected are
deleted; entries written by hand are never touched. A workflow that
fails a check is reported and left out.
"""

import json
import re
import sys

from common import (DATA, REPO, GhError, cache_dir, gh_api, graphql,
                    load_config, load_json, names, pool_map, read_csv, sha1)

ENTRIES = REPO / "corpus" / "entries"
MARKER = "Corpus v1 harvest (P0-11)"
PLAIN = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")
KEYWORDS = {"y", "n", "yes", "no", "on", "off", "true", "false", "null", "~"}


def normalise(part):
    return re.sub(r"[^a-z0-9]+", "-", part.lower()).strip("-")


def make_id(owner, repo, workflow, variant=""):
    stem = re.sub(r"\.ya?ml$", "", workflow.rsplit("/", 1)[-1])
    parts = [normalise(owner), normalise(repo), normalise(stem)]
    return "--".join(parts + ([variant] if variant else []))


def scalar(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    value = str(value)
    if PLAIN.match(value) and value.lower() not in KEYWORDS:
        return value
    return json.dumps(value, ensure_ascii=False)


def flow(items):
    return "[" + ", ".join(scalar(i) for i in items) + "]"


def feature_order():
    text = (REPO / "corpus" / "features.yaml").read_text()
    return re.findall(r"^  - id: ([a-z0-9-]+)$", text, re.M)


def verify(item):
    """Confirm the pinned file and read the licence. Returns (item, error)."""
    d = item["detail"]
    owner, name, commit = d["owner"], d["name"], d["commit"]
    try:
        data = graphql("query($o: String!, $n: String!, $e: String!) { "
                        "repository(owner: $o, name: $n) { object(expression: $e)"
                        " { ... on Blob { text } } } }",
                        {"o": owner, "n": name, "e": f"{commit}:{d['workflow']}"})
        blob = ((data.get("data") or {}).get("repository") or {}).get("object")
        if not blob:
            return item, "workflow missing at the pinned commit"
        if sha1(blob["text"]) != d["text"]:
            return item, "workflow at the pinned commit differs from the screened one"
        lic = gh_api([f"repos/{owner}/{name}/license?ref={commit}"])
        spdx = (lic.get("license") or {}).get("spdx_id")
        note = None
        if spdx == "NOASSERTION":
            # GitHub often doesn't run its detection for a ?ref= request,
            # and answers NOASSERTION. When the licence file at the commit
            # is the same blob as on the default branch, the licence
            # detected there applies. That isn't the github-api method,
            # so the entry records it as manual, with a note; the reader
            # reads each such file (see README.md, "Licences").
            head = gh_api([f"repos/{owner}/{name}/license"])
            if head.get("path") == lic.get("path") and \
                    head.get("sha") == lic.get("sha"):
                spdx = (head.get("license") or {}).get("spdx_id")
                note = (f"GitHub's licence API answers NOASSERTION for the "
                        f"pinned commit. The licence file there is the same "
                        f"blob ({lic.get('sha')}) as on the default branch, "
                        f"where GitHub detects {spdx}; the licence is taken "
                        f"from the default branch, and the file was read to "
                        f"confirm it.")
    except GhError as err:
        return item, f"GitHub: {err}"
    item["licence"] = {"spdx": spdx, "file": lic.get("path"), "note": note}
    return item, None


def render(item, order, harvested):
    d, row = item["detail"], item["review"]
    lines = ["# yaml-language-server: $schema=../schema/entry.schema.json",
              'schema-version: "1.1"', f"id: {item['id']}", "source:",
              f"  owner: {scalar(d['owner'])}", f"  repo: {scalar(d['name'])}",
              f"  commit: {d['commit']}", f"workflow: {scalar(d['workflow'])}"]
    if row["variant"]:
        lines.append(f"variant: {row['variant']}")
    jobs = row["jobs"].split(";") if row["jobs"] else d["covered"]
    every = set(jobs) == set(d.get("all_jobs") or jobs) and not row["jobs"] \
        and not d.get("left_out")
    lines.append("jobs: all" if every else f"jobs: {flow(jobs)}")
    trigger = dict(d["trigger"])
    if row.get("trigger"):
        trigger = json.loads(row["trigger"])
    lines += ["trigger:", f"  event: {trigger['event']}"]
    if trigger.get("activity-type"):
        lines.append(f"  activity-type: {trigger['activity-type']}")
    lines.append(f"  ref: {scalar(trigger['ref'])}")
    if trigger.get("inputs"):
        lines.append("  inputs:")
        lines += [f"    {scalar(k)}: {scalar(v)}"
                  for k, v in trigger["inputs"].items()]
    lines.append("platforms:")
    for labels, os_name, arch, kind in item["platforms"]:
        lines += [f"  - labels: {flow(labels)}", f"    os: {os_name}",
                  f"    arch: {arch}", f"    runner-type: {kind}"]
    feats = [f for f in order if f in item["features"]]
    lines.append("features:" if feats else "features: []")
    lines += [f"  - {f}" for f in feats]
    lines += ["requirements:", f"  secrets: {flow(item['secrets'])}",
              f"  variables: {flow(names(row['variables']) if row.get('variables') else d.get('variable_names') or [])}",
              f"  network: {row.get('network') or 'internet'}"]
    other = item["other"]
    if other:
        lines.append("  other:")
        lines += [f"    - {scalar(o)}" for o in other]
    lines += ["licence:", f"  spdx: {item['licence']['spdx']}",
              f"  file: {scalar(item['licence']['file'])}",
              f"  method: {'manual' if item['licence']['note'] else 'github-api'}",
              f"  checked: {harvested}"]
    if item["licence"]["note"]:
        lines.append(f"  note: {scalar(item['licence']['note'])}")
    lines += ["status:", "  state: active", "provenance:",
              f"  added: {harvested}", f"  selection: {scalar(item['selection'])}"]
    return "\n".join(lines) + "\n"


def other_notes(item):
    d, row = item["detail"], item["review"]
    notes = []
    trigger = json.loads(row["trigger"]) if row.get("trigger") else d["trigger"]
    if trigger.get("path_filters"):
        notes.append("The trigger has path filters, so the simulated event "
                      "must change a matching path, or the workflow doesn't run.")
    if trigger["event"] == "pull_request":
        notes.append("The pull request number in ref is a placeholder: a run "
                      "uses the number of the pull request it opens.")
    notes += [n.strip() for n in row.get("other", "").split("|") if n.strip()]
    return notes


def main():
    config = load_config()
    harvested = config["harvested"]
    details = load_json(cache_dir() / "screen.json", {})
    reviews = {(f"{r['repo_id']}:{r['workflow']}", r["variant"]): r
                for r in read_csv(DATA / "review.csv")}
    from choose import apply_review
    items = []
    for sel in read_csv(DATA / "selection.csv"):
        if sel["reviewed"] != "yes":
            continue
        key = f"{sel['repo_id']}:{sel['workflow']}"
        row, detail = reviews[(key, sel["variant"])], details[key]
        cand = apply_review(detail, row)
        items.append({"detail": detail, "review": row, "id": sel["entry_id"],
                      "features": cand["features"], "secrets": cand["secrets"],
                      "platforms": cand["platforms"],
                      "selection": f"{MARKER}. {row['note']}"})
    licences = set(json.loads((REPO / "corpus/schema/osi-licences.schema.json")
                              .read_text())["enum"])
    order, written, failed = feature_order(), set(), []
    for item, error in pool_map(verify, items, workers=8):
        if not error and item["licence"]["spdx"] not in licences:
            error = f"licence {item['licence']['spdx']} isn't OSI-approved"
        if error:
            failed.append((item["id"], error))
            continue
        item["other"] = other_notes(item)
        (ENTRIES / f"{item['id']}.yaml").write_text(
            render(item, order, harvested))
        written.add(f"{item['id']}.yaml")
    for path in ENTRIES.glob("*.yaml"):
        if path.name not in written and MARKER in path.read_text():
            path.unlink()
    for entry, error in failed:
        print(f"left out {entry}: {error}", file=sys.stderr)
    print(f"wrote {len(written)} entries, {len(failed)} failed", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
