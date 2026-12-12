"""Shared parser for the 3D explainer Short script format.

A script file looks like this (see assets/script_template.md):

    TITLE: Why Your Fingers Wrinkle In Water 🤔
    TOPIC_TYPE: body
    FICTION: no
    SOURCES:
    - https://example.org/study
    ---
    [SHOT 1 | hook | push_in | sfx: water_ripple] Close-up of a fingertip in bath water rippling into ridges.
    VO: Your fingers don't wrinkle because they soak up water.

    [SHOT 2 | setup | orbit] A man lifts his hand out of the bath and stares at it.
    VO: If they did, the rest of your skin would wrinkle too.

Everything above the first line that is exactly '---' is the header.
Each shot starts with a [SHOT n | beat | camera | sfx: a, b] line followed by
the visual description; 'VO:' lines hold the narration for that shot.
A shot may have no VO (a silent beat), and several VO lines are joined.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

BEATS = {"hook", "setup", "mechanism", "proof", "twist", "payoff"}
CAMERA_MOVES = {
    "static", "push_in", "pull_out", "orbit", "pan_left", "pan_right",
    "crane_up", "crane_down", "zoom_impact", "shake",
}

SHOT_RE = re.compile(r"^\[SHOT\s+(\d+)\s*(\|[^\]]*)?\]\s*(.*)$", re.IGNORECASE)


@dataclass
class Shot:
    index: int
    beat: str = "mechanism"
    camera: str = "static"
    sfx: list[str] = field(default_factory=list)
    visual: str = ""
    vo: str = ""


@dataclass
class Script:
    title: str = ""
    topic_type: str = ""
    fiction: bool = False
    sources: list[str] = field(default_factory=list)
    shots: list[Shot] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)  # parse-level problems

    @property
    def narration(self) -> str:
        """The exact text sent to the voice engine: VO lines joined by one space."""
        return " ".join(s.vo for s in self.shots if s.vo)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["narration"] = self.narration
        return d


def _parse_shot_header(m: re.Match, problems: list[str]) -> Shot:
    index = int(m.group(1))
    shot = Shot(index=index)
    parts = [p.strip() for p in (m.group(2) or "").strip("|").split("|") if p.strip()]
    for part in parts:
        low = part.lower()
        if low.startswith("sfx:"):
            shot.sfx = [s.strip() for s in part[4:].split(",") if s.strip()]
        elif low in BEATS:
            shot.beat = low
        elif low in CAMERA_MOVES:
            shot.camera = low
        else:
            problems.append(
                f"Shot {index}: unknown tag '{part}'. Beats: {sorted(BEATS)}; "
                f"camera moves: {sorted(CAMERA_MOVES)}; sound effects as 'sfx: name, name'."
            )
    shot.visual = m.group(3).strip()
    return shot


def parse_script(text: str) -> Script:
    script = Script()
    lines = text.splitlines()
    try:
        sep = next(i for i, l in enumerate(lines) if l.strip() == "---")
    except StopIteration:
        script.problems.append("No '---' line separating the header from the shots.")
        sep = -1

    header = lines[:sep] if sep >= 0 else []
    body = lines[sep + 1:] if sep >= 0 else lines

    in_sources = False
    for raw in header:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        k = key.strip().upper()
        if in_sources and line.startswith("-"):
            script.sources.append(line.lstrip("- ").strip())
            continue
        in_sources = False
        if k == "TITLE":
            script.title = value.strip()
        elif k == "TOPIC_TYPE":
            script.topic_type = value.strip().lower()
        elif k == "FICTION":
            script.fiction = value.strip().lower() in {"yes", "y", "true", "1"}
        elif k == "SOURCES":
            in_sources = True
            if value.strip():
                script.sources.append(value.strip())

    current: Shot | None = None
    for raw in body:
        line = raw.strip()
        if not line or line.startswith("<!--"):
            continue
        m = SHOT_RE.match(line)
        if m:
            current = _parse_shot_header(m, script.problems)
            script.shots.append(current)
            continue
        if current is None:
            script.problems.append(f"Text before the first [SHOT] line was ignored: '{line[:60]}'")
            continue
        if line.upper().startswith("VO:"):
            vo = line[3:].strip()
            current.vo = f"{current.vo} {vo}".strip() if current.vo else vo
        else:
            current.visual = f"{current.visual} {line}".strip()

    expected = list(range(1, len(script.shots) + 1))
    if [s.index for s in script.shots] != expected:
        script.problems.append("Shots should be numbered 1, 2, 3... in order.")
    return script


def load_script(path: str | Path) -> Script:
    return parse_script(Path(path).read_text(encoding="utf-8"))


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", text))


if __name__ == "__main__":
    import sys
    print(json.dumps(load_script(sys.argv[1]).to_dict(), indent=2, ensure_ascii=False))
