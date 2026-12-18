#!/usr/bin/env python3
"""Build registry/skill-profiles.json (skill-profile/1).

One profile per registry entry: categories, steps, audit facts and demo.
Pages and machine records are generated from this file and the snapshot.

Everything comes from a source that can be checked:

- categories from registry/skill-categories.json;
- steps, provenance, licence and safety flags from the skill's own files;
- verdicts from the checker output passed in;
- reviews from registry/skill-reviews.json, and only while the reviewed
  SHA-256 still equals the file's;
- source audits from registry/skill-source-audits.json, for skills adapted
  from outside work or written to audit it;
- demos from registry/skill-demos.json and the assets beside it.

Safety flags are a text scan. Each "found" carries the file, line and
text that triggered it. "Not found" means the scan did not match, not
that the skill is safe.

Skill text can hold private detail, so every extract is redacted, and
--deny names a file of patterns (one per line, kept outside the repo)
that no extract may match.

Usage: build-skill-profiles.py --snapshot F --skills DIR
       (--export F | --adapt-dir DIR) --checked-at DATE [--deny F] [--root DIR]
"""
import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

FORMAT = "skill-profile/1"
MAX_STEPS = 8
STEP_CHARS = 180
EVIDENCE_CHARS = 120
CODE_DIRS = ("scripts", "bin", "src", "checker", "tools")
CODE_EXT = {".py", ".sh", ".rs", ".js", ".mjs", ".ts", ".lua", ".go", ".rb", ""}

NETWORK = re.compile(
    r"\b(curl|wget|rsync|ssh|scp)\s+\S|\bgit\s+(clone|fetch|pull|push)\b|"
    r"\bgh\s+(api|repo|pr|release|run)\b|\b(firebase|sf|az|gcloud)\s+[a-z]+(:\S+|\s+[a-z-]+)|\brequests\.(get|post|put)\b|"
    r"\burllib\.request|\burlopen\(|\breqwest::|\bhttp\.client\b|\bfetch\(['\"`]http|"
    r"\b(hf|huggingface-cli)\s+(download|upload)\b")
INSTALL = re.compile(
    r"\b(pip3?|uv pip|uv tool|pipx|npm|pnpm|yarn|cargo|go|gem|brew|luarocks|rustup|"
    r"dotnet tool|apt|apt-get|dnf)\s+(install|add|component add|target add)\b|"
    r"\b(pacman|paru|yay)\s+-S\w*\b|\b(npx|uvx)\s+[-@\w]|\bnix\s+(profile|shell|run)\b")
CREDENTIAL = re.compile(
    r"\b[A-Z][A-Z0-9_]*(API_KEY|_TOKEN|_SECRET|PASSWORD)\b|"
    r"\b(credentials?|api[ -]keys?|passwords?|passphrases?|private keys?|keystores?|"
    r"access tokens?|auth tokens?|bearer tokens?|signing keys?)\b", re.I)
COMMAND = re.compile(
    r"^\s*\$?\s*([A-Z_]+=\S*\s+)*(python3?|cargo|git|gh|node|npm|npx|uv|uvx|bash|sh|make|cmake|ffmpeg|ffprobe|"
    r"magick|blender|godot|adb|systemctl|systemd-run|docker|podman|nix|curl|wget|ssh|rsync|firebase|sf|az|"
    r"psql|sqlite3|nvim|vhs|pacman|paru|/opt/\S+|(~|<skill-dir>|\.)/\S*(bin|scripts|release)/\S+)\s+\S")
PROCESS = re.compile(r"\bsubprocess\.|\bos\.system\(|\bCommand::new\(|\bchild_process\b|\bos\.execute\(")

WORKFLOW = re.compile(r"workflow|procedure|steps?\b|process|method|pipeline|loop|how |order|sequence|protocol", re.I)
UPSTREAM = re.compile(r"https?://(?:www\.)?(?:github\.com|gitlab\.com|codeberg\.org|huggingface\.co)/"
                      r"([\w.-]+/[\w.-]+)")
# Only sentences that state where the skill itself came from. A loose
# match ("derived from", "rewritten") would misattribute ordinary prose.
BASIS = re.compile(r"^(provenance|attribution|adaptation basis|source)\b.{0,40}(adapted|estate-original|ported)|"
                   r"^((this|the) \w+ (is )?|mechanisms? )?(adapted|ported|rewritten \d{4}-\d\d-\d\d)\b.{0,60}\bfrom\b|"
                   r"^checklists .{0,40}adapted from|\brewritten (takes|\d{4}-\d\d-\d\d) from|"
                   r"^two mechanisms studied clean-room from|"
                   r"^clean[- ]room(: (measured|built|each card)| mechanism \(| estate skill| boundary \(source)", re.I)


