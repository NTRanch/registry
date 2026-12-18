#!/usr/bin/env python3
"""Proofs for skill_llms.py: what it accepts, and what must stop a build.

Run: python3 scripts/test_skill_llms.py  (exit 0 = all pass)
"""
import copy
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_llms as s  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
failures = 0


def check(ok, label):
    global failures
    print("PASS" if ok else "FAIL", label)
    failures += not ok


TEXT = {
    "red-kite": "Fly a red kite on a beach. Use when the wind is steady and the beach is empty enough to run.",
    "blue-kite": "Fly a blue kite on a beach. Use when the wind is strong and the beach is busy.",
    "tax-form": "Fill in a tax form. Use when a return is due.",
    "soup": "Boil vegetables.",
}
ENTRIES = [{"name": n, "description": d} for n, d in TEXT.items()]
PROFILES = {n: {"category": {"primary": "play" if "kite" in n else "home", "secondary": []},
                "audit": {"skill_md_sha256": None if n == "soup" else "a" * 64},
                "environment": {"line": f"env of {n}"}} for n in TEXT}
CATS = {"play": {"name": "Play"}, "home": {"name": "Home"}, "sea": {"name": "Sea"}}
NOTES = {"format": s.NOTES_FORMAT, "added_pairs": [], "rejected_pairs": [],
         "scopes": {"red-kite": "steady wind", "blue-kite": "strong wind"},
         "gaps": [{"need": "Sailing", "evidence": "no boat", "absent": ["sail"]},
                  {"need": "The sea", "evidence": "empty category", "empty_category": "sea"}]}


def lines(notes=NOTES):
    return s.skill_sections(ENTRIES, PROFILES, CATS, notes, lambda e: "/" + e["name"], lambda e: "get " + e["name"])


out = lines()
check(s.neighbours(ENTRIES, PROFILES) == {("blue-kite", "red-kite")}, "only the two kites are neighbours")
check("  - Not for: strong wind (`blue-kite`)." in out, "a neighbour is named with its difference")
check(sum(x.startswith("  - Not for") for x in out) == 2, "a skill with no neighbour has no Not for line")
check([x for x in out if x.startswith("## ")] == ["## Skills: Home", "## Skills: Play"], "grouped by category, empty ones left out")
check(sum(x == f"  - Environment: env of {n}" for n in TEXT for x in out) == 4, "every skill has its environment line")
check(any(x.startswith("- [red-kite]") and x.endswith(" Choose it for steady wind.") for x in out),
      "a skill with a neighbour says what it is chosen for")
away = lines({**NOTES, "scopes": {**NOTES["scopes"], "soup": "hot soup"}, "not_here": {"soup": ["cold soup"]}})
check("  - Not for: cold soup (no skill here does this)." in away, "work nothing here does is named, with no other skill")
check("  - SKILL.md SHA-256: not on record" in out, "a missing hash is said, not invented")
check(s.when_to_use(TEXT["tax-form"]).startswith("Fill") and s.when_to_use(TEXT["blue-kite"]).startswith("Use when"),
      "the trigger sentence is used, or the whole text when it is too short")
check(len(s.when_to_use("word " * 200)) <= s.USE_MAX + 1, "long triggers are cut")
check(out == lines() and s.neighbours(ENTRIES[::-1], PROFILES) == s.neighbours(ENTRIES, PROFILES), "order does not matter")


def stopped(label, needle, edit):
    notes = copy.deepcopy(NOTES)
    edit(notes)
    try:
        lines(notes)
    except s.NotesError as err:
        check(needle in str(err), "stopped: " + label)
    else:
        check(False, "stopped: " + label)


stopped("neighbours nobody described", "no scope phrase for red-kite", lambda n: n["scopes"].pop("red-kite"))
stopped("pair ruled out with no reason", "without a reason",
        lambda n: n.update(scopes={}, rejected_pairs=[{"pair": ["red-kite", "blue-kite"], "reason": " "}]))
stopped("stale ruling", "ruled out but not found", lambda n: n["rejected_pairs"].append({"pair": ["soup", "tax-form"], "reason": "x"}))
stopped("pair naming an unlisted skill", "unlisted skill: ghost", lambda n: n["added_pairs"].append(["ghost", "soup"]))
stopped("leftover scope phrase", "no neighbour: soup", lambda n: n["scopes"].update(soup="x"))
stopped("outside work for an unlisted skill", "unlisted skill: ghost", lambda n: n.update(not_here={"ghost": ["x"]}))
stopped("outside work with no scope phrase", "no scope phrase for soup", lambda n: n.update(not_here={"soup": ["x"]}))
stopped("an empty outside phrase", "empty not_here", lambda n: n.update(not_here={"red-kite": [" "]}))
stopped("gap a listed skill covers", "is named by tax-form", lambda n: n["gaps"][0].update(absent=["tax"]))
stopped("gap in a category that has skills", "category home has skills", lambda n: n["gaps"][1].update(empty_category="home"))
stopped("gap without evidence", "gap without evidence", lambda n: n["gaps"][0].update(evidence=""))
stopped("unknown notes format", "format is", lambda n: n.update(format="x"))

entries, profiles, _, notes = s.load(ROOT)
check(len(s.ruled_pairs(entries, profiles, notes)) > 0, "this registry's own notes settle every neighbour")
print(f"RESULT: {'PASS' if not failures else 'FAIL'} ({failures} failures)")
sys.exit(bool(failures))
