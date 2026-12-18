# Design — NTRanch counterpart registry

Commissioned 2026-12-14. This surface is the counterpart named
by the qompass.ai registry design study §5.4: *"The NTRanch
counterpart — `io.github.NTRanch/*` MCPs and bespoke-census
skills — is a separate surface, fed by bespoke's census, hosted
on an NTRanch property, designed separately… Mechanisms cross;
content does not."*

## Boundary (Bloch lane law)

- Membership is by **content label**: MCP servers whose own
  manifests place them in the `io.github.NTRanch/*` namespace,
  and skills labelled `nsfw` or `nsfw-pure` in their frontmatter
  of record. Nothing else joins — unlabelled artefacts join no
  registry; SFW artefacts belong to the other surface.
- No shared index, shard, or page spans the two registries.
  Nothing published here is linked from, or links to, the other
  surface's web property.
- One standing fence is inherited verbatim: ache is never on
  the SFW surface — it is a founding member here.

## Formats (mechanism reuse, stated explicitly)

The formats are the SFW registry's, reused as §5.4 sanctions —
mechanism crosses, content never does:

- Server snapshot: the SFW snapshot's shape under this
  surface's own format name, `ntranch-registry-snapshot/1`.
- Skill index: the `qompass-skill-index/1` shape under its own
  name, `ntranch-skill-index/1`. One documented delta:
  `token_cost` is omitted (no shared tokenizer of record across
  the surfaces); content size is carried as `content_bytes`.
- Published layout mirrors the SFW published layout
  (`public/registry/v0.1/servers/<slug>/…`, skills under
  `public/registry/skills/v1/…`, an Atom change feed), with this
  surface's own URNs and no cross-surface links.

The generator and verifier are this repo's own small stdlib
Python (`scripts/`): the SFW generator is coupled to its site
build and cannot be lifted; what is reused is the discipline —
deterministic generation from the snapshots, and read-back
verification (the PAIRED pattern): every published
`server.json` byte-compared by sha256 against the snapshot of
record, index membership compared against snapshot membership.

## Join standard

A server joins on evidence, in order: (1) **identity** — its
own repo's `server.json` declares `io.github.NTRanch/<slug>`;
the raw bytes and sha256 are the entry's substance. (2) **live
census** — a firsthand probe of the running server in the MCP
2026-07-28 dialect (the seed census is the porta-nsfw Phase 1
census of 2026-12-14, plus a live socket probe for the
socket-activated member). (3) **card pairing** — recorded true
only when the member's agent card declares the same registry
name and its tool-name set equals the live census set exactly;
a subset or absent card is named in the entry's verification
block, not hidden. A member whose identity fails is a named
non-member, never forced in.

Skills join on frontmatter of record (`content_label`), with
the SKILL.md sha256 as content identity.

The census feed of record is bespoke's roster
(`bespoke/specs/bespoke-roster.md`) read against each member's
own manifests: the seed set is the porta-nsfw live-census set
plus mesmer, which the roster lists and the gateway does not
front. Lupin is excluded by name: dual-lane, not
nsfw-of-record.

## Serving — onion testing deploy

The published surface (`public/`) is served as a **secure
testing deploy** by a Tor onion service on the same VPS that
hosts the SFW site, until a dedicated VPS exists:

- Nothing public is shared with the co-resident site: no
  cross-links, no shared domain, certificate, or vhost. The
  site's own serving is untouched by the deploy.
- Static serving only: a minimal static server bound to
  loopback, fronted by a Tor HiddenServiceDir. The onion
  address is this surface's only address for this deploy. No
  dynamic backend; no logs beyond the minimum the host already
  keeps.
- **Co-residency is an accepted-for-testing tradeoff** (Owner,
  2026-12-14): both estates' material sits on one host for the
  testing period. The exit is a dedicated VPS; this repo and
  its `deploy/` bundle are the portable artefact that makes
  the move a re-run, not a rebuild.
- The onion address is deliberately not printed in this repo;
  it lives in the build record of record and is printed by
  `deploy/deploy.sh` at deploy time.

---