def redact(s):
    s = re.sub(r"/home/[a-z][\w-]*", "~", s)
    s = re.sub(r"\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b", "[address]", s)
    s = re.sub(r"\b[a-z2-7]{16,56}\.onion\b", "[address]", s)
    s = re.sub(r"\b(?!127\.|0\.0\.0\.0)\d{1,3}(\.\d{1,3}){3}\b", "[address]", s)
    return re.sub(r"\bMatt\b(?! Pocock)", "the owner", s)


def clean(s):
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[`*]+", "", s)
    s = re.sub(r"<[^>]{1,40}>", lambda m: m[0].strip("<>"), s)
    return redact(re.sub(r"\s+", " ", s).strip())


def shorten(s, n):
    if len(s) <= n:
        return s
    m = re.match(r"(.{40,%d}?[.!?])\s" % n, s)
    return m[1] if m else s[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


class Deny:
    def __init__(self, path):
        lines = Path(path).read_text().split("\n") if path else []
        pats = [x for x in (line.strip() for line in lines) if x and x[0] != "#"]
        self.re = re.compile("|".join(pats), re.I) if pats else None
        self.held = collections.Counter()

    def hit(self, s):
        return bool(self.re and self.re.search(s))


def split(text):
    m = re.match(r"---\n(.*?)\n---\n?", text, re.S)
    return (yaml.safe_load(m[1]) or {}, text[m.end():]) if m else ({}, text)


def steps(body, deny):
    """The skill's own instructions: its longest numbered list, preferring
    one under a workflow-like heading, else its sections."""
    plain = re.sub(r"^\s*```.*?^\s*```", "", body, flags=re.S | re.M)
    heads = [(m.start(), m[1]) for m in re.finditer(r"^#{2,3}\s+(.+)", plain, re.M)]
    runs, run, last, work = [], [], 0, False
    for m in re.finditer(r"^ {0,1}(\d+)\.\s+(.+(?:\n(?!\s*\n|\s*[-*]\s|\s*\d+\.\s|#).+)*)", plain, re.M):
        n = int(m[1])
        if n != last + 1:
            runs.append((work, run))
            run = []
            head = next((t for at, t in reversed(heads) if at < m.start()), "")
            work = bool(WORKFLOW.search(head))
        run.append(m[2])
        last = n
    runs.append((work, run))
    best = max(runs, key=lambda r: (r[0] and len(r[1]) >= 3, len(r[1])))[1]
    kind = "steps"
    if len(best) < 3:
        kind, best = "sections", []
        for part in re.split(r"^##\s+", plain, flags=re.M)[1:]:
            title, _, rest = part.partition("\n")
            para = next((p for p in re.split(r"\n\s*\n", rest)
                         if p.strip() and not re.match(r"\s*([#|>-]|\*\s)", p)), "")
            best.append(f"{title.strip()}. {para}" if para else title)
    if not best:
        best = [p for p in re.split(r"\n\s*\n", plain) if p.strip() and p.lstrip()[0] not in "#|>-"]
    out = [shorten(clean(s), STEP_CHARS) for s in best]
    kept = [s for s in out if s and not deny.hit(s)]
    return kind, kept[:MAX_STEPS], len(out) - len(kept)


def code_files(tree):
    for d in CODE_DIRS:
        for p in sorted((tree / d).rglob("*")) if (tree / d).is_dir() else []:
            if p.is_file() and not p.is_symlink() and p.suffix in CODE_EXT \
                    and "target" not in p.parts and "__pycache__" not in p.parts:
                try:
                    yield p.relative_to(tree).as_posix(), p.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue


def flags(tree, text, deny):
    """(kind -> first publishable evidence). Commands count only in code."""
    hits = collections.defaultdict(list)

    def add(kind, where, n, line):
        hits[kind].append((f"{where}:{n}", shorten(redact(re.sub(r"\s+", " ", line.strip())), EVIDENCE_CHARS)))

    fence = False
    for n, line in enumerate(text.split("\n"), 1):
        if re.match(r"\s*```", line):
            fence = not fence
            continue
        spans = [line] if fence else re.findall(r"`([^`]+)`", line)
        code = " ".join(spans)
        if any(COMMAND.search(c) for c in spans):
            add("shell", "SKILL.md", n, line)
        if NETWORK.search(code):
            add("network", "SKILL.md", n, line)
        if INSTALL.search(code):
            add("installs", "SKILL.md", n, line)
        if CREDENTIAL.search(line):
            add("credentials", "SKILL.md", n, line)
    for rel, src in code_files(tree):
        if rel.endswith(".sh") or src.startswith(("#!/bin/sh", "#!/bin/bash", "#!/usr/bin/env bash")):
            add("shell", rel, 1, src.split("\n")[0] or "shell script")
        for n, line in enumerate(src.split("\n"), 1):
            if len(line) > 400:
                continue
            for kind, pat in (("network", NETWORK), ("installs", INSTALL),
                              ("credentials", CREDENTIAL), ("shell", PROCESS)):
                if pat.search(line):
                    add(kind, rel, n, line)
    out = {}
    for kind in ("network", "shell", "credentials", "installs"):
        found = hits[kind]
        if not found:
            out[kind] = {"found": False}
            continue
        ok = next((h for h in found if not deny.hit(h[0] + h[1])), None)
        out[kind] = {"found": True, "count": len(found), "at": (ok or (found[0][0], ""))[0],
                     "text": ok[1] if ok else "(line withheld)"}
        if not ok:
            deny.held["evidence"] += 1
    return out


def provenance(tree, front, text, deny):
    meta = front.get("metadata") or {}
    notes = text + "".join((tree / f).read_text(encoding="utf-8", errors="replace")
                           for f in ("PROVENANCE.md", "NOTICE", "NOTICE.md") if (tree / f).is_file())
    up = [u.rstrip(".") for u in UPSTREAM.findall(notes)]
    up = [u.removesuffix(".git") for u in dict.fromkeys(up) if not deny.hit(u)]
    basis = ""
    for line in re.split(r"(?<=[.!?])\s+|\n\s*\n", split(notes)[1]):
        s = clean(line).removeprefix("- ")
        if BASIS.search(s) and 20 < len(s) and not deny.hit(s) and not s.startswith(("#", "|", "- [")):
            basis = shorten(s, STEP_CHARS)
            break
    return {"author": redact(str(meta.get("author") or "")), "upstream": up[:4], "basis": basis,
            "licence": str(front.get("license") or "")}


def adapt_summary(a):
    c = collections.Counter(x["status"] for x in a["checks"])
    return {"verdict": a["verdict"], "pass": c["pass"], "fail": c["fail"], "skip": c["skip"],
            "failed": [x["name"] for x in a["checks"] if x["status"] == "fail"]}


def environment(name, env, pin):
    """The Environment block: the recorded facts plus the rows every page prints."""
    if not env["flake"]:
        line = f"none, {env['reason']}"
        return {**env, "line": line, "rows": [["Nix flake", f"No. {env['reason'][0].upper()}{env['reason'][1:]}."],
                                              ["Checked", "Unverified"]]}
    if env["nixpkgs_rev"] != pin["rev"]:
        raise SystemExit(f"build-skill-profiles: {name} locks {env['nixpkgs_rev']}, not the registry pin")
    if env["state"] == "verified" and (env["outside"] or not (env["flake_check"] and env["tools_resolve"])):
        raise SystemExit(f"build-skill-profiles: {name} says verified without passing every check")
    has = ", ".join(env["packages"]) or ("no programs" if env["outside"] else "no runtime dependencies")
    missing = "; ".join(f"{k} ({why})" for k, why in env["outside"].items())
    state = f"Verified {env['checked']}" if env["state"] == "verified" else f"Unverified. {env['reason']}"
    rows = [["Nix flake", "Yes"],
            ["nixpkgs revision", env["nixpkgs_rev"]],
            ["Lock file", "Committed, on the registry's shared revision"],
            ["Provides", has[0].upper() + has[1:] if not env["packages"] else has],
            ["Enter it", "nix develop, in the skill's folder"],
            ["Checked", state]]
    if missing:
        rows.insert(4, ["Needs from the machine", missing])
    line = f"`nix develop` in the skill's folder; {has}"
    line += f"; also needs {', '.join(env['outside'])}" if missing else ""
    return {**env, "line": f"{line}; {env['state']}", "rows": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--skills", required=True)
    ap.add_argument("--export")
    ap.add_argument("--adapt-dir")
    ap.add_argument("--checked-at", required=True)
    ap.add_argument("--deny")
    a = ap.parse_args()
    reg = Path(a.root) / "registry"
    deny = Deny(a.deny)
    snapshot = json.loads(Path(a.snapshot).read_text())
    entries = snapshot["entries"]
    # Carried entries keep the date of the check they were carried with.
    carried = snapshot.get("derivation", {}).get("carried", {})
    cats = json.loads((reg / "skill-categories.json").read_text())
    demos = json.loads((reg / "skill-demos.json").read_text())
    rp = reg / "skill-reviews.json"
    reviews = json.loads(rp.read_text())["reviews"] if rp.is_file() else {}
    sp = reg / "skill-source-audits.json"
    source_audits = json.loads(sp.read_text())["audits"] if sp.is_file() else {}
    np = reg / "llms-notes.json"
    scopes = json.loads(np.read_text())["scopes"] if np.is_file() else {}
    ep = reg / "skill-environments.json"
    envs = json.loads(ep.read_text())
    adapt = {}
    if a.export:
        adapt = {e["census"]["name"]: e["adapt"] for e in json.loads(Path(a.export).read_text())["entries"]
                 if e.get("kind") == "skill" and e.get("adapt")}
    elif a.adapt_dir:
        adapt = {p.stem: json.loads(p.read_text()) for p in Path(a.adapt_dir).glob("*.json")}
    out, bad = {}, []
    for e in sorted(entries, key=lambda e: e["name"]):
        n = e["name"]
        if n not in cats["skills"]:
            bad.append(f"{n}: no category")
            continue
        c = cats["skills"][n]
        p = {"category": {"primary": c["primary"], "secondary": c["secondary"], "source": c["source"]}}
        tree = Path(a.skills) / e["dir_name"]
        audit = {"format": e["verification"], "format_checked":
                 carried["checked_at"] if n in carried.get("names", ()) else a.checked_at}
        if (tree / "SKILL.md").is_file():
            raw = (tree / "SKILL.md").read_bytes()
            text = raw.decode("utf-8", errors="replace")
            front, body = split(text)
            kind, st, held = steps(body, deny)
            deny.held["steps"] += held
            p["steps"] = {"kind": kind, "items": st}
            audit["skill_md_sha256"] = hashlib.sha256(raw).hexdigest()
            audit["provenance"] = provenance(tree, front, text, deny)
            audit["flags"] = flags(tree, text, deny)
        else:
            p["steps"] = {"kind": "none", "items": []}
            audit.update(skill_md_sha256=None, provenance=None, flags=None)
        own = e["dir_name"]  # the export knows a renamed skill by its own name
        audit["adapt"] = adapt_summary(adapt[own]) if own in adapt else None
        if n in source_audits:
            audit["source_audit"] = source_audits[n]
        r = reviews.get(n)
        audit["review"] = r if r and r["skill_md_sha256"] == audit["skill_md_sha256"] else None
        audit["status"] = "reviewed" if audit["review"] else "unaudited"
        p["audit"] = audit
        if n not in envs["environments"]:
            bad.append(f"{n}: no environment record")
            continue
        p["environment"] = environment(n, envs["environments"][n], envs["pin"])
        d, why = demos["demos"].get(n), demos["none"].get(n)
        if bool(d) == bool(why):
            bad.append(f"{n}: needs exactly one of a demo or a reason")
        p["demo"] = d or {"none": why}
        p["chosen_for"] = scopes.get(n, "")
        out[n] = p
    known = {e["name"] for e in entries}
    bad += [f"{n}: demo or reason for a skill not in the registry"
            for n in sorted((set(demos["demos"]) | set(demos["none"])) - known)]
    bad += [f"{n}: environment for a skill not in the registry" for n in sorted(set(envs["environments"]) - known)]
    bad += [f"{n}: source audit for a skill not in the registry" for n in sorted(set(source_audits) - known)]
    if bad:
        sys.exit("build-skill-profiles: FAIL\n  " + "\n  ".join(bad))
    (reg / "skill-profiles.json").write_text(json.dumps(
        {"format": FORMAT, "checked_at": a.checked_at, "demo_cap_bytes": demos["cap_bytes"],
         "categories": cats["categories"], "profiles": out}, indent=1, ensure_ascii=False) + "\n")
    print(f"build-skill-profiles: {len(out)} profiles, "
          f"{sum(p['audit']['status'] == 'reviewed' for p in out.values())} reviewed, "
          f"{sum('file' in p['demo'] for p in out.values())} demos, withheld by --deny: {dict(deny.held)}")


if __name__ == "__main__":
    main()
