# IX-Julius | Study 07
## Adaptive reasoning and resource allocation | 20 December 2026

**Keep the selector experimental.** Choosing when to request feedback saved 44 observations compared with always using distance weighting. The selector also made 17 additional errors and withheld 16 additional answers. It missed the primary criterion on both runs and every leave-one-seed-out comparison. Existing default behavior stays unchanged.

### What changed

The new dispatch function in julius/router.py chooses one of five actions before feedback. It can skip, count one-bit neighbors, use a distance-weighted kernel, challenge Zero's incumbent rule with Study 06 alternatives, or ask Vincent's native coverage engine. A zero label grant forces a skip. The host can restrict allowed methods. This is a one-step label budget. CPU is measured and priced, with no hard CPU budget.

The selector learns from 144 archived Study 06 layouts. It finds similar layouts using seven distance statistics and estimates each method's cost from earlier outcomes. Historical labels come from the experiment designer. The estimator has no access to the current seed, layout name, hidden labels or other methods' live results. The benchmark runs the fixed alternatives separately. Vincent and the challenger fall back to the first eligible point if they offer no choice.

### Main test

Twenty fresh seeds each produced four layouts. Each of the 80 cases used the same precommitted choice in four possible worlds, yielding 320 decisions and 2,560 target answers per method. Zero actually acquired and called a nested tool. The worker tested each distinct observation on a separate copy of that state. The 337 distinct probe and label pairs per run served all strategies. Counts below are per strategy, with shared responses charged each time they would be needed.

Primary loss charges 6 per wrong answer, 1 per withheld answer, 0.25 per label and 0.02 per measured CPU millisecond. Lower is better. The prices are assumptions. CPU includes planning and native monitoring, excluding shared training, forecasting and transport. These are incremental costs on Linux. The first run used Python 3.12.16. Python 3.13.5 reversed case, policy and world order.

| Strategy | Correct | Wrong | Withheld | Labels | Loss without CPU | Loss 3.12 | Loss 3.13 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Distance weighting | 1,936 | 344 | 280 | 320 | 2,424 | 2,427.17 | 2,427.03 |
| One-bit neighbors | 1,879 | 353 | 328 | 320 | 2,526 | 2,529.16 | 2,529.00 |
| Adaptive | 1,903 | 361 | 296 | 276 | 2,531 | 2,536.83 | 2,536.70 |
| Skip | 2,120 | 440 | 0 | 0 | 2,640 | 2,640.01 | 2,640.01 |
| Julius challenger | 1,765 | 363 | 432 | 320 | 2,690 | 2,694.74 | 2,694.61 |
| Vincent coverage | 1,711 | 361 | 488 | 320 | 2,734 | 2,757.26 | 2,758.12 |

Distance weighting also had the best historical average under the primary prices. The adaptive policy chose neighbors 37 times, distance weighting 19, challenge 11, skip 11 and Vincent twice. It detected 18 regional shifts versus 21 for distance weighting, and triggered 19 unnecessary withdrawals on harmless changes versus 14. Its only layout advantage before CPU was on chains. At an error cost of 1 it always skipped and paid routing overhead. At 20 it always probed and still lost to distance weighting.

**Selective withdrawal remained unsafe in this simulation.** Holding only targets one bit from a contradicted probe would recover 163 correct answers and release 59 additional errors. Native blocking remained in force. A change confined to a single unobservable target escaped every method in all 80 cases.

### Paired follow-up

The frozen policy won on a second sample of ten fresh seeds with an AND or OR final operation. Per family, it returned 953 correct, 183 wrong and 144 withheld on 148 probes. The strongest fixed policy was skipping, with 1,060 correct and 220 wrong. The adaptive losses were 1,281.82 and 1,281.46 against 1,320.00 on Python 3.12. Both advantages survived removing each seed and reversing order on 3.13.

The two gates share input geometry and changed points. Their matching adaptive outcomes count as one paired finding. The seeds also changed relative to the main test, so the gain cannot be attributed to the gate. These authored six-bit worlds provide limited evidence about generalization. The experiment establishes neither autonomous expansion of computational intelligence nor AGI. Both remain open research questions.

### Reproduction

From this extracted directory, run the offline check using standard-library Python.

```powershell
python -B verify7.py
```

For fresh native runs supply both original, unchanged source archives. Adjust the paths for their location.

```powershell
python -B verify7.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The live runner checks the source hashes and revisions in julius/live.py. Use trusted snapshots. Fresh verification compares every non-timing field after validating each timing-dependent seal. Timings vary. Live scoring requires CPU clocks fine enough to resolve even a skip. Use Linux or WSL if the host reports zero-duration operations. Windows and GitHub Actions remain unverified.

- PROTOCOL7.md, freeze7.sha256 and model7.json record the initial design and estimated planning costs. The local digests provide integrity checks without external timestamps. train7.py reconstructs the model with the recorded tariffs during verification.
- live7.gz and reverse7.gz are compressed JSON. score7.py rebuilds summary7.json, including layout and world splits, prices and omitted-seed margins. A positive margin favors adaptive routing. Missing count fields equal zero. Offline checks use archived Vincent choices. Fresh runs invoke Vincent again.
- FOLLOWUP7.md documents the follow-up and the serialization fix. gates7 and gatesrev7 each have raw .gz evidence and a .json summary.
- history/study6 contains the previous guide, inventory and live regression log. Study 06 ZIP SHA-256 was bba04a105563b5da03fc23a75233fa7f4c26f7c0cf6e4b6437f63378a8fe55c5. Earlier workflows remain accessible via verify6.py and verify.py.