*Lifted 2026-12-17 (Phase P0 of the adopted NVIDIA standards adaptation plan) into this design document and into the qompass.ai registry design of record, verbatim in substance, so the provenance lives in the estate's own docs permanently. Source of record: hatch `~/workspace/nvidia-standards-adaptation-plan-20261217/PLAN.md` §1 (record sealed PRESENT `ff2f821b…`); adoption ruling: `RULING-20261217.md` in the same home, 2026-12-17.*

## 1. Standards reference (for the estate's registry documentation)

*This section is written to be lifted, as-is, into the registry design documents of both registries (qompass.ai registry DESIGN and NTRanch registry DESIGN.md), so the provenance lives in the estate's own docs permanently. Each entry: the standard, its canonical source, what it governs, and what was read for this plan (read 2026-12-17/18).*

### 1.1 Agent Skills specification
- **Canonical:** https://agentskills.io/specification (page carries no version string; footer "Updated: 2026-08-04" on the fetched copy — cite by URL + read date).
- **Governs:** the `SKILL.md` format, directory structure, naming rules, and the progressive-disclosure loading model (metadata ~100 tokens at startup → instructions <5,000 tokens on activation → resources as needed). Frontmatter: `name` (required, ≤64 chars, lowercase alnum+hyphens, must equal the parent directory name), `description` (required, 1–1024 chars), optional `license`, `compatibility` (≤500 chars), `metadata` (arbitrary string map), `allowed-tools` (experimental). `scripts/`, `references/`, `assets/` are conventions, not requirements.
- **Read:** the specification page in full. Note: the specification defines **no** evals format; the companion guide https://agentskills.io/skill-creation/evaluating-skills (updated 2026-03-16) places test cases at `evals/evals.json` (prompt / expected output / optional input files; assertions added per case; grading produces `grading.json` / `benchmark.json` in a workspace tree with `with_skill/` and `without_skill/` arms).

### 1.2 OpenSSF Model Signing (OMS)
- **Canonical:** spec repo https://github.com/ossf/model-signing-spec — spec text v1.0 (in-document version; the repo carries no GitHub releases). Reference implementation: https://github.com/sigstore/model-transparency (`model-signing` Python package; PyPI newest 1.1.1, 2025-10-10; Apache-2.0; spec documents under Community Specification License 1.0).
- **Governs:** detached signing of an artefact tree. An OMS bundle is a Sigstore-format JSON bundle wrapping a DSSE envelope carrying an in-toto statement whose predicate (`https://model_signing/signature/v1.0`) lists every regular file in the tree with its digest (`resources[]`: `name`, `digest`, `algorithm`, sorted lexicographically) plus `serialization` (method `files`/`shards`, hash type, `allow_symlinks`, optional `ignore_paths`). Signing methods: `key`, `certificate`, `sigstore` (keyless). Nothing in the spec restricts the signed tree to ML weights — the unit is any directory tree of regular files. Caution of record: the implementation's `main` branch documents flags newer than the 1.1.1 release — pin to a release.
- **Read:** spec v1.0 text and the model-transparency README in full.

### 1.3 The skill card (NVIDIA)
- **Canonical:** NVIDIA Skill Documentation — "Release Checklist", https://docs.nvidia.com/skills/release-checklist, and "A Trust Pipeline for Agent Skills and Plugins", https://docs.nvidia.com/skills/agent-skill-trust-pipeline (both updated 2026-11-25 on the fetched copies). There is no standalone skill-card specification; these two pages are the documents of record.
- **Governs:** the per-skill governance card's contents. Release Checklist, Skill Card section (verbatim requirements): one-sentence description naming the actual behaviour; owner is a person or accountable team; license or terms linked; use case names intended users and workflows; deployment geography explicit; known risks with specific mitigations; output type and format clear; version or signing identifier matches the release. Trust Pipeline adds: references. The card is authored, then reviewed; it is completed after evaluation and before signing.
- **Read:** both pages in full.

