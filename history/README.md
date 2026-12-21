# IX-Julius | Study 05
## Live parent integration • 20 December 2026

**Decision.** Keep the two engines separately executable. Julius can now run selected Zero and Vincent reasoning paths on the same inputs, freeze their proposals and audit them through one interface. A separate experiment shows that a question selected by Vincent can trigger withdrawal of a learned Zero capability. A simpler input-coverage rule matched its detection count. Preserve that control in Study 06.

This report describes the integration experiment. The parent ZIPs are external inputs. Neither source tree was modified or redistributed. There is no pretrained model, network-based inference, background agent or GitHub action required for these tests.

### Reproduce the experiment

Extract the ZIP and open a terminal inside the extracted folder. Python 3.12 or 3.13 with the standard library is sufficient. Windows users can substitute the Python launcher for the interpreter command if needed.

**Offline audit.** Check hashes, reconstruct both recorded runs, compare all decisions against Study 04, rescore the diagnostic and run the tests.

```
python -B verify.py
```

**Fresh execution.** Pass both original ZIPs, in either order. Use absolute paths if they are not in the current folder. The verifier first performs the offline checks. It then executes a new forward campaign, diagnostic and label controls in temporary storage. Allow space for roughly 1 GB of expanded parent data plus working memory. The ZIP bytes are pinned. New downloads of the same projects can differ.

```
python -B verify.py "IX-Zero-main(3).zip" IX-Vincent-main.zip
```

**Save a new campaign.** Choose an unused output path. Add --reverse to reverse cases, worker launch order and unlabeled inputs. Set --workers 1 to reduce peak concurrency.

```
python -B campaign.py "IX-Zero-main(3).zip" IX-Vincent-main.zip --out fresh.json.gz
python -B compare.py fresh.json.gz
```

### What ran

| Per run | Count |
|---|---:|
| Shared cases | 218 |
| Zero calls | 218 |
| Vincent calls | 218 |
| Additional Zero raw tree controls | 96 |
| Raw forecast slots, including controls and abstentions | 11,168 |
| Frozen validation views | 654 |
| Decision records | 4,482 |

The forward run used Python 3.12.16. The reversed run used Python 3.13.5. Both ran on Linux. All raw values, work counters, selected probes, validation failures, missing readings, origins and final decisions matched the previous checkpoint after realigning indices. Host timing and commitment digests can differ between runs. Each run produced 2,498 single-engine answers, 817 agreements and 1,167 withheld decisions. The 1,494 target rows are reused under three validation policies. These figures establish reproducibility. They do not measure a new accuracy gain.

The forward workers consumed approximately 53.86 CPU seconds for Zero, 24.45 for Vincent and 14.36 for the raw tree. These are process CPU sums including startup and imports. They exclude the coordinator and must not be tripled for the three policies. Clock time varies with concurrency. Evidence grants match within a case. Computational effort is unequal.

### How the live path works

1. The host prepares training pairs, unlabeled inputs, disjoint roles and an evidence origin. Batch builds the Study 04 episodes. The scalar and spatial adapters validate their native envelopes.
2. Each worker receives only the domain, training examples and unlabeled inputs. The host launches a fresh isolated interpreter and temporary working directory per call. The Zero paths use the width-two table or raw tree, minimum-cost numeric search and native grid solver. Vincent uses factorization, preferred numeric reasoning and expanded spatial search.
3. A request digest associates the arm and payload with its response. Each episode also checks a context-specific ticket. The host charges attempts before dispatch and rejects malformed replies, worker errors or missing offers. These identifiers check consistency. They do not authenticate an untrusted process.
4. All three policies freeze before the first validation callback. The callback supplies only allowed labels per view. The raw tree never casts a deciding vote. Every issued answer remains conditional.
5. The verifier alone reads archived forecasts. It compares full per-target decisions and replays the coordinator with captured responses to verify the event records. The main campaign does not import the archive loader.

### Cross-engine experiment

