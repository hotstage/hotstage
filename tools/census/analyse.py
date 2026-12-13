#!/usr/bin/env python3
"""Rank complaint categories and draw the review sample.

Reads data/census/items.csv, data/census/classifications.csv and
tools/census/taxonomy.csv, and writes:

- data/census/results.csv: every measure for every category, window and
  source group;
- docs/research/complaint-census-results.md: the tables and the random
  review sample, as Markdown.

Standard library only; see README.md.
"""

import argparse
import csv
import datetime as dt
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DATA = REPO / "data" / "census"
REPORT = REPO / "docs" / "research" / "complaint-census-results.md"

# Source groups, for the breakdown by where a complaint came from.
GROUPS = {
    "nektos/act": "act",
    "actions-oss/act-cli": "act forks",
    "gitea.com/gitea/act": "act forks",
    "ChristopherHX/github-act-runner": "runner services",
    "ChristopherHX/runner.server": "runner services",
    "catthehacker/docker_images": "images",
    "bahdotsh/wrkflw": "wrkflw",
    "hn": "Hacker News",
}
GROUP_ORDER = ["act", "act forks", "runner services", "images", "wrkflw",
                "Hacker News"]
RISING, FALLING, MIN_TREND_ITEMS = 1.25, 0.8, 5


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def num(value):
    return int(value) if value not in ("", None) else 0


def weight(item):
    """Weighted score of one item: 1 + ln(1 + reactions) + 0.5 ln(1 + comments).

    Reactions are the issue's reactions, or an HN story's points. Comments
    are the issue's comments, or an HN story's comment count. HN comments
    have neither, so each counts 1.
    """
    reactions = num(item["reactions"]) + num(item["points"])
    return 1 + math.log1p(reactions) + 0.5 * math.log1p(num(item["comments"]))


def measures(rows):
    """Per-category measures for a list of (item, classification) pairs."""
    out = defaultdict(lambda: Counter())
    for item, cls in rows:
        cat = out[cls["primary"]]
        cat["items"] += 1
        cat["reactions"] += num(item["reactions"])
        cat["points"] += num(item["points"])
        cat["comments"] += num(item["comments"])
        cat["score"] += weight(item)
        cat["ambiguous"] += cls["ambiguous"] == "yes"
        for code in filter(None, cls["secondary"].split(";")):
            out[code]["secondary"] += 1
    return out


def fmt(value):
    return f"{value:.1f}" if isinstance(value, float) else str(value)


def table(header, rows):
    """A Markdown table; columns holding only numbers are right-aligned."""

    def numeric(i):
        return rows and all(
            isinstance(r[i], (int, float))
            or re.fullmatch(r"[0-9.]+%?|new|", str(r[i]))
            for r in rows
        )

    align = ["---:" if numeric(i) else "---" for i in range(len(header))]
    lines = ["| " + " | ".join(header) + " |"]
    lines.append("| " + " | ".join(align) + " |")
    # An empty cell is written as a dash, which markdownlint accepts.
    lines += ["| " + " | ".join(fmt(c) or "–" for c in row) + " |"
              for row in rows]
    return lines


def ranking(stats, names):
    total = sum(s["items"] for s in stats.values()) or 1
    order = sorted(stats, key=lambda c: (-stats[c]["score"], c))
    order = [c for c in order if stats[c]["items"]]
    rank_of = lambda key: {c: i + 1 for i, c in enumerate(
        sorted(order, key=lambda c: (-stats[c][key], c)))}
    by_items, by_react, by_comm = (rank_of("items"), rank_of("reactions"),
                                    rank_of("comments"))
    rows = []
    for rank, code in enumerate(order, start=1):
        s = stats[code]
        rows.append([
            rank, f"{names[code]} (`{code}`)", s["items"],
            f"{100 * s['items'] / total:.1f}%", s["items"] + s["secondary"],
            s["reactions"], s["points"], s["comments"], round(s["score"], 1),
            f"{by_items[code]} / {by_react[code]} / {by_comm[code]}",
            s["ambiguous"],
        ])
    return rows


