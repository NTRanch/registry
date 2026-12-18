#!/usr/bin/env python3
"""Fail when a name or category could be mistaken for another one.

    python3 scripts/check_collisions.py --other PATH

PATH is a checkout of the second skill registry on this machine, or set
SKILL_REGISTRY_OTHER. The two registries are separate and never mention
each other. This build-time check is the only thing that reads both. It
writes nothing.

It fails when, over both registries together:
- two skills share a canonical name, or differ only by case, word order,
  a plural, a version number or the local- prefix;
- an alias is also a canonical name, or stands for two skills;
- a renamed skill does not carry its recorded name;
- two category labels name nearly the same thing;
- a category in both registries has different wording, or is in one but
  not marked registry-local;
- an llms.txt lists other names than its registry data.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

ENV = "SKILL_REGISTRY_OTHER"
ROOT = Path(__file__).resolve().parent.parent


def near_key(name):
    """Names with the same key are too close to tell apart."""
    parts = re.sub(r"^local-", "", name.lower().replace("_", "-")).split("-")
    parts = [re.sub(r"(?<=[a-rt-z]{3})s$", "", p) for p in parts if not re.fullmatch(r"v?\d+(\.\d+)*", p)]
    return " ".join(sorted(parts))


def label_key(label):
    return " ".join(re.findall(r"[a-z0-9]+", label.lower().replace("&", " and ")))


def load(root):
    reg = Path(root) / "registry"
    def read(name):
        return json.loads((reg / name).read_text(encoding="utf-8"))
    return {"entries": read("skills-snapshot.json")["entries"], "names": read("skill-names.json")["names"],
            "categories": read("skill-categories.json")["categories"],
            "near": read("category-near-duplicates.json")["rows"]}


def check_data(registries):
    """Every collision in the union, one line each. Takes the loaded registries."""
    bad, exact, near, aliases = [], {}, {}, {}
    for reg in registries:
        listed = {e["dir_name"]: e["name"] for e in reg["entries"]}
        for e in reg["entries"]:
            if e["name"] in exact:
                bad.append(f"two skills are named {e['name']}")
            elif near_key(e["name"]) in near:
                bad.append(f"names too close: {e['name']} / {near[near_key(e['name'])]}")
            exact[e["name"]] = e
            near.setdefault(near_key(e["name"]), e["name"])
            if e["name"] != e["dir_name"]:
                if reg["names"].get(e["dir_name"], {}).get("canonical") != e["name"]:
                    bad.append(f"{e['name']} is not the name recorded for {e['dir_name']}")
                if e["dir_name"] in aliases:
                    bad.append(f"alias {e['dir_name']} stands for two skills")
                aliases[e["dir_name"]] = e["name"]
        bad += [f"recorded name not in use: {source} as {n['canonical']}" for source, n in sorted(reg["names"].items())
                if listed.get(source) != n["canonical"]]
    bad += [f"alias {a} of {aliases[a]} is also a canonical name" for a in sorted(set(aliases) & set(exact))]

    one, two = (r["categories"] for r in registries)
    if registries[0]["near"] != registries[1]["near"]:
        bad.append("the two near-duplicate lists differ")
    for key in sorted(set(one) | set(two)):
        sides = [c[key] for c in (one, two) if key in c]
        if len(sides) == 2 and sides[0] != sides[1]:
            bad.append(f"category {key} is worded differently in the two registries")
        want = "spine" if len(sides) == 2 else "registry-local"
        if any(c.get("scope") != want for c in sides):
            bad.append(f"category {key} must be marked {want}")
    labels = {}
    for key, c in [*one.items(), *two.items()]:
        if labels.setdefault(label_key(c["name"]), key) != key:
            bad.append(f"two categories are labelled {c['name']}")
    rows = {}
    for reg in registries:
        for i, row in enumerate(reg["near"]):
            rows.update({label_key(x): i for x in row})
    seen = {}
    for label, key in sorted(labels.items()):
        if label in rows and seen.setdefault(rows[label], label) != label:
            bad.append(f"category labels too close: {seen[rows[label]]} / {label}")
    return bad


def check_llms(text, entries):
    """llms.txt must list exactly the canonical names, each once."""
    listed = re.findall(r"^- \[([^\]]+)\]\([^)]*\): When to use:", text, re.M)
    want = {e["name"] for e in entries}
    return ([f"llms.txt lists {n}, which the registry does not" for n in sorted(set(listed) - want)]
            + [f"llms.txt does not list {n}" for n in sorted(want - set(listed))]
            + [f"llms.txt lists {n} more than once" for n in sorted({n for n in listed if listed.count(n) > 1})])


def guard(root, new_text):
    """Stop a regeneration that would publish a collision. Without the second
    registry, only an llms.txt that does not change may pass."""
    root, other = Path(root), os.environ.get(ENV)
    bad = check_llms(new_text, load(root)["entries"])
    if other:
        bad += check_data([load(root), load(other)])
    elif not (root / "public" / "llms.txt").is_file() or (root / "public" / "llms.txt").read_text() != new_text:
        bad.append(f"llms.txt would change, so {ENV} must name a checkout of the second registry to check against")
    if bad:
        raise SystemExit("check_collisions: FAIL\n  " + "\n  ".join(bad))


def main():
    ap = argparse.ArgumentParser(description="Check both skill registries for collisions.")
    ap.add_argument("--other", default=os.environ.get(ENV), help="a checkout of the second registry")
    a = ap.parse_args()
    if not a.other:
        ap.error(f"give --other, or set {ENV}")
    both = [load(ROOT), load(a.other)]
    bad = check_data(both)
    for root, reg in ((ROOT, both[0]), (Path(a.other), both[1])):
        bad += check_llms((root / "public" / "llms.txt").read_text(encoding="utf-8"), reg["entries"])
    if bad:
        sys.exit("check_collisions: FAIL\n  " + "\n  ".join(bad))
    print(f"check_collisions: PASS, {sum(len(r['entries']) for r in both)} skills, no collision")


if __name__ == "__main__":
    main()
