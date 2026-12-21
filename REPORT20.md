# Study 20 | Results and research notes

## Primary comparison

Six new seeds per domain generated 138 cases from 17 earlier and six added families. The binary and numeric cases have eight targets each. Grids have three. Each of the 894 targets appears under three probe policies. Never count these views as independent observations. Training, audit inputs and selected probe labels are shared within a view. Parent compute costs differ. Each wrong answer costs six units and each abstention costs one.

| Projection view | Correct | Wrong | Held | Loss |
|---|---:|---:|---:|---:|
| Zero | 288 | 6 | 600 | 636 |
| Vincent | 459 | 0 | 435 | 435 |
| Require agreement | 132 | 0 | 762 | 762 |
| Julius | 615 | 6 | 273 | 309 |
| Direct rule library | 710 | 6 | 178 | 214 |
| Always abstain | 0 | 0 | 894 | 894 |

The primary vote had 489 sole-parent answers and 132 agreements. It had no explicit conflicts. Both fixed parent priorities reproduced the total. All six errors occurred on the binary one-flip family. Its law changes one scored answer while leaving every probe and training answer unchanged. More agreement cannot identify that exception from this evidence.

| Domain | Targets | Zero correct | Vincent correct | Julius correct | Direct correct |
|---|---:|---:|---:|---:|---:|
| Bits | 384 | 138 | 67 | 205 | 266 |
| Numbers | 384 | 96 | 320 | 320 | 336 |
| Grids | 126 | 54 | 72 | 90 | 108 |

The standalone Zero raw tree also gave 266 correct binary predictions with six errors. The direct binary method takes the first smallest consistent subset of input columns and withholds absent cells. Numeric and grid controls select the first training-consistent rule in an authored list of common transformations. This list overlaps the task generators. It is a deliberately strong control with a home advantage. The added six families accounted for 228 targets. The library answered all 228 correctly and Julius answered 178 correctly. These synthetic comparisons cannot establish broad intelligence or external generalization.

| Julius probe method | Correct | Wrong | Held | Loss |
|---|---:|---:|---:|---:|
| Projection | 615 | 6 | 273 | 309 |
| Distance | 627 | 18 | 249 | 357 |
| Random pool order | 638 | 48 | 208 | 496 |

Projection was the primary method specified before inference. Projection has the lowest penalty here, while random order yields the most correct answers. No universal error price is implied.

## Exploratory interface comparison

After inspecting the primary scores, I froze the direct library and added an optional three-way decision. On the original projection cases it scored 710 correct, six wrong and 178 held. Using the direct rule for bits and Julius elsewhere scored 676 correct, six wrong and 212 held. This is a retrospective comparison.

A second set used six fresh seeds per domain and 12 different families. It has 72 cases and 456 target positions. No method below produced an incorrect answer.

| Method | Correct | Held |
|---|---:|---:|
| Zero | 148 | 308 |
| Vincent | 202 | 254 |
| Direct library | 250 | 206 |
| Julius | 316 | 140 |
| Three-way option | 382 | 74 |
| Fixed domain switch | 382 | 74 |

The fixed switch was proposed after seeing the new scores. It matched all 456 predictions, including the abstentions. All 66 additional correct answers relative to Julius were binary. The direct library alone solved as many binary targets as the three-way option. Julius alone matched the option on grids and numbers. This supports complementary coverage, with no evidence that adaptive arbitration is necessary on these tasks.

## Verification record

- Studies 1–4 were extracted from their separate original archives. All inventories matched. Study 1 repeated its paired diagnostics with both parents. Studies 2 and 3 verified saved evidence. Study 4 checked the Study 3 source. See early20.log. These four original ZIPs remain separate.
- Studies 5–19 were rebuilt in temporary directories and passed their offline verifiers. See history20.log. Study 19 also passed both fresh inference runs in history/study19/retest.log. The original Study 19 archive digest was c37ccfee8cec0a8dc77968038dfd9fcd5617e1ad5f0b9b1a8e9b5a73338f9304.
- The 218-case historical campaign ran 532 fresh worker calls. All 11,168 raw forecast positions and 4,482 decisions across repeated views matched the pinned evidence. The new 138-case campaign ran 324 calls per pass. The follow-up used 168 per pass. Both new campaigns repeated in reversed order on Python 3.13. Scalar work and forecast records were compared after index normalization. Timing is excluded from cross-run equivalence.
- Three command-line examples matched their recorded follow-up outputs. The final native check repeated the original campaign and both new studies. See replay20.log. Parent tests outside these campaigns were not rerun in full.
- PROTOCOL20.md and FOLLOWUP20.md separate the studies. The hashes are consistency checks without independent timestamps. summary20.json includes every domain, family and method. fresh20.json covers the interface. audit20.json contains the retrospective switch comparison.
- A failed superiority criterion is an experimental result. The verifier checks reproducibility regardless of which method wins.