RANK_HEADER = ["Rank (score)", "Category", "Items", "Share",
                "Items incl. secondary", "Reactions", "HN points", "Comments",
                "Score", "Rank by items / reactions / comments", "Ambiguous"]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=20261213)
    parser.add_argument("--sample-size", type=int, default=60)
    args = parser.parse_args()

    sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    until = dt.datetime.fromisoformat(sources["until"].replace("Z", "+00:00"))
    since = (until - dt.timedelta(days=730)).strftime("%Y-%m-%dT%H:%M:%SZ")
    tax = read_csv(HERE / "taxonomy.csv")
    names = {t["code"]: t["name"] for t in tax}
    items = {(r["source"], r["item_id"]): r for r in read_csv(DATA / "items.csv")}
    classes = read_csv(DATA / "classifications.csv")
    pairs = [(items[(c["source"], c["item_id"])], c) for c in classes]
    kept = [(i, c) for i, c in pairs if c["status"] == "classified"]
    recent = [(i, c) for i, c in kept if i["created_at"] >= since]
    older = [(i, c) for i, c in kept if i["created_at"] < since]

    windows = {"all": measures(kept), "last-24-months": measures(recent),
                "before": measures(older)}
    by_group = {g: measures([(i, c) for i, c in kept
                              if GROUPS[i["source"]] == g]) for g in GROUP_ORDER}

    # results.csv: one row per category, window or group, and measure set.
    result_rows = []
    for label, stats in list(windows.items()) + [
            (f"group:{g}", s) for g, s in by_group.items()]:
        for code in sorted(stats):
            s = stats[code]
            result_rows.append({
                "slice": label, "category": code, "items": s["items"],
                "items_incl_secondary": s["items"] + s["secondary"],
                "reactions": s["reactions"], "hn_points": s["points"],
                "comments": s["comments"], "score": f"{s['score']:.3f}",
                "ambiguous": s["ambiguous"]})
    with (DATA / "results.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(result_rows[0]),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(result_rows)

    out = ["<!-- Generated by tools/census/analyse.py. Don't edit by hand:",
            "     change the data or the script and run it again. -->", "",
            "# Complaint census: results tables", "",
            "Generated from the files in [data/census](../../data/census/) by "
            "[tools/census/analyse.py](../../tools/census/analyse.py). The "
            "method and the discussion are in "
            "[complaint-census.md](complaint-census.md).", "",
            f"Collection cut-off: {sources['until'][:10]}. The last 24 months "
            f"are items created on or after {since[:10]}.", "",
            "Score = sum over items of 1 + ln(1 + reactions) + "
            "0.5 × ln(1 + comments). Reactions are an issue's reactions or an "
            "HN story's points; comments are an issue's comments or an HN "
            "story's comment count; an HN comment counts 1. Only primary "
            "categories count towards items, reactions, comments and score.", ""]

    # Counts by source.
    out += ["## Items by source", ""]
    count_rows = []
    for source in sorted({i["source"] for i in items.values()},
                          key=lambda s: GROUP_ORDER.index(GROUPS[s])):
        srcs = [c for i, c in pairs if i["source"] == source]
        excl = Counter(c["exclude_reason"] for c in srcs
                        if c["status"] == "excluded")
        count_rows.append([f"`{source}`", sum(1 for i in items.values()
                                              if i["source"] == source),
                            sum(excl.values()), len(srcs) - sum(excl.values())])
    count_rows.append(["**Total**", len(items),
                        sum(r[2] for r in count_rows),
                        sum(r[3] for r in count_rows)])
    out += table(["Source", "Collected", "Excluded", "Classified"], count_rows)
    out += ["", "## Exclusions by reason", ""]
    excl = Counter(c["exclude_reason"] for _, c in pairs
                    if c["status"] == "excluded")
    out += table(["Reason", "Items"], [[f"{names[r]} (`{r}`)", n]
                                        for r, n in excl.most_common()])

    for title, key in [("All time", "all"), ("Last 24 months", "last-24-months")]:
        n = sum(s["items"] for s in windows[key].values())
        out += ["", f"## Ranking: {title.lower()} ({n} items)", ""]
        out += table(RANK_HEADER, ranking(windows[key], names))

    # Trend: share of items in the last 24 months against the share before.
    out += ["", "## Rising and falling", "",
            "Share of classified items in the last 24 months, against the "
            f"share before. Rising: ratio at least {RISING}; falling: at most "
            f"{FALLING}; only categories with at least {MIN_TREND_ITEMS} items "
            "in the last 24 months are marked.", ""]
    n_recent = sum(s["items"] for s in windows["last-24-months"].values()) or 1
    n_older = sum(s["items"] for s in windows["before"].values()) or 1
    trend_rows = []
    for code in sorted(windows["all"], key=lambda c: -windows["all"][c]["items"]):
        r, o = (windows["last-24-months"][code]["items"],
                windows["before"][code]["items"])
        if not r and not o:
            continue
        share_r, share_o = r / n_recent, o / n_older
        ratio = share_r / share_o if share_o else math.inf
        mark = ""
        if r >= MIN_TREND_ITEMS:
            mark = ("rising" if ratio >= RISING else
                    "falling" if ratio <= FALLING else "")
        trend_rows.append([f"{names[code]} (`{code}`)", o,
                            f"{100 * share_o:.1f}%", r, f"{100 * share_r:.1f}%",
                            "new" if ratio == math.inf else f"{ratio:.2f}", mark])
    out += table(["Category", "Items before", "Share before",
                  "Items last 24 months", "Share last 24 months", "Ratio",
                  "Trend"], trend_rows)

    # Breakdown by source group.
    out += ["", "## Items by category and source group", ""]
    group_rows = []
    for code in sorted(windows["all"], key=lambda c: -windows["all"][c]["items"]):
        if windows["all"][code]["items"]:
            group_rows.append([f"`{code}`"] + [by_group[g][code]["items"]
                                                for g in GROUP_ORDER])
    out += table(["Category"] + GROUP_ORDER, group_rows)

    # Review sample.
    rng = random.Random(args.seed)
    ordered = sorted(kept, key=lambda p: (p[0]["source"], int(p[0]["item_id"])))
    sample = rng.sample(ordered, min(args.sample_size, len(ordered)))
    out += ["", "## Review sample", "",
            f"{len(sample)} classified items drawn with Python's "
            f"`random.Random({args.seed}).sample()` from the classified items "
            "sorted by source and id. Check each category and paraphrase "
            "against the item.", ""]
    sample_rows = []
    for n, (item, cls) in enumerate(sample, start=1):
        label = (f"{item['source']}#{item['item_id']}" if item["source"] != "hn"
                  else f"HN {item['item_id']}")
        sample_rows.append([
            n, f"[{label}]({item['url']})", f"`{cls['primary']}`",
            " ".join(f"`{c}`" for c in cls["secondary"].split(";") if c),
            cls["ambiguous"], cls["paraphrase"].replace("|", "\\|")])
    out += table(["#", "Item", "Primary", "Secondary", "Ambiguous",
                  "Paraphrase"], sample_rows)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(kept)} classified ({len(recent)} in the last 24 months); "
          f"wrote {REPORT.relative_to(REPO)} and data/census/results.csv")


if __name__ == "__main__":
    main()
