# IX-Julius | Study 09
## Evidence quality and independent validation | 20 December 2026

**Decision**

Keep the evidence policy experimental. It cut false probe approvals in half relative to majority voting. It also rejected all perfectly agreeing honest panels and accepted every unanimously inverted panel with distinct histories. Under the specified costs, withholding all targets beat every active policy. The existing default and both parent repositories remain unchanged.

### What Julius can check

The reviewer gets a scoped six-bit query, reporter IDs, claimed upstream origins, 24 aligned past answers per reporter and a current bit. It gets no correct historical answers, hidden target labels, scenario tags or parent predictions. It collapses repeated IDs, rejects contradictory submissions under one ID and groups reporters connected by shared origins or exactly matching histories. Split groups cast no vote. A decision needs at least two groups supporting the winning bit and a strict lead. This measures agreement across groups. The grouping assumptions can be wrong.

A decision receipt binds the normalized reports, policy, scope and query. Withdrawing any contributor retires the decision. The optional PanelMemory adapter binds a receipt to an exact calibration snapshot and propagates withdrawal through the Study 08 graph. Two integration tests cover its accepted and withheld paths. The benchmark separately tests reviewer withdrawal and graph withdrawal, using one provisional panel observation per accepted branch. The host must maintain the link between each receipt and its selected branch. Source declarations and calibration remain trusted inputs.

### Main comparison

Sixteen fresh seeds produced 64 six-bit tasks across four geometries. Five possible worlds and eight simulated source profiles yielded 2,560 panel decisions and 20,480 target decisions per method. These reuse tasks and noise draws. They are paired scenarios, not independent trials or estimates of real-world prevalence.

Zero and Vincent ran on each case with no probe, a zero response and a one response. The scorer used only the selected branch. A declined probe withheld all eight targets. Accepted probes entered Zero's monitor and Vincent's audit. Released targets required agreement. A correct probe can still miss a change elsewhere.

| Policy | False probe approvals | Declined probes | Correct targets | Wrong targets | Withheld targets | Loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Withhold all | 0 | 2,560 | 0 | 0 | 20,480 | 20,480 |
| Unanimous | 640 | 1,455 | 1,660 | 989 | 17,831 | 23,765 |
| Origins and exact history | 960 | 640 | 3,216 | 1,644 | 15,620 | 25,484 |
| Declared origins only | 1,280 | 320 | 3,377 | 2,020 | 15,083 | 27,203 |
| First reporter | 1,515 | 0 | 3,923 | 2,272 | 14,285 | 27,917 |
| Majority | 1,920 | 0 | 2,788 | 2,600 | 15,092 | 30,692 |
| No monitoring | N/A | N/A | 9,344 | 4,696 | 6,440 | 34,616 |

Loss charges six units for a wrong target and one per withheld target. Lower is better. Label acquisition and CPU are excluded. The primary method missed the criterion overall and after omitting each seed. It prevented 956 target errors relative to majority while returning 428 more correct answers. Compared with unanimity it released 1,556 more correct answers and 655 more wrong answers.

### What the controls exposed

- The reviewer chose correctly on all 320 declared-copy and 320 hidden exact-copy probes. It withheld all 320 false reports from a single declared origin. It also withheld all 320 clean panels because honest agreement produced identical histories.
- Slightly altered copies, a coordinated late error and common inversion each produced 320 false approvals out of 320. These profiles were deliberately constructed to stress the policy.
- In 128 paired checks, the same visible reports were truthful in one world and wrong in another. Julius returned identical receipts for both. No rule using only those observations can identify the right world in every pair. An additional observation must distinguish the possibilities.

### Separate follow-up

After the main failure, a second rule grouped histories differing in up to two positions. On 512 fresh source-only cases per profile, wrong approvals fell from 408 to 89 for copies with one changed position per stream. With three changes, 414 errors remained. Among highly accurate independent reporters, the looser rule withheld 485 cases compared with 73 for exact matching. A common shock still yielded 481 wrong approvals. The follow-up did not run target forecasts or replace the main policy.

### Verification

From this extracted directory, use standard-library Python for offline verification.

```powershell
python -B verify9.py
```

For fresh parent inference, supply the original pinned ZIPs. Adjust paths as needed.

```powershell
python -B verify9.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The verifier checks manifests, rebuilds the graph from stored parent responses and regenerates the panels, receipts, scores and sensitivity study. Fresh mode executes trusted parent sources after checking their revisions and digests. Python 3.12.16 and 3.13.5 on Linux produced identical decoded responses and receipts with reversed case and report order. Windows and GitHub Actions remain unverified.

- PROTOCOL9.md and freeze9.sha256 record the rules established before scoring. Native branches were computed in advance. Local hashes provide no independent timestamp.
- study9.py generates live9.gz and reverse9.gz. worlds9.py simulates the panel. score9.py generates summary9.json, receipts9.gz and revreceipts9.gz. Each compressed file is JSON.
- FOLLOWUP9.md, followup9.sha256, stress9.py and stress9.json document the separate study. julius/evidence.py implements the primary method. julius/similarity.py implements the alternative.
- history/study8 contains the original guide, inventory and fresh regression log. The Study 08 ZIP SHA-256 was 8979012d6a3d2a0c766f319a7697b2adf41291be7381de550213cd07d85d7551.

