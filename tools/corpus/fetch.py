#!/usr/bin/env python3
"""Fetch candidate repositories, their workflows, and the actions they use.

For each repository in data/corpus-harvest/candidates.csv, one GraphQL
request per batch reads its metadata and every file in .github/workflows
at the default branch's current commit, which becomes the pin. Workflows
are parsed with yq. Then every action the workflows use is read at the
version they reference (action.yml or action.yaml), to tell JavaScript,
Docker and composite actions apart; composite actions are followed to the
actions they use in turn. Remote reusable workflows are read too.

Texts go to the cache (see common.cache_dir), never into the repository.
Writes data/corpus-harvest/repositories.csv: metadata only, by numeric
repository id. Re-running reuses the cache; --refresh starts again.

Takes about 5 minutes for 8,000 repositories. Standard library only, plus
the GitHub CLI and yq; see README.md.
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from common import (DATA, GhError, cache_dir, graphql, load_config,
                    load_json, parse_yaml_texts, pool_map, read_csv,
                    save_json, sha1, write_csv)

REPO_FIELDS = ["repo_id", "owner_type", "stars", "star_band", "language",
                "licence", "archived", "fork", "mirror", "last_commit",
                "workflows"]

REPO_QUERY = """
query($ids: [ID!]!) { nodes(ids: $ids) { ... on Repository {
  databaseId name owner { login __typename }
  isArchived isFork isPrivate isDisabled isMirror stargazerCount
  primaryLanguage { name } licenseInfo { spdxId }
  defaultBranchRef { name target { ... on Commit { oid committedDate
    file(path: ".github/workflows") { object { ... on Tree { entries {
      name type object { ... on Blob { byteSize isBinary text } } } } } }
  } } }
} } }
"""

USES = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(/[^@]*)?@(.+)$")


def star_band(stars):
    return "<1k" if stars < 1000 else ("1k-10k" if stars < 10000 else ">=10k")


def fetch_repo_batch(ids):
    """Fetch one batch of repositories; split it in two if it fails."""
    try:
        # Few retries: a batch that keeps failing (usually a 502 for a
        # response that is too large) is split instead.
        data = graphql(REPO_QUERY, {"ids": ids}, attempts=3)
        return [n for n in (data.get("data") or {}).get("nodes") or [] if n]
    except GhError as err:
        if len(ids) == 1:
            print(f"  skipped {ids[0]}: {err}", file=sys.stderr)
            return []
        half = len(ids) // 2
        return fetch_repo_batch(ids[:half]) + fetch_repo_batch(ids[half:])


def repo_record(node):
    ref = node.get("defaultBranchRef") or {}
    target = ref.get("target") or {}
    tree = ((target.get("file") or {}).get("object") or {})
    workflows = {}
    for entry in tree.get("entries") or []:
        blob = entry.get("object") or {}
        if entry["type"] == "blob" and re.search(r"\.ya?ml$", entry["name"]) \
                and not blob.get("isBinary") and blob.get("text") is not None:
            workflows[f".github/workflows/{entry['name']}"] = blob["text"]
    return {
        "repo_id": node["databaseId"], "owner": node["owner"]["login"],
        "owner_type": node["owner"]["__typename"], "name": node["name"],
        "archived": node["isArchived"], "fork": node["isFork"],
        "private": node["isPrivate"], "disabled": node["isDisabled"],
        "mirror": node["isMirror"], "stars": node["stargazerCount"],
        "language": (node.get("primaryLanguage") or {}).get("name") or "",
        "licence": (node.get("licenseInfo") or {}).get("spdxId") or "",
        "branch": ref.get("name") or "", "commit": target.get("oid") or "",
        "committed": target.get("committedDate") or "",
        "workflows": workflows,
    }


def fetch_repositories(cache, refresh, cached_only=False):
    store = cache / "repos"
    store.mkdir(exist_ok=True)
    candidates = read_csv(DATA / "candidates.csv")
    todo = [c["node_id"] for c in candidates
            if refresh or not (store / f"{c['repo_id']}.json").exists()]
    if cached_only:
        print(f"Not fetching {len(todo)} repositories missing from the cache",
              file=sys.stderr)
        todo = []
    batches = [todo[i:i + 15] for i in range(0, len(todo), 15)]
    print(f"Fetching {len(todo)} repositories in {len(batches)} requests",
          file=sys.stderr)
    done = 0
    # Save each batch as it arrives, so that an interrupted fetch resumes.
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(fetch_repo_batch, b) for b in batches]
        for i, future in enumerate(as_completed(futures), 1):
            for node in future.result():
                record = repo_record(node)
                save_json(store / f"{record['repo_id']}.json", record)
                done += 1
            if i % 50 == 0:
                print(f"  {i} of {len(batches)} requests", file=sys.stderr)
    print(f"  fetched {done}", file=sys.stderr)
    repos = {}
    for candidate in candidates:
        record = load_json(store / f"{candidate['repo_id']}.json")
        if record:
            repos[record["repo_id"]] = record
    return repos


def parse_workflows(cache, repos):
    """Parse every workflow text, caching results by the text's SHA-1."""
    parsed_path = cache / "parsed.json"
    parsed = load_json(parsed_path, {})
    texts = {}
    for repo in repos.values():
        for text in repo["workflows"].values():
            key = sha1(text)
            if key not in parsed:
                texts[key] = text
    if texts:
        print(f"Parsing {len(texts)} workflow files", file=sys.stderr)
        parsed.update(parse_yaml_texts(texts))
        save_json(parsed_path, parsed)
    return parsed


