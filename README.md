# NTRanch Registry

The registry surface for the NTRanch lane: `io.github.NTRanch/*`
MCP servers and the estate's nsfw / nsfw-pure labelled skills.
This is the counterpart surface named in the qompass.ai registry
design (§5.4 of that design study): a **separate** surface, on
NTRanch properties only. No index, shard, or page is shared with
any other registry; membership here is by content label, under
Bloch lane law — only nsfw / nsfw-pure labelled artefacts are
members, and membership is proven from each artefact's own
manifests and a live census, never asserted.

## Layout

- `registry/snapshot.json` — MCP server snapshot
  (`ntranch-registry-snapshot/1`): each member's own
  `server.json`, verbatim, with its sha256 and the verification
  evidence (live tool census, agent-card pairing state).
- `registry/skills-snapshot.json` — skill index
  (`ntranch-skill-index/1`): every skill whose frontmatter of
  record carries `content_label: nsfw` or `nsfw-pure`.
- `registry/skill-profiles.json` — what the skill pages show
  beyond the snapshot (`skill-profile/1`): category, main
  instructions, audit facts, demo. Built by
  `scripts/build-skill-profiles.py` from the skill tree and
  `skill-categories.json`, `skill-demos.json` and, where one
  exists, `skill-reviews.json`.
- `registry/tooling-snapshot.json` — tooling index
  (`ntranch-tooling-index/1`): the lane's MCP servers, gateway,
  and cueing surface (Tasks, skills-over-MCP, extensions), each
  member's paths verified firsthand on primo.
- `public/` — the published surface, generated from the
  snapshots by `scripts/generate.py`:
  - `public/registry/v0.1/index.json` + `servers/<slug>/`
    (`server.json`, `entry.json`, `versions`)
  - `public/registry/skills/v1/index.json` + one JSON per skill
  - `public/registry/skills/profiles/` one profile per skill, and
    `public/registry/skills/demos/` the recordings (300 KiB cap)
  - `public/llms.txt` every skill, its neighbours and the known
    gaps, for an agent choosing one; the hand-written half is
    `registry/llms-notes.json`
  - `public/skills/` the human pages: an index with filters, one
    page per skill, one per category
  - `public/registry/tooling/v1/index.json` + one JSON per
    tooling member, and `public/registry/tooling/changes.atom`
  - `public/registry/changes.atom`
- `scripts/verify.py` — read-back verification: the published
  surface byte-compared against the snapshots of record.
- `deploy/` — the serving bundle for the testing deploy
  (a Tor onion service; see `DESIGN.md` §Serving).

## Working on it

```
export SKILL_REGISTRY_OTHER=PATH      # the second skill registry's checkout, read only
python3 scripts/generate.py   # regenerate public/ from registry/
python3 scripts/check_collisions.py   # no name or category can be mistaken for another
python3 scripts/verify.py     # prove public/ matches the snapshots
python3 scripts/test_skill_pages.py   # proofs for the pages and their gates
python3 scripts/test_skill_llms.py    # proofs for llms.txt
```

`SKILL_REGISTRY_OTHER` lets the generator check names against both
registries. Without it, only an unchanged `llms.txt` regenerates.
Nothing from the second registry is written here.

Regeneration is deterministic; a snapshot change is the only
input. Verify must pass before any push, and again against a
fresh clone after it.
