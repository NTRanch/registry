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
import hashlib, json, os, sys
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
              and ent["content_label"] == e["content_label"],
              "skill " + e["dir_name"], "published entry == snapshot entry")
    except Exception as ex:
        check(False, "skill " + e["dir_name"], str(ex))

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