def steps_uses(doc):
    """Yield every `uses` in a workflow's jobs or a composite's steps."""
    if not isinstance(doc, dict):
        return
    jobs = doc.get("jobs") if isinstance(doc.get("jobs"), dict) else {}
    for job in jobs.values():
        if not isinstance(job, dict):
            continue
        if isinstance(job.get("uses"), str):
            yield job["uses"]
        for step in job.get("steps") or []:
            if isinstance(step, dict) and isinstance(step.get("uses"), str):
                yield step["uses"]
    runs = doc.get("runs") if isinstance(doc.get("runs"), dict) else {}
    for step in runs.get("steps") or []:
        if isinstance(step, dict) and isinstance(step.get("uses"), str):
            yield step["uses"]


def action_key(uses, repo):
    """Key for an action or reusable workflow reference, or None.

    Remote: "owner/repo/path@ref". Local: "local:<repo_id>:<path>", read at
    the repository's pinned commit. docker:// references need no fetch.
    """
    uses = uses.strip()
    if uses.startswith("docker://") or "${{" in uses:
        return None
    if uses.startswith("./"):
        return f"local:{repo['repo_id']}:{uses[2:].rstrip('/')}"
    if USES.match(uses):
        return uses
    return None


def action_request(key, repos):
    """(owner, name, ref, path) to read for a key."""
    if key.startswith("local:"):
        _, repo_id, path = key.split(":", 2)
        repo = repos[int(repo_id)]
        return repo["owner"], repo["name"], repo["commit"], path
    owner, name, path, ref = USES.match(key).groups()
    return owner, name, ref, (path or "").strip("/")


