# IX-Zero v7.0.0 continuous grounded candidate validation

This unpublished extension preserves the exact preceding grounded candidate's 727-entry inventory and the original bytes of all five changed files in `results/v7_continuous_baseline`. Prior validation is preserved in `results/v7_continuous_baseline/originals/docs/RELEASE_VALIDATION.md`. The older runtime source and tests are unchanged. The new host-mediated continuous learner, CLI, 18 tests, authored experiments and verification command are additive. No previous workflow command was removed.

Executed on Linux x86_64 with Python 3.13.5:

- Pre-extension baseline: 436 unit tests passed. Integrated run: 453 tests passed, followed by one additional reinvestigation test. Final full run: 454/454 unit tests passed in 139.363 seconds. Logs are retained in `results/v7_continuous/logs/`.
- Prior v7 and grounding evidence verifiers passed; preserved 570 ARC solver-task rows and 4,992 paired authored predictions, plus exact replay of the 52 grounding environments, 23,200 trajectory-arm predictions and 1,856 lexical predictions. No new external ARC results are claimed.
- New evidence verifier recovered all 727 prior manifest entries, validated source and result hashes, 5,760 primary and 2,880 confirmation arm predictions, and exactly replayed the historical Unfamiliar World regression. The primary campaign was also independently rerun in this same development environment and its output matched byte-for-byte. These are authored fixtures, not independently designed external tests. Signed audit roots in the campaigns are simulated; genuine observer independence is not established.
- Built the wheel without build isolation or new runtime dependencies, installed in a separate target and successfully invoked the installed continuous CLI help from outside the checkout. This is a packaging smoke check, not an end-to-end installed-wheel cognitive benchmark.
- Parsed 183 Python source/test/tool files with Python 3.11 grammar. This does not establish Python 3.11 runtime compatibility.

The final byte manifest is generated after these logs and documentation are frozen; the release verifier and ZIP member integrity are checked separately. Hosted GitHub CI was not executed. The complete workflow command set was not rerun in this extension; the workflow retains Ubuntu and Windows with Python 3.11/3.13 targets. Only the Linux/Python 3.13.5 runtime was exercised. See `RESEARCH_V7_CONTINUOUS.md` for quantitative findings, unfavorable results and unresolved scientific requirements.
