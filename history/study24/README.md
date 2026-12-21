# IX-Julius | Study 24
## Intrinsic inquiry and autonomous question generation

Julius can now generate a six-bit experiment without a supplied list of candidate questions. It asks for an observation, rules out incompatible explanations, and chooses the next question from the remaining possibilities. It can also stop when there is nothing useful to ask under its current assumptions.

**Decision. Keep this optional.** Directed inquiry needed 22 fewer replies than a simple balanced split on the primary supported tasks, but it answered two fewer targets correctly. Its small cost advantage did not survive every leave-one-seed-out comparison. Intrinsic inquiry also fell short of the balanced control. Neither method identified changes that occurred only on protected targets.

This is a bounded question generator. The search space and allowed rules are supplied by the implementation. A person or a trusted environment must supply replies. No language model, network connection or parent ZIP is needed for this feature. The Study 23 operating modes and existing prediction defaults remain available.

### Try it in PowerShell

Extract the folder. Use Python 3.12 or 3.13 with the standard library. Run init once for a new local store. An existing Study 23 store is also compatible. Use a fresh inquiry name for each run.

```powershell
$db = Join-Path $env:LOCALAPPDATA "IX-Julius-24.sqlite3"
python -B run23.py $db init
python -B run23.py $db mode exploratory
python -B run24.py $db start demo example24.json
```

In this demonstration the answer is 1 when at least two of bits 2, 4 and 5 are 1, counting from the left. The first generated input is 100011. The four fixture replies are 0, 1, 1 and 0. These replies apply only to this example.

```powershell
foreach ($bit in 0,1,1,0) {
    $q = python -B run24.py $db show demo | ConvertFrom-Json
    $q.decision.prompt
    python -B run24.py $db answer demo $q.anchor demo-v1 $bit
}
python -B run23.py $db status
```

The four replies narrow 37 possible rules to 2. Julius answers 15 of 16 targets correctly and withholds the remaining one. It returns to rest at the local budget limit. Reopening with show does not spend another question. The anchor and source bind each reply to the outstanding question. An old reply cannot be applied to the next question.

### Define another inquiry

Supply a JSON object with a versioned source name, known observations, optional protected targets, forbidden inputs, a selector and a limit. The following example has no target list and lets Julius decide what to investigate.

```json
{
  "source": "switchboard-v1",
  "known": [[[0,0,0,0,0,0],0], [[1,0,0,0,0,0],1]],
  "forbidden": [[1,1,1,1,1,1]],
  "method": "intrinsic",
  "limit": 4,
  "tolerate": 0
}
```

- Intrinsic inquiry ranks questions by their expected effect on other accessible inputs. Directed inquiry uses a nonempty list of unlabeled target inputs instead. Split simply divides surviving rules as evenly as possible. Use the lowercase names intrinsic, directed or split.
- For a completed main binary job in the same database, supply a job ID instead of known and targets. For example, use `{"source":"bench-v1","job":"demo","method":"directed","limit":4}`. The bridge reads only consumed training, audit and selected probe observations. It protects all job targets. Withdrawal of the source job blocks further inspection and replies. Inquiry outputs cannot change the original job.
- Each input is six binary integers. Each observation pairs an input with a binary answer. Keep known, forbidden and target inputs distinct. By default every other point in the 64-input domain can be proposed. Include every prohibited input in forbidden. The CLI never executes the proposed experiment itself.
- Limits range from 1 to 16 questions. Each issued question spends one exploratory unit before being shown. A pending reply remains stored. If you manually leave exploratory mode, return to it to answer, granting budget while resting if necessary. A closed inquiry returns the controller to rest. It cannot be reopened under the same ID.
- A null prediction means unresolved. Reasons include identified, resolved, inconsistent, no_distinguishing_input, no_one_step_gain and budget. A zero one-step gain does not rule out useful multi-step experiments.
- Tolerance defaults to zero. A value of one admits rules with at most one disagreement across the entire history. This changes the model assumption. It does not locate a faulty source with certainty. The latest trial evidence below explains the tradeoff.

### How selection works

The library contains 4,524 distinct Boolean functions representable on at most three of six coordinates. Equivalent truth tables count once. Each compatible function receives equal weight for question ranking. For each admissible input Julius calculates how many other unknown answers would become unanimous on average over its two possible responses. Ties favor larger reductions in summed prediction variance, then more balanced splits, then input order. The reported fractions are exact under that model weighting. They are not calibrated probabilities about the outside world.

### Results

The primary study used 32 seeds, 12 initial labels, 16 protected targets and up to four questions per world. The supported families were XOR, majority, switch and random three-input tables. All methods used the same hypothesis library. No method made an error in the supported group.

| Selector | Correct / 2,048 | Withheld | Questions | Loss |
|---|---:|---:|---:|---:|
| No questions | 1,258 | 790 | 0 | 790 |
| Random | 1,727 | 321 | 371 | 413.75 |
| Study 23 novelty | 1,845 | 203 | 320 | 283 |
| Balanced split | 2,033 | 15 | 256 | 79 |
| Intrinsic | 2,008 | 40 | 250 | 102.5 |
| Directed | 2,031 | 17 | 234 | 75.5 |

Loss charges six per wrong answer, one per withheld and one quarter per question. JSON loss4 is four times this loss. Directed inquiry beat split by 3.5 units overall. Removing one seed reversed the lead by 0.75 units in the worst case. The Study 23 baseline ranks the same generated inputs by gaps in coverage. It did not have to generate its own candidate set.

**Failure modes.** On four-bit parity the directed method produced 26 correct, 38 wrong and 448 withheld. With a single corrupted training label on three-bit XOR it produced 115 correct, 61 wrong and 336 withheld. When only target answers were inverted, it gave all 512 answers incorrectly. The visible observations and question sequences were identical to ordinary XOR. Protected targets were never queried. No selector can distinguish these paired worlds from those observations alone.

### Follow-up on 32 new seeds

| Directed selector | Exact correct / wrong / held | One mismatch allowed, correct / wrong / held |
|---|---:|---:|
| Clean supported tasks | 2,013 / 0 / 35 | 1,277 / 0 / 771 |
| One flipped initial label | 639 / 270 / 1,139 | 1,737 / 0 / 311 |
| Four-bit parity | 28 / 36 / 448 | 129 / 253 / 130 |
| Hidden target reversal | 0 / 512 / 0 | 0 / 421 / 91 |

On noisy supported tasks the tolerant method spent 464 questions versus 100 for exact matching. It gave up substantial clean coverage and made more errors outside the grammar. This extension was designed after the primary run. No default change was made.

### Verification

Run `python -B verify24.py` for the offline checks. To additionally repeat the Study 23 parent comparisons, run `python -B verify24.py "..\IX-Zero-main(3).zip" "..\IX-Vincent-main.zip"`. The pinned parent archives are separate. The workflow is configured for Linux and Windows. Only Linux was run here.

The verifier reconstructs both studies, compares decoded forward and reverse traces and checks the paired hidden worlds. The CLI demonstration runs across separate processes. See PROTOCOL24.md, FOLLOWUP24.md, summary24.json and fresh24.json. The primary selector source is retained in julius/curiosity_original.py. The Study 23 archive digest was 4b4e46a62c50c7bb16c2f6f14a3e8fa5326de93fa059dcd97c096252efafed3f. Its guide and native retest are in history/study23. The inherited arc17.zip retains its own Apache 2.0 license.

