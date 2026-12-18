"""The skills part of llms.txt: selection rules, one entry per skill,
neighbours it is mistaken for, and needs no listed skill covers.

Everything comes from three files in registry/: the skills snapshot,
skill-profiles.json and llms-notes.json. The first two are generated.
The notes hold what a person decided: one scope phrase per skill that has
a neighbour, pairs added by hand, pairs ruled out (with the reason), work a
skill is mistaken for that nothing here does (not_here) and the coverage
gaps (with the evidence).

Neighbours are found mechanically, never picked: shared category, shared
rare words, shared rare name parts. A pair that has neither a scope phrase
on both sides nor a ruling stops the build, so a new skill cannot arrive
next to an old one without somebody saying how they differ.
"""
import collections
import json
import math
import re
from pathlib import Path

NOTES_FORMAT = "skill-llms-notes/1"
NEIGHBOUR_SCORE = 0.32  # tuned by reading the pairs above and below it
USE_MAX = 320
STOP = set("""a an and any are as at be been being between both but by can did do does done each either every for from had
has have how if in into is it its may more most must neither never no not of on one only or other our out over own per rather
same should so such than that the their them then they this to under up use used uses using via was were what when where which
while who will with without work working you your estate skill skills trigger keywords""".split())

RULES = [
    "Pick a skill by its exact canonical name only. Do not shorten, translate or guess a name.",
    "A name in this file selects only a skill in this registry. When a request matches a name or a skill found only "
    "somewhere else, select nothing from this file, never the nearest name here.",
    "A skill applies only when the task matches its stated trigger, the \"When to use\" text of its entry.",
    "Similarity of name, topic or category is not applicability. Read the \"Not for\" line where there is one.",
    "When two skills' triggers both match, the more specific trigger wins.",
    "When no trigger matches, use no skill rather than the nearest one. \"No skill covers\" at the end lists known gaps.",
]


class NotesError(ValueError):
    pass


def words(text):
    return [w for w in re.findall(r"[a-z][a-z0-9+#]+", text.lower().replace("_", " ")) if w not in STOP]


def name_parts(name):
    return [p for p in name.split("-") if p not in ("local", "tiger", "style")]


def neighbours(entries, profiles):
    """Every pair scoring NEIGHBOUR_SCORE or more, as sorted name tuples."""
    counts = {e["name"]: collections.Counter(words(e["description"]) + 3 * name_parts(e["name"])) for e in entries}
    seen_in = collections.Counter(w for c in counts.values() for w in c)
    weight = {n: {w: (1 + math.log(k)) * math.log(len(counts) / seen_in[w]) for w, k in c.items()}
              for n, c in counts.items()}
    size = {n: math.sqrt(sum(x * x for x in v.values())) or 1.0 for n, v in weight.items()}
    part_in = collections.Counter(p for n in counts for p in set(name_parts(n)))
    cats = {n: {profiles[n]["category"]["primary"], *profiles[n]["category"]["secondary"]} for n in counts}
    names, out = sorted(counts), set()
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            score = sum(x * weight[b][w] for w, x in sorted(weight[a].items()) if w in weight[b]) / (size[a] * size[b])
            shared = sum(1 for p in set(name_parts(a)) & set(name_parts(b)) if part_in[p] <= 6)
            if score + 0.08 * bool(cats[a] & cats[b]) + 0.08 * min(shared, 2) >= NEIGHBOUR_SCORE:
                out.add((a, b))
    return out