The diagnostic runs a separate interactive protocol. It is not part of the 218-case comparison. Zero first learns a two-input XOR operation. It then learns a three-input rule by calling that operation inside a second program. Each of 16 seeds required an actual nested call. Without the earlier tool the same width-two table learner admitted zero of the 16 downstream programs. A full decision tree could have different results.

Vincent independently examined the downstream examples and suggested one check covering unfamiliar combinations of inputs. The host acquired its label from the synthetic environment only after Zero committed predictions. Zero monitored the chosen point on a detached copy of the learned state. Each policy had a one-label monitoring budget.

| Environment and probe | Withdrawals out of 16 | Correct | Wrong | Withheld |
|---|---:|---:|---:|---:|
| Stable, shuffled | 0 | 128 | 0 | 0 |
| Stable, Vincent | 0 | 128 | 0 | 0 |
| Changed region, shuffled | 2 | 28 | 84 | 16 |
| Changed region, Vincent | 16 | 0 | 0 | 128 |
| Isolated exception, shuffled | 0 | 112 | 16 | 0 |
| Isolated exception, Vincent | 0 | 112 | 16 | 0 |

Zero withdrew the whole downstream capability on contradiction. Compared with shuffling, Vincent's probe prevented 84 wrong forecasts and also suppressed 28 correct ones. Julius did not repair the changed rule. The deliberately hidden region favors coverage checks. Two of twelve legal probes reveal the regional change, making the expected random detection rate one in six. The isolated exception is unreachable from the pool.

A post hoc check applied Study 03's simpler projection selector to those same pools. It selected an informative point on all 16 seeds, choosing the identical point as Vincent on ten. This comparison uses the known law to score probe locations. It does not add another live monitoring arm. The integration works, but the extra cost of Vincent's search has yet to earn a performance advantage. The diagnostic reproduced byte for byte on both local Python versions.

### Verification boundaries

The live negative controls use one representative case per domain. Flipping every hidden target label left requests, raw forecasts, probe choices, audit results and decisions invariant. Changing initial audit labels preserved packets, raw forecasts and probe choices while changing post-freeze evaluation. Separate tests simulate a timeout, missing parent, stale binding, invalid output length, duplicate use, unauthorized labels and failed process. Fault tests are simulations. A failed batch raises an exception and returns no decisions. The observed attempt log counts failures and elapsed time, without claiming CPU usage for a killed worker.

The process boundary is for reproducibility with trusted local code. It is not a hostile-code sandbox. The fixed input sizes belong to the current benchmark adapters. No general conversational interface, learned router, universal validator, primitive invention or AGI claim is included. Windows and hosted CI have not been run.

### Evidence and research notes

- julius/live.py implements the coordinator. julius/core.py preserves the Study 04 contract. julius/worker.py and julius/spatial.py adapt the unchanged parent paths. tasks.py generates the cases.
- forward.json.gz and reverse.json.gz hold raw values, probe choices, resource measurements and full reports. fixtures.json.gz and traces.json.gz preserve the Study 04 reference data. replay.py is the earlier reference utility. Do not regenerate reference data during a live comparison.
- CROSSOVER.md and protocol.sha256 record the diagnostic design. diagnostic.py controls the conversation with julius/interaction.py. diagnostic.json contains seed-level feedback, program dependencies and forecasts. controls.json records the label checks and post hoc probe comparison.
- previous.log, tests.log and verification logs document local checks. Study 04 archive SHA-256 is 2ce078144c712c5f61c1336a970d48d20f0b480b5a9d19bb0ad03c12913854a5. The two required parent digests and revisions are in julius/live.py.

**Study 06.** Test adversarial questioning on fresh, less favorable changes. Give the challenger no family identifier. Compare Vincent with shuffled, distance, projection-only and simple disagreement probes under equal label grants. Include harmless changes, undetectable exceptions and cases where disagreement is uninformative. Report what is lost when an entire capability is withdrawn. Preserve the current benchmark as a regression suite.
