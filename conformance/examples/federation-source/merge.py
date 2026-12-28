"""Reference merge: what registry `me` serves after merging another registry's results.

Strip or re-verify on source takeover:
  - `me` read the publisher's manifest itself  -> the result and the check are `me`'s;
  - `me` re-scores without re-reading          -> `me` takes `source` and the score, drops the check;
  - otherwise                                   -> relayed untouched; `source` stays the upstream's.
Standard library only.
"""
import copy

CHECK_KEYS = ("binding", "observedAt", "manifest")  # what the check claims, and where it was read


def merge(upstream_results, me, my_reads, rescore=None):
    """my_reads maps identifier -> time `me` read that identifier's manifest.
    rescore, if given, is a function(result) -> score that `me` computes itself."""
    out = []
    for r in upstream_results:
        r = copy.deepcopy(r)
        m = r.get("metadata") or {}
        if r["identifier"] in my_reads:
            r["source"] = me
            m.update(binding="manifest", observedAt=my_reads[r["identifier"]])
            if rescore:
                r["score"] = rescore(r)
        elif rescore:
            r["source"] = me
            r["score"] = rescore(r)
            for k in CHECK_KEYS:
                m.pop(k, None)
        if m:
            r["metadata"] = m
        else:
            r.pop("metadata", None)
        out.append(r)
    return out
