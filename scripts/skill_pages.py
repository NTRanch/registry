"""The skill pages: one per skill, one per category, and the index.

Plain HTML from the snapshot and registry/skill-profiles.json
(skill-profile/1). Nothing is fetched from anywhere else, and every page
works with scripting off; skills.js only adds filtering to the index.
"""
import html
import os

import skill_llms

DEMO_URL = "/registry/skills/demos/"
ADAPT_LABEL_NOTE = " The checker does not know the nsfw-pure label yet, which is why bloch-label fails."

CSS = """\
:root { color-scheme: dark; --bg: #140d14; --card: #20151f; --line: #45303f; --text: #f1e6ec;
  --dim: #b9a3b0; --link: #f2a7c3; --ok: #9fdcae; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text); font: 16px/1.55 system-ui, sans-serif; }
main { max-width: 62rem; margin: 0 auto; padding: 1.5rem 1rem 4rem; }
a { color: var(--link); }
h1 { font-size: 1.7rem; overflow-wrap: anywhere; margin: .6rem 0; }
h2 { font-size: 1.2rem; margin: 2rem 0 .5rem; }
code, pre { font-family: ui-monospace, monospace; font-size: .88em; overflow-wrap: anywhere; }
pre { background: var(--card); border: 1px solid var(--line); border-radius: 6px; padding: .7rem; white-space: pre-wrap; }
.grid { display: grid; gap: .8rem; grid-template-columns: repeat(auto-fill, minmax(17rem, 1fr)); padding: 0; list-style: none; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: .8rem .9rem; }
.card h3 { margin: 0 0 .3rem; font-size: 1rem; overflow-wrap: anywhere; }
.card p { margin: .3rem 0; font-size: .92rem; }
[hidden] { display: none !important; }
.tags { display: flex; flex-wrap: wrap; gap: .4rem; padding: 0; margin: .4rem 0; list-style: none; }
.tags a, .chip, .badge { border: 1px solid var(--line); border-radius: 999px; padding: .15rem .6rem; font-size: .82rem;
  background: none; color: var(--dim); text-decoration: none; }
.badge.ok { color: var(--ok); border-color: var(--ok); }
.chip { cursor: pointer; font-family: inherit; }
.chip[aria-pressed=true] { color: var(--bg); background: var(--link); }
.dim { color: var(--dim); font-size: .9rem; }
input { width: 100%; max-width: 32rem; padding: .55rem .7rem; border-radius: 6px; border: 1px solid var(--line);
  background: var(--card); color: var(--text); font: inherit; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; vertical-align: top; padding: .45rem .5rem; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; }
th { width: 14rem; font-weight: 600; color: var(--dim); }
figure { margin: 0; } figure img { width: 100%; height: auto; border: 1px solid var(--line); border-radius: 6px; display: block; }
details[open] .poster { display: none; } summary { cursor: pointer; color: var(--link); }
@media (max-width: 40rem) { th, td { display: block; width: auto; border: 0; padding: .15rem 0; } tr { display: block; border-bottom: 1px solid var(--line); padding: .4rem 0; } }
"""

JS = """\
(function () {
  "use strict";
  var box = document.getElementById("filters");
  if (!box) return;
  box.hidden = false;
  var input = document.getElementById("q");
  var count = document.getElementById("count");
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var groups = Array.prototype.slice.call(document.querySelectorAll("section[data-group]"));
  var chips = Array.prototype.slice.call(box.querySelectorAll(".chip"));
  var on = {};
  function apply() {
    var q = input.value.trim().toLowerCase();
    var shown = 0;
    cards.forEach(function (card) {
      var ok = (!q || card.textContent.toLowerCase().indexOf(q) !== -1) &&
        Object.keys(on).every(function (k) {
          return card.getAttribute("data-" + k).split(" ").indexOf(on[k]) !== -1;
        });
      card.hidden = !ok;
      if (ok) shown += 1;
    });
    groups.forEach(function (g) { g.hidden = !g.querySelector(".card:not([hidden])"); });
    count.textContent = shown + " of " + cards.length + " skills shown";
  }
  input.addEventListener("input", apply);
  chips.forEach(function (chip) {
    var k = chip.getAttribute("data-key"), v = chip.getAttribute("data-value");
    chip.addEventListener("click", function () {
      if (on[k] === v) delete on[k]; else on[k] = v;
      chips.forEach(function (c) {
        c.setAttribute("aria-pressed", String(on[c.getAttribute("data-key")] === c.getAttribute("data-value")));
      });
      apply();
    });
  });
  apply();
})();
"""


def esc(s):
    return html.escape(str(s), quote=True)


