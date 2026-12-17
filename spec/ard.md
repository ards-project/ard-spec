# Agentic Resource Discovery Specification

**Federated Discovery and Search for Agentic Resources**

**Version**: v0.91
**Status**: Proposal
**Date**: August 26, 2026

**Authors**:

- Junjie Bu — Google
- R.V.Guha
- Shaun Smith — Hugging Face
- Jeffrey Damick - Amazon

## 1. Overview

LLMs increasingly rely on external capabilities — MCP tools, A2A agents, skills, and other callable services — to extend their functionality. In this document, we refer to these generically as agentic resources.

The **Agentic Resource Discovery Specification (ARD)** defines how agentic resources are described, discovered, and searched across federated networks.

This version (v0.91) restates the description layer in terms of JSON-LD and namespaces. An entry is a JSON-LD node whose terms come from a default namespace unless it declares otherwise. This is a repositioning, not a redefinition: existing manifests remain valid entries unchanged. What it adds is a `@context` seam, so an entry MAY draw terms from additional namespaces, and those terms become available to discovery without any change to this specification. Which namespaces beyond the default are recognized is left open and expected to grow over time; that evolution does not affect entries written today.

## 2. Motivation

The prevailing model requires users or developers to explicitly "install" or hardcode each agent before use. As the ecosystem scales to thousands or millions of agents, we need a model where LLMs can discover and invoke agents dynamically, similar to how search engines discover web pages.

Agent descriptions tend to be generic, and most LLMs currently select tools by including all descriptions in the context window — which does not scale. ARD addresses this by moving discovery outside the LLM into a dedicated search service, where richer signals (representative queries, publisher identity, compliance metadata, usage patterns) can be leveraged without consuming context window tokens.

Grounding the description layer in JSON-LD extends the same reasoning. A resource is described once, on its own domain; a discovery service indexes the terms it recognizes and preserves the rest; and a publisher can enrich an entry with domain-specific vocabulary without waiting for a revision of this specification.

## 3. Core Design Principles

ARD is guided by the following core design principles to ensure scalability, interoperability, and ease of adoption:

### 3.1 Search-First Discovery

Rather than requiring users or systems to pre-install agents (analogous to the mobile app store paradigm), ARD promotes a model where agents are discovered dynamically through search. Registries maintain a shared, continuously updated index, making capabilities discoverable the moment they are published.

### 3.2 Scalability Beyond Context Windows

Traditional tool selection relies on injecting all descriptions into the LLM's context window, which does not scale. ARD moves the selection problem outside the LLM into a dedicated search service, leveraging information retrieval techniques to scale to thousands or millions of capabilities without consuming context window tokens.

### 3.3 Artifact-Agnostic Envelope

The specification does not define or constrain the internal schema of specific agent types (MCP, A2A, etc.). Instead, it acts as a clean envelope that uses a `type` term (formatted as an RFC 6838 / IANA Media Type) to identify what an artifact is, delegating the definition of artifact-specific metadata to the respective protocol specifications.

The `type` term is an open media-type string: any syntactically valid media type is accepted. For common agentic resources and discovery services, the standard recognized types are:

* `application/mcp-server-card+json` — MCP Server Card
* `application/a2a-agent-card+json` — A2A Agent Card
* `application/agent-card+json` — generic Agent Card
* `application/agent-skills+json` — Agent Skill metadata descriptor (JSON)
* `application/agent-skills+md` — Agent Skill defined in Markdown (or `text/markdown; profile="urn:air:agent-skills"`)
* `application/agent-skills+zip` / `application/agent-skills+gzip` — packaged Agent Skill archive
* `application/agent-plugins+zip` / `application/agent-plugins+gzip` — packaged Agent Plugin archive
* `application/ai-registry+json` (or `application/ai-registry`) — ARD Registry search service (§5.3)
* `application/ai-catalog+json` — nested manifest / catalog of entries

> **[!NOTE] IANA Registration Status**: The types above (such as `application/a2a-agent-card+json`, `application/mcp-server-card+json`, and the `agent-skills` / `agent-plugins` types) are de-facto community standards tracking towards formal registration. Implementers should note that while well-known path directories (like `/.well-known/agent-card.json`) are officially registered permanent entries, full type registrations are pending working group joint submission and the format may change. In the meantime, omit strict verification of these types by intermediaries.

### 3.4 JSON-LD Entries and Namespaces

An entry is a JSON-LD node. Terms written plainly, without a prefix, belong to the default namespace — the same terms a manifest uses today, interpreted the same way. Through the entry's `@context`, a publisher MAY additionally draw terms from other namespaces to describe the resource. A consumer processes the terms it recognizes and preserves the others (§5.3.1). This keeps a single entry model while making the vocabulary open at the edges rather than closed.

### 3.5 Universal Baseline for Federation

To guarantee that any system can participate in discovery regardless of its execution stack, an Agent Registry **MUST** expose a standard HTTP REST search interface. While specialized protocols may be used for execution, discovery requires a universal baseline that any HTTP client can access.

### 3.6 Separation of Concerns

To maintain a clean and implementable standard, the protocol delegates operational details:

* **Authentication is Delegated**: Agent authentication is handled by the specific artifact protocol, not the discovery layer.
* **Discovery is Not Authorization**: Discovery results identify candidate resources, while referrals identify additional registry search endpoints; neither by itself establishes consent or authorization to contact or invoke a discovered resource. Applications evaluate applicable access requirements separately before interacting with a discovered resource.
* **Distribution is Infrastructure**: Mechanisms for physical delivery (OCI, npm, etc.) are left to backend implementation and are not part of the discovery record.

## 4. The ARD Entry

The unit ARD describes, indexes, and returns is the **ARD entry** — the description of a single agentic resource in a form that can be found by search. ARD is defined over ARD entries; the container an entry travels in (a hosted manifest, a web page, an API response) is a transport concern, addressed in §5.

