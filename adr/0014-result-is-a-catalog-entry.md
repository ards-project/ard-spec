# ADR-0014: A Search or List Result Is an AI Catalog Catalog Entry

## Status
Proposed

## Context
ARD states the shape of a result three times: as a CDDL group in [`spec/schemas/ard.cddl`](../spec/schemas/ard.cddl), as
`SearchResultItem` and the `ListResponse` item in [`spec/schemas/ard.openapi.yaml`](../spec/schemas/ard.openapi.yaml),
and as prose in §5.3.2 and §5.3.4. All three were written by hand and they do not agree.

- `ard.cddl` restated the member list: `identifier` required, `displayName`, `type`, `url` and `data` each optional and
  independent, so a result with a `type` and no pointer matched.
- `SearchResultItem` is `allOf: [EntryFields]` with `required: [identifier, score, source]`. `EntryFields` declares no
  `required`, no `oneOf` and `additionalProperties: true`; the `url`-against-`data` `oneOf` lives on `ArdEntry`, which
  the result model does not reference. The same combination therefore validated here too.
- Its `description` said "only `identifier` is required" while the schema also required `score` and `source`, so the
  description was wrong before this change.
- §5.3.2 said "In a response, an entry MUST carry `identifier`; every other term is at the registry's discretion".

[ADR-0010](0010-ard-and-ai-catalog-loose-coupling.md) (Accepted 2026-07-09, the `ai-catalog` working group and R.V.
Guha, [issue 61](https://github.com/ards-project/ard-spec/issues/61)) set the direction this decision follows. Its
Decision section says "Entries returned by ARD are ARD entries, or AI Resources (AIR)", "All `ai-catalog` fields are
used in AIR, with the same meaning", and "So an AIR is the `ai-catalog` entry core plus flat, namespaced extensions.
Nothing else changes."

ADR-0010 is about **entries**, and it does not say what a search or list **result** may omit, which is the question
answered here. The nearer record on results is [ADR-0002](0002-registry-search-pagination.md), whose Decision describes
the response as "returning standard catalog entries wrapped in a `results` array". This decision closes the gap those
two leave rather than reversing either.

Two things in ADR-0010 cut against a strict reading of it. Its title and Summary say "loose coupling" and "at least
for now", and the example AIR in its own Example section carries `identifier` and `type` and neither `url` nor
`data`, so that example does not conform to the requirement adopted here.

This is gap G2 in [issue 117](https://github.com/ards-project/ard-spec/issues/117).

## Decision
A result is an ARD entry, and an ARD entry is an AI Catalog `CatalogEntry` with ARD's own terms beside it. `ard.cddl`
says so by unwrapping rather than by restating members:

```
ard-entry = { ard-entry-local, ~CatalogEntry }
search-result-item = { score: 0..100, source: tstr, ~ard-entry }
result-entry = ard-entry
```

`result-entry` is the `ListResponse` item. The reuse is the point: RFC 8610 §3.7's unwrap operator strips "the type
defined for a name by one layer, exposing the underlying group (for maps and arrays)", so the catalog member list
exists in exactly one file, `spec/schemas/ai-catalog.cddl`, ARD's copy cannot drift from it, and a result's ARD terms
are typed by the same rule that types an entry's.

Reuse also changes what a result MUST carry, because `CatalogEntry` requires `identifier`, `type` and exactly one of
`url` or `data`. The OpenAPI document and §5.3.2 and §5.3.4 now state that requirement; `score` and `source` stay
required on the Search item and absent from the List item.

**`score` and `source` are written before the unwrap in `search-result-item`, and must stay there.** `CatalogEntry`
ends in `* text => any`, which `ard-entry` inherits, and a map entry written after a group whose last entry is a
wildcard is never reached: the wildcard takes the remaining members and, under the PEG semantics of Appendix A, the
match does not back up. With `score` and `source` written after the unwrap, the reference Ruby tool rejects a fully valid result; moving
them ahead of it accepts. The cause is the wildcard and not the unwrap: on two-rule probes, `r = { ~m, z: int }` with
`m = { a: tstr }` accepts, the same shape with `m = { a: tstr, * tstr => any }` rejects, `r = { z: int, ~m }` with that
same `m` accepts, and a plain group reference with no unwrap at all, `m = ( a: tstr, * tstr => any )` in
`r = { m, z: int }`, rejects as well. `conformance/tests/test_cddl.py` pins the order and carries those probes.

Measured with the reference Ruby tool (gem 0.12.14, Ruby 2.6.10) over `ard.cddl` and `ai-catalog.cddl` together, with
`tdate` read as `tstr` for JSON instances:

| Instance | `result-entry` | `search-result-item` (with `score` and `source`) |
| :--- | :--- | :--- |
| `identifier` + `type` + `url` | accepted | accepted |
| `identifier` + `type` + `data` | accepted | accepted |
| `identifier` + `type` + `url` + `displayName` | accepted | accepted |
| `identifier` + `type` + `url` + a namespaced term | accepted | accepted |
| `identifier` + `type` + `url` + `capabilities` as an array | accepted | accepted |
| `identifier` + `type` + `url` + `capabilities` as a string | **rejected** | **rejected** |
| `identifier` alone | **rejected** | **rejected** |
| `identifier` + `type`, no `url` and no `data` | **rejected** | **rejected** |
| `identifier` as a number | **rejected** | **rejected** |
| `tags` as a string | **rejected** | **rejected** |
| `identifier` + `type` + both `url` and `data` | accepted | accepted |
| `score` missing, or `source` missing | not applicable | **rejected** |
| `score` as a string, or `score` 101 | not applicable | **rejected** |

## Alternatives Considered

**A group choice, `( ~CatalogEntry // identifier: tstr )`.** A result would be either a complete catalog entry or a
bare `identifier`. Measured: `identifier` + `type` + `url` accepted, `identifier` alone accepted, `identifier` +
`type` with no pointer rejected, `identifier` as a number rejected. Rejected on two counts. The branch is redundant as
a way to require `identifier`, since `CatalogEntry` already requires it; its actual effect is to permit an
identifier-only result, which is the looser rule this decision declines. It is also order-dependent in a way nothing in
the grammar records: group choices match with PEG semantics, first branch wins and there is no backtracking, so
`( identifier: tstr // ~CatalogEntry )` rejects a complete entry, measured.

**An optional unwrap, `( ? ~CatalogEntry )`.** The gem accepts it and distributes the `?` across the threaded-in
members: `identifier` alone, `identifier` + `type` with no pointer, and even an empty map are all accepted, while
`identifier` as a number is rejected. RFC 8610 does not define this form. Appendix B gives
`grpent = [occur S] [memberkey S] type`, which makes `? ~CatalogEntry` an occurrence indicator on a memberkey-less
type, and Appendix C says of that production: "If the memberkey is not given, the entry can only be used for matching
arrays, not for maps." Rejected as one tool's extension rather than CDDL. The plain unwrap adopted above takes no
occurrence indicator and is the form §3.7 defines for use in a map.

**Keeping the hand-written member list.** The status quo. Rejected because it is the source of the drift described in
Context: three files restating one shape, already disagreeing, with nothing that fails when they diverge again.

**`.within` as a drift check**, keeping a restated member list and asserting it stays inside `CatalogEntry`. Rejected,
and the reason is RFC 8610 rather than the tool, on both halves:

- The form ARD would need is on a group, `result-fields = ( restated .within CatalogEntry )`. Appendix B admits a
  control operator only in `type1 = type2 [S (rangeop / ctlop) S type2]`, and a group is not a `type2`, so this is not
  CDDL. The gem reports exactly that, refusing to compile with "not a type" and naming the group entry.
- Between two map types it does parse: `r = n .within m` compiles and validates, and against the real `CatalogEntry` a
  restated result map rejected an `identifier` + `type` instance with no pointer. It still would not pin anything,
  because §3.8.5 gives `.within` the formal semantics of `.and`, an intersection checked per instance, and leaves the
  subset check optional: "a tool **might** flag an error if type1 allows data items that are not allowed by type2."
  The gem does not. Measured: with `n = { a: tstr, ? q: int }` and `m = { a: tstr }`, where `n` is plainly not a subset
  of `m`, the grammar compiles and `{"a": "x"}` is accepted. A restatement could therefore drift and the grammar would
  say nothing until some instance happened to exercise the difference.

## Consequences
- **Breaking: an identifier-only result stops conforming.** A registry that answers with `identifier` and nothing else,
  which §5.3.2 explicitly permitted, is no longer conformant. The `g2-flat-results` proposal reaches the same break by
  writing the requirement out by hand; this one reaches it through the grammar it reuses.
- **Breaking: `identifier` plus `type` with no `url` and no `data` stops conforming.** That combination is legal today
  in all three files, and a registry reaches it without meaning to: an implementation that caps `url` at a maximum
  length, 2048 characters being a common one, and drops a longer value while always setting `type`, emits exactly
  that shape. Such an implementation needs a `data` fallback, or a longer cap, before it can claim conformance.
- **ADR-0010's own example does not conform.** The AIR in its Example section carries `identifier` and `type` with
  neither `url` nor `data`. ADR-0010 is a record and its body is left unchanged, as ADR-0011 §6 left it; its status
  is superseded by [ADR-0015](0015-ard-entry-is-a-catalog-entry.md), which carries the entry side of this decision.
- **One member list, in a pinned file.** A member added to `CatalogEntry` reaches ARD's results by updating the pin,
  with no edit to `ard.cddl`, and a required member added there fails `test_result_requirements_match_catalog_entry`
  until the OpenAPI document follows.
- **ARD's own terms keep their types on results.** `capabilities`, `representativeQueries` and `metadata` are typed by
  `ard-entry-local`, and a result unwraps `ard-entry`, so a result carrying `capabilities` as a string is rejected.
  Unwrapping `CatalogEntry` directly in the result rules would have left all three as unconstrained extras under
  `CatalogEntry`'s trailing wildcard; unwrapping `ard-entry` is what avoids that, and it is the shape R.V. Guha
  sketched on [PR 124](https://github.com/ards-project/ard-spec/pull/124).
- **The grammar admits both `url` and `data` together; the OpenAPI document does not.** `CatalogEntry`'s
  `* text => any` reopens its own `(url: text // data: any)` choice, so an instance carrying both matches the CDDL.
  Exactly-one is enforced by the `oneOf` with `not` on `SearchResultItem` and the `ListResponse` item, and by §4.3 for
  entries. The same gap already applies to `ard-entry`.
- **The Rust CDDL tool cannot check the result rules.** It rejects every map built with `~`
  ([anweiss/cddl#65](https://github.com/anweiss/cddl/issues/65)), which now covers `search-result-item`,
  `result-entry`, `search-response` and `list-response` as well as `ard-entry` and `ard-manifest`. Those rules are
  checked by the reference Ruby tool only, as `UNWRAP_RULES` in `conformance/tests/test_cddl.py` records.
