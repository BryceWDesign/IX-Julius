# IX-Julius | Study 06
## Independent adversarial reasoning • 20 December 2026

**Decision.** Retain the new challenger as an experimental option. Leave Study 05's default behavior unchanged. Julius beat the six original controls in the authored comparison. Two added target-aware controls exposed a more important tradeoff. One detected almost as many changes while keeping more correct answers and making fewer errors. Study 07 should price these outcomes before deciding when to spend more computation.

### What was built

The challenger asks which legal observation could refute the current model in a way that matters to the pending questions. For a six-bit world it enumerates 792 different ways a rule might change, using combinations of fixed input bits and neighborhoods within one or two bit changes. It rejects alternatives inconsistent with the observed labels. It then ranks each legal observation by how many target answers the surviving alternatives would change, summed across alternatives that the observation could distinguish. It records explicit competing predictions for the selected probe and affected targets.

This is finite, rule-based search. Alternatives can overlap and are not calibrated probabilities. The challenger receives the current forecast table but no family names, hidden labels or true change regions. The host supplies one fresh response, and Zero's live monitor decides whether to block the learned capability. The challenger proposes a falsification test. It cannot establish truth independently of the host.

The implementation lives in julius/challenge.py. The runner is study6.py. The experimental runner uses the same pinned parents as Study 05, Vincent's native factorization suggestions and Zero's real nested tools. It is separate from the main integration runner. The parent projects were neither edited nor redistributed.

### Primary result

The primary protocol covered 12 seeds with four related layouts each. Each method saw the same evidence and could obtain one additional label. Julius found 33 of 48 regional changes. The best original control found 23. Julius unnecessarily blocked seven capabilities when only the probes changed, versus 16–25 among the original controls. It passed the prespecified comparison both overall and after removing any single seed.

| Policy | Regional changes detected / 48 | Unnecessary withdrawals / 48 | Correct across all four worlds / 1,536 |
|---|---:|---:|---:|
| Julius | 33 | 7 | 1,114 |
| Same search ignoring targets | 23 | 25 | 1,027 |
| Farthest input | 21 | 16 | 1,084 |
| Vincent coverage | 18 | 19 | 1,087 |
| Projection coverage | 18 | 20 | 1,079 |
| Vincent disagreement | 17 | 19 | 1,089 |
| Shuffled first input | 12 | 20 | 1,079 |

Without monitoring there were 1,284 correct answers across the four worlds. Monitoring reduces errors by withholding answers, at a cost to coverage. Correct counts should always be read alongside errors and abstentions. The primary comparison did not require beating an unmonitored model on correct answers.

### Fresh-seed follow-up

After reviewing the primary results we declared an additional test on 24 fresh seeds from the same generator, with two simpler strategies using target positions. One counts targets one bit away from each legal observation. The other weights all targets by distance. Both were scored first by simulation and then verified on actual detached Zero states. The full live results match the simulation.

| Method | Regional detections / 96 | Regional correct | Wrong | Withheld | Unnecessary withdrawals / 96 | Correct across all worlds / 3,072 |
|---|---:|---:|---:|---:|---:|---:|
| No monitoring | 0 | 360 | 408 | 0 | 0 | 2,568 |
| Julius | 70 | 116 | 92 | 560 | 12 | 2,228 |
| One-bit neighbors | 69 | 130 | 86 | 552 | 11 | 2,250 |
| Distance-weighted targets | 69 | 122 | 94 | 552 | 8 | 2,266 |
| Farthest input | 50 | 184 | 184 | 400 | 33 | 2,128 |
| Same search ignoring targets | 50 | 230 | 138 | 400 | 44 | 2,086 |
| Projection coverage | 42 | 249 | 183 | 336 | 42 | 2,121 |
| Vincent coverage | 39 | 260 | 196 | 312 | 41 | 2,140 |
| Vincent disagreement | 36 | 266 | 214 | 288 | 40 | 2,154 |
| Shuffled first input | 36 | 225 | 255 | 288 | 39 | 2,121 |

A detection blocks all eight answers in that case. Some changes threaten more answers than others. This is why detecting one more change can still leave more errors. The new challenger passed the original six comparisons in every leave-one-seed-out analysis. It failed the added comparisons both overall and after every single-seed deletion.

- **Structure matters.** Julius detected 24 of 24 three-bit changes, 24 of 24 radius-one changes, 18 of 24 four-bit changes and 4 of 24 scattered changes. Under a truly uniform probe the expected detection rate is 2/12, or 4/24 per layout. The shuffled first position is one realized control, not the exact expectation.
- **What cannot be observed.** In the isolated-exception world, every method missed all 96 changes. In the stable world every method preserved all 768 correct answers. A decoy-only change leaves targets correct but can cause avoidable withdrawal.
- **Tie sensitivity.** Across 32 deterministic pool reorderings per fresh case, mean regional detections were 69.78 for Julius, 69.50 for distance weighting and 66.91 for one-bit neighbors. Mean wrong answers were 91.94, 91.00 and 99.38 respectively. These dependent simulations do not add independent trials.
- **Limits.** These are project-authored binary tasks. The candidate grammar favors structured changes. Even the scattered tasks sample a constrained partition. Nothing here proves broad superiority, autonomous primitive discovery, independent validation, repair or AGI. Label budgets were matched, computation was not. No Windows or hosted CI run is claimed.

### Reproduction

Extract the checkpoint and run from its root with Python 3.12 or 3.13. The offline verifier requires only the standard library. It recomputes the finite alternatives independently as sets, checks probe choices and monitoring results, scores the controls and runs all 46 tests.

```
python -B verify6.py
```

To repeat every new live experiment with the original two ZIPs, use the following command. The pinned archives are extracted temporarily. A new archive downloaded later may have a different digest.

```
python -B verify6.py "IX-Zero-main(3).zip" IX-Vincent-main.zip
```

The previous integration benchmark remains available through verify.py with the same optional archive arguments. The main Study 06 sample and the fresh sample matched across Python 3.12.16 and 3.13.5 on Linux. The primary repeat reversed job order. The added live control confirmation was run on Python 3.12. The limited API and subprocesses assume trusted source snapshots. They are not a security sandbox.

### Evidence map

- PROTOCOL6.md and freeze6.sha256 specify the original test. FOLLOWUP.md and fresh.sha256 document the later, separate stress test. These local records are not third-party timestamps.
- results6.json.gz and cross6.json.gz contain the original cases and the reverse-order repeat. holdout6.json.gz and holdout313.gz contain the fresh cases. confirm6.gz records the extra live controls. All are compressed JSON.
- summary6.json and fresh-summary.json contain outcomes, layout splits and leave-one-seed-out checks. score6.py, stress6.py and verify6.py reconstruct them. Missing counter fields in the follow-up represent zero.
- Each of the seven main policies has one probe per world. Identical probe-label pairs within a case reuse the same detached monitoring result. This means 250 distinct monitor executions in the primary sample and 474 in the follow-up, plus 768 separate live checks for the two added controls. The monitor copies all start from the same pre-feedback state.
- history/ contains the prior README, inventory and fresh Study 05 regression log. The original Study 05 ZIP digest is b4b7be73f6672bcc15c0c39871b62ef0158008be3e09d5374efebdd20c179bf8. Other inherited files support the existing Study 05 workflow.

