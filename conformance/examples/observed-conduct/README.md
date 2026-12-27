# Observed-conduct attestation (independently observed)

**No normative spec change.** This is a standalone offline fixture.

An entry that carries, beside the publisher's own trust manifest, a manifest whose `contributor` is a third-party observer and whose attestation points to that observer's signed record of what the endpoint served to several agent identities. The example also shows when that record must not be relied on. It follows the ARD 1.0 entry: `trustManifests` is an array of manifests, each attributed to one contributor (§4.5), and an attestation carries only `type`, `uri`, `digest`, `size` and `description` (§D.1).

Everything runs offline with the Python standard library. Nothing here depends on any live service.

## Verify it in one command

```
python3 check.py --all
```

```
ok    ed25519_min matches RFC 8032 test 1          PASS
ok    revision A, before expiry                    APPLIES
ok    revision B, before expiry                    DOES NOT APPLY
ok    revision A, after expiry                     EXPIRED
ok    record edited after signing                  REJECT: signature
ok    vantage contradicts the manifest             REJECT: vantage
ok    record about a different artifact type       REJECT: type
ok    signed by a key the issuer does not publish  REJECT: key
ok    client is ClaudeBot (observed)               APPLIES
ok    client is Bytespider (never observed)        NOT COVERED
ok    record about another entry of the same type  REJECT: identifier
ok    record under another contributor             REJECT: issuer
ok    observer on a subdomain of the publisher     APPLIES
ok    a character outside ASCII in the record      APPLIES
ok    at the exact moment of expiry                EXPIRED
ok    revision B, after expiry                     EXPIRED
ok    client is Bytespider, after expiry           EXPIRED
ok    client is claudebot (another case)           NOT COVERED
17 of 17 cases gave the expected result
```

`check.py --all` first checks its own Ed25519 code against RFC 8032 test 1, then exits 0 only if every case in `cases.data` gives its expected result. For each case it:

1. finds the record by its digest among the files here (content-addressed, no network);
2. checks that the manifest's `contributor` is the issuer the record names, and that the signing key is one `issuer-keys.data` (or the key file that the case names) pins for that issuer. A valid signature by any other key is rejected;
3. verifies the Ed25519 signature;
4. checks that the signed record's identifier and artifact type match the entry, and that its vantage matches the one the entry presents: a manifest whose `contributor` does not denote the publisher domain (§4.5.1) presents a third party's observation, so the record must say `independently-observed`. Only the same domain denotes the publisher: a subdomain of it does not align;
5. checks expiry. The record is current only while `now` is before `expiresAt`; at that exact moment it is expired;
6. checks that the record observed the artifact revision the client holds;
7. when the client names the agent asking (`--agent`), checks that the record observed that identity. An identity the observer never tested is **NOT COVERED**: no observation is not the same as a clean result. Agent names are compared exactly, including case.

The checker runs the steps in this order and reports the first one that fails, so each case has one expected result. The order does not change whether a client may rely on the record: it may only when every step passes.

Six of the seventeen cases must be rejected, and two are not covered. The six rejected manifests still pass `conformance-test manifest`, because each is structurally valid and wrong only in what it claims. That is the gap this check covers.

The last eight cases each catch one shortcut that the first nine let through: not comparing the record's identifier with the entry's, not comparing its issuer with the contributor, taking a subdomain for the publisher, escaping characters outside ASCII in the signed text, accepting the record at the moment it expires, checking the revision or the agent before the expiry, and comparing agent names without case.

## What the record shows

A scan attestation says what an artifact contains. This record says what the endpoint did when agents asked, and the answer can differ by identity:

- a browser and GPTBot get the same 200 response;
- ClaudeBot gets a 403;
- PerplexityBot gets a 402 with a quoted price.

The envelope discussed in #68 put `vantage` and `issuer` beside `type` on the attestation. Under ARD 1.0 the attestation's member list is closed, so this example carries both without new members: the issuer is the manifest's `contributor`, and the vantage follows from whether that contributor denotes the publisher. Both stay filterable without dereferencing the record: `$.trustManifests[*].attestations[*].type: ["observed-conduct"]` finds the evidence and `$.trustManifests[*].contributor: ["did:web:observer.example"]` names who observed. Matching both on one manifest is the open item in #117 (§5.3.1).

## When it stops applying

The same URL serves two revisions, and revision B adds a `submit_payment` tool. The record is signed and unexpired, but it observed revision A. A client holding revision B gets **DOES NOT APPLY** and needs a new observation.

## How a consumer reads it

The rule is the same as for compliance and scan attestations. A filter match on `$.trustManifests[*].attestations[*].type: ["observed-conduct"]` only says the evidence exists. Rely on it only after every step above passes, and then weigh the vantage and the issuer. It is not a safety verdict and never feeds the relevance score.

## What is signed

The signature covers a fixed prefix followed by the record without its `signature` member, serialized as JSON with sorted keys and no whitespace. A re-serialized copy of the record therefore still verifies. The attestation `digest` deliberately pins the exact published bytes (§4.5.2), so a consumer fetches the record from `uri` as published.

## Files

| File | What it is |
|---|---|
| `ard.json` | The entry. It passes `conformance-test manifest`. |
| `observation.data` | The signed record (JSON). Its SHA-256 is the attestation `digest`. |
| `issuer-keys.data` | The pinned issuer key, plus a statement of exactly what is signed. |
| `ard-subdomain-observer.json`, `observation-subdomain-observer.data`, `issuer-keys-subdomain.data` | An observer on a subdomain of the publisher, with its record and its own key file. |
| `ard-non-ascii.json`, `observation-non-ascii.data` | A record with a character outside ASCII. |
| `card-rev-a.data`, `card-rev-b.data` | Two revisions of the artifact at one URL. |
| `negative/` | Six entries with their records: edited after signing, vantage contradicted, wrong artifact type, signed by an unpinned key, about another entry, and under another contributor (which cites `observation.data`). |
| `cases.data` | The seventeen cases and their expected results. |
| `check.py` | The checker. |
| `ed25519_min.py` | RFC 8032 Ed25519 in the standard library. `check.py --all` checks it against RFC 8032 test 1 before the cases. |
| `make_fixture.py` | Regenerates every file. |

The issuer key is a **test key**: its seed is the SHA-256 of a public label, so anyone can regenerate the fixture, and anyone could forge with it. Never use it outside this example.

Every `.json` file in `conformance/examples` is an ARD document that `conformance-test manifest` validates, so the supporting JSON here (records, artifact revisions, keys, cases) ends in `.data`, as the scan-attestation example's report ends in `.sarif`.
