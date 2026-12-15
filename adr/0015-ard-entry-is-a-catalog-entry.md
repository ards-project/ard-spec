# ADR-0015: An ARD Entry Is a Catalog Entry

## Status
Proposed. The subclass relationship and the pinned copy below were decided at the 2026-12-14 working meeting
(R.V. Guha and the `ai-catalog` working group), recorded in the
[review of PR 125](https://github.com/ards-project/ard-spec/pull/125#pullrequestreview-6342569186). Supersedes
[ADR-0010](0010-ard-and-ai-catalog-loose-coupling.md).

## Context
[ADR-0010](0010-ard-and-ai-catalog-loose-coupling.md) (Accepted 2026-07-09, the `ai-catalog` working group and
R.V. Guha, [issue 61](https://github.com/ards-project/ard-spec/issues/61)) settled on a **loose coupling** between
ARD entries and AI Catalog entries, "at least for now": an ARD entry is "the `ai-catalog` core plus flat, namespaced
extensions", and each specification keeps its own definition of its own object.

Five months of that arrangement produced the drift [issue 117](https://github.com/ards-project/ard-spec/issues/117)
lists. ARD restated AI Catalog's member list by hand in `spec/ard.md`, `spec/schemas/ard-entry.schema.json`,
`spec/schemas/ard.cddl` and `spec/schemas/ard.openapi.yaml`, and the four copies disagreed with each other and with AI
Catalog:

- ARD required `displayName` on every entry where a catalog entry leaves it optional, so one document could not be both.
- ARD pinned `identifier` to the `urn:air` pattern where a catalog entry accepts any absolute URI.
- ARD's trust envelope required `trustManifest.identity`, a member AI Catalog does not have; AI Catalog requires
  `contributor` on each element of `trustManifests`, a member ARD did not have. A registry that verified a publisher's
  domain had no interoperable way to say so.
- A search result required only `identifier` in ARD's prose while both of ARD's machine-readable artefacts also
  required `score` and `source`.

ADR-0010's own Example section carries an AIR with `identifier` and `type` and neither `url` nor `data`, which no
version of either specification accepts.

The tension ADR-0010 recorded is real and is not resolved by this decision: a catalog entry carries what the
publisher asserts, and a discovery service synthesizes signals from many sources. What has changed is where that
tension is resolved. ARD's own extension mechanism, the JSON-LD `@context` of §4.1 and the open member list a
catalog entry already has, carries the synthesized signals, so ARD does not need a separate object definition to
hold them.

## Decision
An ARD entry is a subclass of the catalog entry. It remains ARD's own object, defined by this specification, and
every ARD entry is a valid catalog entry at the pinned version. `spec/schemas/ard.cddl` states this by
unwrapping AI Catalog's own `CatalogEntry` rule from a pinned copy rather than restating its members:

```
ard-entry = { ard-entry-local, ~CatalogEntry }
search-result-item = { score: 0..100, source: tstr, ~ard-entry }
result-entry = ard-entry
```

`ard-entry-local` names only what `CatalogEntry` does not: `@context`, `@id`, `capabilities`,
`representativeQueries` and `metadata`. An unwrap admits no duplicate member, required or optional, so this is not a
style choice: a member re-declared beside the unwrap makes the reference tool reject a valid entry.

Four consequences follow and are adopted with it:

1. `identifier` is any absolute URI, and the `urn:air` form of Appendix C is a convention a conformance tool reports
   on rather than a constraint a schema enforces.
2. `displayName` is SHOULD, with the three-step resolution order of §4.2.
3. `version` and `updatedAt` are the catalog entry's members, and §4.6 states the rules a catalog applies to them.
4. The trust envelope is the catalog's: `trustManifests`, an array, each element requiring `contributor`, with §4.5.1
   restated as a binding on that contributor.

`spec/schemas/ard-entry.schema.json` stays authoritative for the ARD entry, as Appendix D.1 says, and mirrors the
pinned grammar member for member; `conformance/tests/test_schema_consistency.py` compares the two files and declares
every remaining difference.

## Alternatives Considered

**Keep the loose coupling and fix the four copies by hand.** The status quo plus a one-time reconciliation. Rejected:
it was already the plan, the copies drifted anyway, and nothing fails when they drift again. The drift is not a
discipline problem but a structural one, since each file is edited for its own reason and no tool reads the others.

**Reference AI Catalog's grammar rather than vendoring it.** RFC 8610 has no import mechanism, so there is nothing to
reference: a CDDL file either contains a rule or it does not. Rejected because it is not expressible.

**Vendor the grammar but keep ARD's own entry rule, with `.within CatalogEntry` as a drift check.** Rejected on
RFC 8610 grounds, measured, and recorded in [ADR-0014](0014-result-is-a-catalog-entry.md): the control operator is
not admitted on a group, and between two map types §3.8.5 leaves the subset check optional, so a restatement could
drift and the grammar would say nothing.

**Adopt the catalog entry for entries but not for results.** Rejected: §5.3.2's requirement set is the thing a
registry and a client have to agree on, and leaving results restated keeps the one place the four copies most
visibly disagreed.

## Consequences
- **One member list, in a pinned file.** A member added to `CatalogEntry` reaches ARD by updating the pin, with no
  edit to `ard.cddl`. A required member added there fails `test_result_requirements_match_catalog_entry` until the
  OpenAPI document follows.
- **The pin is a decision to maintain.** `spec/schemas/ai-catalog.cddl` is AI Catalog `main` at commit `579333fa`,
  under CC BY 4.0, copied with only a header comment added. Updating it is a reviewed change, and a drift between the
  pin and the entry schema fails the suite: the gap from the v0.9 release candidate `19208af2` to this pin changed one
  rule, `Subject`, and changing it moved a requirement the entry schema has to restate by hand.
- **ARD's requirement levels remain ARD's.** Composition sets the member list and what each member is; which members
  an ARD entry must carry, and the discovery terms it adds, are stated in §4.2 and checked in §D.2.
- **Breaking in both directions.** An identifier-only search result, and an entry carrying `identifier` and `type`
  with neither `url` nor `data`, stop conforming (ADR-0014). A consumer that read `entry["displayName"]`
  unconditionally, or parsed every `identifier` as a `urn:air`, has to handle entries that do neither.
- **A member closed on the catalog side is closed in ARD.** `TrustManifest` and the five shapes beneath it are closed
  maps, so a manifest carrying `identity`, or an attestation carrying `mediaType`, is rejected by the grammar.
  Measured with the reference Ruby tool (gem 0.12.14).
- **ADR-0010's framing is superseded, its record is unchanged.** Its Decision section is the direction this one
  completes rather than reverses, and it is left as written, as ADR-0011 §6 left it.
