#!/usr/bin/env python3
"""Check a Short script against the format's rules before any money or render time is spent.

Usage:
    python scripts/check_script.py my_short.md [--wpm 165] [--json]

Exit code 1 when anything FAILs, so it can gate a pipeline.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from script_format import load_script, word_count  # noqa: E402

TOPIC_TYPES = {"body", "objects", "what_if", "animals", "true_story", "history",
               "psychology", "diy", "fiction"}
NEEDS_TWO_SOURCES = {"body", "true_story", "diy"}
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕]")
FICTION_TAG_RE = re.compile(r"\((fiction|folktale|story|murder mystery|legend|parody)\)\s*$", re.I)
OPENER_FAIL = ["hey guys", "hi guys", "welcome", "in this video", "today we", "today i",
               "let me tell you", "what's up"]
OPENER_WARN = ["did you know", "have you ever wondered", "so,"]
CTA_FAIL = ["subscribe", "like and", "follow for", "comment below", "part 2", "link in bio",
            "smash that"]
SMALL_WORDS = set()  # the format capitalises every word, so no exceptions


def check(path: str, wpm: int, demo: bool = False) -> dict:
    s = load_script(path)
    results: list[tuple[str, str]] = []

    def add(level: str, msg: str):
        results.append((level, msg))

    for p in s.problems:
        add("WARN", f"Format: {p}")

    # ---- title -------------------------------------------------------------
    title = s.title
    if not title:
        add("FAIL", "Missing TITLE line.")
    else:
        core = FICTION_TAG_RE.sub("", title).strip()
        emojis = EMOJI_RE.findall(title)
        core_no_vs = core.replace("️", "").rstrip()
        if len(emojis) != 1:
            add("WARN", f"Title has {len(emojis)} emoji; the format uses exactly one, at the end.")
        elif not EMOJI_RE.match(core_no_vs[-1:]):
            add("WARN", "Put the single emoji at the end of the title (before any (fiction) tag).")
        text_words = [w for w in re.findall(r"[A-Za-z][A-Za-z'’-]*", core)]
        lower = [w for w in text_words if w[0].islower() and w.lower() not in SMALL_WORDS]
        if lower:
            add("WARN", f"Title Case every word (found: {', '.join(lower[:5])}).")
        if len(text_words) > 9:
            add("WARN", f"Title is {len(text_words)} words; 3-8 words read best in the Shorts feed.")
        if len(title) > 60:
            add("WARN", f"Title is {len(title)} characters; keep it under 60 so it isn't cut off.")
        if s.fiction and not FICTION_TAG_RE.search(title):
            add("FAIL", "FICTION is yes, so the title must end with a label such as (fiction) or (folktale).")
        if not s.fiction and FICTION_TAG_RE.search(title):
            add("WARN", "Title has a fiction label but FICTION is not 'yes'.")

    # ---- topic & sources ---------------------------------------------------
    if s.topic_type and s.topic_type not in TOPIC_TYPES:
        add("WARN", f"TOPIC_TYPE '{s.topic_type}' is not one of {sorted(TOPIC_TYPES)}.")
    if not s.fiction:
        if not s.sources:
            add("FAIL", "Non-fiction needs SOURCES. Every claim on screen must be checkable.")
        elif s.topic_type in NEEDS_TWO_SOURCES and len(s.sources) < 2:
            add("WARN", f"'{s.topic_type}' Shorts reach millions; confirm the key claim with a second source.")

    # ---- shots & narration -------------------------------------------------
    shots = s.shots
    if not shots:
        add("FAIL", "No [SHOT] blocks found.")
        return _finish(path, s, results, 0, 0.0)

    words = word_count(s.narration)
    secs = words / wpm * 60
    if not words:
        add("FAIL", "Add narration in VO lines.")
    elif demo:
        add("PASS", f"Demo narration is {words} words (~{secs:.1f} s at {wpm} wpm).")
    elif 75 <= words <= 110:
        add("PASS", f"Narration is {words} words (~{secs:.0f} s at {wpm} wpm).")
    elif 60 <= words <= 130:
        add("WARN", f"Narration is {words} words (~{secs:.0f} s). Aim for 75-110 words, about 30-40 s.")
    else:
        add("FAIL", f"Narration is {words} words (~{secs:.0f} s). Rewrite to 75-110 words.")

    if not demo and len(shots) < 5:
        add("WARN", f"Only {len(shots)} shots. Plan a new picture every 2-4 seconds (roughly 8-14 shots).")

    first, last = shots[0], shots[-1]
    if first.beat != "hook":
        add("WARN", "Shot 1 should be tagged 'hook' and show the question happening in frame one.")
    first_vo = first.vo.lower()
    for phrase in OPENER_FAIL:
        if first_vo.startswith(phrase) or f" {phrase}" in f" {first_vo}"[:40]:
            add("FAIL", f"The opening line starts with filler ('{phrase}'). Open on the surprise itself.")
            break
    for phrase in OPENER_WARN:
        if first_vo.startswith(phrase):
            add("WARN", f"'{phrase}' openers are weaker than stating the surprising claim directly.")
    if word_count(first.vo) > 14:
        add("WARN", f"Hook line is {word_count(first.vo)} words; keep it to one short sentence (14 or fewer).")
    if not first.visual:
        add("FAIL", "Shot 1 has no visual description; the hook must be visual.")

    if last.beat not in {"payoff", "twist"}:
        add("WARN", "Last shot should be tagged 'payoff' (or 'twist'): the answer lands on the final line.")
    all_vo = s.narration.lower()
    for phrase in CTA_FAIL:
        if phrase in all_vo:
            add("FAIL", f"Remove the call to action ('{phrase}'). End on the payoff so the Short loops.")
    for sh in shots:
        n = word_count(sh.vo)
        if n > 22:
            add("WARN", f"Shot {sh.index} narration is {n} words; split it so each shot carries one fact.")
        if not sh.visual and sh is not first:
            add("WARN", f"Shot {sh.index} has no visual description.")

    return _finish(path, s, results, words, secs)


def _finish(path, s, results, words, secs):
    status = "FAIL" if any(l == "FAIL" for l, _ in results) else (
        "WARN" if any(l == "WARN" for l, _ in results) else "PASS")
    return {"file": path, "title": s.title, "status": status, "words": words,
            "estimated_seconds": round(secs, 1), "shots": len(s.shots),
            "checks": [{"level": l, "message": m} for l, m in results]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--wpm", type=int, default=165, help="narration speed for the duration estimate")
    ap.add_argument("--demo", action="store_true", help="allow short demo lengths and shot counts")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    report = check(a.script, a.wpm, a.demo)
    if a.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"{report['status']}: {report['title']}  ({report['words']} words, "
              f"~{report['estimated_seconds']} s, {report['shots']} shots)")
        for c in report["checks"]:
            print(f"  [{c['level']}] {c['message']}")
    sys.exit(1 if report["status"] == "FAIL" else 0)


if __name__ == "__main__":
    main()