**This specification defines the ARD entry.** An ARD entry, and every result a registry returns for one, is a fully formed [AI Catalog catalog entry](https://github.com/Agent-Card/ai-catalog/blob/579333fa30f843e7573deab9e2b2aa6b1b28f2a2/specification/ai-catalog.md#catalog-entry) that may carry further terms. The further terms are what discovery needs, chiefly `representativeQueries`, which a listing written only to be a listing has no reason to carry.

It follows that **every ARD entry is a well-formed catalog entry, but not every catalog entry is an ARD entry** — a listing that omits the discovery terms remains a perfectly valid catalog entry and is simply not discoverable through ARD. ARD keeps this expectation soft at the schema level: a missing or under-populated `representativeQueries` is flagged by conformance tooling as a warning, not a hard validation failure, so entries emitted by existing tooling still validate (§4.2).

An ARD entry is a subclass of the AI Catalog catalog entry. It carries everything the catalog entry requires, at the version of AI Catalog this specification pins (§D.1), plus ARD's own terms and requirement levels. A change to AI Catalog reaches ARD only when ARD updates that pin. What ARD adds on top of that is its own: the discovery terms, the requirement levels of §4.2, and the constraints §D.2 checks.

Within this specification, "entry" means "ARD entry" unless stated otherwise.

### 4.1 An ARD Entry Is a JSON-LD Node

An entry is a JSON-LD node describing an agentic resource. Its terms acquire meaning through the **ARD base context**, published at `https://agenticresourcediscovery.org/context/v1`, which maps the core terms to IRIs under the default namespace (`https://agenticresourcediscovery.org/ns#`).

A conforming consumer MUST expand an entry with the ARD base context as the initial expansion context (the JSON-LD `expandContext` option). An entry's own `@context`, when present, is applied after the base context: it MAY add or override namespaces but does not remove the base. Under this rule the core terms resolve to their IRIs and namespaced terms (e.g. `okf:taxonomy`) resolve through the prefixes the entry declares.

Carrying `@context` in the entry itself is OPTIONAL. An entry that omits it — including every entry published against the predecessor format — is interpreted by any consumer that applies the base context, and needs no changes. An entry SHOULD include `"@context": "https://agenticresourcediscovery.org/context/v1"` (optionally as the first element of an array whose later elements add local namespaces) when it may be read by generic JSON-LD tooling that has not been told to apply the base context — most importantly when embedded as in-page markup. The consequence is deliberate: an entry with no `@context` is interpretable only by a consumer that knows it is an ARD entry and applies the base context. That is the trade for terse authoring and backward compatibility.

### 4.2 Entry Terms

The default namespace supplies definitions for the terms below; ARD determines which of them an entry is required to carry. An ARD entry MUST carry:

| Term | Requirement | Notes |
| :--- | :--- | :--- |
| identifier | MUST | Discovery handle for the resource, an absolute URI, which SHOULD stay the same across its versions; with `version` it names one entry (§4.6). Appendix C gives the `urn:air:<publisher>:<name>[:<kind>]` form that ARD identifiers follow by convention, where `<name>` has publisher-defined structure and `<kind>` is optional; an identifier in another form is valid and a conformance tool reports the departure (§D.2). The JSON-LD `@id` MAY mirror it. |
| type | MUST | Artifact type as an IANA Media Type (§3.3). |
| url _or_ data | MUST (exactly one) | Value-or-reference (§4.3). |

`displayName` is SHOULD and not MUST, as in the catalog entry an ARD entry subclasses (§4), and an entry that omits a name the catalog form leaves optional is still an entry here.

| Term | Requirement | Notes |
| :--- | :--- | :--- |
| displayName | SHOULD | Human-readable name for the entry. Set it whenever the entry is the only place a human-readable name for the resource can be found, which is the case for an artifact that embeds no canonical name of its own, as a dataset, a model blob or a skill bundle doesn't. A present `displayName` is authoritative for display and a consumer SHOULD render it as given, even where it differs from a name the referenced artifact carries. The conformance tester flags an absent `displayName` as informational on a type whose artifact embeds a name of its own and as a warning on any other type (§D.2). |

A consumer resolves an entry's display name in this order: (1) the entry's `displayName`, when present; (2) the referenced artifact's own canonical name, when it is available in the entry's inline `data` or in an artifact the consumer has already fetched or cached; (3) the `<name>` component of the entry's `identifier`, verbatim, where the identifier is in the form of Appendix C. A consumer SHOULD avoid fetching an artifact automatically for the sole purpose of naming it while rendering a list of entries, and a registry SHOULD resolve the name once at ingestion, alongside the other metadata it derives, and cache the result; a fetch a user or application explicitly asks for is not a fetch on the rendering path.

An ARD entry SHOULD additionally carry `representativeQueries`, and `capabilities` is recommended where it applies; these are the discovery signals, so they are described in full here rather than by reference.

| Term | Requirement | Description |
| :--- | :--- | :--- |
| representativeQueries | SHOULD | Sample natural-language queries a user might issue that this resource can serve — the signal a registry builds its semantic index from. An entry without it cannot be found by search, which is what distinguishes an ARD entry from a bare catalog entry. SHOULD contain 2–5 examples. It is not hard-required: the schema does not reject an entry that omits it or supplies a different count — the conformance tester flags those as warnings (§D.2), so output from existing tooling still validates. |
| capabilities | MAY | Short skill or tool tokens (e.g. `["WeatherTool"]`) enabling fast structured filtering without fetching the full artifact. |

The remaining terms are optional and descriptive.

| Term | Description |
| :--- | :--- |
| description, tags, version, updatedAt, metadata | Descriptive terms. `version` is discussed in §4.6. |
| trustManifests | An array of trust manifests, each attributed to one contributor; discussed in §4.5. ARD requires only `contributor` on a manifest, but registries are expected to inspect and verify each one. |

Terms from any additional namespace declared in the entry's `@context` MAY also appear and become available as filter dimensions (§5.3.1) with no change to this specification.

### 4.3 Value or Reference

An entry's artifact content is delivered by exactly one of two mutually exclusive terms — `url` (a reference to the artifact document) or `data` (the document inline). An entry MUST NOT carry both.

### 4.4 Examples

A plain entry — no `@context`, so its terms resolve to the default namespace:

```json
{
  "identifier": "urn:air:acme.com:server/weather",
  "displayName": "Weather Data Node",
  "type": "application/mcp-server-card+json",
  "url": "https://api.acme.com/mcp/weather.json",
  "capabilities": ["WeatherTool", "ForecastTool"],
  "description": "Enterprise weather MCP server for live telemetry.",
  "representativeQueries": [
    "what is the current wind speed in Chicago",
    "get the 5-day forecast for Seattle"
  ]
}
```

The same entry enriched with terms from an additional namespace via `@context`. Unprefixed terms remain in the default namespace; the prefixed terms (here, a publisher's own extension namespace) become filter dimensions:

```json
{
  "@context": {
    "acme": "https://acme.com/vocab#"
  },
  "identifier": "urn:air:acme.com:server/weather",
  "displayName": "Weather Data Node",
  "type": "application/mcp-server-card+json",
  "url": "https://api.acme.com/mcp/weather.json",
  "capabilities": ["WeatherTool", "ForecastTool"],
  "description": "Enterprise weather MCP server for live telemetry.",
  "representativeQueries": [
    "what is the current wind speed in Chicago",
    "get the 5-day forecast for Seattle"
  ],
  "acme:serviceTier": "enterprise",
  "acme:region": ["us-east", "eu-west"]
}
```

A skill entry from a solo developer, no trust ceremony required:

```json
{
  "identifier": "urn:air:github.com:alice-dev/pptx-creator",
  "displayName": "pptx-creator",
  "type": "application/agent-skills+md",
  "url": "https://github.com/alice-dev/pptx-creator",
  "description": "Create professional PowerPoint presentations following brand guidelines.",
  "representativeQueries": [
    "turn these bullet points into a branded slide deck",
    "make a PowerPoint from this outline"
  ]
}
```

### 4.5 Identity and Trust

Identity binding, compliance attestations, provenance, and cryptographic signatures are carried in the optional `trustManifests` term, an array of trust manifests. Each element groups one contributor's claims about the artifact and MAY carry its own signature. Array order carries no trust or precedence, and a consumer MUST evaluate each element independently; an entry MAY carry more than one manifest from the same contributor. An absent `trustManifests` and an empty array are equivalent. This keeps the entry lightweight for simple use cases while providing a robust hook for enterprise compliance, separate from the artifact's native operational metadata. ARD requires only `contributor` on each manifest, for the binding rule in §4.5.1, and constrains the rest of an element only as the catalog entry an entry is does (§4, §D.1), so a trust manifest issued under any framework — SPIFFE, a DID method, an enterprise PKI — is structurally valid. This is agnosticism about the framework, not indifference to trust: a federated registry is expected to inspect each manifest and verify it according to the framework that manifest declares (§4.5.2). Each manifest's attestations, provenance, and signature are inputs to verification and to trust-aware filtering and ranking — not a black box to be passed through unread.

#### 4.5.1 Contributor Authority Binding

A manifest's `contributor` MUST be an absolute URI [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986) identifying the party to whom that manifest's claims are attributed. A signed manifest's `signature.signer` MUST exactly equal its `contributor`, compared as decoded JSON strings, case-sensitively and without URI normalization.

An element of `trustManifests` whose `contributor` denotes the `<publisher>` domain embedded in the entry's discovery identifier (Appendix C) is the entry's **publisher manifest**. A verifying registry MUST NOT treat a manifest whose `contributor` does not denote that `<publisher>` domain as the entry's publisher manifest. The trust domain aligns with the publisher only when the two are the same domain: both are compared as lowercase ASCII A-labels, so an internationalised domain name is converted before the comparison. A subdomain does not align. This is ARD's defense against namespace squatting: an entry claiming `urn:air:google.com:...` is rejected by a verifying registry unless it carries a publisher manifest that produces a verifiable attestation issued by `google.com`.

Subdomains such as `dev.acme.com`, staging hosts, and vendor-hosted or multi-tenant hosts often run at a lower trust level than `acme.com`, and must not be able to publish under its namespace. A subdomain that is its own trust domain publishes under its own name, as in `urn:air:prod.acme.com:weather`, or is delegated by the publisher at the key, DID, or trust bundle layer. Exact matching also means a verifier needs no Public Suffix List. For example, with the identifier `urn:air:acme.com:weather`, the contributors `spiffe://acme.com/ns/prod/sa/weather` and `did:web:acme.com` align and denote the publisher, while `spiffe://prod.acme.com/ns/prod/sa/weather` and `spiffe://acme.com.evil.example/...` do not.

A verifying registry MUST NOT reject an entry because some other element's `contributor` denotes a party other than the publisher. A third-party manifest attributes its claims to that party and makes no claim on the publisher's namespace; a registry that cannot authenticate it MUST treat its claims as unverified rather than treat the entry as squatted.

**This binding has no anchor when the identifier is not in the form of Appendix C.** The `<publisher>` domain it compares against is a component of that form, and an entry's `identifier` is any absolute URI (§4.2). For an entry whose identifier carries no `<publisher>` component, this specification defines no rule binding a contributor to a publisher: a registry has nothing to compare, every manifest on the entry is governed by the paragraph above, and the entry carries no publisher manifest. A registry that requires a publisher manifest SHOULD state that it accepts only identifiers in the form of Appendix C.

The discovery identifier and the security principal are otherwise decoupled — the former is a stable searchable handle, the latter a dynamic cryptographic credential.

#### 4.5.2 Verification

ARD does not define a signing or verification procedure of its own. The signed payload, its canonicalization, signature processing, and key resolution are defined by the trust framework each manifest declares in its own `trustSchema` (through its `governanceUri` and `verificationMethods`). ARD mandates only the contributor-authority binding of §4.5.1; two implementations verifying the same manifest defer to the same declared framework. A future ARD profile MAY pin a concrete default scheme, but this specification does not. A federated registry SHOULD run the verification each declared framework specifies and MAY use the outcome in filtering, ranking, and admission decisions; a registry that passes an unverified trust manifest through untouched forfeits the trust the federation depends on.

Where a publisher's manifest is identified by a `did:web` contributor, the DID's domain is the `<publisher>` domain of Appendix C and its DID document is the publisher's own profile, so resolving the DID and comparing its domain is both the key resolution step and the binding check of §4.5.1.

Entries in `trustManifests[].attestations` can carry verifiable claims across distinct scopes — including **organizational compliance** (e.g., `SOC2-Type2`, `HIPAA-Audit`), **artifact security scans** (e.g., SARIF analysis of the artifact's content), **build provenance and SBOMs** (e.g., SLSA, in-toto DSSE), **transparency-log receipts** (e.g., SCITT/ANS registrations), and **runtime evaluations**. Consumers and registries should interpret each attestation according to its scope: an organizational compliance attestation applies to the publisher's control environment rather than the safety of a specific artifact, whereas artifact-scoped attestations (such as security scans or build provenance) should identify the evaluated artifact by cryptographic digest inside the referenced attestation document so the claim cannot be reattached to a modified artifact. Note that the `digest` field on the attestation item covers the referenced attestation document itself.

A relevance score returned by Search (§5.3.2) reflects semantic relevance only and MUST NOT be interpreted as a trust, compliance, or safety judgment; trust evaluation is fully decoupled.

### 4.6 Versions

An entry MAY carry `version`, the version of the artifact it describes. The term is the one an entry carries as a catalog entry (§4), and the rules below are the rules a catalog applies to it, so a versioned entry means the same thing read either way. `version` is a string and ARD requires no format, but only versions that are valid [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html) strings are ordered by their value (below). ADR-0012 records where each rule comes from.

**Publishing a version.** Where the artifact an entry describes declares its own release version, a publisher's `version` MUST equal that version, and a mismatch is a publishing error, as the catalog entry requires at the pinned version (§D.1). A registry MAY report a mismatch to the publisher, and resolves the entry's version as below. Where a trust manifest's `subject` carries a `version`, it MUST be present exactly when the entry's `version` is and MUST equal it.

**Uniqueness.** A document listing entries MAY list several with the same `identifier` and different `version` values, one for each version of the artifact. Within one document, the pair (`identifier`, `version`) MUST be unique, and an entry without `version` MUST be the only entry with its `identifier`. The `identifier` SHOULD stay the same across versions. Both members compare as exact strings, so `1.0` and `1.0.0` are two versions.

**Resolving a version.** A registry resolves each entry's version once, at ingestion, and does not fetch the artifact at query time to do it. The resolved version is the entry's `version` if present, otherwise the referenced artifact's own version (for example the `version` of an A2A Agent Card or an MCP Server Card) if the registry has fetched the artifact, and otherwise the entry has no version. When the entry and the artifact both carry a version and the two differ, the entry's `version` is used, and the registry MAY report the mismatch to the publisher. A registry is not required to fetch artifacts, so for an entry without `version` two registries can resolve different versions, and can disagree on a `version` filter and on the order for its `identifier`.

**Latest version.** A registry orders the versions of an `identifier` over every entry it holds for that `identifier`, and the latest within any subset of them, such as the entries satisfying a query's `filter`, is the highest in that order. If every entry the registry holds for that `identifier` has a resolved version that is a valid Semantic Versioning 2.0.0 string, the order is precedence ([SemVer §11](https://semver.org/spec/v2.0.0.html#spec-item-11)), so build metadata is ignored and `2.0.0-rc.1` precedes `2.0.0`. Otherwise the order is `updatedAt`, which decides only if every entry the registry holds for that `identifier` has an `updatedAt` that is an [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339#section-5.6) date-time with a UTC offset (`Z` or `±hh:mm`). Where neither rule decides, for example two versions of equal precedence, an entry without such an `updatedAt`, or two entries with the same instant, the registry chooses one and SHOULD choose the same one on every request. Search and Explore use the latest version unless a query filters on `version` (§5.3.2, §5.3.3), and a `version` filter matches the resolved version; List returns every version (§5.3.4). Which of several entries arriving from different documents is authoritative, when they share one (`identifier`, `version`) or share an `identifier` without a resolved version, is outside this specification; the ordering and selection above apply to every entry the registry holds.

## 5. Discovery

Discovery is what ARD is fundamentally about, and it spans this entire section: how entries are published and ingested (§5.1–5.2), how a client searches the resulting index (the search API, §5.3), and how registries compose across a federation (§5.4). It operates in two layers:

1. **Static Discovery**: A decentralized publishing mechanism where developers and enterprises publish entries as static documents or in-page markup.
2. **Dynamic Discovery**: Active, searchable services (Registries) that index published entries and expose the dynamic search API.

### 5.1 Discovery Mechanisms

Publishers advertise entries via the following mechanisms. Each points a consumer at a source of entries; the entries themselves follow §4 regardless of how they are found.

* **Well-Known URI**: Hosting the domain's entries at `https://{domain}/.well-known/ai-catalog.json`, at `https://{domain}/.well-known/ard.json`, or at both, which a consumer resolves alike (Consumer resolution, below). The document carries an `entries` array of ARD entries (§4) and SHOULD be served as `application/ai-catalog+json`, the requirement level AI Catalog itself gives the media type ([Location Independence](https://github.com/Agent-Card/ai-catalog/blob/579333fa30f843e7573deab9e2b2aa6b1b28f2a2/specification/ai-catalog.md#location-independence)), so a consumer MUST NOT refuse to resolve a well-known document on the ground of its media type when the body parses as a JSON object carrying `entries`; it SHOULD carry `specVersion`, the version of the document format, and it MAY carry `host`, naming the operator. Any other top-level member is transport-defined and ignored by ARD. Its shape is given by the `ArdManifest` definition in the entry schema (Appendix D).
* **In-page markup**: Embedding entry JSON-LD in a web page describing the resource, discoverable by ordinary web crawling.
* **Agentmap Directive**: Adding an entry-source directive in `robots.txt` (e.g. `Agentmap: https://example.com/entries.json`).
* **Link Relation**: Including `<link rel="ai-catalog" href="...">` in the `<head>` of a document, or returning the same relation in an HTTP `Link` header ([RFC 8288](https://www.rfc-editor.org/rfc/rfc8288.html)), as in `Link: <https://example.com/entries.json>; rel="ai-catalog"`. The relation `ard` carries the same meaning in both places and a consumer honours it alike (Consumer resolution, below).
* **DNS**: Publishing Service Binding records that point to either a static entry source (e.g. `_entries._agents.example.com`) or a dynamic Agent Registry search endpoint (e.g. `_search._agents.example.com`).

**Consumer resolution (normative).** The document a domain publishes under the Well-Known URI mechanism is an `application/ai-catalog+json` document, and resolving a domain's entries means reading that document's `entries` as ARD entries (§4). A consumer MUST fetch both `/.well-known/ai-catalog.json` and `/.well-known/ard.json`, and MUST honour both `rel="ai-catalog"` and `rel="ard"`, in an HTTP `Link` header and in an HTML `<link>` element alike. Entries resolved at either name are the domain's entries, and neither name is an alias of the other in requirement level: a consumer that resolves only one of the two misses the publishers that serve only the other. Many publishers serve the same document at both paths, so the same `identifier` resolved at both names one artifact, which §4.6 leaves the consumer to reconcile as it does a nested document (§5.2). A consumer resolving entries from an HTTP response it already holds takes the response's `Link` header first, then a `<link>` element when the response is an HTML document, then the well-known paths. Serving a well-known path is OPTIONAL for a publisher, so a consumer MUST NOT read the absence of both paths and both relations as the domain publishing no entries; the other mechanisms above remain.

**Canonicalisation (normative).** A publisher MUST produce a well-known document that is valid input to the JSON Canonicalization Scheme ([RFC 8785](https://www.rfc-editor.org/rfc/rfc8785.html)), including every nested value, whether or not the document carries a signature. A document carrying a duplicate member name, a string that is not valid Unicode, or a number JCS cannot serialise is not valid input, and a consumer MAY reject it. A publisher need not serialise the document in canonical form, and a consumer that accepts a document carrying a duplicate member name retains only the last occurrence of that name. This is the requirement the catalog document carries at the version this specification pins (§D.1), stated here so that it holds for an ARD document whatever that pin becomes. It governs the document, and not the signed payload of a trust manifest, whose canonicalisation the framework each manifest declares defines (§4.5.2).

**Publishing (informative).** A publisher adopting the mechanism for the first time SHOULD serve `/.well-known/ai-catalog.json` and emit `rel="ai-catalog"`, the name AI Catalog registers. A publisher already serving `/.well-known/ard.json`, or already emitting `rel="ard"`, stays discoverable and needs no change, because every conformant consumer resolves that path and that relation too; so does a publisher serving the same document at both paths or emitting both relations. `specVersion` is SHOULD and not required (§D.1), so a document published against an earlier revision of this specification keeps validating, and a conformance tool reports its absence as a warning. ADR-0016 records where each rule above comes from, and why both names are resolved rather than one of them demoted.

### 5.2 Ingestion Pipelines

Agent Registry instances populate their indexes through ingestion pipelines:

* **Web Ingestion (Required)**: Crawling entry sources — hosted manifests and in-page markup — from discovered URIs. All ARD implementations MUST support this.
* **Additional Pipelines (Optional)**: Registries may support scanning git repositories, npm registries, or OCI registries as indicated by their configuration.

**Nested entry sources (normative).** An entry whose `type` is `application/ai-catalog+json` carries, in `url` or in `data`, a further document of the shape §5.1 gives, and ingesting that entry means reading that document's `entries` as ARD entries (§4). A registry that follows these references SHOULD impose a maximum nesting depth, and 4 levels below the document it started from is RECOMMENDED; a registry that follows deeper SHOULD document the depth it follows. A depth limit does not by itself stop a cycle, so a registry SHOULD record the URLs it has fetched in the current traversal and refuse one it has already fetched. A nested document is its own document for §4.6, so the uniqueness rule applies within each one, and the same `identifier` carried by a nested document and by the document that referenced it names one artifact, which §4.6 leaves the registry to reconcile. A registry that stops following, whether at the depth limit or at a URL it has already fetched, MAY report that it stopped in what it returns. This specification defines no mechanism for reporting it, and a normative one is out of scope for this revision.

### 5.3 The Search API

The search API is the dynamic half of discovery. An Agent Registry **MUST** expose a standard HTTP REST search interface to guarantee universal federation. The operational base URL for these endpoints is discovered dynamically by identifying entries whose `type` is `application/ai-registry+json`. The `url` of such a well-known entry is the registry's **base URL**, and a client appends the endpoint path (for example `/search`). The `url` of a `RegistryReferral` in a search response's `referrals[]` is instead the referred registry's **search endpoint**, already complete, and a client MUST NOT append `/search` to it.

#### 5.3.1 The Query Model

The `POST /search` and `POST /explore` endpoints accept a common `query` object with three members: `@context`, `text`, and `filter`. Each endpoint defines its own additional parameters alongside `query` (see §5.3.2 and §5.3.3) and its own presence requirements for `text` and `filter`.

```json
{
  "query": {
    "@context": { "okf": "https://openknowledgeformat.org/ns#" },
    "text": "find me a flight booking agent",
    "filter": {
      "type": ["application/a2a-agent-card+json"],
      "tags": ["finance"],
      "okf:taxonomy": ["us-gaap"],
      "$.trustManifests[*].attestations[*].type": ["SOC2-Type2"]
    }
  }
}
```

| Field | Type | Description |
| :--- | :--- | :--- |
| @context | Object/String | Optional. Binds the prefixes used in `filter` keys, exactly as an entry's `@context` binds the terms it carries. Layered on the ARD base context (§4.1); absent, only the base context applies. |
| text | String | Natural-language description of the need. Narrows the result set by semantic relevance. |
| filter | Object | Structured constraints. A key is a term name, the derived key `publisher`, or a JSONPath query; values are arrays (a bare scalar is accepted as a single-element array). |

`text` and `filter` compose: an entry is in the matched set if it satisfies the relevance criteria for `text` (when present) AND every constraint in `filter` (when present).

**Term resolution.** A filter key that names a term is resolved to its IRI through the query's effective context — the ARD base context plus the query's `@context` — and matched against entries by that IRI, not by the literal key string. This is what makes namespaced filtering work across publishers: a client filtering on `okf:taxonomy` matches any entry whose author bound the same namespace, regardless of the prefix that author chose (`okf:`, `openknowledge:`, …), because both sides resolve to the same IRI. Core terms (`type`, `tags`, `capabilities`, `version`, …) resolve through the base context and need no `@context`.

**Filter keys.** A filter key takes one of three forms, told apart by its first character. A key beginning with the root identifier `$` is a **path key**: a JSONPath query, [RFC 9535](https://www.rfc-editor.org/rfc/rfc9535), evaluated against the entry. A key that is one of the reserved names a registry derives rather than reads, of which this specification defines one, `publisher`, is a **derived key**. Any other key is a **term key**, resolved to its IRI as above.

**Path keys.** A path key MUST be a well-formed and valid JSONPath query as RFC 9535 defines, and MUST carry at least one segment; the bare root identifier is not a filter key. A registry evaluates it with the entry as the query argument and obtains a nodelist, and the constraint matches the entry when any node of that nodelist equals any of the constraint's values, compared as JSON values per RFC 9535 Section 2.3.5.2.2. A node whose value is an array or an object equals no string constraint value. So `$.trustManifests[*].attestations[*].type` matches an entry carrying any manifest carrying any attestation of that type, and the wildcard selectors say where the walk happens instead of leaving it to the shape of the value.

**A path key's first segment names a term.** The name selector of a path key's first segment is resolved to its IRI through the query's effective context, exactly as a term key is, and a registry reads the member the entry carries for that IRI. Later segments are literal JSON on the raw member, because ARD does not expand `trustManifests`, `metadata`, or inline `data` into the JSON-LD graph (§4.1). Not expanding a member is a statement about the graph, not about inspection: registries verify `trustManifests` per §4.5.2. A term whose name is not a `member-name-shorthand` under RFC 9535 Section 2.5.1.1, which is every prefixed term and every term carrying `-` or `.`, can only be written as a bracketed name selector, so `$['okf:taxonomy'][*]` rather than `$.okf:taxonomy`. A path key whose first segment carries anything other than a single name selector names no term, and a registry MAY reject it with a 400 error.

**The ARD Filter Path Profile.** A registry that has to answer an arbitrary JSONPath query is a different proposition from one that has to answer a fixed set of shapes, so ARD requires a named subset of the query language rather than all of it. A path key is in the **ARD Filter Path Profile** when it is built from the root identifier and child segments only, each segment carries exactly one selector, and every selector is a name selector or a wildcard selector. A conforming registry MUST support every path key in the profile, on every term it indexes. A registry MAY reject a path key outside the profile with a 400 error: descendant segments, filter selectors, index selectors, array slice selectors, a segment carrying more than one selector, and the function extensions of RFC 9535 Section 2.4 are all outside it. A registry that does accept one of those MUST evaluate it as RFC 9535 defines and MUST NOT give it a local meaning.

The profile falls where it does because a key built from name and wildcard selectors describes a static path through an entry, which a registry can index before any query arrives, and the existential match above falls out of that index. A filter selector is a predicate over entry content that has to be evaluated per entry, it carries RFC 9535's comparison type system and its `match()` and `search()` function extensions with it, and it is the attack surface RFC 9535 Section 4.1 names, along with the descendant segment. An index selector and an array slice selector are outside the profile because no array an ARD entry carries is ordered: the order of `trustManifests` carries no trust or precedence (§4.5), and `tags`, `capabilities`, and `representativeQueries` are sets, so `$.trustManifests[0].contributor` constrains a position that means nothing.

**Two keys under one array.** Each filter key is evaluated as its own query over its own nodelist, so a registry MUST NOT require that two path keys selecting through the same array be satisfied by the same element: `{"$.trustManifests[*].contributor": ["did:web:acme.com"], "$.trustManifests[*].attestations[*].type": ["SOC2-Type2"]}` matches an entry where one contributor supplies the attribution and another supplies the attestation. A client that requires both claims from one contributor evaluates the manifests itself (§4.5), or sends the filter selector `$.trustManifests[?@.contributor=='did:web:acme.com'].attestations[*].type`, which a registry MAY reject under the profile above.

**Filter Semantics**: When the value at a resolved term key or derived key is an array, a constraint matches if any element satisfies it; a path key is governed by the nodelist rule above. Within a single key, values are combined with OR; across keys, with AND.

**Extensibility**: Any term an entry carries MAY be used as a filter key with no specification change: core terms, path keys into non-expanded members, and any namespaced term the query binds in `@context`. A registry that indexes a term makes it filterable.

The `publisher` filter key is a derived key: a registry computes it from the `<publisher>` segment of an entry's URN identifier (Appendix C) rather than reading it from the entry, so it is not a path key and has no path form. It does not match a `publisher` member an entry carries: that member may name a party other than the URN publisher domain, and a filter on `publisher` matches the URN segment only. A client constraining the member sends the path key `$.publisher.identifier`.

**Registry Support**: Registries SHOULD support filtering on common standard terms; support for `metadata.*` and other extension terms is registry-defined. A registry MAY reject a filter that references an unsupported term path with a 400 error.

#### 5.3.2 Search (POST /search)

Accepts a `query` (§5.3.1) and returns entries ranked by relevance. For Search, `text` is required; `filter` is optional.

**Request Schema:**

```json
{
  "query": {
    "text": "find me a flight booking agent",
    "filter": {
      "type": ["application/a2a-agent-card+json"]
    }
  },
  "federation": "referrals",
  "pageSize": 5
}
```

In addition to the `query` object (§5.3.1), Search accepts:

| Field | Type | Description |
| :--- | :--- | :--- |
| federation | String | Optional. auto (default), referrals, or none. |
| pageSize | Integer | Optional (root-level). Max results to return per page (default: 10, max: 100). |
| pageToken | String | Optional (root-level). Pagination token to retrieve the next page. |

**Response Schema:**

The response returns entries with additional relevance scores, plus optional referrals. The `score` parameter denotes semantic relevance ranking (0–100) computed by the search registry, indicating how well the entry satisfies the natural language query. It is strictly an informational relevance metric and MUST NOT be interpreted by orchestrators as a cryptographic trust, compliance, or safety rating. Trust evaluation is fully decoupled and handled independently via the trust manifest (§4.5).

Each result is an entry (§4.2) with ARD's `score` and `source` beside its terms, so a result MUST carry `identifier`, `type` and exactly one of `url` or `data`, and MUST carry `version` and `updatedAt` as described under **Versions** below. Beyond those, a registry returns what is useful for selecting among results and MAY omit the rest — `representativeQueries` in particular serve indexing rather than presentation and are normally omitted. A result is therefore not necessarily a complete ARD entry (§4.2); its `identifier`, together with the entry's own `version` when the entry has one (§4.6), names the authoritative one. A result's `version` is the resolved version and can come from the artifact, so a client looking for the published entry looks up (`identifier`, `version`) and, when the source has no such entry, the entry with that `identifier` and no `version`. Note that `url`, where present, addresses the artifact (an Agent Card, Server Card, and so on) — not the ARD entry that describes it. A normative operation for retrieving a complete entry by `identifier` and `version` is out of scope for this draft; a client that needs the full entry obtains it from the source that published it.

**Versions.** Unless `filter` has a `version` key, the registry applies `filter`, keeps only the latest version (§4.6) of each identifier among the entries that satisfy it, and only then applies `text` and relevance. An earlier version is not returned because it matches `text` better, and it is returned when it's the latest version that satisfies `filter`: under `"type": ["application/mcp-server-card+json"]`, an identifier whose `2.0.0` entry is an A2A card and whose `1.4.2` entry is an MCP card returns the `1.4.2` entry. When `filter` has a `version` key, it matches the resolved version and every entry satisfying the filter is in the matched set, so `"version": ["2.0.0", "1.4.2"]` can return both versions of one identifier. When several entries share one (`identifier`, `version`), for example the same entry ingested from two documents, the matched set holds one of them, chosen as §4.6 does for versions it can't order. A result for an entry with a resolved version MUST carry it in `version`, and MUST carry `updatedAt` when the entry has one, so a merging registry can order the results it receives. In `auto` federation (§5.4), unless `filter` has a `version` key, the merging registry runs the §4.6 selection over its own selected results together with the results it received, choosing between Semantic Versioning precedence and `updatedAt` from that combined set, so an identifier appears once in a merged response even when upstream registries return different versions of it. Its order can differ from an upstream's, since an upstream that holds a non-SemVer version orders by `updatedAt` while the results it returns may all be SemVer, and an upstream's later version that fell below that upstream's relevance cutoff, or sat on a page the merger didn't fetch, is not considered, so a merged response can return an earlier version than the latest an upstream holds. When `filter` has a `version` key, the merging registry keeps every result that satisfies it, and one result for each (`identifier`, `version`), choosing as §4.6 does when two can't be ordered.

```json
{
  "results": [
    {
      "identifier": "urn:air:acme.com:agent/assistant",
      "displayName": "Corporate Assistant (A2A)",
      "type": "application/a2a-agent-card+json",
      "url": "https://api.acme.com/agents/assistant.json",
      "score": 95,
      "source": "https://registry.acme.com/api/v1/"
    },
    {
      "identifier": "urn:air:example.com:weather-server",
      "displayName": "Global Weather Service",
      "type": "application/mcp-server-card+json",
      "url": "https://weather.example.com/mcp",
      "capabilities": ["WeatherTool"],
      "score": 88,
      "source": "https://finder.external.org/api/"
    }
  ],
  "referrals": [
    {
      "identifier": "urn:air:nlweb.ai:registry/public",
      "displayName": "Public Agent Finder",
      "type": "application/ai-registry+json",
      "url": "https://finder.nlweb.ai/search"
    }
  ],
  "pageToken": "eyJwYWdlIjogMn0="
}
```

##### 5.3.2.1 Query Processing and Resolution (Informative)

While this specification mandates the REST interface for interoperability, implementations may employ advanced techniques to resolve natural language queries to specific agent endpoints. An example flow, drawing from research on Agent Naming Services (ANS) and Federated Registries, involves the following steps:

1. **Semantic Translation & Embedding**:
   * **LLM Query Interpretation**: The Registry uses an LLM to extract specific multi-dimensional requirements from the natural language `text` field, translating it into structured capability attributes (e.g. domain: travel, skill: flight_booking, constraints: meal_preference).
   * **Vector Embeddings**: The Registry may also convert the query description into a dense vector embedding to understand semantic meaning (e.g. matching "foreign exchange" to "forex" or "international money transfer").
2. **Global Discovery via Federated Routing**:
   * Advanced implementations may execute this query against a federated network. For example, using semantic attributes or embedding vectors to perform a search across a Distributed Hash Table (DHT) (e.g. an extended IPFS Kademlia DHT) or by leveraging DNS-AID to discover authoritative registries for specific domains.
   * This maps the semantic capabilities to cryptographic digests or endpoints of agents that possess those skills across the federated network.

#### 5.3.3 Explore (POST /explore) — Optional

Accepts a `query` (§5.3.1) and returns an aggregation over the matched set rather than ranked entries. Explore lets clients introspect a registry — for example, "which artifact types are available?" — and obtain facet breakdowns narrowed by the same `text` and `filter` as Search. For Explore, `text` and `filter` are both optional; when both are absent, the aggregation covers the entire registry.

**Request Schema:**

```json
{
  "query": {
    "text": "currency conversion",
    "filter": {
      "$.trustManifests[*].attestations[*].type": ["SOC2-Type2"]
    }
  },
  "resultType": {
    "facets": [
      { "field": "type" },
      { "field": "publisher", "limit": 50 }
    ]
  }
}
```

In addition to the `query` object (§5.3.1), Explore accepts:

| Field | Type | Description |
| :--- | :--- | :--- |
| resultType | Object | Required. The shape of result to compute. The only defined shape is facets (below); future shapes such as counts or sample extend this field without protocol changes. |

Each element of `resultType.facets`:

| Field | Type | Description |
| :--- | :--- | :--- |
| field | String | Required. Term path to aggregate (same syntax as filter keys, §5.3.1). |
| limit | Integer | Optional. Maximum number of buckets returned. Default: 20. |
| minCount | Integer | Optional. Suppress buckets with counts below this threshold. |

**Response Schema:**

```json
{
  "resultType": "facets",
  "facets": {
    "type": {
      "buckets": [
        { "value": "application/mcp-server-card+json", "count": 1247 },
        { "value": "application/a2a-agent-card+json", "count": 389 }
      ],
      "otherCount": 23
    },
    "publisher": {
      "buckets": [
        { "value": "acme.com", "count": 412 }
      ]
    }
  }
}
```

Each bucket carries `value` and SHOULD carry `count` (the number of matching entries; a registry MAY omit it where counts cannot be computed efficiently). `otherCount` reports the number of matching entries in buckets beyond `limit`.

Facets are computed over the full matched set, not a single page. The matched set is Search's, including its version selection (§5.3.2), so a facet counts each identifier once unless `filter` has a `version` key. A bucket's `count` can therefore be lower than the number of results Search returns when `filter` adds that bucket's value: an identifier whose `2.0.0` entry is an A2A card and whose `1.4.2` entry is an MCP card adds nothing to the MCP bucket without a `type` filter, and Search under `"type": ["application/mcp-server-card+json"]` returns the `1.4.2` entry. For semantic text queries, the registry applies a relevance cutoff: entries whose relevance falls below the cutoff are excluded from the matched set. The cutoff is registry-defined, but within a single registry the same cutoff governs both Search results and Explore facets. The cutoff and the relevance score (§5.3.2) reflect relevance only and MUST NOT be interpreted as a trust, compliance, or safety judgment.

Explore does not federate; it is scoped to the registry queried. Federated discovery is the role of Search (§5.3.2), via its federation modes (§5.4). A registry that does not implement Explore returns a `501 Not Implemented` HTTP status code.

#### 5.3.4 List (GET /agents) — Optional

Deterministic browsing, designed for developer portals. Highly cacheable, relies on strict database filtering, and does not support relevance-based sorting.

Each item in `items` is an entry (§4.2), so it MUST carry `identifier`, `type` and exactly one of `url` or `data`, and MAY carry any other entry term, as a Search result does (§5.3.2).

List does not select a latest version: it returns one item for each resolved (`identifier`, `version`) the registry holds, and `total` counts each version. When several entries share one pair, for example the same entry ingested from two documents, the registry returns one of them, choosing as §4.6 does for versions it can't order. An item for an entry with a resolved version MUST carry it in `version`, so items sharing an `identifier` can be told apart. A client that wants one version filters on `version`.

**Parameters:**

| Parameter | Type | Description |
| :--- | :--- | :--- |
| filter | String | EBNF filter expression. |
| orderBy | String | Sorting fields (e.g. name, created_at DESC). |
| pageSize | Integer | Max results (default: 20, max: 100). |
| pageToken | String | Pagination token. |

#### 5.3.5 Protocol Wrappers (Optional)

While the REST API is mandated as the floor for interoperability, a Registry **MAY** additionally expose its search capability natively via an MCP Tool or an A2A Skill to preserve native orchestrator flows.

The return response from these protocol-specific wrappers **MUST** follow the same entry model as defined in this specification. However, the request format for these wrappers may differ slightly to accommodate protocol-specific conventions and is pending further definition.

### 5.4 Federation

Because the REST API is mandated, Registry-to-Registry routing (federation) becomes a simple HTTP operation. The client controls federation through the federation query parameter:

* **auto**: The Registry queries upstream registries automatically, merges their results with its own, and returns a unified response. The client gets a single merged result set.
* **referrals**: The Registry returns its results plus entries for other Registries the client may query. The client decides which to follow.
* **none**: The Registry searches only its own index.

This gives the client full control over the federation topology without requiring complex protocol translation layers.

#### Example: Referrals Mode

**Request:**

```json
{
  "query": {
    "text": "find me a flight booking agent"
  },
  "federation": "referrals"
}
```

**Response:**

```json
{
  "results": [
    {
      "identifier": "urn:air:acme.com:agent/expense",
      "displayName": "Corporate Expenses",
      "type": "application/a2a-agent-card+json",
      "url": "https://internal.corp/agents/expense.json",
      "score": 97,
      "source": "https://finder.internal.corp"
    }
  ],
  "referrals": [
    {
      "identifier": "urn:air:nlweb.ai:registry/public",
      "displayName": "Public Agent Finder",
      "type": "application/ai-registry+json",
      "url": "https://finder.nlweb.ai/search"
    },
    {
      "identifier": "urn:air:example.com:registry/travel",
      "displayName": "Travel Agent Finder",
      "type": "application/ai-registry+json",
      "url": "https://travel.finder.example/search"
    }
  ]
}
```

### 5.5 Observability (Informative)

Implementations can correlate discovery, federation, consumer-side trust verification, resource selection, policy decisions, and native-protocol handoff using distributed tracing. This subsection is non-normative: tracing is optional and introduces no ARD conformance requirements or changes to entry schemas or Registry API bodies.

For Registry HTTP operations (`POST /search`, `POST /explore`, and `GET /agents`), implementations are encouraged to use [W3C Trace Context](https://www.w3.org/TR/trace-context/) headers (`traceparent` and, where appropriate, `tracestate`). Client and Registry spans can correlate a discovery request with the Registry work it triggers. In automatic federation, a Registry can propagate context on outbound upstream requests; in referrals mode, a client can correlate the referral it follows with the subsequent Registry request.

Federated registries are trust boundaries. Implementations should validate inbound trace context, apply local acceptance and sampling policies, and avoid blindly trusting caller-supplied trace identifiers or sampling flags. Before forwarding context to an external registry or resource, they should filter or omit internal `tracestate` and caller metadata, including baggage. Telemetry collection and export should also minimize sensitive data: queries, credentials, trust-evidence contents, and resource URLs or identifiers may expose private information. The W3C Trace Context specification's security and privacy guidance applies at each boundary.

On the consumer side, telemetry can correlate the discovery result and its contributing Registry with trust-evidence verification, selection or rejection, and any policy or authorization decision before native-protocol invocation. These stages should remain distinguishable: discovery is not authorization, provider acceptance is not a verified outcome, and a rejected candidate should have decision telemetry without a downstream invocation. Trace correlation records that a decision occurred; it does not establish that the decision was valid or that the resource is trustworthy.

For native-protocol handoff, implementations can continue context when discovery and invocation happen inline and the selected protocol supports propagation. When discovery results are cached and invoked later, or work crosses an independent execution boundary, an [OpenTelemetry span link](https://opentelemetry.io/docs/concepts/signals/traces/#span-links) can correlate the invocation with the earlier discovery context. Propagation follows the native protocol's supported mechanisms and local trust policy; where context cannot be propagated, local correlation can identify the handoff boundary without modifying the discovered artifact.

Trace context is operational metadata, not ARD entry data, a `trustManifests` claim, an authorization grant, or an input to relevance `score`. For concrete span names and attributes, implementations should consult applicable [OpenTelemetry semantic conventions](https://opentelemetry.io/docs/specs/semconv/) and AAIF semantic-convention work as it becomes available, rather than treating this subsection as a new ARD telemetry schema.

## 6. Integration Example

A user asks an orchestrator: "Book me a flight to Tokyo and file the travel expense report."

1. The orchestrator queries the enterprise Agent Registry with federation: "referrals".
2. The Registry returns an internal expense agent, plus referrals to other Registries.
3. The orchestrator follows a referral to a public Agent Registry and queries it for flight booking agents.
4. The orchestrator now has both capabilities and can proceed to invoke them using their respective protocols (e.g. A2A for booking, MCP for expense filing).

---

## Appendix A: Filter Expression Syntax

The filter parameter in the List API (GET /agents) uses a simple EBNF-like format for structured constraints.

| Filter Field | Type | Description |
| :--- | :--- | :--- |
| displayName | String | Case-insensitive name filter. |
| type | String | Comma-separated media types (OR logic). |
| publisherId | String | Comma-separated publisher IDs (OR logic). |
| createdAfter | String | ISO 8601 timestamp. |
| updatedAfter | String | ISO 8601 timestamp. |

Logical AND is used across different parameters; OR is used within a single parameter with multiple values (comma-separated).

## Appendix B: Standard Error Codes

| HTTP Code | Error Code | Description |
| :--- | :--- | :--- |
| 400 | INVALID_ARGUMENT | Malformed query or invalid filter syntax. |
| 401 | UNAUTHENTICATED | Invalid or missing credentials. |
| 404 | NOT_FOUND | Non-existent agent or registry. |
| 429 | RATE_LIMIT_EXCEEDED | Too many requests. |
| 500 | INTERNAL_ERROR | Internal server failure. |

## Appendix C: Agent Naming URN Format {#appendix-c:-agent-naming-urn-format}

An entry's `identifier` is an absolute URI (§4.2). ARD identifiers follow the `urn:air` form by convention, and a publisher that wants its identifier preserved when the resource is listed elsewhere SHOULD use it (ADR-0011):

```text
urn:air:<publisher>:<name>[:<kind>]
```

- `<publisher>` is the fully qualified domain name of the publisher, and is everything between `urn:air:` and the next colon.
- `<name>` is the stable logical name the publisher assigns. Its internal structure is the publisher's: a publisher MAY use `/` or `.` to organize names, as in `urn:air:example.com:finance/trading/trader`.
- `<kind>` is an OPTIONAL single-component suffix describing the conceptual kind of resource, assigned by the publisher. This specification defines no vocabulary of kinds; an entry's `type` continues to say how to process it.

Colons separate only these three components, and neither `<name>` nor `<kind>` contains a literal colon. Both are otherwise drawn from the characters RFC 8141 permits in a namespace-specific string. `urn:air:example.com:weather-server`, `urn:air:example.com:engineering/code-review` and `urn:air:example.com:engineering/code-review:skill` are all in this form; the last two are different identifiers.

An identifier that departs from this form is structurally valid: neither `ard-entry.schema.json` nor `ard.cddl` (§D.1) constrains `identifier` beyond requiring a string, so a publisher using an `https:` URI or another URN namespace produces a conformant entry. What it gives up is everything the form buys below, chiefly the authority anchor of item 3, which §4.5.1 reads the publisher domain from. The conformance tool reports a departure as a warning (§D.2).

Identifiers are compared as complete strings, case-sensitively and without normalization, kind included, so a registry MUST NOT strip or ignore `<kind>` when matching, deduplicating or filtering on `identifier`. This comparison is stricter than RFC 8141 §3.1 equivalence, which ignores the case of `urn` and the NID and of percent-encoding hex digits; a registry MUST NOT substitute a generic URN equivalence function. So that one resource has one spelling, a publisher writes `urn:air:` in lowercase, SHOULD write `<publisher>` in lowercase, and writes percent-encodings with uppercase hex digits. A registry incorporating an entry under a publisher-authorized `urn:air` identifier MUST preserve it exactly.

An identifier written to the grammar ADR-0007 described, `urn:air:<publisher>:[<namespace>:]<agent-name>`, reads differently under this one. `urn:air:acme.com:finance:trader` is name `finance` and kind `trader`, and an identifier with more than three components after `urn:air:` is invalid. A publisher that used colon-separated namespaces SHOULD move the namespace into the name, as `urn:air:acme.com:finance/trader`.

Following this form, rather than using an arbitrary URI, provides fundamental architectural benefits for federated discovery:

1. **Nomenclature Stability (Immutable Noun vs. Mutable Location)**: Arbitrary URIs, particularly HTTP URLs, conflate the logical identity of a capability with its physical network location. The `urn:air:` identifier acts as an abstract, permanent contract; physical distribution and transport bindings are decoupled into the `url` or `data` term, allowing infrastructure to evolve without breaking client discovery, indexing, or orchestration code.
2. **Strict Separation of Concerns**: Federated registries require a stable primary key to index capabilities; zero-trust runtimes require dynamic cryptographic tokens (SPIFFE IDs, DIDs, X.509 certificates) to authenticate workloads. The `urn:air:` form cleanly decouples the searchable discovery handle from the security principal, allowing the discovery index and the security mesh to operate independently.
3. **Decentralized Trust and Authority Binding**: A `<publisher>` that is a valid FQDN establishes a verifiable authority anchor. Registries extract the domain and cross-reference it with the `contributor` of each trust manifest the entry carries (§4.5.1); a workload that cannot produce a valid attestation issued by that domain is rejected, without a centralized naming committee.
4. **Search and Discovery Ergonomics (The @ Resolution Pattern)**: The fixed component boundaries let registries parse the publisher and the name deterministically (e.g. `Assistant@Acme`), enabling high-performance semantic filtering, aggregation, and conflict resolution (e.g. displaying `Assistant` with a verified `Acme` shield). When a display name is derived from the identifier, it is the entire `<name>`, taken verbatim without interpreting its internal structure (§4.2, step 3).
5. **Cross-Network Uniqueness and Federation Scalability**: Domain-anchored URNs guarantee global uniqueness across federated registries without centralized registration, because domain names are already globally unique via the DNS root — eliminating collision risks when merging catalogs in auto or referrals federation modes.

The JSON-LD `@id` of an entry MAY be set to the same identifier (or to an IRI that resolves to the resource); when both are present they MUST denote the same resource.

## Appendix D: Formal Schema Definitions

To support automated validation, testing, and machine-readable compliance checking, this specification defines its own entry schema.

### D.1 The ARD Entry Schema

The ARD entry — its required terms, the value-or-reference rule, and the `trustManifests` envelope — is formally defined in JSON Schema (Draft 2020-12). That schema is authoritative for the ARD entry. The grammar below states the same entry as the catalog entry's member list plus the terms of §4.2, by unwrapping the catalog entry's own rule from a pinned copy, so the members the two specifications share are declared once (ADR-0015). Where the JSON Schema and the grammar disagree, `conformance/tests/test_schema_consistency.py` names the difference and fails on a new one.

* **Authoritative schema**: [`spec/schemas/ard-entry.schema.json`](schemas/ard-entry.schema.json): defines `ArdEntry` and `ArdManifest` (the `application/ai-catalog+json` document served at `/.well-known/ai-catalog.json`, at `/.well-known/ard.json`, or at both, §5.1).
* **Base context**: [`spec/schemas/ard.context.jsonld`](schemas/ard.context.jsonld) — the initial expansion context of §4.1, served at `https://agenticresourcediscovery.org/context/v1`.
* **Structural grammar (CDDL, RFC 8610)**: [`spec/schemas/ard.cddl`](schemas/ard.cddl), which does not resolve on its own: it unwraps `CatalogEntry` from [`spec/schemas/ai-catalog.cddl`](schemas/ai-catalog.cddl), a pinned copy of the catalog grammar carrying its own attribution header. Validate an ARD payload against the two files together. The pinned copy types `updatedAt`, `signature.issuedAt` and `signature.expiresAt` as `tdate`, which [RFC 8610](https://www.rfc-editor.org/rfc/rfc8610.html) defines as CBOR tag 0 around a string. JSON carries no tags, so a JSON instance holds the string alone and a validator checking JSON reads each `tdate` as its string; a tool that does not rejects every conforming `updatedAt`, and `conformance/tests/test_cddl.py` makes that substitution before it validates.

Note that the schema sets `additionalProperties: true` by design. Terms drawn from namespaces declared in an entry's `@context` (§4.1) are valid and become filter dimensions; a closed schema would defeat the extension mechanism. A `trustManifests` element is the exception: its member list is closed, so a manifest carrying a member this schema does not name is rejected by the grammar of §D.1. ARD reads only `contributor` (§4.5).

To validate an entry with AJV CLI:
```bash
npx ajv-cli validate -s spec/schemas/ard-entry.schema.json -d path/to/entry.json
```

### D.2 ARD Discovery Constraints

Beyond structural validity, conformance checks the following:

* `representativeQueries` is present and contains 2–5 examples (§4.2) — **warning**, not error: an entry that omits it or supplies a different count still validates structurally, but is flagged, since it will not be found by search.
* `displayName` is present (§4.2). An entry that omits it is conformant, so the absence is **informational** on a type whose artifact embeds a canonical name of its own, where step 2 of §4.2's resolution order can supply one, and a **warning** on any other type, where a consumer has nothing but step 3, the identifier's name component.
* `identifier` follows the form of Appendix C — **warning**, not error: an identifier in another form is structurally valid (§4.2), and what it gives up is the publisher component §4.5.1 reads and the preservation rule of Appendix C.
* Every element of `trustManifests` carries `contributor` (§4.5.1) — an **error** when one omits it: a manifest that omits it attributes its claims to nobody.
* The element whose `contributor` denotes the URN publisher domain is the entry's publisher manifest (§4.5.1). Conformance names it, and reports an entry carrying no publisher manifest as **informational**, not an error: a conformance check runs no cryptographic verification, which §4.5.2 defers to the framework each manifest declares, and §4.5.1 requires a third-party manifest's claims to be treated as unverified rather than the entry treated as squatted. Whether to admit an entry whose publisher claim is unverified is the registry's decision under §4.5.2.
* A singular `trustManifest` member is a **warning**, not an error: the term is `trustManifests` (§4.5), and an entry carrying the old member stays structurally valid (§D.1) but is not verified.
* `capabilities` are treated as structured filter tokens (§5.3.1).
* A `filter` key is a term key, the derived key `publisher`, or a path key (§5.3.1). A key beginning with `$` that is not a well-formed and valid JSONPath query, or that carries no segment, is an **error**; a path key outside the ARD Filter Path Profile is **informational**, since a registry MAY reject it; a key that is not a path key and carries a `.` is a **warning**, since this specification defines no dotted path form and such a key is a term name.
* A manifest carries `specVersion` (§5.1), reported as a **warning** when it does not: the document is conformant without the member, and a catalog consumer that requires it does not accept the document.
* A manifest is valid JCS input (§5.1), reported as an **error** when an object in it carries a duplicate member name: a consumer MAY reject such a document, and two consumers that accept it can disagree about which value the member holds. A string that is not valid Unicode, and a number JCS cannot serialise, are the other two ways a document fails the requirement; conformance does not check either, so a clean report is not a statement about them.
* Within a manifest, (`identifier`, `version`) is unique and an entry without `version` is the only entry with its `identifier` (§4.6), reported as an **error**.
* Several versions of one `identifier` that cannot be ordered (§4.6), reported as a **warning** because a registry cannot tell which is the latest. That is two versions of equal Semantic Versioning precedence, such as `1.0.0+a` and `1.0.0+b`, or, when not every version is a Semantic Versioning 2.0.0 string, an entry without an RFC 3339 `updatedAt` that has a UTC offset, or two entries whose `updatedAt` values are the same instant.
* Versions of one `identifier` of which some are Semantic Versioning 2.0.0 strings and some are not (§4.6), reported as a **warning** because every version is then ordered by `updatedAt`.

### D.3 The Registry REST API Specification (OpenAPI)

The HTTP query interfaces (`POST /search`, `POST /explore`, and `GET /agents`) exposed by compliant Agent Registries are formally defined using the **OpenAPI 3.1.0 Specification** in YAML.

* **Authoritative Specification File**: [`spec/schemas/ard.openapi.yaml`](schemas/ard.openapi.yaml)

### D.4 Official Conformance Testing Tool

To simplify development and guarantee compliance, this repository provides an official, zero-dependency **Conformance Testing CLI Tool**. It allows publishers to test their entries and registry developers to validate their REST API servers.

* **Testing Tool Executable**: [`conformance/bin/conformance-test`](../conformance/bin/conformance-test)

#### Features:
* **Manifest validation mode**: Parses a JSON manifest, validates it against `ArdManifest` and each of its entries against `ArdEntry` (§D.1), and executes ARD's discovery constraints (§D.2) — URN formatting, value-or-reference enforcement, `representativeQueries` presence and sizing.
* **Publisher resolution mode**: Given a domain, performs the resolution of §5.1: fetches both `/.well-known/ai-catalog.json` and `/.well-known/ard.json`, validates whatever it resolves, and warns when the two paths return different bodies.
* **Registry validation mode**: Probes live endpoints (`POST /search` and `GET /agents`), sends spec-compliant search requests, and validates status codes, pagination envelopes, relevance scores, and returned entries (§5.3.2).

## Acknowledgements

The authors thank the following people for their contributions and feedback, in alphabetical order.

- Amazon Web Services — Jeffrey Damick, Martin Ristov
- Cisco — Guillaume De Saint Marc, Karen Jaworski, Luca Muscariello, Ramiz Polic, Vijoy Pandey
- Databricks — Jonathan Keller, Vinod Marur
- GitHub — Evan Boyle, Jeremy Moseley, Meagan Cojocar, Trent Jones
- GoDaddy — Scott Courtney
- Google — Alan Blount, Antonio Gulli, Ines David, John Murray, Krishna Thota, Natasha Balasubramanian, Polong Lin, Rao Surapaneni, Sam Sharaf, Sampath Kumar Maddula, Srinivas Krishnan, Todd Segal
- Microsoft — Adam Zukor, Chelsea Carter, Dee Templeton, Jennifer Marsman, Kevin Scott, Lindsey Li, Lisa Jaloza, Miesha Baker, Ryan Nadel, Shelby Delano
- Nvidia — Aysen Ilkhabar
- Salesforce — Mariano Gonzales, Vijay Pandiarajan
- Snowflake — Baris Gultekin, Vivek Raghunathan