def fetch_action_batch(batch, repos):
    parts = []
    for i, key in enumerate(batch):
        owner, name, ref, path = action_request(key, repos)
        if path.endswith((".yml", ".yaml")):
            files = [path]
        else:
            prefix = f"{path}/" if path else ""
            files = [f"{prefix}action.yml", f"{prefix}action.yaml"]
        objects = " ".join(
            f'f{j}: object(expression: {json.dumps(f"{ref}:{f}")}) '
            "{ ... on Blob { text } }" for j, f in enumerate(files))
        parts.append(f"a{i}: repository(owner: {json.dumps(owner)}, "
                      f"name: {json.dumps(name)}) {{ {objects} }}")
    try:
        data = graphql("query { " + " ".join(parts) + " }", attempts=3)
    except GhError as err:
        if len(batch) == 1:
            print(f"  action {batch[0]}: {err}", file=sys.stderr)
            return {batch[0]: None}
        half = len(batch) // 2
        return {**fetch_action_batch(batch[:half], repos),
                **fetch_action_batch(batch[half:], repos)}
    result = {}
    for i, key in enumerate(batch):
        node = ((data or {}).get("data") or {}).get(f"a{i}") or {}
        texts = [(node.get(f"f{j}") or {}).get("text") for j in range(2)]
        result[key] = next((t for t in texts if t is not None), None)
    return result


def fetch_actions(cache, repos, parsed, max_lines):
    """Read every action and reusable workflow used, following composites."""
    store_path = cache / "actions.json"
    store = load_json(store_path, {})
    texts_dir = cache / "texts"
    texts_dir.mkdir(exist_ok=True)
    pending = set()
    for repo in repos.values():
        for text in repo["workflows"].values():
            if text.count("\n") > max_lines:
                continue
            for uses in steps_uses(parsed.get(sha1(text))):
                key = action_key(uses, repo)
                if key and key not in store:
                    pending.add(key)
    rounds = 0
    while pending and rounds < 4:
        rounds += 1
        keys = sorted(pending)
        print(f"Reading {len(keys)} actions (round {rounds})",
              file=sys.stderr)
        batches = [keys[i:i + 25] for i in range(0, len(keys), 25)]
        texts = {}
        for result in pool_map(lambda b: fetch_action_batch(b, repos),
                                batches, workers=6):
            texts.update(result)
        docs = parse_yaml_texts({k: t for k, t in texts.items() if t})
        pending = set()
        for key in keys:
            text = texts.get(key)
            doc = docs.get(key) if text else None
            runs = doc.get("runs") if isinstance(doc, dict) else None
            using = runs.get("using", "") if isinstance(runs, dict) else ""
            entry = {"found": text is not None, "using": str(using).lower(),
                      "workflow": isinstance(doc, dict) and "jobs" in doc,
                      "text": sha1(text) if text else ""}
            if text:
                (texts_dir / f"{entry['text']}.yml").write_text(text)
            store[key] = entry
            if isinstance(doc, dict):
                owner_repo = None
                if key.startswith("local:"):
                    owner_repo = repos[int(key.split(":")[1])]
                for uses in steps_uses(doc):
                    if owner_repo:
                        nested = action_key(uses, owner_repo)
                    else:
                        nested = action_key(uses, {"repo_id": 0}) \
                            if not uses.startswith("./") else None
                    if nested and nested not in store:
                        pending.add(nested)
        save_json(store_path, store)
    return store


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refresh", action="store_true",
                        help="fetch every repository again")
    parser.add_argument("--cached-only", action="store_true",
                        help="don't fetch repositories missing from the "
                        "cache, such as those whose responses keep failing")
    args = parser.parse_args()
    config = load_config()
    cache = cache_dir()
    repos = fetch_repositories(cache, args.refresh, args.cached_only)
    parsed = parse_workflows(cache, repos)
    fetch_actions(cache, repos, parsed, config["max_workflow_lines"])
    rows = [{
        "repo_id": r["repo_id"], "owner_type": r["owner_type"],
        "stars": r["stars"], "star_band": star_band(r["stars"]),
        "language": r["language"], "licence": r["licence"],
        "archived": str(r["archived"]).lower(),
        "fork": str(r["fork"]).lower(), "mirror": str(r["mirror"]).lower(),
        "last_commit": r["committed"][:10], "workflows": len(r["workflows"]),
    } for r in sorted(repos.values(), key=lambda r: r["repo_id"])]
    write_csv(DATA / "repositories.csv", REPO_FIELDS, rows)
    print(f"{len(rows)} repositories", file=sys.stderr)


if __name__ == "__main__":
    main()
