#!/usr/bin/env python3
"""Prepare items for reading, and check and merge the classifications.

  classify.py export --work DIR [--batch-size N]
      Write the items that have no classification yet to DIR/batch-NN.jsonl,
      with their title, labels and a shortened text from the cache, for a
      person to read. DIR must be outside the repository.

  classify.py import [--dry-run] FILE.csv [FILE.csv ...]
      Check classification files written by readers against taxonomy.csv
      and merge them into data/census/classifications.csv. With --dry-run,
      only check them.

  classify.py check
      Check data/census/classifications.csv against items.csv: every item
      classified once, codes valid, paraphrases present and not quoted.

Standard library only; see README.md.
"""

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DATA = REPO / "data" / "census"
FIELDS = ["source", "item_id", "status", "exclude_reason", "primary",
          "secondary", "ambiguous", "paraphrase"]
TEXT_LIMIT = 1500
PARAPHRASE_LIMIT = 200


def default_cache():
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "hotstage-census"


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def key(row):
    return (row["source"], row["item_id"])


def sort_key(row):
    return (row["source"], int(row["item_id"]))


def taxonomy():
    rows = read_csv(HERE / "taxonomy.csv")
    cats = {r["code"] for r in rows if r["kind"] == "category"}
    excl = {r["code"] for r in rows if r["kind"] == "exclusion"}
    return cats, excl


def load_texts(cache):
    texts = {}
    with (cache / "texts.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            entry = json.loads(line)
            texts[(entry["source"], entry["item_id"])] = entry
    return texts


def shorten(text):
    text = re.sub(r"<!--.*?-->", " ", text or "", flags=re.S)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:TEXT_LIMIT] + (" [...]" if len(text) > TEXT_LIMIT else "")


def export(args):
    work = args.work.resolve()
    if work.is_relative_to(REPO):
        sys.exit("--work must be outside the repository.")
    items = read_csv(DATA / "items.csv")
    done_path = DATA / "classifications.csv"
    done = {key(r) for r in read_csv(done_path)} if done_path.exists() else set()
    texts = load_texts(args.cache_dir)
    todo = [r for r in items if key(r) not in done]
    work.mkdir(parents=True, exist_ok=True)
    batches = [todo[i:i + args.batch_size]
                for i in range(0, len(todo), args.batch_size)]
    for number, batch in enumerate(batches, start=1):
        path = work / f"batch-{number:02d}.jsonl"
        with path.open("w", encoding="utf-8") as fh:
            for row in batch:
                entry = texts.get(key(row), {})
                record = {
                    "source": row["source"], "item_id": row["item_id"],
                    "kind": row["kind"], "url": row["url"],
                    "title": entry.get("title", row["title"]),
                    "state": row["state"], "state_reason": row["state_reason"],
                    "labels": row["labels"], "created_at": row["created_at"],
                    "text": shorten(entry.get("text", "")),
                }
                if entry.get("link"):
                    record["link"] = entry["link"]
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"{len(todo)} items to classify in {len(batches)} batches in {work}")


def problems(rows, texts=None):
    """Return a list of problems with classification rows."""
    cats, excl = taxonomy()
    found, seen = [], set()
    for row in rows:
        where = f"{row['source']}#{row['item_id']}"
        if key(row) in seen:
            found.append(f"{where}: classified more than once")
        seen.add(key(row))
        if row["status"] == "excluded":
            if row["exclude_reason"] not in excl:
                found.append(f"{where}: bad exclude_reason "
                              f"{row['exclude_reason']!r}")
            if row["primary"] or row["secondary"]:
                found.append(f"{where}: excluded but has categories")
            continue
        if row["status"] != "classified":
            found.append(f"{where}: bad status {row['status']!r}")
            continue
        if row["primary"] not in cats:
            found.append(f"{where}: bad primary {row['primary']!r}")
        for code in filter(None, row["secondary"].split(";")):
            if code not in cats or code == row["primary"]:
                found.append(f"{where}: bad secondary {code!r}")
        if row["ambiguous"] not in ("yes", "no"):
            found.append(f"{where}: ambiguous must be yes or no")
        para = row["paraphrase"]
        if not para or len(para) > PARAPHRASE_LIMIT:
            found.append(f"{where}: paraphrase missing or over "
                          f"{PARAPHRASE_LIMIT} characters")
        if "@" in para or "\n" in para:
            found.append(f"{where}: paraphrase contains '@' or a newline")
        if texts is not None and quoted(para, texts.get(key(row), {})):
            found.append(f"{where}: paraphrase repeats 8 or more words "
                          "of the item's text")
    return found


def quoted(paraphrase, entry):
    """True if the paraphrase repeats a run of 8 words from the text."""
    words = lambda s: re.findall(r"[a-z0-9']+", s.lower())
    source = " " + " ".join(words(entry.get("text", ""))) + " "
    para = words(paraphrase)
    return any(" " + " ".join(para[i:i + 8]) + " " in source
                for i in range(len(para) - 7))


def import_files(args):
    items = {key(r) for r in read_csv(DATA / "items.csv")}
    path = DATA / "classifications.csv"
    merged = {key(r): r for r in read_csv(path)} if path.exists() else {}
    new = []
    for file in args.files:
        for row in read_csv(file):
            row = {f: (row.get(f) or "").strip() for f in FIELDS}
            if key(row) not in items:
                sys.exit(f"{file}: {row['source']}#{row['item_id']} "
                          "is not in items.csv")
            new.append(row)
    texts = load_texts(args.cache_dir) if args.cache_dir.exists() else None
    found = problems(new, texts)
    if found:
        print("\n".join(found), file=sys.stderr)
        sys.exit(f"{len(found)} problem(s); nothing merged.")
    if args.dry_run:
        print(f"{len(new)} rows checked; no problems")
        return
    for row in new:
        merged[key(row)] = row
    write_csv(path, sorted(merged.values(), key=sort_key))
    print(f"merged {len(new)} rows; {len(merged)} of {len(items)} items "
          "classified")


def check(args):
    items = {key(r) for r in read_csv(DATA / "items.csv")}
    rows = read_csv(DATA / "classifications.csv")
    texts = load_texts(args.cache_dir) if args.cache_dir.exists() else None
    found = problems(rows, texts)
    keys = {key(r) for r in rows}
    found += [f"{s}#{i}: not classified" for s, i in sorted(items - keys)]
    found += [f"{s}#{i}: not in items.csv" for s, i in sorted(keys - items)]
    if found:
        print("\n".join(found[:200]), file=sys.stderr)
        sys.exit(f"{len(found)} problem(s)")
    print(f"all {len(items)} items classified; no problems"
          + ("" if texts else " (text cache not found: quote check skipped)"))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache-dir", type=Path, default=default_cache())
    sub = parser.add_subparsers(dest="command", required=True)
    exp = sub.add_parser("export")
    exp.add_argument("--work", type=Path, required=True)
    exp.add_argument("--batch-size", type=int, default=150)
    imp = sub.add_parser("import")
    imp.add_argument("--dry-run", action="store_true")
    imp.add_argument("files", type=Path, nargs="+")
    sub.add_parser("check")
    args = parser.parse_args()
    {"export": export, "import": import_files, "check": check}[args.command](args)


if __name__ == "__main__":
    main()
