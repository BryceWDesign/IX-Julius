# IX-Julius | Study 10
## Active inquiry | 20 December 2026

**Decision**

Julius passed the two-question experiment when replies were truthful and the supplied candidate family included the actual rule. It recovered 721 additional correct answers with 30 fewer questions than the best fixed subset. Keep the planner experimental. Under systematically inverted replies, 7,146 of its released answers were wrong.

### What changed

The planner builds a decision tree before seeing the answers. Each possible question splits the candidate explanations. It evaluates the best follow-up for each reply, including stopping early. It releases a target only if every remaining explanation gives it the same known value. If no candidate matches the feedback it withholds the entire batch.

For example, in seed 101000, layout relations, binary threshold family, Julius first asked about pool index 11. A zero reply sent it to index 1. A one reply sent it to index 0. Across the nine candidate thresholds, this tree withheld 11 target answers compared with 18 for the best fixed subset at the same 18 total probes. The stored tree uses zero-based indices.

Zero acquired a nested capability and Vincent supplied audited forecasts from the same 44 shared calibration rows. Julius used only agreed baseline values. It could neither probe nor release a point without that agreement. Eight of 48 tasks lacked any agreed baseline and remained in the totals. The parent engines ran before the simulated change. Julius then reasoned about how their baseline might change. This experiment did not retrain or repair either parent.

### Main experiment

Twelve new seeds, four layouts and three supplied families produced 144 planning problems. Enumerating 35 settings per task yielded 1,680 episodes with eight targets each. These are related counterfactuals. The first two families change answers above a threshold on a binary rank or distance. The third explicitly allows an invisible change to the first target. The experiment gives that family twice the settings of the binary threshold family. The host supplies the family, the eligible pool and truthful single-bit feedback.

| Policy | Correct | Wrong | Withheld | Questions | Loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Two-step adaptive | 8,741 | 0 | 4,699 | 2,762 | 5,389.5 |
| Greedy one-step | 8,678 | 0 | 4,762 | 2,742 | 5,447.5 |
| Best fixed subset | 8,020 | 0 | 5,420 | 2,792 | 6,118 |
| Seeded random | 6,026 | 0 | 7,414 | 2,800 | 8,114 |
| First available | 5,877 | 0 | 7,563 | 2,800 | 8,263 |
| No questions | 0 | 0 | 13,440 | 0 | 13,440 |

Loss charges six units per error, one per withheld answer and 0.25 per question. CPU is excluded. The no-question policy faces conflicting candidate rules even when the baseline is known. The planner's zero errors follow from the completeness and truthfulness assumptions plus unanimous release. This is a test of information gained under a budget.

An independent enumeration checked the optimal cost and question count for the adaptive and fixed plans. The adaptive advantage over the fixed subset survived removing each seed. The second action depended on the first answer in 119 of 144 trees. Compared with greedy inquiry, looking ahead added 63 correct answers and cost 20 extra questions. The first target stayed withheld in all 864 blind episodes.

### Where the assumptions failed

- Reversing every reply produced 1,902 correct answers, 7,146 errors and 4,392 withheld. No observed path eliminated every candidate. Internal consistency failed to expose the misleading reports.
- Adding a hidden change only to the first target while leaving it out of the candidate set caused 316 errors in 432 episodes. A planner can recognize only the ambiguity represented in its assumptions.

### Separate follow-up

After seeing the failure, I tested a model that considers two possible sources throughout an episode. One always tells the truth and the other always reverses the bit. The planner gets no indication of which applies. It used eight fresh seeds and the threshold and distance families. Each condition covered 4,352 targets.

| Reply behavior | Trusting planner errors | Expanded planner correct | Expanded planner errors | Expanded planner withheld |
| --- | ---: | ---: | ---: | ---: |
| Always truthful | 0 | 1,116 | 0 | 3,236 |
| Always reversed | 2,676 | 1,116 | 0 | 3,236 |
| Reversed only on second question | 921 | 749 | 901 | 2,702 |

The expanded planner tied its best fixed subset on all three conditions. It recovered some useful answers under consistent inversion but gave up 2,042 correct answers on honest feedback. Switching behavior broke the assumption. The initial follow-up implementation erased target values in the reversed candidate set. The corrected runs preserve them and include a regression test. FOLLOWUP10.md records the fix. The primary experiment used separate code.

### Verification

From this extracted directory, run the standard-library offline check.

```powershell
python -B verify10.py
```

To rerun both native experiments, supply the unchanged source archives. Adjust paths for their location.

```powershell
python -B verify10.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The verifier checks inventory digests, reconstructs plans, enumerates the optimum independently, and rebuilds traces, summaries and follow-up scores. Fresh mode verifies and executes the trusted pinned parents. Python 3.12.16 and 3.13.5 on Linux produced matching decoded records with reversed task order. Windows and GitHub Actions remain unverified.

- julius/inquiry.py implements planning and execution. julius/polarity.py holds the separate source model. test_inquiry.py covers budgets, illegal probes, unknown targets, response handling and optimality.
- PROTOCOL10.md and freeze10.sha256 record the main assumptions. Local hashes provide no independent timestamp. study10.py produced live10.gz and reverse10.gz. score10.py produced traces10.gz, revtraces10.gz and summary10.json. Stored tree costs are in quarter units summed over candidate settings.
- follow10.py produced follow10.gz, revfollow10.gz and follow10.json. Each compressed file contains JSON. The Study 09 guide, inventory and fresh verification log are in history/study9. Previous archive SHA-256 was ae099a4ab1b649751498babb749b5b04e13125434507bfffd415bf9be8379625.