def ruled_pairs(entries, profiles, notes):
    """The published pairs, or NotesError naming everything unsettled."""
    names = {e["name"] for e in entries}
    found = neighbours(entries, profiles)
    added = {tuple(sorted(p)) for p in notes["added_pairs"]}
    rejected = {tuple(sorted(r["pair"])): r["reason"] for r in notes["rejected_pairs"]}
    bad = []
    if notes.get("format") != NOTES_FORMAT:
        bad.append(f"format is {notes.get('format')!r}")
    for pair in sorted(added | set(rejected)):
        bad += [f"pair names an unlisted skill: {n}" for n in pair if n not in names]
    bad += [f"pair added by hand but already found: {a} / {b}" for a, b in sorted(added & found)]
    bad += [f"pair ruled out but not found: {a} / {b}" for a, b in sorted(set(rejected) - found)]
    bad += [f"pair ruled out without a reason: {a} / {b}" for (a, b), why in sorted(rejected.items()) if not why.strip()]
    pairs = (found - set(rejected)) | added
    not_here = notes.get("not_here", {})
    bad += [f"not_here names an unlisted skill: {n}" for n in sorted(set(not_here) - names)]
    bad += [f"empty not_here phrase for {n}" for n, why in sorted(not_here.items()) if not why or not all(w.strip() for w in why)]
    wanted = {n for p in pairs for n in p} | set(not_here)
    bad += [f"no scope phrase for {n}" for n in sorted(wanted) if not notes["scopes"].get(n, "").strip()]
    bad += [f"scope phrase for a skill with no neighbour: {n}" for n in sorted(set(notes["scopes"]) - wanted)]
    prose = {e["name"]: f'{e["name"]} {e["description"]}'.lower() for e in entries}
    used = collections.Counter(c for p in profiles.values() for c in (p["category"]["primary"], *p["category"]["secondary"]))
    for gap in notes["gaps"]:
        if not gap["evidence"].strip() or not (gap.get("absent") or gap.get("empty_category")):
            bad.append(f"gap without evidence or a check: {gap['need']}")
        for term in gap.get("absent", []):
            hits = [n for n, text in sorted(prose.items()) if re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", text)]
            if hits:
                bad.append(f"gap {gap['need']!r}: {term!r} is named by {hits[0]}")
        if gap.get("empty_category") and used[gap["empty_category"]]:
            bad.append(f"gap {gap['need']!r}: category {gap['empty_category']} has skills")
    if bad:
        raise NotesError("llms-notes.json does not settle this registry:\n  " + "\n  ".join(bad))
    return pairs


def when_to_use(text):
    """The description's own trigger sentence, else the whole description."""
    text = " ".join(text.split())
    starts = [m.start() for m in re.finditer(r"(?:Use (?:this skill |it |ONLY )?(?:when|whenever|for|if|before|after|together)|"
                                             r"Trigger (?:when|on|whenever)|Reach for it when)\b", text)]
    text = text[starts[0]:] if starts and len(text) - starts[0] >= 40 else text
    if len(text) <= USE_MAX:
        return text
    cut = text[:USE_MAX]
    stop = max(cut.rfind(". "), cut.rfind("; "))
    return cut[:stop + 1].rstrip(";") if stop >= USE_MAX // 2 else cut.rsplit(" ", 1)[0].rstrip(",;:—- ") + "…"


def load(root):
    reg = Path(root) / "registry"
    snap, prof, notes = (json.loads((reg / f).read_text(encoding="utf-8"))
                         for f in ("skills-snapshot.json", "skill-profiles.json", "llms-notes.json"))
    return snap["entries"], prof["profiles"], prof["categories"], notes


def rules_section():
    return ["## Selection rules", "", *(f"{i}. {r}" for i, r in enumerate(RULES, 1)), ""]


def skill_sections(entries, profiles, cats, notes, page_url, command):
    """One H2 per category and one link entry per skill, as lines."""
    near = collections.defaultdict(set)
    for a, b in ruled_pairs(entries, profiles, notes):
        near[a].add(b)
        near[b].add(a)
    groups = collections.defaultdict(list)
    for e in entries:
        groups[profiles[e["name"]]["category"]["primary"]].append(e)
    lines = []
    for key in sorted(groups, key=lambda k: cats[k]["name"].lower()):
        lines += [f"## Skills: {cats[key]['name']}", ""]
        for e in sorted(groups[key], key=lambda e: e["name"]):
            scope = notes["scopes"].get(e["name"])
            lines.append(f"- [{e['name']}]({page_url(e)}): When to use: {when_to_use(e['description'])}"
                         + (f" Choose it for {scope}." if scope else ""))
            lines.append(f"  - Install: `{command(e)}`")
            lines.append(f"  - SKILL.md SHA-256: {profiles[e['name']]['audit']['skill_md_sha256'] or 'not on record'}")
            lines.append(f"  - Environment: {profiles[e['name']]['environment']['line']}")
            others = [f"{notes['scopes'][n]} (`{n}`)" for n in sorted(near[e["name"]])]
            others += [f"{what} (no skill here does this)" for what in notes.get("not_here", {}).get(e["name"], [])]
            if others:
                lines.append(f"  - Not for: {'; '.join(others)}.")
        lines.append("")
    return lines


def gaps_section(notes):
    return ["## No skill covers", "", "Nothing listed here does these. Use no skill for them.", "",
            *(f"- {g['need']}. Evidence: {g['evidence']}" for g in notes["gaps"]), ""]
