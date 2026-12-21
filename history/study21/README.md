# IX-Julius | Study 21
## Research and architectural compatibility

**Decision. Proceed with persistence for completed batches in Study 22.** The new bridge restored the decisions of 72 archived batches and 36 fresh native executions. It retained abstentions, kept predictions out of evidence-only reads and invalidated predictions when a required fact was withdrawn. Existing inference and voting are unchanged.

This is a compatibility prototype. It requires an original request and a trusted current receipt to restore a packet. It does not yet provide an always-running process, crash-safe database or recovery of in-flight work.

Read [RESEARCH21.md](../../RESEARCH21.md) for five research references, the component assessment and proposed experiments through Study 30. The [Study 20 guide](../../history/study20/README.md) describes the original runner. Its detailed results remain in [REPORT20.md](../../REPORT20.md).

### Results

| Domain | Batches | Target positions | Julius answers restored | Optional combined answers restored |
|---|---:|---:|---:|---:|
| Six-bit rules | 24 | 192 | 118 | 184 |
| Numeric tasks | 24 | 192 | 144 | 144 |
| Grid tasks | 24 | 72 | 54 | 54 |
| Total | 72 | 456 | 316 | 382 |

All outputs, including the withheld positions, matched the archived decisions. The two columns refer to alternative policies on the same targets. This measures fidelity, not an improvement in accuracy.

- Each of ten mismatch checks rejected all 72 affected batches, for 720 expected rejections. Tests cover task substitution, receipt, generation, revision, scope, source, target order, training, audit and selected probe evidence.
- Withdrawing the first consumed fact in each batch disabled all dependent outputs. This intentionally conservative dependency rule may discard still-useful predictions.
- Removing all unused pool labels left every packet unchanged. Scored answers were excluded from the bridge.
- The layout-only control rotated tasks within 18 groups sharing the same input layouts. It produced 75 correct answers, 241 wrong and 140 withheld. The correct-task reference produced 316 correct, zero wrong and 140 withheld. The bridge refused each substitution. It did not automatically discover the right answers.
- The live study reran 36 existing cases from Study 20 with the pinned engines. Six pairs shared exactly the same visible request, including the available labels, but differed on the first hidden target. The packet and answer matched across each pair. All six answers were right under XOR and wrong under its hidden exception. A current receipt cannot detect an unobserved change.

### How it works

1. A trusted host submits a completed run20.process response with its request, scope, revision, evidence origin and generation.
2. julius/compat.py recomputes the projection probes and checks engine revisions, audit eligibility and voting consistency. It binds the batch to selected source files, parent archive pins, the complete input layout and consumed facts.
3. The Study 8 Memory graph records observations first, then conditional predictions with those observation roots. Alternative decisions retain their policy identities. The serialized packet includes historical results even after withdrawal. Consume only the active outputs returned by resume.
4. Restore requires canonical packet bytes and the expected receipt from the host. It rebuilds the graph against the request and replays the evidence events. Old state can still be accepted if the caller supplies an old packet together with its old receipt, generation and context. Keep that authority separate in the planned persistent runtime.

The bridge does not authenticate an untrusted producer. The included receipt file is a reproducibility fixture. Full request layouts are required at restore time. No worker, unresolved proposal, speculative observation or network connection is resumed.

### Reproduce

Use Python 3.12 or 3.13 with the standard library. Extract the ZIP and run from the enclosed folder.

```powershell
python -B verify21.py
```

The offline verifier includes the Study 20 regression, the complete current test suite, packet reconstruction, rejection checks and comparison of the decoded live records. To repeat the 36 native calls to the batch interface, supply the original trusted parent archives separately.

```powershell
python -B verify21.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

To read the archived state study without launching the parent engines, run the following command.

```powershell
python -B study21.py read snapshots21.gz receipts21.json --reverse
```

The Study 20 native campaigns were repeated before this build. The log is in history/study20/retest.log. The Study 20 ZIP digest was 35d0030303af121fbfd7b1a8ec4fbf14416ea74599b97d04c80e41c16bf1e3dd. Study 21 records are in summary21.json, live21.gz and reverse21.gz. The offline workflow now runs verify21.py. Linux Python 3.12 and 3.13 were tested. Windows and hosted GitHub Actions remain unverified.

This research archive contains no parent source archives. The inherited arc17.zip retains the public ARC data and its own Apache 2.0 license. No new ARC result or licensing change is claimed.
