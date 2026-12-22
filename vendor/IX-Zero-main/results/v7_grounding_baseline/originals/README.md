# IX-Zero v7.0.0 — Adaptive Cognition Research Candidate

Continual neural-symbolic research without pretrained models or external AI inference in the learner. IX-Zero synthesizes executable programs from observations, retains scoped knowledge, generates discriminating questions and investigates alternatives under explicit resource grants. The aim is general intelligence; the current implementation is experimental and does not demonstrate AGI.

## Current results

| Research question | Executed finding | Limitation |
|---|---|---|
| Can broader structural search discover useful programs? | 1,872/2,496 held-out predictions correct, 624 abstentions, zero wrong across two authored campaigns. v6 structural search: 0/2,496, all abstained. | Targeted authored families; not a full v6-system comparison. v6 flat control matched v7 on two scalar families. |
| Can it resume and retain validated components? | Native resumable episodes, signed scope-specific audit, partial retention, checkpoint replay, dependency withdrawal tested. | Host-defined trust roots do not prove honest or independent observations. |
| Does it solve external reasoning problems? | v6 reviewer run reproduced exactly except runtime: 1/50 enumerator, 1/50 objects, 4/50 relational. | Public training sample, not an official ARC result. |
| Does new grid strategy selection improve external accuracy? | Fresh 30-task evaluation sample: all four arms 0/30; all abstained. | No demonstrated external improvement; restricted vocabulary and selection remain open. |
| Can it investigate an external environment? | Native generated query through IX-Equilibrium virtual adapter, 7/7 unpromoted predictions; single-root promotion refused. | Host-built translation, no physical actuation; not a full donor merge. |
| Engineering regression | 416 local unit tests; original 39 executable CI commands passed on Linux/Python 3.13.5. | Hosted Windows/Linux matrix not yet run for this candidate. |

## Run

Python 3.11+; no mandatory third-party runtime dependencies.

```sh
python -m unittest discover -s tests -v
python tools/verify_v7_evidence.py
python tools/verify_release.py
python -m ix_zero.adaptive_cli --help
python -m ix_zero.research_cli --help
```

[Adaptive interface and reproduction](docs/ADAPTIVE.md) • [Research methods and remaining goals](docs/RESEARCH_V7.md) • [Release verification](docs/RELEASE_VALIDATION.md) • [Evidence inventory](results/README.md)

The prior v6 README is preserved byte-for-byte in [the baseline archive records](results/v7_baseline/README-v6.0.0.md), including the earlier architecture, historical results, commands and limitations. The pre-v7 research package, reviewer files, external corpus and fresh evaluation results are preserved in `results/`.

## Rights and scope

Source-available for noncommercial evaluation, not open source. See [LICENSE](LICENSE), [NOTICE](NOTICE.md) and [component licensing](LICENSE-COMPONENTS.md). No independent AGI certification, production readiness, autonomous architecture invention or unrestricted external execution is claimed.
