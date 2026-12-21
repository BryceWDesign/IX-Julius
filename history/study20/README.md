# IX-Julius | Study 20
## Integration milestone and comparative audit

Julius coordinates selected Zero and Vincent solvers in one bounded decision process. It accepts a batch, collects predictions before receiving audit labels, validates the solvers against the same evidence and withholds unresolved answers.

**The two engines complement each other. A performance advantage over simpler methods remains unproven.** The retained coordinator gave 615 correct answers on 894 fresh targets. The direct rule library gave 710. A new combined option tied the library on the primary cases and tied a simple domain switch on every follow-up prediction. Keep it optional.

### Quick start

Extract the folder. Python 3.12 or 3.13 with the standard library is sufficient for the offline audit.

```powershell
python -B verify20.py
```

This checks manifests, reconstructs the original and new campaign decisions from stored proposals, compares forward and reverse runs, rescores the interface and runs 208 tests. To rebuild and verify the cumulative Studies 5 through 19 in separate temporary directories, add `--history`. The historical scripts use their original manifests and test files.

**Live inference requires the pinned parent archives.** Keep both original ZIPs outside this directory. The following commands assume they are one folder above it.

```powershell
python -B run20.py example-bits.json "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
python -B run20.py example-numbers.json "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
python -B run20.py example-grids.json "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

To repeat all three milestone inference campaigns, run the following command.

```powershell
python -B verify20.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"
```

The loader checks archive bytes and revisions against julius/live.py. New downloads may differ. Only use trusted parent sources. The workers execute Python code in separate interpreters and temporary directories. They are not a security sandbox. Allow roughly 1 GB of temporary storage. No external model, inference service or GPU is required.

### Using the batch interface

Use one example as the input template. The top-level fields are domain, train, audit, pool and targets. Each of the first three data groups consists of input and answer pairs. Targets contain inputs alone. All inputs must be distinct. The host supplies the pool labels. The coordinator selects two pool positions by input projection coverage before reading their labels. Each worker receives training examples and unlabeled inputs only.

| Domain | Train | Audit | Pool | Targets | Input |
|---|---:|---:|---:|---:|---|
| bits | 40 | 4 | 12 | 8 | Six binary integers |
| numbers | 10 | 4 | 12 | 8 | Two to eight integers from -6 through 6 |
| grids | 5 | 1 | 4 | 3 | Rectangular arrays with dimensions 3 to 6 and colors 0 through 3 |

The examples use these role counts. The adapters enforce training and total query sizes. Other partitions must also satisfy label and probe limits.

Each result lists decisions in target order. A null answer means withheld. The julius field reports the retained rule. A lone audited parent can answer, agreeing parents can answer, and disagreements are withheld. The binary raw tree is a comparison only. The direct field reports a separately audited training-fitted rule. The combined field can fill an abstention with that rule or withhold on conflicting evidence. It never overrides a parent conflict. Status describes the original parent decision. The response also includes zero-based pool probe positions, parent versions, audit flags and parent work counters. The direct library is excluded from those counters.

### What is integrated

| Studies | Current role |
|---|---|
| 1–4 | Parent inventories, comparative baselines and the episode contract |
| 5 | Live batch execution for binary, numeric and spatial tasks |
| 6–7 | Experimental challenger and resource selection |
| 8–12 | Separate experiments in shared memory, evidence quality, active inquiry, change detection and repair |
| 13–16 | Bounded feature reconstruction, composition and induction experiments |
| 17–19 | Experimental arbitration, counterexample search and correction validation |
| 20 | Command-line batch interface, optional direct control, comparative and historical verification |

The runtime connects the parent engines without modifying their archives. Studies 6–19 remain separately executable experiments. Their results do not establish that combining all policies improves performance. The batch runner does not maintain a persistent mind, retrain the parents or invent unrestricted primitives. Autonomous computational expansion and AGI remain open research questions.

### Evidence and release status

See [REPORT20.md](../../REPORT20.md) for full comparisons, failure analysis and research notes. The workflow under .github/workflows runs offline verification on Ubuntu and Windows with Python 3.12 and 3.13. Local verification ran on Linux. Hosted Actions and Windows remain unverified. This is a private research checkpoint. No GitHub publication or licensing change is included.

The parent ZIPs are separate. The inherited arc17.zip contains François Chollet's public ARC evaluation data and its Apache 2.0 license. Study 20 uses synthetic grid tasks. No new official ARC result is claimed.
