#!/usr/bin/env python3
"""Generate the published surface (public/) from the registry snapshots.

Deterministic: sorted entries, fixed JSON encoding (indent 1,
ensure_ascii=False, trailing newline) — the encoding discipline of
record for this surface. Published server.json files are the
snapshot's server_json_raw bytes, verbatim.

Usage: python3 scripts/generate.py [repo-root] [--skill-files DIR]

With --skill-files, every skill entry is first checked against its
DIR/<name>/SKILL.md; any mismatch stops the run before a write.
"""
import hashlib, json, os, shutil, sys
import xml.etree.ElementTree as ET

import check_collisions, skill_pages

ARGS = sys.argv[1:]
SKILL_FILES = None
if "--skill-files" in ARGS:
    at = ARGS.index("--skill-files")
    if at + 1 >= len(ARGS):
        sys.exit("--skill-files needs a directory")
    SKILL_FILES = ARGS[at + 1]
    del ARGS[at:at + 2]
ROOT = os.path.abspath(ARGS[0] if ARGS else
                       os.path.join(os.path.dirname(__file__), ".."))

def check_skill_files(entries):
    """content_sha256 and content_bytes both describe SKILL.md alone."""
    bad = []
    for e in entries:
        with open(os.path.join(SKILL_FILES, e["dir_name"], "SKILL.md"), "rb") as f:
            raw = f.read()
        if (hashlib.sha256(raw).hexdigest(), len(raw)) != (e["content_sha256"], e["content_bytes"]):
            bad.append(e["dir_name"])
    if bad:
        sys.exit(f"REFUSED: snapshot disagrees with SKILL.md for {len(bad)}: {', '.join(bad)}")

def dump(obj):
    return (json.dumps(obj, indent=1, ensure_ascii=False) + "\n").encode("utf-8")

def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)

