#!/usr/bin/env python3
"""Proofs for the skill pages: what a good registry renders, and what
the generator refuses or the verifier catches. Standard library only.

    python3 scripts/test_skill_pages.py
"""
import copy, hashlib, os, shutil, subprocess, sys, tempfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import skill_pages

failures = 0


def check(ok, label):
    global failures
    print(("PASS " if ok else "FAIL ") + label)
    failures += not ok


SHA = "a" * 64
OFF = {"found": False}
ENTRY = {"name": "alpha", "dir_name": "alpha", "description": "Does <b>one</b> thing. Use when asked.",
         "content_label": "nsfw", "content_sha256": SHA, "content_bytes": 9, "version": SHA[:12]}
GIF = b"GIF89a"
DOC = {"demo_cap_bytes": 100, "categories": {"c": {"name": "Cat", "description": "Cat."},
                                             "d": {"name": "Dog", "description": "Dog."}},
       "profiles": {"alpha": {
           "category": {"primary": "c", "secondary": ["d"], "source": "registry"},
           "steps": {"kind": "steps", "items": ["<script>x</script>"]},
           "audit": {"format": {"status": "well-formed", "issues": []}, "format_checked": "2026-01-01",
                     "skill_md_sha256": SHA, "adapt": None, "review": None, "status": "unaudited",
                     "provenance": {"author": "", "upstream": [], "basis": "", "licence": ""},
                     "flags": {"network": OFF, "shell": OFF, "credentials": OFF, "installs": OFF}},
           "chosen_for": "one <i>job</i>",
           "environment": {"line": "`nix develop` in the skill's folder; jq; verified", "rows": [["Nix flake", "Yes"], ["Provides", "<b>jq</b>"]]},
           "demo": {"file": "a.gif", "poster": "a.webp", "bytes": len(GIF), "seconds": 1.0,
                    "sha256": hashlib.sha256(GIF).hexdigest(), "recorded": "2026-01-01", "caption": "A run."}}}}
SKILLS = {"snapshot": {"generated_at": "t"}, "entries": [ENTRY]}

with tempfile.TemporaryDirectory() as tmp:
    for name, data in (("a.gif", GIF), ("a.webp", b"p")):
        with open(os.path.join(tmp, name), "wb") as f:
            f.write(data)
    check(skill_pages.check_profiles(DOC, [ENTRY], tmp) == [], "a good profile is accepted")
    files = {k: v.decode() for k, v in skill_pages.render(SKILLS, DOC).items()}
    check(set(files) == {"index.html", "skills.css", "skills.js", "alpha/index.html",
                         "category/c/index.html", "category/d/index.html"}, "one page per skill and category")
    text = files["alpha/index.html"]
    check("<script>x" not in text and "<b>one</b>" not in text, "skill text is escaped")
    env = text.split('id="environment"')[1].split("</table>")[0]
    check("Nix flake" in env and "&lt;b&gt;jq" in env, "the environment is shown, escaped")
    check("<th scope=\"row\">Audit of outside sources</th><td>None on record</td>" in text, "no source audit is said")
    doc = copy.deepcopy(DOC)
    doc["profiles"]["alpha"]["audit"]["source_audit"] = {"summary": "CLEAN <i>x</i>"}
    check("<td>CLEAN &lt;i&gt;x&lt;/i&gt;</td>" in skill_pages.render(SKILLS, doc)["alpha/index.html"].decode(),
          "a source audit is shown, escaped")
    check("Choose it for one &lt;i&gt;job&lt;/i&gt;." in text, "the sharpened trigger is shown, escaped")
    check("Also known as" not in text, "a skill under its own name claims no alias")
    renamed = skill_pages.render({**SKILLS, "entries": [{**ENTRY, "name": "alpha-two"}]},
                                 {**DOC, "profiles": {"alpha-two": DOC["profiles"]["alpha"]}})
    check("alpha/index.html" not in renamed and b"Also known as alpha, " in renamed["alpha-two/index.html"],
          "a renamed skill has one page, which gives its old name")
    check("Unaudited" in text and "Reviewed" not in text, "an unreviewed skill says unaudited")
    check("Use when asked." in text.split("When to use it")[1], "when to use it comes from the skill")
    check(skill_pages.render(SKILLS, DOC) == skill_pages.render(SKILLS, DOC), "rendering is deterministic")

    def refused(label, needle, edit):
        doc = copy.deepcopy(DOC)
        edit(doc, doc["profiles"]["alpha"])
        check(any(needle in b for b in skill_pages.check_profiles(doc, [ENTRY], tmp)), "refused: " + label)

    refused("missing profile", "different skills", lambda d, p: d["profiles"].clear())
    refused("unknown category", "unknown category", lambda d, p: p["category"].update(primary="zz"))
    refused("no demo and no reason", "no reason", lambda d, p: p.update(demo={"none": ""}))
    refused("altered demo", "does not match", lambda d, p: p["demo"].update(sha256="0"))
    refused("missing demo", "missing", lambda d, p: p["demo"].update(file="b.gif"))
    refused("demo over the cap", "over the", lambda d, p: d.update(demo_cap_bytes=1))
    refused("review without a record", "without its review", lambda d, p: p["audit"].update(status="reviewed"))
    refused("other bytes", "different bytes", lambda d, p: p["audit"].update(skill_md_sha256="0"))

# The verifier, against a damaged copy of the real published tree.
with tempfile.TemporaryDirectory() as tmp:
    for d in ("registry", "public", "scripts"):
        shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d))

    def verify():
        p = subprocess.run([sys.executable, os.path.join(tmp, "scripts", "verify.py")], capture_output=True, text=True)
        return p.returncode, p.stdout

    check(verify()[0] == 0, "verifier passes the published tree")
    site = os.path.join(tmp, "public", "skills")
    slug = sorted(d for d in os.listdir(site) if d.startswith("local-"))[0]
    path = os.path.join(site, slug, "index.html")
    good = open(path, encoding="utf-8").read()
    for label, bad in (("missing audit", good.replace('id="audit"', "")),
                       ("outside link", good.replace("</main>", '<a href="https://example.com">x</a></main>')),
                       ("false review", good.replace("Unaudited", "Reviewed 2026-01-01"))):
        with open(path, "w", encoding="utf-8") as f:
            f.write(bad)
        check(verify()[0] != 0, "verifier catches: " + label)
    with open(path, "w", encoding="utf-8") as f:
        f.write(good)
    path = os.path.join(tmp, "public", "llms.txt")
    good = open(path, encoding="utf-8").read()
    entry = next(x for x in good.splitlines() if x.startswith(f"- [{slug}]("))
    for label, bad in (("llms entry missing", good.replace(entry + "\n", "", 1)),
                       ("llms entry twice", good.replace(entry, entry + "\n" + entry, 1)),
                       ("llms neighbour that is not listed", good.replace("Not for: ", "Not for: x (`no-such-skill`); ", 1)),
                       ("llms link to another site", good + "- [x](https://example.com/)\n")):
        with open(path, "w", encoding="utf-8") as f:
            f.write(bad)
        check(verify()[0] != 0, "verifier catches: " + label)
    with open(path, "w", encoding="utf-8") as f:
        f.write(good)
    shutil.rmtree(os.path.join(site, slug))
    check(verify()[0] != 0, "verifier catches: missing page")

print(f"RESULT: {'PASS' if not failures else 'FAIL'} ({failures} failures)")
sys.exit(bool(failures))
