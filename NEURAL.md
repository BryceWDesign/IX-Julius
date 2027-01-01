# Hybrid neural experiment

The default neural path handles six-bit binary tasks. An optional projection experiment also accepts six bounded integers per input for binary classification. It starts from deterministic random features with zero readout weights. There are no downloaded weights, external inference calls or additional packages. Use Python 3.12 or 3.13 from the repository root.

```powershell
python -B -m julius neural example-bits.json
python -B -m julius neural example-bits.json --adapt --source lab-v1 --save "$env:TEMP\julius-first.json"
python -B -m julius neural example-bits.json --source lab-v1 --resume "$env:TEMP\julius-first.json"
python -B -m unittest -v neural_tests
python -B bench_neural.py
python -B compare_neural.py
```

The second command refuses to overwrite an existing file. Replay requires the same starting size, source revision and every previously learned row in train, with unchanged labels. Supply a cumulative request to learn additional rows and save to a fresh path. Keep the earlier file to roll back. Checkpoints contain plaintext observations and adaptation decisions as replay instructions. Use trusted local files with the same code and interpreter. The digest checks accidental changes only. No already learned input can move into audit, pool or targets. A hidden change in the underlying rule can invalidate learning. Start fresh when the source changes.

## Larger selective population

The separate [population path](POPULATION.md) supports an explicitly allocated 22,000-unit bank, bounded group recruitment and sparse readout fitting. It preserves this original learner, including its cap and checkpoint semantics. The larger path is task-local and does not modify the legacy local-plasticity process.

## Computation and limits

Each of 999 units belongs to one of 27 groups of 37. Each receives eight distinct intra-group signals. The two-tick leaky integrate-and-fire encoder starts at zero per sample, leaks by 0.65 and resets by subtracting 0.8 on a spike. A fixed random projection supplies the scalar query and key. A softmax over twice the query-key product weights five-knot piecewise linear splines plus an event term. The SiLU query gates this sum. A residual path includes the original projection, voltage and spike count. A tanh output goes to a common linear readout. The resulting score is clipped to [0,1]. Distance from 0.5 is an uncalibrated margin.

Online updates train readouts and spline knots with a clipped residual and local derivatives. This is a small hybrid reservoir with scalar attention. There is no full Transformer stack, backpropagation through spike times, persistent membrane across examples or biological simulation. The network learns different weights per unit. Functional specialization requires separate evidence.

* Micro control ranks each unit's edges by accumulated absolute gated contribution and proposes retaining enough to cover 80 percent. This reduces work only if accepted.
* Group control proposes removing the group with lowest mean absolute readout. Growth trains up to 37 additional units under the 4,096 cap. New units compete with an extra training pass on the current network.
* System control reuses fixed encoder signals across training epochs and coalesces duplicate predictions in a frozen batch. The existing fixed and adaptive SQLite replay caches remain independent. There is no whole-system scheduler or guaranteed speedup.

Use --size to select 2 through 4096 units. Without --adapt the structure stays fixed. With --adapt each new stage needs at least eight new rows. The last fifth (minimum two) of new training rows is reserved for selection, then learned once. Candidate changes run on copies. Pruning must reduce a proxy for work (units plus active edges) without increasing validation mistakes or mean squared error. Growth must reduce mean squared error by more than 0.001 against the current selection, beat the equal-training control and avoid extra mistakes. An extra pass alone can be retained if it improves validation error without extra mistakes. Selection reuses a small validation set and can overfit. JSON changes record the trials. No background learning runs.

## Integration and evaluation

The CLI calls the same pinned native Zero and Vincent engines as live. Baseline decisions remain accessible in baseline. Neural scores for all inputs are frozen before using audit and selected probe labels. An experimental fill requires perfect agreement on those checks, a margin of at least 0.10, abstention by both Julius and direct rules, and no parent conflict. Scores are fallible even after these checks. The live command and evidence store remain unchanged.

The population screen in neural-screen.jsonl uses four seeds per family across majority, switch, three-bit parity and table tasks. Each case has 24 fitting rows, eight extra selection rows only for auto, and 16 held-out targets. Size 0 is three-nearest neighbors. Correct totals out of 256 were 168 for neighbors, 173 for 32 units, 169 for 256, 172 for 999 and 175 for auto starting at 999. Adaptive selection used extra information and compute. It accepted ten edge reductions and ten group removals, with no growth accepted. The small-network growth test exercises a separate example. Timings include concurrent workloads. No speed or superiority claim follows. The live comparison script independently scores all 24 existing binary regression requests and the raw ungated classifier. These known synthetic cases cannot establish general intelligence or independent real-world generalization.