def shell(title, body):
    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<meta name=\"robots\" content=\"noindex\">\n"
            f"<title>{esc(title)}</title>\n<link rel=\"stylesheet\" href=\"/skills/skills.css\">\n"
            f"</head>\n<body>\n<main>\n{body}</main>\n</body>\n</html>\n").encode("utf-8")


def cat_link(key, cats):
    return f'<a href="/skills/category/{key}/">{esc(cats[key]["name"])}</a>'


def badges(p):
    r = p["audit"]["review"]
    audit = f'<span class="badge ok">Reviewed {esc(r["date"])}</span>' if r else '<span class="badge">Unaudited</span>'
    return f'<p>{audit} <span class="dim">{"Has a demo" if "file" in p["demo"] else "No demo"}</span></p>\n'


def first_sentence(text, limit=200):
    text = " ".join(text.split())
    cut = text[:limit]
    stop = cut.rfind(". ")
    if stop > 40:
        return cut[:stop + 1]
    return text if len(text) <= limit else cut.rsplit(" ", 1)[0].rstrip(",;:") + "…"


def use_when(text):
    """The description's own "use when" sentence onwards, if it has one."""
    text = " ".join(text.split())
    at = min((i for i in (text.find(k) for k in ("Use when", "Use for", "Use if", "Trigger when")) if i >= 0),
             default=-1)
    return text[at:] if at >= 0 else "The skill does not say."


def card(e, p, cats):
    keys = " ".join([p["category"]["primary"], *p["category"]["secondary"]])
    return (f'<li class="card" data-cat="{keys}" data-audit="{p["audit"]["status"]}" '
            f'data-demo="{"yes" if "file" in p["demo"] else "no"}">\n'
            f'<h3><a href="/skills/{e["name"]}/">{esc(e["name"])}</a></h3>\n'
            f'<p>{esc(first_sentence(e["description"]))}</p>\n'
            f'<p class="dim">{cat_link(p["category"]["primary"], cats)}</p>\n{badges(p)}</li>\n')


def demo_html(p):
    d = p["demo"]
    if "none" in d:
        extra = " The instructions above are the written walkthrough." if p["steps"]["items"] else ""
        return f'<p>There is no recording for this skill. {esc(d["none"])}{extra}</p>\n'
    return ('<figure>\n<details>\n<summary>'
            f'<img class="poster" src="{DEMO_URL}{d["poster"]}" alt="The last frame of the recording" '
            f'width="960" height="600" loading="lazy">Play the recording ({-(-d["bytes"] // 1024)} KB)</summary>\n'
            f'<img src="{DEMO_URL}{d["file"]}" alt="Terminal recording. {esc(d["caption"])}" '
            'width="960" height="600" loading="lazy">\n</details>\n'
            f'<figcaption class="dim">{esc(d["caption"])} Recorded {d["recorded"]} in a sandbox with no account '
            'signed in.</figcaption>\n</figure>\n')


def environment_html(p):
    return ('<h2 id="environment">Environment</h2>\n<table>\n'
            + "".join(f'<tr><th scope="row">{esc(k)}</th><td>{esc(v)}</td></tr>\n' for k, v in p["environment"]["rows"])
            + "</table>\n")


def audit_html(e, p):
    a = p["audit"]
    pv, fl, ad, rv = a["provenance"], a["flags"], a["adapt"], a["review"]
    lead = f'Reviewed {rv["date"]}. {rv["verdict"]}' if rv else \
        "Unaudited. No review of this version is on record. The checks below are automated."
    if ad:
        failed = f' Failed: {", ".join(ad["failed"])}.' if ad["failed"] else ""
        note = ADAPT_LABEL_NOTE if e["content_label"] == "nsfw-pure" and "bloch-label" in ad["failed"] else ""
        adapt = f'{ad["pass"]} passed, {ad["fail"]} failed, {ad["skip"]} could not be judged.{failed}{note}'
    else:
        adapt = "Not run"

    def flag(f):
        if not f["found"]:
            return "Not found"
        lines = "1 line" if f["count"] == 1 else f'{f["count"]} lines'
        return f'Found, {lines}. {esc(f["at"])}: <code>{esc(f["text"])}</code>'

    unstated = "Not stated in the skill"
    rows = [("Last reviewed", esc(rv["date"]) if rv else "Never"),
            ("Format check", f'{esc(a["format"]["status"])}, {a["format_checked"]}'),
            ("Audit of outside sources", esc(a.get("source_audit", {"summary": "None on record"})["summary"])),
            ("Source and licence check", esc(adapt)),
            ("Author", esc(pv["author"] or unstated)),
            ("Projects it cites", esc(", ".join(pv["upstream"]) or "None")),
            ("How it was adapted", esc(pv["basis"] or unstated)),
            ("Licence", esc(pv["licence"] or unstated)),
            ("SKILL.md SHA-256", f'<code>{a["skill_md_sha256"]}</code>'),
            ("Uses the network", flag(fl["network"])),
            ("Runs commands", flag(fl["shell"])),
            ("Mentions credentials", flag(fl["credentials"])),
            ("Installs software", flag(fl["installs"]))]
    return (f"<p>{esc(lead)}</p>\n<table>\n"
            + "".join(f"<tr><th scope=\"row\">{k}</th><td>{v}</td></tr>\n" for k, v in rows)
            + '</table>\n<p class="dim">The last four rows come from a text search of the skill\'s SKILL.md and '
              "scripts, showing the first matching line. “Not found” means the search matched nothing, "
              "which is not proof that the skill is safe.</p>\n")


