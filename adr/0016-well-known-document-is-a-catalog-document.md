# ADR-0016: The Well-Known Document Is a Catalog Document

## Status
Proposed.

## Context
[ADR-0014](0014-result-is-a-catalog-entry.md) and [ADR-0015](0015-ard-entry-is-a-catalog-entry.md) made the ARD
entry and every search result a
[catalog entry](https://github.com/Agent-Card/ai-catalog/blob/579333fa30f843e7573deab9e2b2aa6b1b28f2a2/specification/ai-catalog.md#catalog-entry),
declared once by unwrapping `CatalogEntry` from a pinned copy of AI Catalog's grammar. The container those entries
travel in was the last piece of §5.1 still restating a catalog shape by hand: ARD defined its own document at
`/.well-known/ard.json` whose only required member was `entries`, named `/.well-known/ai-catalog.json` and
`rel="ai-catalog"` as "ARD's predecessor", and told a publisher on that path to move to `ard.json`.

Three facts contradict that framing. AI Catalog is a live v0.9 Release Candidate for v1.0, not a predecessor
(`specification/ai-catalog.md:1-12` at `579333fa`). Its document requires `specVersion` and `entries` and leaves
`host` optional ([Top-Level Structure](https://github.com/Agent-Card/ai-catalog/blob/579333fa30f843e7573deab9e2b2aa6b1b28f2a2/specification/ai-catalog.md#top-level-structure)),
so an ARD manifest carrying only `entries` was not a document a catalog consumer accepts, while every entry inside
it had just become a catalog entry. And `application/ai-catalog+json` is already an ARD media type (§4.2's list),
which an entry uses to point at a nested document, so ARD already required a reader of that media type and defined
nothing about following one.

[Issue 117](https://github.com/ards-project/ard-spec/issues/117) G1 asks for the consequence: ARD's well-known
document is an AI Catalog document, consumers read `/.well-known/ai-catalog.json` and `rel="ai-catalog"`, `ard.json`
becomes an alias or goes away, nested catalog entries are followed under AI Catalog's depth limit, and ingestion
therefore means reading a catalog rather than reading an ARD manifest.

Three constraints bound the decision. Serving a well-known URI is optional for a catalog host (AI Catalog
[ADR-0011](https://github.com/Agent-Card/ai-catalog/blob/main/adr/0011-no-well-known-requirement.md), Accepted
2026-04-02, and
[Location Independence](https://github.com/Agent-Card/ai-catalog/blob/579333fa30f843e7573deab9e2b2aa6b1b28f2a2/specification/ai-catalog.md#location-independence):
a catalog "MAY be served from any URL"), so no requirement ARD places on a consumer reaches a publisher that serves
neither path. ARD published `ard.json` as the path a consumer MUST fetch through v0.91, with `entries` as the
document's only required member, so every publisher that followed §5.1 as written serves that path and some of them
publish no `specVersion`. And publishers are split across the two names today:
[frmoretto's measurement](https://github.com/ards-project/ard-spec/pull/125#issuecomment-7720245993) of 2,837 hosts
on 4 November found 29 serving a document with an `entries` array at `ard.json` and 15 more serving one only at
`ai-catalog.json`, among them github.com, notion.com and att.com, so a consumer that resolves one name misses the
group on the other, whichever name it picks. The same measurement found 24 of the 29 `ard.json` documents carrying
`specVersion`, so requiring the member invalidates the other 5.

## Decision
**The document published under the Well-Known URI mechanism is an `application/ai-catalog+json` document.** It
carries an `entries` array of ARD entries, it SHOULD carry `specVersion`, and it MAY carry `host`. `entries` stays
the only required member of `ArdManifest` in `spec/schemas/ard-entry.schema.json` and of `ard-manifest` in
`spec/schemas/ard.cddl`, `specVersion` and `host` are named by both as optional members, and every other top-level
member stays transport-defined and ignored by ARD. `ard-manifest` restates the member list rather than unwrapping
`AICatalog`, because `entries` is narrowed to `ard-entry`: a member restated over a narrower type on top of an
unwrap makes the reference CDDL tool demand that member twice, which is the same tool behaviour ADR-0015 recorded
for `identifier`.

**`specVersion` is SHOULD and not required,** which is where this decision departs from AI Catalog's own document.
ARD published a document whose only required member was `entries`, so requiring `specVersion` now stops the
documents already published under §5.1 from validating, 5 of the 29 measured above. Publisher resolution mode and
manifest validation report its absence as a warning rather than an error, and a conforming ARD document without it
is not a document an AI Catalog consumer that enforces the member accepts.

**A consumer MUST fetch both `/.well-known/ai-catalog.json` and `/.well-known/ard.json`, and MUST honour both
`rel="ai-catalog"` and `rel="ard"`,** in an HTTP `Link` header
([RFC 8288](https://www.rfc-editor.org/rfc/rfc8288.html)) and in an HTML `<link>` element alike, and takes a `Link`
header, then a `<link>` element, then the well-known paths when it already holds an HTTP response. Entries resolved
at either name are the domain's entries, and neither name is an alias of the other in requirement level. A
publisher adopting the mechanism for the first time SHOULD serve `ai-catalog.json`, the name AI Catalog registers,
and a publisher already on `ard.json` stays discoverable and needs no change.

**Nested entries are followed under AI Catalog's own limit.** An entry whose `type` is
`application/ai-catalog+json` carries a further document of the same shape; a registry following these references
SHOULD impose a maximum nesting depth, 4 levels below the document it started from is RECOMMENDED, a registry that
follows deeper SHOULD document its depth, and a registry SHOULD record the URLs fetched in the current traversal
and refuse one it has already fetched. The number and both rules are AI Catalog's
[Nested Catalog Depth and Circular References](https://github.com/Agent-Card/ai-catalog/blob/579333fa30f843e7573deab9e2b2aa6b1b28f2a2/specification/ai-catalog.md#nested-catalog-depth-and-circular-references)
under Security Considerations (`specification/ai-catalog.md:1962-1972` at `579333fa`), quoted rather than reset:
ARD choosing its own number would make an ARD ingester reject a hierarchy its publisher built to the catalog's
limit, or follow one the catalog's own consumers stop at.

## Alternatives Considered
**(A) Remove `ard.json` and `rel="ard"` from the specification.** Issue 117's wording allows it, and it leaves one
name instead of two. Rejected on cost: ARD named `ard.json` as the MUST path through v0.91, so a publisher that
followed §5.1 serves it and nothing else, and removal makes the 29 publishers measured on that path undiscoverable
through the mechanism with no transition. Keeping the name costs the specification two sentences and costs a
consumer one more fetch per domain.

**(B) Make `ai-catalog.json` the one required path, with `ard.json` a MAY alias.** The primary-and-alias form of
issue 117 G1, and the narrowest reading of "ARD's well-known document is an AI Catalog document". Rejected: a
minimally conformant 1.0 consumer then fetches one path and misses every publisher on the other, which the 4
November measurement puts at 29 hosts, while a publisher that followed §5.1 as written has to add a path to stay
discoverable. A MAY a consumer may decline is not a transition. `ard.json` as the one required path with
`ai-catalog.json` a MAY alias is the same arrangement reversed and fails the same way, against the 15 hosts found
only at `ai-catalog.json`.

**(C) Keep `ard.json` primary and `ai-catalog.json` a MAY, as §5.1 read before this change.** Rejected: it is the
text G1 is raised against, it calls a live release candidate a predecessor, and it leaves a manifest that no
catalog consumer accepts.

**(D) Require `specVersion`, as AI Catalog's own document does.** One member list, with no ARD-specific departure to
maintain, and the shape a catalog consumer validates. Rejected: it invalidates 5 of the 29 documents already
published at `ard.json` and every document a publisher wrote against §5.1 before this revision, for a member ARD
reads nothing from. SHOULD plus a conformance warning reaches the same documents without stopping them validating.
Requiring it is available to a later revision once publishers have followed the SHOULD; the reverse order is not.

An earlier draft on `g1-well-known-equivalence` (`efa464f`) required a consumer to fetch `ard.json` and then
`ai-catalog.json` when the first returned no document. It ordered the two names without saying what the document
is, which is the half this decision keeps from G1.

## Consequences
Every publisher measured on 4 November is reached by a minimally conformant consumer, at either name, with no
change on the publisher's side and no document invalidated. No publisher has to add a path or a member to stay
discoverable through the mechanism.

A consumer makes two well-known requests per domain instead of one, and a domain serving different documents at the
two names delivers the same `identifier` twice. §4.6 already leaves that reconciliation to the consumer, as it does
for a nested document, and publisher resolution mode reports two differing bodies as a warning.

A document that carries no `specVersion` validates and draws a warning, so `ArdManifest` is not the AI Catalog
document shape member for member: ARD accepts a document a catalog consumer enforcing `specVersion` rejects. The
examples and test helpers in this repository carry the member, which is what the SHOULD asks of a new document.

A consumer that implements ARD now implements a catalog reader: it reads an `application/ai-catalog+json` document
at a path the catalog registers, honours the relation the catalog registers, and follows nested documents to the
catalog's depth. What remains ARD's own is the entry's discovery terms (§4.2), the search API (§5.3), and the
constraints conformance checks (§D.2).

Nested documents reach §4.6. A nested document is its own document for the uniqueness rule, and one `identifier`
carried by a nested document and by the document that referenced it names one artifact, which §4.6 already leaves
the registry to reconcile.