def main():
    snap = json.load(open(os.path.join(ROOT, "registry", "snapshot.json")))
    skills = json.load(open(os.path.join(ROOT, "registry", "skills-snapshot.json")))
    if SKILL_FILES:
        check_skill_files(skills["entries"])
    profiles = json.load(open(os.path.join(ROOT, "registry", "skill-profiles.json")))
    bad = skill_pages.check_profiles(profiles, skills["entries"],
                                     os.path.join(ROOT, "public", "registry", "skills", "demos"))
    if bad:
        sys.exit("REFUSED:\n  " + "\n  ".join(bad))
    llms = skill_pages.llms(ROOT)
    check_collisions.guard(ROOT, llms.decode("utf-8"))
    gen_at = snap["snapshot"]["generated_at"]
    pub = os.path.join(ROOT, "public", "registry")

    servers_index = []
    for e in sorted(snap["entries"], key=lambda x: x["name"]):
        slug = e["slug"]
        base = os.path.join(pub, "v0.1", "servers", slug)
        write(os.path.join(base, "server.json"), e["server_json_raw"].encode("utf-8"))
        write(os.path.join(base, "entry.json"), dump(e))
        write(os.path.join(base, "versions"), dump({
            "name": e["name"],
            "versions": [{"version": e["currency"]["published"],
                          "snapshot_date": gen_at}],
        }))
        servers_index.append({
            "name": e["name"], "title": e["title"],
            "description": e["description"],
            "version": e["currency"]["published"],
            # member_class passes through when the snapshot carries
            # it (gateway members, Owner ruling 2026-12-14): the
            # index marks the class; entry.json carries the route.
            **({"member_class": e["member_class"]} if e.get("member_class") else {}),
            "server_json": f"/registry/v0.1/servers/{slug}/server.json",
            "entry": f"/registry/v0.1/servers/{slug}/entry.json",
            "versions": f"/registry/v0.1/servers/{slug}/versions",
        })
    write(os.path.join(pub, "v0.1", "index.json"), dump({
        "format": "ntranch-mcp-registry-index/0.1",
        "divergence": "Full index in one document; no cursor/limit pagination.",
        "snapshot": snap["snapshot"],
        "servers": servers_index,
    }))

    skills_index = []
    for e in sorted(skills["entries"], key=lambda x: x["name"]):
        p = profiles["profiles"][e["name"]]
        write(os.path.join(pub, "skills", "v1", e["name"] + ".json"), dump(e))
        # Beside the entry, not in it: an entry must equal its snapshot row.
        write(os.path.join(pub, "skills", "profiles", e["name"] + ".json"), dump(p))
        skills_index.append({
            "name": e["name"], "dir_name": e["dir_name"],
            "content_label": e["content_label"],
            "description": e["description"],
            "entry": f"/registry/skills/v1/{e['name']}.json",
            "page": f"/skills/{e['name']}/",
            "profile": f"/registry/skills/profiles/{e['name']}.json",
            "category": p["category"]["primary"], "audit": p["audit"]["status"],
            "demo": "file" in p["demo"],
        })
    write(os.path.join(pub, "skills", "v1", "index.json"), dump({
        "format": "ntranch-skill-index/1",
        "snapshot": skills["snapshot"],
        "skills": skills_index,
    }))

    # The human pages. The directory is rebuilt whole so a page for a
    # skill that left cannot linger.
    pages = os.path.join(ROOT, "public", "skills")
    shutil.rmtree(pages, ignore_errors=True)
    for rel, data in skill_pages.render(skills, profiles).items():
        write(os.path.join(pages, rel), data)
    write(os.path.join(ROOT, "public", "llms.txt"), llms)

    # Tooling index (ntranch-tooling-index/1) — the lane's tooling
    # layer beside the skills layer, generated from its own snapshot
    # under the same discipline (landing 2026-12-16: generate.py was
    # taught the tooling surface rather than carrying its files as
    # static artefacts, so regeneration reproduces the whole surface).
    tooling = json.load(open(os.path.join(ROOT, "registry", "tooling-snapshot.json")))
    t_gen = tooling["snapshot"]["generated_at"]
    t_entries = sorted(tooling["entries"], key=lambda x: x["slug"])
    for e in t_entries:
        write(os.path.join(pub, "tooling", "v1", e["slug"] + ".json"),
              dump({"format": "ntranch-tooling-index/1", "entry": e}))
    write(os.path.join(pub, "tooling", "v1", "index.json"), dump({
        "format": "ntranch-tooling-index/1",
        "generated_at": t_gen,
        "members": [{"slug": e["slug"], "kind": e["kind"], "name": e["name"],
                     "href": e["slug"] + ".json"} for e in t_entries],
    }))
    t_lines = ['<?xml version="1.0" encoding="utf-8"?>',
               '<feed xmlns="http://www.w3.org/2005/Atom">',
               "  <id>urn:ntranch-registry:tooling:changes</id>",
               "  <title>NTRanch registry — tooling changes</title>",
               f"  <updated>{t_gen}</updated>"]
    for e in t_entries:
        t_lines += ["  <entry>",
                    f"    <id>urn:ntranch-registry:tooling:{e['slug']}</id>",
                    f"    <title>{e['slug']} ({e['kind']})</title>",
                    f"    <updated>{t_gen}</updated>",
                    f"    <summary>Tooling census entry: {e['name']} — binary {e['binary']}.</summary>",
                    "  </entry>"]
    t_lines += ["</feed>", ""]
    t_atom = "\n".join(t_lines).encode("utf-8")
    ET.fromstring(t_atom)  # well-formedness gate
    write(os.path.join(pub, "tooling", "changes.atom"), t_atom)

    # changes.atom — one "added" entry per server, one for the skills seed.
    sid = "urn:ntranch-registry:changes:" + gen_at
    lines = ['<?xml version="1.0" encoding="utf-8"?>',
             '<feed xmlns="http://www.w3.org/2005/Atom">',
             "  <title>NTRanch Registry — changes</title>",
             f"  <id>{sid}</id>",
             f"  <updated>{gen_at}</updated>"]
    for e in sorted(snap["entries"], key=lambda x: x["name"]):
        repo = e["slug"]
        lines += ["  <entry>",
                  f"    <title>{e['name']} — added</title>",
                  f"    <id>urn:ntranch-registry:{gen_at}:{e['slug']}:added</id>",
                  f"    <updated>{gen_at}</updated>",
                  f"    <summary>{e['name']} added at version {e['currency']['published']}</summary>",
                  f'    <link href="https://github.com/NTRanch/{repo}" />',
                  "  </entry>"]
    n_sk = len(skills["entries"])
    lines += ["  <entry>",
              "    <title>ntranch-skill-index — seeded</title>",
              f"    <id>urn:ntranch-registry:{gen_at}:skills:seeded</id>",
              f"    <updated>{gen_at}</updated>",
              f"    <summary>{n_sk} nsfw / nsfw-pure labelled skills seeded into ntranch-skill-index/1</summary>",
              '    <link href="https://github.com/NTRanch/registry" />',
              "  </entry>", "</feed>", ""]
    atom = "\n".join(lines).encode("utf-8")
    ET.fromstring(atom)  # well-formedness gate
    write(os.path.join(pub, "changes.atom"), atom)
    print(f"generated: {len(servers_index)} servers, {n_sk} skills, {len(t_entries)} tooling, at {gen_at}")

if __name__ == "__main__":
    main()