def skill_page(e, p, cats):
    slug = e["name"]
    tags = "".join(f"<li>{cat_link(c, cats)}</li>" for c in [p["category"]["primary"], *p["category"]["secondary"]])
    tag = "ol" if p["steps"]["kind"] == "steps" else "ul"
    steps = ""
    if p["steps"]["items"]:
        steps = ('<h2 id="steps">Main instructions</h2>\n<p class="dim">Taken from the skill\'s own text and '
                 f'shortened.</p>\n<{tag}>\n' + "".join(f"<li>{esc(s)}</li>\n" for s in p["steps"]["items"])
                 + f"</{tag}>\n")
    alias = "" if e["name"] == e["dir_name"] else \
        f'<p class="dim">Also known as {esc(e["dir_name"])}, the name in its own files.</p>\n'
    chosen = f'<p>Choose it for {esc(p["chosen_for"])}.</p>\n' if p["chosen_for"] else ""
    return shell(f"{e['name']} - NTRanch skills", (
        f'<p><a href="/skills/">All skills</a></p>\n<h1>{esc(e["name"])}</h1>\n<ul class="tags">{tags}</ul>\n'
        f'<p>{esc(first_sentence(e["description"]))}</p>\n{badges(p)}'
        f'<p class="dim">Version {e["version"]}, {e["content_bytes"]} bytes, labelled {esc(e["content_label"])}.</p>\n{alias}'
        f'<h2>What it does</h2>\n<p>{esc(e["description"])}</p>\n'
        f'<h2>When to use it</h2>\n<p>{esc(use_when(e["description"]))}</p>\n{chosen}{steps}'
        f'<h2 id="demo">Demo</h2>\n{demo_html(p)}{environment_html(p)}<h2 id="audit">Audit</h2>\n{audit_html(e, p)}'
        "<h2>Get the record</h2>\n"
        f"<pre><code>torsocks curl -fsS http://ADDRESS/registry/skills/profiles/{slug}.json</code></pre>\n"
        "<p>Replace ADDRESS with this site's onion address. This fetches the facts on this page as JSON. "
        "The skill's own files are not published.</p>\n"))


def grid(members, profiles, cats):
    return '<ul class="grid">\n' + "".join(card(e, profiles[e["name"]], cats) for e in members) + "</ul>\n"


def index_page(entries, profiles, cats, at):
    used = [k for k in cats if any(profiles[e["name"]]["category"]["primary"] == k for e in entries)]
    n = len(entries)
    reviewed = sum(profiles[e["name"]]["audit"]["status"] == "reviewed" for e in entries)
    demos = sum("file" in profiles[e["name"]]["demo"] for e in entries)

    def chip(k, v, label):
        return f'<button type="button" class="chip" data-key="{k}" data-value="{v}" aria-pressed="false">{esc(label)}</button>\n'

    body = ("<h1>NTRanch skills</h1>\n"
            f"<p>A skill is a written method an AI agent can follow. This registry lists {n} of them, all for adult "
            "work. Each has its own page showing what it does, when to use it, what it can touch on your machine, "
            "and whether anyone has reviewed it.</p>\n"
            f"<p>{reviewed} of {n} have a recorded review of their current text. The rest say unaudited. All of them "
            "passed an automated format check, which says nothing about whether a skill is safe or works well. "
            f"{demos} have a recorded demo, and the rest say why not.</p>\n"
            f'<p class="dim">Snapshot of {at}. <a href="/registry/skills/v1/index.json">The same list as JSON</a>.</p>\n'
            '<div id="filters" hidden>\n<label for="q">Search skills</label><br>\n<input id="q" type="search" autocomplete="off">\n'
            '<p>' + chip("audit", "reviewed", "Reviewed") + chip("audit", "unaudited", "Unaudited")
            + chip("demo", "yes", "Has a demo") + "</p>\n<p>"
            + "".join(chip("cat", k, cats[k]["name"]) for k in used)
            + '</p>\n<p id="count" class="dim" aria-live="polite"></p>\n</div>\n')
    for k in used:
        members = [e for e in entries if profiles[e["name"]]["category"]["primary"] == k]
        body += (f'<section data-group="{k}">\n<h2>{cat_link(k, cats)} ({len(members)})</h2>\n'
                 f"{grid(members, profiles, cats)}</section>\n")
    return shell("NTRanch skills", body + '<script src="/skills/skills.js"></script>\n')


