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
  the surfaces); content size is carried as
  `content_bytes`, the size of SKILL.md alone (the bytes the sha256 covers).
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
