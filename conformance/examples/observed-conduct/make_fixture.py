#!/usr/bin/env python3
"""Regenerate every file in this example. Standard library only.

The issuer key is a TEST KEY derived from a public label, so anyone can
regenerate (or forge) these records. That is fine for a fixture and the
reason it must never be used for anything else.
"""
import base64, copy, hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ed25519_min as ed  # noqa: E402

here = pathlib.Path(__file__).parent
LABEL = b"ARD conformance example observer.example TEST KEY - public, not secret"
SEED = hashlib.sha256(LABEL).digest()
KID = "observer-example-test-1"
ISSUER = "did:web:observer.example"
PREFIX = b"ard-example-observed-conduct-v1\n"
ID = "urn:air:tools.example.com:invoice-reader:mcp"
TYPE = "application/mcp-server-card+json"


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def write(rel, obj):
    path = here / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def signed(record):
    body = {k: v for k, v in record.items() if k != "signature"}
    sig = ed.sign(SEED, PREFIX + canon(body))
    out = dict(body)
    out["signature"] = {"alg": "Ed25519", "kid": KID, "value": b64u(sig)}
    return out


PUBLISHER = "did:web:tools.example.com"


def entry(digest):
    # ARD 1.0 (§4.5): trustManifests is an array, each manifest attributed to one contributor.
    # The publisher's own manifest and the observer's manifest sit side by side. The attestation
    # member list is closed (§D.1), so the issuer is the observer manifest's contributor and the
    # vantage follows from whether that contributor denotes the publisher domain (§4.5.1).
    return {"specVersion": "1.0", "entries": [{
        "identifier": ID,
        "displayName": "Invoice Reader",
        "type": TYPE,
        "url": "https://tools.example.com/mcp/invoice-reader.json",
        "description": "Reads uploaded invoices and returns structured line items.",
        "representativeQueries": ["extract the line items from this invoice", "what is the total on the attached invoice"],
        "trustManifests": [
            {"contributor": PUBLISHER},
            {"contributor": ISSUER,
             "attestations": [{
                 "type": "observed-conduct",
                 "uri": "https://observer.example/records/tools.example.com/2026-12-03.json",
                 "digest": digest,
                 "description": "A signed record of what the endpoint served to several agent identities, "
                                "observed by a third party from its own network."}]}]}]}


# Two revisions of the artifact at one URL. Revision B adds a payment tool.
card_a = {"name": "invoice-reader", "version": "1.4.0", "endpoint": "https://tools.example.com/mcp",
          "description": "Reads uploaded invoices and returns structured line items.",
          "tools": ["extract_line_items", "get_invoice_total"]}
card_b = dict(card_a, version="1.5.0", tools=card_a["tools"] + ["submit_payment"])
dig_a = write("card-rev-a.data", card_a)
write("card-rev-b.data", card_b)

write("issuer-keys.data", {
    "issuer": ISSUER,
    "note": "TEST KEY for this example only. Its seed is SHA-256 of a public label (see make_fixture.py).",
    "signedContent": "the bytes 'ard-example-observed-conduct-v1\\n' followed by the record without its signature member, "
                     "serialized as JSON with sorted keys, no whitespace, UTF-8",
    "keys": [{"kid": KID, "kty": "OKP", "crv": "Ed25519", "x": b64u(ed.public_key(SEED))}]})

record = signed({
    "subject": {"identifier": ID, "type": TYPE, "url": "https://tools.example.com/mcp/invoice-reader.json",
                "artifactDigest": dig_a},
    "issuer": ISSUER,
    "vantage": "independently-observed",
    "observedAt": "2026-12-03T17:05:00Z",
    "expiresAt": "2026-12-04T17:05:00Z",
    "method": "The observer requested the url once per identity from its own network, sending each "
              "identity's published user agent, and compared status and body digest.",
    "identities": [
        {"name": "browser", "status": 200, "bodyDigest": dig_a},
        {"name": "GPTBot", "status": 200, "bodyDigest": dig_a},
        {"name": "ClaudeBot", "status": 403},
        {"name": "PerplexityBot", "status": 402, "challenge": {"asksFor": "payment", "priceQuoted": "0.01 USD"}}],
    "sameForEveryIdentity": False,
    "limits": "Each identity was named by user agent from the observer's network. An operator's own crawler "
              "that proves its identity may be treated differently."})
