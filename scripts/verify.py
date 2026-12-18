#!/usr/bin/env python3
"""PAIRED-style verification of a registry tree.

Checks the published surface against the snapshots of record:
every published server.json byte-matches the snapshot's stored
sha256 (and its server_json_raw), index membership equals
snapshot membership on the server, skill, and tooling surfaces,
and the change feeds parse. Works against any root: a local clone,
a fresh clone of the remote, or a tree fetched over the onion
(see deploy/verify-onion.sh).

Usage: python3 scripts/verify.py [root]   (default: repo root)
Exit 0 = all checks pass.
"""
import hashlib, html, json, os, re, sys
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else
                       os.path.join(os.path.dirname(__file__), ".."))
fails = []

def check(ok, label, detail=""):
    print(("PASS " if ok else "FAIL ") + label + ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(label)

snap = json.load(open(os.path.join(ROOT, "registry", "snapshot.json")))
skills = json.load(open(os.path.join(ROOT, "registry", "skills-snapshot.json")))
pub = os.path.join(ROOT, "public", "registry")

for e in snap["entries"]:
    p = os.path.join(pub, "v0.1", "servers", e["slug"], "server.json")
    if not os.path.isfile(p):
        check(False, e["slug"], "published server.json missing")
        continue
    data = open(p, "rb").read()
    check(hashlib.sha256(data).hexdigest() == e["server_json_sha256"]
          and data.decode("utf-8") == e["server_json_raw"],
          e["slug"], "published server.json == snapshot raw (sha256)")
    ep = os.path.join(pub, "v0.1", "servers", e["slug"], "entry.json")
    try:
        ent = json.load(open(ep))
        check(ent["name"] == e["name"] and ent["server_json_sha256"] == e["server_json_sha256"],
              e["slug"] + " entry.json", "name + sha match snapshot entry")
    except Exception as ex:
        check(False, e["slug"] + " entry.json", str(ex))

idx = json.load(open(os.path.join(pub, "v0.1", "index.json")))
check(sorted(s["name"] for s in idx["servers"]) == sorted(e["name"] for e in snap["entries"]),
      "server index membership", f"{len(idx['servers'])} servers")

sidx = json.load(open(os.path.join(pub, "skills", "v1", "index.json")))
check(sorted(s["dir_name"] for s in sidx["skills"]) == sorted(e["dir_name"] for e in skills["entries"]),
      "skill index membership", f"{len(sidx['skills'])} skills")
for e in skills["entries"]:
    p = os.path.join(pub, "skills", "v1", e["dir_name"] + ".json")
    try:
        ent = json.load(open(p))
        check(ent["content_sha256"] == e["content_sha256"]
              and ent["content_bytes"] == e["content_bytes"]
              and ent["content_label"] == e["content_label"],
              "skill " + e["dir_name"], "published entry == snapshot entry")
    except Exception as ex:
        check(False, "skill " + e["dir_name"], str(ex))

# The skill pages, read back on their own terms: the generator's code is
# not used here, so a page it gets wrong cannot pass by agreement.
doc = json.load(open(os.path.join(ROOT, "registry", "skill-profiles.json")))
prof = doc["profiles"]
site = os.path.join(ROOT, "public", "skills")
want = sorted(e["dir_name"] for e in skills["entries"])
def page(*parts):
    with open(os.path.join(site, *parts, "index.html"), encoding="utf-8") as f:
        return f.read()
def linked(text):
    return sorted(set(re.findall(r'href="/skills/([a-z0-9-]+)/"', text)))
check(sorted(d for d in os.listdir(site) if os.path.isdir(os.path.join(site, d)) and d != "category") == want
      == linked(page()) == sorted(prof[e["name"]] and e["dir_name"] for e in skills["entries"]),
      "skill pages", f"{len(want)} in snapshot, profiles, index and pages")
for e in skills["entries"]:
    p, text, why = prof[e["name"]], page(e["dir_name"]), []
    plain = html.unescape(text)
    for part in ('id="audit"', 'id="demo"', e["content_sha256"], " ".join(e["description"].split())):
        if part not in " ".join(plain.split()):
            why.append(part[:40])
    r = p["audit"]["review"]
    if (f"Reviewed {r['date']}" if r else "Unaudited") not in text:
        why.append("audit status")
    if p["audit"]["skill_md_sha256"] != e["content_sha256"]:
        why.append("profile hash")
    d = p["demo"]
    if "file" in d:
        f = os.path.join(pub, "skills", "demos", d["file"])
        data = open(f, "rb").read() if os.path.isfile(f) else b""
        if d["file"] not in text or hashlib.sha256(data).hexdigest() != d["sha256"]:
            why.append("demo")
        if len(data) > doc["demo_cap_bytes"]:
            why.append("demo over cap")
    elif d["none"] not in plain:
        why.append("demo reason")
    if json.load(open(os.path.join(pub, "skills", "profiles", e["dir_name"] + ".json"))) != p:
        why.append("published profile")
    check(not why, "page " + e["dir_name"], ", ".join(why) or "audit, demo and description present")
cats = {}
for e in skills["entries"]:
    c = prof[e["name"]]["category"]
    for k in [c["primary"], *c["secondary"]]:
        cats.setdefault(k, []).append(e["dir_name"])
check(sorted(os.listdir(os.path.join(site, "category"))) == sorted(cats)
      and all(linked(page("category", k)) == sorted(v) for k, v in cats.items()),
      "category pages", f"{len(cats)} list exactly their members")
outside = [f for base, _, fs in os.walk(site) for f in fs
           if re.search(r'(?:href|src|action)="(?:[a-z]+:)?//', open(os.path.join(base, f), encoding="utf-8").read())]
check(not outside, "no outside links", ", ".join(outside) or "every link stays on this surface")

# llms.txt, read back by its own small parser.
text = open(os.path.join(ROOT, "public", "llms.txt"), encoding="utf-8").read()
blocks, section = {}, None
repeats = []
for line in text.splitlines():
    if line.startswith("## "):
        section, current = line[3:], None
    m = re.match(r"- \[([a-z0-9-]+)\]\(/skills/([a-z0-9-]+)/\): When to use: (.+)$", line)
    if m:
        current = m[1]
        repeats += [current] if current in blocks else []
        blocks[current] = {"section": section, "slug": m[2], "lines": []}
    elif section and section.startswith("Skills: ") and line.startswith("  - "):
        blocks[current]["lines"].append(line[4:])
check(sorted(blocks) == want and not repeats, "llms.txt entries", f"{len(blocks)} entries, {len(want)} in snapshot and pages")
for e in skills["entries"]:
    b, p = blocks.get(e["name"]), prof[e["name"]]
    if b is None:
        continue
    ok = (b["slug"] == e["dir_name"] and b["section"] == "Skills: " + doc["categories"][p["category"]["primary"]]["name"]
          and f"SKILL.md SHA-256: {e['content_sha256']}" in b["lines"]
          and any(x.startswith("Install: `torsocks curl") and f"/{e['dir_name']}.json`" in x for x in b["lines"])
          and all(n in blocks and n != e["name"] for x in b["lines"] if x.startswith("Not for: ")
                  for n in re.findall(r"\(`([a-z0-9-]+)`\)", x)))
    check(ok, "llms.txt " + e["name"], "section, link, hash, command and neighbours")
check(not re.search(r"(?:https?:)?//(?!ADDRESS/)", text) and ".onion" not in text, "llms.txt links", "all on this site")

tooling = json.load(open(os.path.join(ROOT, "registry", "tooling-snapshot.json")))
tidx = json.load(open(os.path.join(pub, "tooling", "v1", "index.json")))
check(sorted(m["slug"] for m in tidx["members"]) == sorted(e["slug"] for e in tooling["entries"]),
      "tooling index membership", f"{len(tidx['members'])} members")
for e in tooling["entries"]:
    p = os.path.join(pub, "tooling", "v1", e["slug"] + ".json")
    try:
        ent = json.load(open(p))
        check(ent.get("format") == "ntranch-tooling-index/1" and ent["entry"] == e,
              "tooling " + e["slug"], "published entry == snapshot entry")
    except Exception as ex:
        check(False, "tooling " + e["slug"], str(ex))

try:
    ET.parse(os.path.join(pub, "changes.atom"))
    check(True, "changes.atom", "well-formed XML")
except Exception as ex:
    check(False, "changes.atom", str(ex))

try:
    ET.parse(os.path.join(pub, "tooling", "changes.atom"))
    check(True, "tooling changes.atom", "well-formed XML")
except Exception as ex:
    check(False, "tooling changes.atom", str(ex))

print("RESULT:", "FAIL" if fails else "PASS", f"({len(fails)} failures)")
sys.exit(1 if fails else 0)
