# IX-Julius | Study 11
## Systematic bias and changing sources | 20 December 2026

**Decision**

Keep the change detector experimental. It detected 3,570 of 4,896 simulated switches and raised no false alarms in 1,632 stable-source episodes under the stated model. The best fixed schedule tied the adaptive planner on detection, target accuracy and total loss. That tie fails the requirement for a strict improvement. Existing defaults and both parent repositories remain unchanged.

The most important limitation is attribution. A source reversing its answers and a world changing underneath an honest source produced identical observations. When the world changed, Julius incorrectly blamed the source in 595 of 816 episodes and withheld judgment in 221.

### How the detector works

Zero and Vincent first make predictions from shared calibration data. Julius considers only the first six pool positions and can ask about a position only when both engines agree there. It considers two possible initial reporting directions, truthful or inverted, and allows that direction to switch once before any of the last three readings. The underlying deployment rule is either a binary threshold or a distance threshold. The experiment supplies the family. Each parent runs before simulated changes begin.

Julius considers every allowed combination of threshold and source history. It chooses a four-question tree to reduce unresolved target answers and uncertainty about whether a change has occurred. A reply removes incompatible explanations. An alarm requires every surviving explanation to imply a switch by the current round. A target requires agreement on its value. A separate calculation enumerates the best fixed sequence and verifies the optimal adaptive loss. Both use the same information and budget.

### Main experiment

Twelve new seeds and four layouts produced 48 calibration tasks. Each task has 17 threshold settings across two families and eight source histories. The 6,528 episodes share inputs. They are paired synthetic scenarios. Thirteen tasks had no supported probe. Their 1,326 switch episodes account for every missed adaptive detection. For the other 35 tasks, asking the same question repeatedly detected just as many changes and detected some sooner. Repeating alone could not establish any target values.

| Policy | Detected changes | Correct targets | Wrong targets | Withheld targets | Readings | Loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Adaptive | 3,570 | 10,192 | 0 | 42,032 | 19,040 | 49,104 |
| Best fixed sequence | 3,570 | 10,192 | 0 | 42,032 | 19,040 | 49,104 |
| Repeat one point | 3,570 | 0 | 0 | 52,224 | 19,040 | 59,296 |
| Sweep points in order | 2,154 | 5,976 | 0 | 46,248 | 19,040 | 63,112 |
| Assume constant direction | 0 | 10,590 | 4,834 | 36,800 | 16,796 | 151,068 |

The detector identified the final reporting direction in only 1,808 episodes. It withheld that judgment in 4,720. Detecting a change does not necessarily establish which answer was true. The adaptive approach tied the best fixed schedule after every single-seed omission.

Loss charges one unit for a withheld target, six for a wrong target, four for unresolved change status and 24 for incorrect change status. Lower is better. The score excludes computation, detection delay and direction identification. The constant-direction control stops early on contradiction. All counted observations are simulated, with no held-out labels given to the planner.

### Stress tests

Each condition uses 816 episodes. The main results depend on a stable underlying rule, a correct candidate family and at most one source change.

- A temporary inversion only on reading two produced 47 detections and 1,206 wrong target predictions.
- An omitted target-only change produced 177 wrong target predictions.
- A deployment reversal before reading three produced the same transcript as an honest-to-inverted source on all 816 paired cases, including 221 without observations. Julius made 1,289 target errors in the deployment reversal cases.
- A second reporter copying the first did not resolve the ambiguity. A second reporter remaining honest triggered quarantine on all 595 observable disagreements. Quarantine prevented target errors by withholding everything. The two-reporter conditions count both readings and are scored separately.

### Follow-up with a known reference

The primary failure motivated a second experiment on eight fresh seeds. Julius checks one previously measured training point and one live point in each of two time periods. The extra assumption is that the reference stays fixed and both readings in each pair experience the same reporting behavior. This changes information access and timing while keeping the four-reading maximum. The simulation includes simultaneous source and deployment changes. The known training value is an external reference.

| Condition for the selected live point | Source errors | World errors | Correct targets | Wrong targets | Withheld |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stable reference and synchronized readings | 0 | 0 | 17,176 | 0 | 17,640 |
| Reference changes with deployment | 1,836 | 1,836 | 8,588 | 8,588 | 17,640 |
| Second live reading inverted relative to its reference | 0 | 3,672 | 0 | 17,176 | 17,640 |

Of 4,352 cases per condition, 680 lacked an eligible live point. In the stable reference condition Julius correctly classified both causes in the remaining 3,672 cases. Choosing the live point to reduce uncertainty yielded 8,776 more correct targets than using the first supported point at the same 14,688 readings. That same choice increased exposure to errors when the reference assumption failed. The method cannot establish the reliability of its own reference.

### Reproduction

From the extracted directory, run the standard-library offline checks.

```powershell
python -B verify11.py
```

For fresh inference, supply both original ZIPs. Adjust paths to their location.

```powershell
python -B verify11.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The verifier checks manifests, regenerates schedules from archived parent outputs, independently calculates optimal costs, reconstructs responses and scores, and runs unit tests. Fresh mode checks the pinned ZIPs and executes trusted parent code. Python 3.12.16 and 3.13.5 on Linux yielded matching decoded results with reversed case order. Windows and GitHub Actions remain unverified.

- julius/change.py implements planning and detection. study11.py generates live11.gz and reverse11.gz. score11.py produces summary11.json and the two trace archives. Source patterns are ordered from first to fourth reading, with 1 meaning inverted.
- julius/reference.py implements the paired reference method. reference11.py produces ref11.gz, revref11.gz and ref11.json. All .gz files contain JSON.
- PROTOCOL11.md and FOLLOWUP11.md separate the main design from the exploratory check. The two digest files provide local integrity checks without external timestamps.
- history/study10 contains the previous guide, inventory and fresh verification log. Study 10 ZIP SHA-256 was 1067fa318d6fc3b5a031e506b1775177a0e1497dd59f0a65b90a7372966d7ef1.