### 1.4 SkillEvaluator and BENCHMARK.md (NVIDIA)
- **Canonical:** https://docs.nvidia.com/skills/evaluating-agent-skills (updated 2026-11-25); repo https://github.com/NVIDIA/SkillEvaluator (Apache-2.0; README states support level **Experimental**, community-supported, no SLA; install line assumes `skillevaluator[all]>=1.4.0`).
- **Governs:** the three-tier evaluation model and the published benchmark report. Tier 1 — Validation (schema, license, PII, Unicode safety, SkillSpector security scan over a staged subset; can block on high-severity findings). Tier 2 — Deduplication (semantic overlap against the catalog; advisory). Tier 3 — Live evaluation (real agents run the task set in a sandbox, with and without the skill; can block via the verdict). `BENCHMARK.md` records the agents used, the evaluation date, per-dimension scores in both conditions as `baseline → with skill (change)`, and an overall verdict, across five dimensions: **security, correctness, discoverability, effectiveness, efficiency**. PASS requires every configured dimension to pass for at least one supported agent. A skill with no task set gets a BENCHMARK.md reporting no live results, "treated the same as a missing report during review."
- **Read:** the evaluating page in full; the repo README.

### 1.5 The evals dataset and run configuration (NVIDIA SkillEvaluator)
- **Canonical:** "Eval Datasets" format reference, https://docs.nvidia.com/skills/skillevaluator/eval-datasets (updated 2026-12-17 — the freshest page read for this plan), and "Prepare a Tier 3 Dataset", https://docs.nvidia.com/skills/skillevaluator/prepare-dataset (updated 2026-11-19); run options at https://docs.nvidia.com/skills/skillevaluator/tier3-run-options.
- **Governs:** the task-set format and its run policy. New datasets use the agentskills.io shape: top-level `skill_name` + `evals[]`; per case, required `id`, `prompt`, `expected_output`; optional `assertions[]`, `expected_skill` (null for negative cases), `expected_script`, `acceptable_skills`, `should_trigger`, `files`, deterministic `checks[]`. Dataset sufficiency policy `dataset-sufficiency-v1`: ≥10 distinct cases, ≥1 negative case, 95% Wilson pass-rate interval half-width ≤0.20, ≥10 paired cases for lift comparison — runs below it are labelled provisional. `evals/config.yml` (schema_version 1) governs the run: `harbor.*` (attempts, thresholds, budgets, case selection, resources, agents), `skill_workspace.*`, `grading.mode`, `plugin.*`; unknown keys are rejected. Only `evals/evals.json` is required in the directory; `config.yml`, `EVAL.md`, `files/`, `environment/`, `grader.py|sh` are optional and additive.
- **Read:** all three pages in full, including the complete config key list.

### 1.6 SkillSpector (NVIDIA)
- **Canonical:** https://docs.nvidia.com/skills/scanning-agent-skills (updated 2026-11-25) and https://github.com/NVIDIA/SkillSpector (Apache-2.0). It is the security scanner inside SkillEvaluator's Tier 1: static analysis plus optional LLM semantic analysis over git repos, URLs, zips, directories, or single files; reports in terminal/JSON/Markdown/SARIF with a 0–100 risk score. Discrepancy of record: the docs page says 68 vulnerability patterns across 17 categories; the repo README says 71 — the docs lag the repo. No canonical latest-release version was asserted by the recon (the Releases page was not fetched); do not cite a version from secondary roundups.
- **Read:** the docs page and the repo README (pinned-commit copy).

### 1.7 SEP-2640 — Skills over MCP
- **Canonical:** SEP text https://modelcontextprotocol.info/seps/2640-skills-extension/ and the current overview https://modelcontextprotocol.info/extensions/skills/overview (the pages resolve on modelcontextprotocol.info; no modelcontextprotocol.io page was fetched). SEP-2640: Status **Final**, created 2026-04-23, Extensions Track; the SEP page itself directs readers to the current specification for authoritative requirements.
- **Governs:** transport only — serving Agent Skills over MCP's Resources primitive. `skills/list` / `skills/get` return entries of `{uri, frontmatter (verbatim, as JSON), resources}` where each resource is `{uri, digest (sha256:{hex}), size}` or the string `"dynamic"`; identity is the pair (server identity, URI); hosts must verify size + digest before use and compare fetched frontmatter field-by-field. The SEP states the limit plainly: **"Digests are unsigned… Hosts MUST NOT treat a digest match as a security boundary."** Limits: ≤512 resources per skill, ≤16 MiB total.
- **Read:** the SEP text and the overview in full.

---
