#!/usr/bin/env python3
"""Proofs for the collision checker: what passes, and what it must refuse.

    python3 scripts/test_check_collisions.py
"""
import copy
import json
import os
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_collisions as c

failures = 0


def check(ok, label):
    global failures
    print(("PASS " if ok else "FAIL ") + label)
    failures += not ok


def entry(name, own=None):
    return {"name": name, "dir_name": own or name}


NEAR = [["Movement rules", "Movement"], ["Tools"]]
A = {"entries": [entry("alpha"), entry("maps-of-code", "maps")], "names": {"maps": {"canonical": "maps-of-code"}},
     "categories": {"m": {"name": "Movement rules", "scope": "spine"}, "t": {"name": "Tools", "scope": "registry-local"}},
     "near": NEAR}
B = {"entries": [entry("gamma")], "names": {}, "near": NEAR,
     "categories": {"m": {"name": "Movement rules", "scope": "spine"}}}


def found(edit):
    a, b = copy.deepcopy(A), copy.deepcopy(B)
    edit(a, b)
    return c.check_data([a, b])


def refused(label, needle, edit):
    bad = found(edit)
    check(any(needle in x for x in bad), f"refused: {label}")


check(c.check_data([A, B]) == [], "two clean registries pass")
check(found(lambda a, b: b["entries"].append(entry("local-guide-go"))
            or a["entries"].append(entry("local-guide-d"))) == [], "names that differ by a real word pass")
check(c.near_key("local-weather-systems") == c.near_key("weather-system"), "prefix and plural do not separate names")
check(c.near_key("guide-css") != c.near_key("guide-cs"), "a short name ending in s is not a plural")
TEXT = "- [alpha](/a): When to use: x\n- [maps-of-code](/m): When to use: y\n- [Other page](/o): text\n"
check(c.check_llms(TEXT, A["entries"]) == [], "llms.txt naming every skill once passes")

refused("the same name in both registries", "two skills are named alpha", lambda a, b: b["entries"].append(entry("alpha")))
refused("names apart only by prefix, across registries", "too close", lambda a, b: b["entries"].append(entry("local-alpha")))
refused("an alias that is a canonical name elsewhere", "also a canonical name", lambda a, b: b["entries"].append(entry("maps")))
refused("a rename the registry does not record", "not the name recorded", lambda a, b: a["names"].clear())
refused("a recorded name that was lost", "recorded name not in use", lambda a, b: a["entries"].pop())
refused("two labels on one near-duplicate row", "labels too close",
        lambda a, b: b["categories"].update(z={"name": "Movement", "scope": "registry-local"}))
refused("one label on two categories", "two categories are labelled",
        lambda a, b: b["categories"].update(z={"name": "Tools", "scope": "registry-local"}))
refused("a shared category worded two ways", "worded differently", lambda a, b: b["categories"]["m"].update(name="Moves"))
refused("a one-sided category not marked local", "must be marked registry-local", lambda a, b: a["categories"]["t"].update(scope="spine"))
refused("different near-duplicate lists", "lists differ", lambda a, b: b.update(near=[]))
check(any("does not list" in x for x in c.check_llms(TEXT.replace("[alpha]", "[alpa]"), A["entries"]))
      and any("more than once" in x for x in c.check_llms(TEXT + TEXT, A["entries"])),
      "refused: llms.txt with a wrong, missing or repeated name")

with tempfile.TemporaryDirectory() as tmp:
    roots = []
    for name, reg in (("a", A), ("b", B)):
        root = Path(tmp) / name
        (root / "registry").mkdir(parents=True)
        (root / "public").mkdir()
        for f, data in (("skills-snapshot", {"entries": reg["entries"]}), ("skill-names", {"names": reg["names"]}),
                        ("skill-categories", {"categories": reg["categories"]}),
                        ("category-near-duplicates", {"rows": reg["near"]})):
            (root / "registry" / f"{f}.json").write_text(json.dumps(data))
        roots.append(root)
    (roots[0] / "public" / "llms.txt").write_text(TEXT)

    def stops(text, other):
        os.environ.pop(c.ENV, None)
        if other:
            os.environ[c.ENV] = str(other)
        try:
            c.guard(roots[0], text)
        except SystemExit:
            return True
        return False

    check(not stops(TEXT, None), "an unchanged llms.txt regenerates without the second registry")
    check(not stops(TEXT + "\n", roots[1]), "a changed llms.txt regenerates after the union check")
    check(stops(TEXT + "\n", None), "refused: a changed llms.txt with nothing to check it against")
    (roots[1] / "registry" / "skills-snapshot.json").write_text(json.dumps({"entries": [entry("alpha")]}))
    check(stops(TEXT, roots[1]), "refused: regenerating while the second registry holds the same name")

print(f"RESULT: {'PASS' if not failures else 'FAIL'} ({failures} failures)")
sys.exit(bool(failures))
