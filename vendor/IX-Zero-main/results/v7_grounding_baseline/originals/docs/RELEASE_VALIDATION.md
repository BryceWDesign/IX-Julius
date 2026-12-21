# IX-Zero v7.0.0 candidate validation

The corrected, public v6 baseline is preserved in `results/v7_baseline`. Full prior release validation is retained byte-for-byte as `RELEASE_VALIDATION_V6_STRUCTURAL.md`. No previous CI command has been removed or relaxed. This candidate adds 14 unit tests and a read-only evidence verification step. Runtime output remains separate from shipped results, including the v6 Windows integrity correction.

Executed locally in Linux x86_64, Python 3.13.5:

- 416/416 unit tests passed (402 previous and 14 new), in 114.567 seconds in this run.
- All 39 previous executable CI commands preceding the manifest check passed, exact commands and exit codes in `results/v7_ci/summary.json`, with logs.
- Built and installed the wheel without dependencies into an isolated target; imported installed v7 modules and exercised installed adaptive CLI help. Logs included.
- New read-only evidence verifier checked 570 ARC solver-task rows and 4,992 paired authored arm predictions, the prior research package, reviewer checksums, source hashes and historical file preservation.
- The final byte manifest is verified separately after packaging. This is a local release preparation, not a hosted GitHub run.

The GitHub workflow retains Ubuntu/Windows with Python 3.11 and 3.13. Only Linux 3.13.5 execution was available here; Python 3.11 syntax checking is not a substitute for runtime tests. Do not claim the hosted matrix passed until it actually does. Results are reproducibility records, not independent certification or proof of AGI. See `RESEARCH_V7.md` for scientific failures and incomplete goals.
