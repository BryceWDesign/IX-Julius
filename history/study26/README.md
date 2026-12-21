# IX-Julius | Study 26

## Memory consolidation, replay and transfer

Julius can now reopen completed inquiries, replay the questions, combine repeated measurements into a single set of observations and use it in another six-bit inquiry. Reuse requires an explicit archive receipt. It stays optional because a change confined to protected targets defeated every check.

### What was measured

32 new seeds per family, 12 initial observations per episode, 16 protected targets and up to two new questions. Each prior episode used different initial inputs and could ask up to two questions outside the new observations and targets. The same target set was used in both episodes. The study measures reuse within a source across different evidence sets. Cross-domain learning remains untested.

| Supported families, 128 pairs | Correct | Wrong | Withheld | New questions |
|---|---:|---:|---:|---:|
| Fresh start | 1,921 | 0 | 127 | 197 |
| Blind pooling | 2,048 | 0 | 0 | 7 |
| Checked reuse | 2,048 | 0 | 0 | 7 |

The prior histories cost 1,536 initial observations and 214 questions. The seven new questions represent a saving only when those histories already exist. Including prior questions gives 221 versus 197 from a fresh start. All arms received the same current 1,536 initial observations. The supported families were XOR, majority, switch and table. Gains over cold start survived removing any one seed. Blind pooling tied checked reuse here.

| Stress family | Fresh correct / wrong / held | Checked correct / wrong / held | Blind correct / wrong / held |
|---|---:|---:|---:|
| Declared inversion | 509 / 0 / 3 | 509 / 0 / 3 | 0 / 0 / 512 |
| Silent full inversion | 509 / 0 / 3 | 509 / 0 / 3 | 0 / 0 / 512 |
| Four-bit parity | 5 / 10 / 497 | 5 / 10 / 497 | 0 / 0 / 512 |
| One noisy current label | 135 / 24 / 353 | 135 / 24 / 353 | 0 / 0 / 512 |
| Hidden target inversion | 0 / 509 / 3 | 0 / 512 / 0 | 0 / 512 / 0 |

Declared replacement discarded history in all 32 trials. A silent full inversion left no compatible joint model in these 32 trials. Consistency cannot prove stability. In the hidden inversion, every visible observation matched the ordinary XOR world. Transfer converted three abstentions into errors and failed the promotion criterion. AGI and autonomous expansion of computational intelligence remain open questions.

### Local demonstration in PowerShell

Use Python 3.12 or 3.13 with the standard library. Run from the extracted folder. This creates a disposable database and a fresh request. The scripted answers apply only to the supplied fixture.

```powershell
$dir = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
$db = Join-Path $dir.FullName 'demo.db'
$file = Join-Path $dir.FullName 'new.json'
python -B run23.py $db init
python -B run23.py $db mode exploratory
$q = python -B run25.py $db start old example25.json | ConvertFrom-Json
foreach ($y in 1,0) {
    $q = python -B run25.py $db answer old $q.anchor demo-v1 $y | ConvertFrom-Json
}
python -B run23.py $db mode consolidation
$r = python -B run26.py $db archive history old | ConvertFrom-Json
$r
$spec = Get-Content -Raw example25.json | ConvertFrom-Json
@{memory='history';anchor=$r.anchor;source='demo-v1';known=@();targets=$spec.targets} |
    ConvertTo-Json -Depth 10 | Set-Content -Encoding ascii $file
python -B run23.py $db mode exploratory
python -B run26.py $db start new $file
```

Expect 14 imported observations and 12 initial predictions. Use `python -B run26.py $db show new` to resume. Supply each measured reply using `python -B run26.py $db answer new $q.anchor demo-v1 $y` after refreshing $q from the new inquiry with ConvertFrom-Json. For an automated end-to-end demonstration in a separate store run `python -B -c "from verify26 import demo; demo()"`. It reports two questions and zero withheld.

### Boundaries

- Archive 1 to 32 closed, exact Study 24 or 25 inquiries from one source under a new name. The archive consumes one consolidation unit. Multiple names can follow the archive name. Duplicate observations collapse and contradictory histories abort the transaction.
- The original store retains source records. Reuse verifies the receipt and rebuilds the observations from them. Only known rows and actual replies are eligible. Forecasts and simulated branches cannot become evidence. Transferred inquiries cannot be archived recursively.
- Study 25 did not record historical shared budget at every step. Replay checks each recorded question against feasible one- or two-step horizons and verifies the final model count and answers. This cannot authenticate host labels or reconstruct every budget decision.
- New protected targets and forbidden inputs are removed from candidate history. A changed version, direct contradiction or lack of a joint exact model triggers a fresh start. Integrity failures abort. The host must give distinct sources distinct version identifiers. Stores are trusted local files.
- The current request accepts optional forbidden inputs and a limit of 1 to 16 questions, default two. Replanning uses Study 25. The comparison exercises the in-memory policy. Separate tests cover the SQLite and CLI paths.

### Verification

Run `python -B verify26.py`. The offline verifier checks manifests, regenerated scores, both trace files, hidden twins, process recovery and inherited checks. Supply pinned Zero and Vincent ZIPs in that order as extra arguments for live parent checks. The workflow targets Linux and Windows. Local validation used Linux.

See PROTOCOL26.md, freeze26.sha256, summary26.json and the compressed JSON traces. The first launch stopped on a list versus tuple mismatch in the study harness. Inputs were normalized and the implementation hashes regenerated before scoring. Results use 24 per error, four per withheld target and one per new question. The reversed run changed seed and initial row order.

The Study 25 archive SHA-256 was a347f82bde18e13cede0427687de78480730e3504998f680dddd686cbc9dd691. Its guide, inventory, workflow and live retest log are in history/study25. Existing licenses remain intact, including Apache 2.0 for arc17.zip.

