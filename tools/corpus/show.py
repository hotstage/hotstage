#!/usr/bin/env python3
"""Print a screened workflow for a person to read and check.

Usage: show.py REPO_ID:PATH [...]

Prints the screening summary (trigger, covered and left-out jobs,
platforms, detected features, flags, secrets), then the workflow text
from the cache without comment-only and blank lines, then the text of
every local action and local reusable workflow it uses, and the steps of
the remote composite actions it uses. Nothing is written anywhere.
"""

import json
import re
import sys

from common import cache_dir, load_json
from detect import UNSAFE_RUN, Context
from fetch import action_key

USES = re.compile(r"^\s*-?\s*uses:\s*['\"]?([^'\"\s#]+)", re.M)


def strip(text):
    out = []
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        out.append(line.rstrip())
    return "\n".join(out)


def show(key, details, actions, cache, seen):
    d = details[key]
    repo = load_json(cache / "repos" / f"{d['repo_id']}.json")
    print(f"=== {key}  [{d['owner']}/{d['name']}@{d['commit'][:10]}] "
          f"{d['language']} {d['stars']}* {d['licence']}")
    print(f"decision {d['decision']} {d['reasons']}; trigger "
          f"{json.dumps(d.get('trigger'))}")
    print(f"covered {d.get('covered')}; left out {d.get('left_out')}")
    print(f"unsafe {d.get('unsafe')}; flags {d.get('job_flags')}")
    print(f"platforms {[(' '.join(p[0]), p[1], p[2]) for p in d.get('platforms') or []]}"
          f" runs {d.get('job_runs')} lines {d.get('lines')}")
    print(f"features {' '.join(d.get('features') or [])}")
    print(f"secrets {d.get('secret_names')} vars {d.get('variable_names')}")
    text = repo["workflows"][d["workflow"]]
    print(strip(text))
    ctx = Context(repo, actions, {})
    pending = list(dict.fromkeys(USES.findall(text)))
    while pending:
        uses = pending.pop(0)
        akey = action_key(uses, repo)
        if not akey or akey in seen:
            continue
        seen.add(akey)
        record = actions.get(akey) or {}
        if not record.get("found"):
            print(f"--- {uses}: metadata not found")
            continue
        body = (cache / "texts" / f"{record['text']}.yml").read_text()
        if akey.startswith("local:") or record.get("workflow"):
            print(f"--- {uses} ({'workflow' if record.get('workflow') else record['using']})")
            print(strip(body))
            pending += USES.findall(body)
        elif record["using"] == "composite":
            nested = [u for u in USES.findall(body) if not u.startswith("./")]
            hits = sorted({c for c, p in UNSAFE_RUN.items() if p.search(body)})
            print(f"--- {uses} (composite): uses {', '.join(nested) or 'none'}"
                  f"; run lines {body.count('run:')}; unsafe-run hits {hits}")
            pending += nested
        else:
            print(f"--- {uses} ({record['using']})")
    del ctx


def main():
    cache = cache_dir()
    details = load_json(cache / "screen.json", {})
    actions = load_json(cache / "actions.json", {})
    for key in sys.argv[1:]:
        show(key.split("#")[0], details, actions, cache, set())
        print()


if __name__ == "__main__":
    main()
