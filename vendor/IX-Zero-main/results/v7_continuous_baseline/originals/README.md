# IX-Zero v7.0.0 — Grounded Adaptive Cognition Research Candidate

Continual neural-symbolic research without pretrained models or external AI inference in the learner. IX-Zero synthesizes executable programs from observations, retains scoped knowledge, generates discriminating questions and investigates alternatives under explicit resource grants. The aim is general intelligence; the current implementation is experimental and does not demonstrate AGI. The grounding extension learns predictive state classes from opaque action/observation streams before planning, with no supplied hidden-state schema. Both the original and localized refinement mechanisms remain available.

## Current results

| Research question | Executed finding | Limitation |
|---|---|---|
| Can broader structural search discover useful programs? | 1,872/2,496 held-out predictions correct, 624 abstentions, zero wrong across two authored campaigns. v6 structural search: 0/2,496, all abstained. | Targeted authored families; not a full v6-system comparison. v6 flat control matched v7 on two scalar families. |
| Can it resume and retain validated components? | Native resumable episodes, signed scope-specific audit, partial retention, checkpoint replay, dependency withdrawal tested. | Host-defined trust roots do not prove honest or independent observations. |
| Does it solve external reasoning problems? | v6 reviewer run reproduced exactly except runtime: 1/50 enumerator, 1/50 objects, 4/50 relational. | Public training sample, not an official ARC result. |
| Does new grid strategy selection improve external accuracy? | Fresh 30-task evaluation sample: all four arms 0/30; all abstained. | No demonstrated external improvement; restricted vocabulary and selection remain open. |
| Can it investigate an external environment? | Native generated query through IX-Equilibrium virtual adapter, 7/7 unpromoted predictions; single-root promotion refused. | Host-built translation, no physical actuation; not a full donor merge. |
| Can it construct a world model before solving? | Original grounding: 29/32 equivalent finite-world models, 2,900/3,200 exact held-out trajectories, 300 abstentions, zero wrong. | Authored deterministic resettable environments; three horizon stops. |
| Can it improve its investigative representation strategy? | Fresh paired comparison: localized refinement 20/20 equivalent models and 2,000/2,000 correct trajectories vs original 19/20 and 1,900/2,000, with 43,043 vs 84,453 experimental actions. | Matched host grants, not equal CPU cost; bounded authored comparison, not external generalization. |
| Can learned behavioral concepts support language and action? | 1,856/1,856 lexical predicate predictions and 29/29 shortest goal plans achieved in worlds with promoted models. | 29 of 32 worlds entered this test; single-word labels and host-defined virtual goals, not free English. |
| Engineering regression | See current [release verification](docs/RELEASE_VALIDATION.md) and replay logs. | Hosted Windows/Linux matrix remains unverified for this candidate. |

## Run

Python 3.11+; no mandatory third-party runtime dependencies.

```sh
python -m unittest discover -s tests -v
python tools/verify_v7_evidence.py
python tools/verify_grounding_evidence.py
python tools/verify_release.py
python -m ix_zero.adaptive_cli --help
python -m ix_zero.grounding_cli --help
python -m ix_zero.research_cli --help
```

[Grounding interface and host protocol](docs/GROUNDING.md) • [Current grounding research and remaining goals](docs/RESEARCH_V7_GROUNDING.md) • [Adaptive interface](docs/ADAPTIVE.md) • [Earlier v7 research record](docs/RESEARCH_V7.md) • [Release verification](docs/RELEASE_VALIDATION.md) • [Evidence inventory](results/README.md)

The prior v6 README is preserved byte-for-byte in [the baseline archive records](results/v7_baseline/README-v6.0.0.md), including the earlier architecture, historical results, commands and limitations. The pre-v7 research package, reviewer files, external corpus and fresh evaluation results are preserved in `results/`. The exact pre-grounding v7 manifest and original copies of updated files are also retained; use `python tools/reconstruct_pre_grounding.py --out ../IX-Zero-v7-pre-grounding` to reconstruct that exact historical source inventory for the frozen ARC runner.

## Rights and scope

Source-available for noncommercial evaluation, not open source. See [LICENSE](LICENSE), [NOTICE](NOTICE.md) and [component licensing](LICENSE-COMPONENTS.md). No independent AGI certification, production readiness, autonomous architecture invention or unrestricted external execution is claimed.