def category_page(key, entries, profiles, cats):
    main = [e for e in entries if profiles[e["name"]]["category"]["primary"] == key]
    also = [e for e in entries if key in profiles[e["name"]]["category"]["secondary"]]
    body = (f'<p><a href="/skills/">All skills</a></p>\n<h1>{esc(cats[key]["name"])}</h1>\n'
            f'<p>{esc(cats[key]["description"])}</p>\n')
    if main:
        body += f"<h2>Skills ({len(main)})</h2>\n{grid(main, profiles, cats)}"
    if also:
        body += f"<h2>Also relevant ({len(also)})</h2>\n{grid(also, profiles, cats)}"
    return shell(f"{cats[key]['name']} - NTRanch skills", body)


def check_profiles(doc, entries, demo_dir):
    """Why these profiles cannot be published; empty when they can."""
    import hashlib
    bad, cats = [], doc["categories"]
    if set(doc["profiles"]) != {e["name"] for e in entries}:
        bad.append("profiles and snapshot list different skills")
        return bad
    for e in entries:
        n, p = e["name"], doc["profiles"][e["name"]]
        a, d = p["audit"], p["demo"]
        bad += [f"{n}: unknown category {c}" for c in [p["category"]["primary"], *p["category"]["secondary"]]
                if c not in cats]
        if a["skill_md_sha256"] != e["content_sha256"]:
            bad.append(f"{n}: profile describes different bytes")
        if (a["status"] == "reviewed") != bool(a["review"]):
            bad.append(f"{n}: audit status without its review")
        if "file" not in d:
            if not d.get("none"):
                bad.append(f"{n}: no demo and no reason")
            continue
        paths = [os.path.join(demo_dir, d[k]) for k in ("file", "poster")]
        if not all(os.path.isfile(x) for x in paths):
            bad.append(f"{n}: demo asset missing")
            continue
        data = open(paths[0], "rb").read()
        if hashlib.sha256(data).hexdigest() != d["sha256"]:
            bad.append(f"{n}: demo asset does not match its sha256")
        if len(data) > doc["demo_cap_bytes"]:
            bad.append(f"{n}: demo over the {doc['demo_cap_bytes']} byte cap")
    return bad


def render(skills, doc):
    """Every file under public/skills/, as {relative path: bytes}."""
    entries = sorted(skills["entries"], key=lambda e: e["name"])
    profiles, cats = doc["profiles"], doc["categories"]
    used = {c for e in entries for c in [profiles[e["name"]]["category"]["primary"],
                                         *profiles[e["name"]]["category"]["secondary"]]}
    out = {"skills.css": CSS.encode(), "skills.js": JS.encode(),
           "index.html": index_page(entries, profiles, cats, skills["snapshot"]["generated_at"])}
    for e in entries:
        out[f"{e['name']}/index.html"] = skill_page(e, profiles[e["name"]], cats)
    for k in used:
        out[f"category/{k}/index.html"] = category_page(k, entries, profiles, cats)
    return out


def llms(root):
    """/llms.txt for this registry: rules, every skill, known gaps."""
    entries, profiles, cats, notes = skill_llms.load(root)
    lines = [
        "# NTRanch registry", "",
        "> The skills NTRanch publishes a record for: adult and NTRanch work in animation, games, voice, media and "
        "the servers behind them. Every skill has one page with what it does, when to use it, a demo or the reason "
        "there is none, and an audit.", "",
        "Generated by scripts/generate.py from the same snapshot and profiles as the skill pages. Links are relative "
        "to this site. The skills' own files are not published, so an Install command fetches the skill's public "
        "record (its facts as JSON), not the skill; replace ADDRESS with this site's onion address. The SKILL.md "
        "SHA-256 is the same value the skill's page shows.", "",
        *skill_llms.rules_section(),
        *skill_llms.skill_sections(
            entries, profiles, cats, notes, lambda e: f"/skills/{e['name']}/",
            lambda e: f"torsocks curl -fsS http://ADDRESS/registry/skills/profiles/{e['name']}.json"),
        *skill_llms.gaps_section(notes),
    ]
    return ("\n".join(lines).rstrip() + "\n").encode("utf-8")
