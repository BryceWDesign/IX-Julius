# IX-Julius | Study 12
## Correction, recovery and rollback | 20 December 2026

**Decision**

The guarded repair policy passed its primary comparison. Across 384 simulated episodes it made 479 wrong predictions over three decision stages, compared with 936 when the second review was skipped. It also withheld 252 more answers. Its advantage survived dropping any single seed. Keep this experimental. A corrupt reference can still make a harmful repair look correct, and delaying publication helps only under some assumptions.

### What changed

Julius starts with an existing capability after a suspected change. It compares a known reference bit with its reported value to correct a possible source inversion. It then evaluates a replacement learned from 40 training and four audit observations. Each native fit runs Zero's nested acquisition and Vincent's factorization engine. The repair layer accepts only agreed, audited predictions. It can change the active version without altering the parent source code.

1. **Stage.** Check four points. Retain the original if it passes, otherwise provisionally use the candidate if it passes. Withhold when neither passes.
2. **Review.** Check four different points. If the candidate fails, retire its observations and dependent predictions. Restore the original only if it passes these new checks. Otherwise quarantine the capability.
3. **Recover.** Reacquire a batch on the original input coordinates and check the new version against four unused points. Retire previous versions. If final checks fail, withhold all answers.

Every stage has a new receipt. A read using an earlier receipt fails. The graph records source observations, each parent's claims and joint claims. The verifier rebuilds the transaction history and separately reconstructs the release decisions from the recorded fits. This is a bounded in-memory workflow. It assumes a trusted host, a known calibration reference, correctly paired readings and a supplied change alert. It does not establish that Julius can authenticate a source or independently validate truth.

### Main experiment

Twelve new seeds, four layouts and eight equally weighted profiles yielded 384 episodes. Each episode has eight targets scored at each stage, including errors made before correction. These 9,216 decisions reuse targets. A wrong answer costs six units and a withheld answer costs one. Correct answers cost zero. Labels and computation are excluded. The underlying worlds are authored six-bit tasks.

| Policy | Correct | Wrong | Withheld | Loss |
| --- | ---: | ---: | ---: | ---: |
| Guarded repair | 5,151 | 479 | 3,586 | 6,460 |
| Skip second review | 4,946 | 936 | 3,334 | 8,950 |
| Quarantine throughout | 0 | 0 | 9,216 | 9,216 |
| Always return to original at review | 4,938 | 1,326 | 2,952 | 10,908 |
| Direct refit after source correction | 5,162 | 1,708 | 2,346 | 12,594 |
| Keep original | 4,410 | 2,574 | 2,232 | 17,676 |
| Direct refit on raw readings | 3,416 | 3,454 | 2,346 | 23,070 |

The evidence budget offers 88 calibration and audit labels, 12 diagnostic labels and five reference readings per episode. Some controls ignore parts of that information. Identical training data within a task reuse the same deterministic native fit. Each recovery has a separate memory version. The host precomputed all four possible fits per task and selected by the exact observed calibration records. No target answers enter the repair policy.

| Guarded stage | Correct | Wrong | Withheld |
| --- | ---: | ---: | ---: |
| Initial decision | 1,478 | 468 | 1,126 |
| Second review | 1,683 | 11 | 1,378 |
| Fresh recovery | 1,990 | 0 | 1,082 |

Review turned 235 mistakes into correct answers and withheld another 228 previously wrong answers. It also introduced six wrong answers where Julius previously withheld. Of 150 provisional episodes, review confirmed 84, rolled back 30 and isolated 36. Final recovery accepted 256 versions and isolated 128. The primary design supplies honest final evidence. Zero final errors depend on that condition and substantial withholding.

### Where it failed

Each stress profile has 48 episodes. The four profiles were excluded from the primary criterion.

- A persistently inverted reference produced 732 wrong releases across the three stages and no correct releases.
- A false second check reversed 232 correct predictions and released another 18 wrong answers that had been withheld. Fresh recovery removed all 250 errors.
- A change confined to one unobserved target caused 95 wrong releases across the three stages.
- A false final audit quarantined every episode, withdrawing 232 previously correct predictions.

In 48 matched pairs, a bad provisional repair and a good repair facing a bad review produced identical receipts and forecasts through review. The correct target labels were opposite in every pair. Given those observations alone, a decision that fixes one case can damage the other.

### When should Julius release a repair?

An exploratory replay delayed only provisional replacements until review. It prevented 457 wrong releases at the cost of 711 correct answers withheld. A separate test then ran the publication adapter on eight fresh seeds, four layouts and eight profiles. Each delayed answer counted as withheld.

| Fresh policy | Correct | Wrong | Withheld | Loss |
| --- | ---: | ---: | ---: | ---: |
| Release immediately | 2,720 | 315 | 3,109 | 4,999 |
| Delay provisional replacements | 2,302 | 16 | 3,826 | 3,922 |
| Delay all first decisions | 1,918 | 11 | 4,215 | 4,281 |

The preferred timing reversed when the three corrupt-calibration profiles received only 3/98 of the total weight. Immediate release then had a lower weighted loss of 39,577 versus 46,024 for delaying provisional replacements. Those weights are illustrative. The timing study uses the same task generator and does not justify a universal default.

### Reproduction

From the extracted directory, run the standard-library offline verification.

```powershell
python -B verify12.py
```

For live re-execution of both native studies, supply the original unchanged ZIPs. Adjust paths as needed.

```powershell
python -B verify12.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

Offline mode checks manifests, native record structure, transaction state, scores, timing studies and unit tests. Live mode additionally verifies and executes trusted parent sources. Python 3.12.16 and 3.13.5 on Linux produced matching decoded results in opposite task orders. Windows and GitHub Actions remain unverified.

- julius/repair.py implements the version lifecycle. julius/publication.py provides optional release timing. test_repair.py covers stale receipts, withdrawal, data separation, incorrect sequencing and recovery.
- PROTOCOL12.md and freeze12.sha256 cover the primary experiment. Native fits were computed before scoring. study12.py generated live12.gz and reverse12.gz. score12.py produced summary12.json and both trace files.
- FOLLOWUP12.md and delay12.py describe the timing replay in delay12.json. HOLDOUT12.md and holdout12.py describe the fresh sample in fresh12.gz, revfresh12.gz and holdout12.json. Compressed files contain JSON. Local digests do not establish external timestamps.
- history/study11 preserves the prior guide, inventory and live verification log. Study 11 archive SHA-256 was c8627c8eeb20745be0797074986b08a938dd534ce5cbc1c4d6f733e7a94b32f4.

