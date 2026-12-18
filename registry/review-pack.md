# Review pack: skill pages, labels, categories and llms.txt

Branch `claude/skills-llms-20261217`, off `claude/skills-subpages-20261217` (d00b993), against main 502bb3e.
Nothing is merged or deployed.

## What changed

- 78 skills listed (76 before): `ache-haptics` and `ardor-name-clearance` gained their label. None is left out.
- 1 category corrected; `registry/category-review.md` opens with the ones that want a ruling.
- `/llms.txt`: selection rules, one entry per skill, neighbours, and needs no skill covers.

## Diffstat against main

Both instruction sets together, without this file. Binary recordings count as files only.

| Path | Files | Added | Removed |
|---|---|---|---|
| `DESIGN.md` | 1 | 2 | 1 |
| `README.md` | 1 | 15 | 0 |
| `public/llms.txt` | 1 | 353 | 0 |
| `public/registry/` | 1 | 1 | 1 |
| `public/registry/skills/demos/` | 20 | 0 | 0 |
| `public/registry/skills/profiles/` | 78 | 5199 | 0 |
| `public/registry/skills/v1/` | 51 | 997 | 251 |
| `public/skills/` | 95 | 6007 | 0 |
| `registry/category-review.md` | 1 | 46 | 0 |
| `registry/llms-notes.json` | 1 | 179 | 0 |
| `registry/skill-categories.json` | 1 | 512 | 0 |
| `registry/skill-demos.json` | 1 | 177 | 0 |
| `registry/skill-profiles.json` | 1 | 5264 | 0 |
| `registry/skills-snapshot.json` | 1 | 478 | 171 |
| `scripts/build-skill-profiles.py` | 1 | 298 | 0 |
| `scripts/generate.py` | 1 | 49 | 3 |
| `scripts/skill_llms.py` | 1 | 152 | 0 |
| `scripts/skill_pages.py` | 1 | 322 | 0 |
| `scripts/test_skill_llms.py` | 1 | 81 | 0 |
| `scripts/test_skill_pages.py` | 1 | 107 | 0 |
| `scripts/verify.py` | 1 | 79 | 1 |
| **All** | 261 | 20318 | 428 |

## Failures that were there before

None. `scripts/verify.py` passes on main 502bb3e, run on 2026-12-17, and on this branch.

## How this registry is deployed

DESIGN.md, "Serving", describes it and `deploy/deploy.sh` does it: it copies `public/` to the server, removing what is
no longer there, and restarts two services. `public/llms.txt` goes with it. Run it from the one machine that holds the
server key, as its header says. It was not run for this work.

## Checks after a merge

```
git fetch origin && git log -1 --format=%H origin/main
python3 scripts/verify.py
python3 scripts/test_skill_pages.py
python3 scripts/test_skill_llms.py
```

After a deploy, `deploy/verify-onion.sh` compares the served files over Tor. It does not cover the pages or llms.txt, so
also run these, with ADDRESS as this site's onion address:

```
torsocks curl -fsSI http://ADDRESS/llms.txt | grep -i '^content-type: text/plain'
torsocks curl -fsS http://ADDRESS/llms.txt | cmp - public/llms.txt
torsocks curl -fsS http://ADDRESS/llms.txt | grep -c '^- \[.*/skills/[a-z0-9-]*/): When to use'    # 78
torsocks curl -fsS http://ADDRESS/skills/ | cmp - public/skills/index.html
```

## Added by instruction set 7, 2026-12-17

Branch `claude/skills-adopt-20261217`, stacked on `claude/skills-llms-20261217`. 80 skills listed, 2 new, 12 recordings.
Each new page shows the audit of the outside work it was adapted from (`registry/skill-source-audits.json`).
The diffstat and the expected counts above describe the branch below this one.

## Added by instruction set 8, 2026-12-17

Branch `claude/skills-flakes-20261217`, stacked on `claude/skills-adopt-20261217`. 82 skills listed, 2 new from another estate lane, 12 recordings.
Every page has an Environment block, from `registry/skill-environments.json`: 82 flakes, 53 verified, 29 unverified with the reason.
Gates: verifier and tests pass; 98 pages fit a phone; all 82 `llms.txt` links resolve; data, pages, `llms.txt` and flakes on disk agree.

## Added by instruction set 9, 2026-12-17

Branch `claude/skills-collisions-20261217`, stacked on `claude/skills-flakes-20261217`.

- `local-mature-avatar-pipeline` is now `local-ntranch-mature-sprites` here. The old name is on the card. The skill's own files are unchanged.
- "Animation grammar" is now "Measured animation rules". "Adult lane" is marked as local to this registry.
- Every `llms.txt` entry with a neighbour says what to choose it for and what it is not for. A new rule says a name found only somewhere else selects nothing here.
- `scripts/check_collisions.py` stops a regeneration that brings a collision back. A changed `llms.txt` needs `SKILL_REGISTRY_OTHER` set.

Gates: verifier and tests pass; 98 pages fit a phone; all 82 links resolve; data, pages, `llms.txt` and flakes agree for all 82.