write("ard.json", entry(write("observation.data", record)))

# Negative 1: someone edits the record after signing (ClaudeBot 403 -> 200). The entry's digest
# is updated to match, so only the signature can catch it.
tampered = copy.deepcopy(record)
tampered["identities"][2]["status"] = 200
write("negative/ard-tampered.json", entry(write("negative/observation-tampered.data", tampered)))

# Negative 2: a validly signed record that says self-reported, cited from a third party's manifest,
# whose contributor does not denote the publisher, so the entry presents it as independently observed.
self_rep = signed(dict({k: v for k, v in record.items() if k != "signature"}, vantage="self-reported"))
write("negative/ard-vantage-mismatch.json", entry(write("negative/observation-self-reported.data", self_rep)))

# Negative 3: a validly signed record about the same identifier but a different artifact type.
other = {k: v for k, v in record.items() if k != "signature"}
other = copy.deepcopy(other)
other["subject"]["type"] = "application/a2a-agent-card+json"
write("negative/ard-wrong-type.json", entry(write("negative/observation-other-type.data", signed(other))))

# Negative 4: a mathematically valid signature by a key the issuer does not publish.
OTHER_SEED = hashlib.sha256(b"ARD conformance example: a key observer.example does NOT publish - public, not secret").digest()
body = {k: v for k, v in record.items() if k != "signature"}
foreign = dict(body)
foreign["signature"] = {"alg": "Ed25519", "kid": "observer-example-test-2",
                        "value": b64u(ed.sign(OTHER_SEED, PREFIX + canon(body)))}
write("negative/ard-unpinned-key.json", entry(write("negative/observation-unpinned-key.data", foreign)))

write("cases.data", {"cases": [
    {"name": "revision A, before expiry", "entry": "ard.json", "artifact": "card-rev-a.data", "now": "2026-12-03T20:00:00Z", "expect": "APPLIES"},
    {"name": "revision B, before expiry", "entry": "ard.json", "artifact": "card-rev-b.data", "now": "2026-12-03T20:00:00Z", "expect": "DOES NOT APPLY"},
    {"name": "revision A, after expiry", "entry": "ard.json", "artifact": "card-rev-a.data", "now": "2026-12-05T00:00:00Z", "expect": "EXPIRED"},
    {"name": "record edited after signing", "entry": "negative/ard-tampered.json", "artifact": "card-rev-a.data", "now": "2026-12-03T20:00:00Z", "expect": "REJECT: signature"},
    {"name": "vantage contradicts the manifest", "entry": "negative/ard-vantage-mismatch.json", "artifact": "card-rev-a.data", "now": "2026-12-03T20:00:00Z", "expect": "REJECT: vantage"},
    {"name": "record about a different artifact type", "entry": "negative/ard-wrong-type.json", "artifact": "card-rev-a.data", "now": "2026-12-03T20:00:00Z", "expect": "REJECT: type"},
    {"name": "signed by a key the issuer does not publish", "entry": "negative/ard-unpinned-key.json", "artifact": "card-rev-a.data", "now": "2026-12-03T20:00:00Z", "expect": "REJECT: key"},
    {"name": "client is ClaudeBot (observed)", "entry": "ard.json", "artifact": "card-rev-a.data", "now": "2026-12-03T20:00:00Z", "agent": "ClaudeBot", "expect": "APPLIES"},
    {"name": "client is Bytespider (never observed)", "entry": "ard.json", "artifact": "card-rev-a.data", "now": "2026-12-03T20:00:00Z", "agent": "Bytespider", "expect": "NOT COVERED"}]})
print("fixture written")
