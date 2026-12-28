#!/usr/bin/env python3
"""Decide whether an observed-conduct record applies to the artifact a client holds.

Standard library only, no network. The record is found by its digest among the files
in this folder (content-addressed), and its signature is checked against the pinned
key in issuer-keys.data, or in the key file that a case names.

  python3 check.py --all
      runs every case in cases.data and exits 0 only if each gives its expected result

  python3 check.py --entry ard.json --artifact card-rev-b.data --now 2026-12-03T20:00:00Z
      checks one case
"""
import argparse, base64, hashlib, json, pathlib, sys
from datetime import datetime
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ed25519_min as ed  # noqa: E402

here = pathlib.Path(__file__).parent
PREFIX = b"ard-example-observed-conduct-v1\n"


def digest(b):
    return "sha256:" + hashlib.sha256(b).hexdigest()


def b64u_dec(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def when(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def find_by_digest(d):
    for f in sorted(here.rglob("*.data")):
        if digest(f.read_bytes()) == d:
            return f
    return None


def publisher_domain(identifier):
    # urn:air:<publisher>:<name>[:<kind>] (Appendix C)
    parts = identifier.split(":")
    return parts[2].lower() if len(parts) >= 4 and parts[:2] == ["urn", "air"] else None


def contributor_domain(contributor):
    # did:web:<domain>[:path] or a URI with an authority
    if contributor.startswith("did:web:"):
        return contributor[len("did:web:"):].split(":")[0].lower()
    if "://" in contributor:
        return contributor.split("://", 1)[1].split("/")[0].split("@")[-1].split(":")[0].lower()
    return None


def check(entry_file, artifact_file, now, agent=None, keys_file="issuer-keys.data"):
    entry = json.loads((here / entry_file).read_text())["entries"][0]
    # ARD 1.0 (§4.5): the record is cited by an attestation in one of the entry's trust manifests.
    found = [(m, a) for m in entry.get("trustManifests", []) for a in m.get("attestations", [])
             if a.get("type") == "observed-conduct"]
    if not found:
        return "REJECT: no observed-conduct attestation"
    manifest, att = found[0]
    contributor = manifest.get("contributor")
    keys = json.loads((here / keys_file).read_text())

    # 1. The record the attestation points to, found by its digest.
    rec_file = find_by_digest(att["digest"])
    if rec_file is None:
        return "REJECT: no record with the attested digest"
    record = json.loads(rec_file.read_text())

    # 2. The manifest's contributor is the issuer, and it signed with a key it publishes.
    if record.get("issuer") != contributor or keys["issuer"] != contributor:
        return "REJECT: issuer"
    sig = record.get("signature") or {}
    key = next((k for k in keys["keys"] if k["kid"] == sig.get("kid")), None)
    body = {k: v for k, v in record.items() if k != "signature"}
    if key is None:
        return "REJECT: key"
    if sig.get("alg") != "Ed25519" or not ed.verify(b64u_dec(key["x"]), PREFIX + canon(body), b64u_dec(sig.get("value", ""))):
        return "REJECT: signature"

    # 3. The signed record says what the entry presents it as. The vantage the entry presents is
    #    read from the manifest: a contributor that does not denote the publisher domain (§4.5.1)
    #    presents a third party's observation.
    subj = record.get("subject", {})
    if subj.get("identifier") != entry["identifier"]:
        return "REJECT: identifier"
    if subj.get("type") != entry["type"]:
        return "REJECT: type"
    presented = ("self-reported" if contributor_domain(contributor) == publisher_domain(entry["identifier"])
                 else "independently-observed")
    if record.get("vantage") != presented:
        return "REJECT: vantage"

    # 4. It is still current.
    if when(now) >= when(record["expiresAt"]):
        return "EXPIRED"

    # 5. It observed the revision the client holds.
    if digest((here / artifact_file).read_bytes()) != subj.get("artifactDigest"):
        return "DOES NOT APPLY"

    # 6. It says something about the agent asking. An identity the observer never tested is not
    #    covered by the record; absence of an observation is not a clean result.
    if agent and agent not in [i.get("name") for i in record.get("identities", [])]:
        return "NOT COVERED"
    return "APPLIES"


ap = argparse.ArgumentParser()
ap.add_argument("--all", action="store_true")
ap.add_argument("--entry")
ap.add_argument("--artifact")
ap.add_argument("--now")
ap.add_argument("--agent", help="the agent identity asking, e.g. GPTBot")
ap.add_argument("--keys", default="issuer-keys.data", help="the pinned issuer keys")
a = ap.parse_args()

if a.all:
    # The verifier itself first: RFC 8032 section 7.1, test 1 (empty message).
    seed = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    pub = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
    sig = bytes.fromhex("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
    rfc_ok = ed.public_key(seed) == pub and ed.sign(seed, b"") == sig and ed.verify(pub, b"", sig) and not ed.verify(pub, b"x", sig)
    print(("ok  " if rfc_ok else "FAIL") + "  " + "ed25519_min matches RFC 8032 test 1".ljust(45) + ("PASS" if rfc_ok else "MISMATCH"))
    if not rfc_ok:
        sys.exit(1)
    cases = json.loads((here / "cases.data").read_text())["cases"]
    bad = 0
    for c in cases:
        got = check(c["entry"], c["artifact"], c["now"], c.get("agent"), c.get("keys", "issuer-keys.data"))
        ok = got == c["expect"]
        bad += not ok
        print(("ok  " if ok else "FAIL") + "  " + c["name"].ljust(45) + got + ("" if ok else "   (expected " + c["expect"] + ")"))
    print(str(len(cases) - bad) + " of " + str(len(cases)) + " cases gave the expected result")
    sys.exit(1 if bad else 0)

if not (a.entry and a.artifact and a.now):
    ap.error("give --all, or --entry, --artifact and --now")
res = check(a.entry, a.artifact, a.now, a.agent, a.keys)
print(res)
sys.exit(0 if res == "APPLIES" else 1)