## Optional interaction features

Run `python -B -m julius neural example-bits.json --interactions`. This option preserves the original live and neural defaults. It also works with --adapt. The two modes use separate checkpoint formats. Keep the original checkpoint to replay its original mode.

Each unit now optionally receives a signed product of a subset of input bits in addition to its ordinary projection. The 63 nonempty masks cycle deterministically with a stride of 37. Each unit still runs its spiking encoder, contextual gate and spline connections. After local learning, a sparse linear readout fits the final hidden activations to signed labels using greedy residual updates, with a bias and at most 16 steps. The readout is reconstructed on replay. The original readout still guides local plasticity and optional structural selection. A training residual of 0.75 or greater on any example blocks all fills in this mode. The original audit, probes, conflict and margin checks also apply.

Run `python -B interaction_audit.py` to compare four policies using the same live parent outputs. The script emits one JSON record per case. The previous arm uses the original adaptive learner. The hybrid arm uses 999 units with interaction features and fixed structure. The basis control uses the same sparse fitting method directly on 63 signed products, bypassing the neural network. Raw counts force predictions before admission. The comparison changes both features and readout, so it cannot isolate individual mechanisms.

The original 24 requests include the nested rule used to develop this extension. The 36 additional cases use six randomized partitions and six functions per partition. Each case supplies 40 training examples, four audits, a pool of 12 and eight protected targets. Random labels are a negative control. No target label enters fitting or admission. This experiment covers only synthetic binary inputs. Perfect checks on observed examples cannot guarantee correct unseen answers.

## Learned projections and sparse execution

```powershell
python -B -m julius neural example-bits.json --specialize
python -B -m julius neural example-classification.json --specialize
python -B -m julius neural example-bits.json --specialize --adapt
python -B specialization_audit.py
```

The new switch implies --interactions. In bits mode the parent protocol requires 40 training rows. For the numbers example it requires 10 training rows. Both examples use four audits, a pool of 12, and eight targets. All inputs must be distinct. The numeric experiment uses exactly six integers between -6 and 6, divides each by six and accepts binary labels only. Variable-length sequences, general regression and grids remain outside this learner. The original live command still handles its existing domains.

### Learning and admission

After training the base units, the learner proposes new encoder weights and biases for five evenly spaced units. It fits regularized logistic projections to signed labels by stochastic gradient descent for 80 passes. One projection sees all training rows. The other four omit different folds. The proposed units retain their spike integration, spline edges and attention. They replace the corresponding encoders only in a temporary inference view. A proposal needs both classes, at least ten examples, at least five units, a separating full-data projection and no wrong non-abstaining votes in the combined training check. At most a quarter of those checks may abstain. Otherwise the original product-feature readout is fitted. This is selection on training data, not independent validation.

For a selected projection model, each unit must agree with the aggregate sign with absolute activation at least 0.20. A disagreement returns 0.5 and blocks that proposal. On any required audit or selected probe this also blocks the entire projection batch. The original evidence and abstention checks remain in force. Audit failure never triggers another selection attempt. Retain the previous checkpoint to undo a training update. Learned projections are reconstructed from cumulative observations. Checkpoint formats 3 and 4 separate specialized bits and numbers from the two earlier modes. The live engine's fixed training counts limit the usefulness of incremental learning across CLI calls.

### Execution cost

For a frozen readout, only output units with readout entries and their directly referenced encoder signals are needed. Neighbor activation does not feed another activation recursively. The evaluator skips unused groups, evaluates each required encoder once per distinct input and reuses repeated batch scores. The result's execution object counts groups, encoders, output units and cache hits. This optimization applies to the product readout and learned projections. It does not accelerate parent startup, learning, adaptation or evidence checks. No GPU or general system scheduler is used.

The audit script compares both native engines with optional neural fills. The bits control uses the earlier product learner with equivalent sparse execution. The numeric control uses the original combined policy. Eight seeds generate threshold, parity, selector and random-label bits tasks, plus sign, contrast, sum and random-label numeric tasks. Each has eight protected targets. Predictions are evaluated externally. The final three rows measure median scoring time for 64 distinct binary inputs over five alternating trials per method. Both methods must reproduce the original full feature calculation exactly. The probe stream is deliberately small. Generalization to new domains and sustained autonomous learning remain unverified.
