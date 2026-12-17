# Federation: whose check does a merged result report?

**No normative spec change.** This is a standalone offline fixture.

In #92 a maintainer agreed that `source` is the registry that indexed the entry and produced its `score`. This fixture applies the same reading to any registry-asserted fact a result carries. The example fact is a publisher-binding check reported as `metadata.binding: "manifest"` with an `observedAt` time.

**The rule:** strip or re-verify on source takeover.

| What B does with A's result | Allowed? |
|---|---|
| Relays it and keeps A as `source` | Yes. The check stays A's. |
| Re-reads the publisher's manifest and names itself, with its own check time | Yes. The check is B's. |
| Re-scores it, names itself and drops A's check | Yes. B claims the score, not the check. |
| Names itself and keeps A's check | **No.** B would be claiming a check it never ran. |

The same holds across more hops: a relay C keeps the registry that ran the check, not the relay it got the result from.

## Run it

```
python3 check.py --all
```

```
ok    every result has the ARD 1.0 result shape         PASS
ok    1  A answers from its own read                    CONSISTENT
ok    2  B merges A's result, keeps A as source         CONSISTENT
ok    3  B names itself, reports A's 17:00 check        MISATTRIBUTED
ok    4  B re-reads the manifest, names itself          CONSISTENT
ok    5  B re-scores, names itself, drops A's check     CONSISTENT
ok    6  C relays B's merge, keeps A as source          CONSISTENT
ok    7  C relays B's merge, names the relay B          MISATTRIBUTED
ok    8  reference merge: B relays                      CONSISTENT
ok    9  reference merge: B re-scores                   CONSISTENT
ok    10 reference merge: B re-reads and re-scores      CONSISTENT
10 of 10 cases gave the expected result
```

A read is the triple (registry, identifier, time). A result that reports a check must name, in `source`, a registry that read that identifier at the time the result gives. That is why case 3 fails even though B also read the manifest at 17:20: the result reports A's 17:00 check. Case 4 passes because it carries B's own 17:20 check. The two cases differ in the result itself, not only in the log.

Before the cases, `check.py` checks that every result, fixed or merged, has the ARD 1.0 result shape (ADR-0014, §5.3.2): an ARD entry, so `identifier`, `type` and exactly one of `url` or `data`, with `score` and `source` beside it.

Cases 1–7 are fixed responses. Cases 8–10 run `merge.py`, a short reference merge that implements the rule, and check its output, so the fixture shows a passing implementation as well as the test.

`reads.data` and `reads-with-b.data` record which registry fetched which manifest, and when. In a live federation each registry knows only its own reads, so the fixture writes them down to make the expected result checkable. Standard library only, no network.

## Files

| File | What it is |
|---|---|
| `1-a-own-read.data` … `7-c-relays-names-b.data` | The seven fixed search responses (JSON). |
| `reads.data`, `reads-with-b.data` | Which registry read the publisher's manifest, and when. |
| `cases.data` | Cases 1–7 and their expected results. |
| `merge.py` | Reference merge: strip or re-verify on source takeover. |
| `check.py` | The checker. It also runs cases 8–10 through `merge.py`. |

## What this does not decide

- Whether `binding` belongs in the spec: that is #118.
- Nothing about the result shape: ARD 1.0 settled that (#117, G2; ADR-0014), and these results follow it. The rule only needs each result to name one registry, and `source` already does that.

Every `.json` file in `conformance/examples` is an ARD document that `conformance-test manifest` validates, so the responses, reads and cases here are JSON files ending in `.data`, as the scan-attestation example's report ends in `.sarif`.
