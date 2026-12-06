# Observed-conduct attestation (independently observed)

**No normative spec change.** This is a standalone offline fixture.

An entry whose `trustManifest` points to a third party's signed record of what the endpoint served to several agent identities. The example also shows when that record must not be relied on.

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
ok    vantage contradicts the envelope             REJECT: vantage
ok    record about a different artifact type       REJECT: type
ok    signed by a key the issuer does not publish  REJECT: key
ok    client is ClaudeBot (observed)               APPLIES
ok    client is Bytespider (never observed)        NOT COVERED
9 of 9 cases gave the expected result
```

`check.py --all` first checks its own Ed25519 code against RFC 8032 test 1, then exits 0 only if every case in `cases.json` gives its expected result. For each case it:

1. finds the record by its digest among the files here (content-addressed, no network);
2. checks the issuer named in the envelope against the record, and checks that the signing key is one `issuer-keys.json` pins for that issuer. A valid signature by any other key is rejected;
3. verifies the Ed25519 signature;
4. checks that the signed record's identifier, artifact type and vantage match what the entry and its envelope claim;
5. checks expiry;
6. checks that the record observed the artifact revision the client holds;
7. when the client names the agent asking (`--agent`), checks that the record observed that identity. An identity the observer never tested is **NOT COVERED**: no observation is not the same as a clean result.

Four of the nine cases must be rejected, and one is not covered. The four rejected manifests still pass `conformance-test manifest`, because each is structurally valid and wrong only in what it claims. That is the gap this check covers.

## What the record shows

A scan attestation says what an artifact contains. This record says what the endpoint did when agents asked, and the answer can differ by identity:

- a browser and GPTBot get the same 200 response;
- ClaudeBot gets a 403;
- PerplexityBot gets a 402 with a quoted price.

The attestation object carries `type`, `vantage`, `issuer`, `uri`, `mediaType` and `digest`, following the envelope discussed in #68. `vantage` and `issuer` sit beside `type`, so `trustManifest.attestations.vantage` filters work without dereferencing the record.

## When it stops applying

The same URL serves two revisions, and revision B adds a `submit_payment` tool. The record is signed and unexpired, but it observed revision A. A client holding revision B gets **DOES NOT APPLY** and needs a new observation.

## How a consumer reads it

The rule is the same as for compliance and scan attestations. A filter match on `trustManifest.attestations.type: ["observed-conduct"]` only says the evidence exists. Rely on it only after every step above passes, and then weigh the vantage and the issuer. It is not a safety verdict and never feeds the relevance score.

## What is signed

The signature covers a fixed prefix followed by the record without its `signature` member, serialized as JSON with sorted keys and no whitespace. A re-serialized copy of the record therefore still verifies. The attestation `digest` deliberately pins the exact published bytes (§4.5.2), so a consumer fetches the record from `uri` as published.

## Files

| File | What it is |
|---|---|
| `ard.json` | The entry. It passes `conformance-test manifest`. |
| `observation.json` | The signed record. Its SHA-256 is the attestation `digest`. |
| `issuer-keys.json` | The pinned issuer key, plus a statement of exactly what is signed. |
| `card-rev-a.json`, `card-rev-b.json` | Two revisions of the artifact at one URL. |
| `negative/` | Four entries with their records: edited after signing, vantage contradicted, wrong artifact type, signed by an unpinned key. |
| `cases.json` | The nine cases and their expected results. |
| `check.py` | The checker. |
| `ed25519_min.py` | RFC 8032 Ed25519 in the standard library. `check.py --all` checks it against RFC 8032 test 1 before the cases. |
| `make_fixture.py` | Regenerates every file. |

The issuer key is a **test key**: its seed is the SHA-256 of a public label, so anyone can regenerate the fixture, and anyone could forge with it. Never use it outside this example.
