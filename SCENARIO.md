# Grounded scenario comprehension

The native universal semantic entry point includes a bounded, local
compositional scenario parser and possible-world evaluator. It binds
references to supplied premises, distinguishes explicit event updates
from conflicting reports, preserves alternatives, and answers only
when the supported interpretations agree. It does not use an external
language model, train on answer strings, or assert supplied premises
as externally validated knowledge.

## Natural-language examples

Enter a complete scenario and one question in ordinary chat, or run:

```powershell
python -B -m julius semantic "The token is in box A. I transferred it to box B. Where is the token now?"
python -B -m julius semantic "A vorlin is a blue container. What color is a vorlin?"
python -B -m julius semantic "Entry requires a token. Ira does not have a token. Can Ira enter?"
```

All premises must match supported grammar before the scenario evaluator
is selected. The native typed result contains the premises, query,
interpretation count, candidate answers, logical transitions, and a
premise fingerprint. The conclusion scope is only the supplied
scenario. If no supported scenario grammar matches, the existing
universal pipeline runs unchanged; for strictly local scenario parsing,
use the explicit controls below. A scenario that parses but has an
unknown, disputed or ambiguous answer is not sent for public research.

## Persistent local context

These are explicit chat controls (the context persists with the
conversation's existing SQLite record, without another database):

```text
Scenario: Nora gave Mira a crate. She went home.
Scenario question: Who went home?
Scenario add: Nora did not go home.
Scenario question: Who went home?
Clear scenario
```

Names alone do not imply gender. The two possible antecedents are
retained after the first statement; the added negative report
eliminates only the incompatible interpretation. An unsupported
addition or a capacity overflow does not alter the stored context.
An explicitly contradictory addition is retained as disputed rather
than arbitrarily selecting a report. These controls do not make
network requests, execute commands, modify the unified checkpoint,
or add claims to the protected dictionary. Starting another scenario
replaces that conversation-local context; ordinary compound questions
are ephemeral and do not automatically populate it. Each conversation
has its own context. Other conversation topics remain separate.

## Supported forms and modeling boundaries

- Explicit location reports, movement/transfer events, optional
  source location checks, and bounded object pronoun references.
  A transfer may update a location; two inconsistent location
  reports without a transfer are disputed.
- Stipulated colors and colored types with bounded novel names.
  The controlled color vocabulary is finite; local stipulations
  are not promoted into the protected dictionary.
- Give/handed events, ambiguous person references in home events,
  positive and negative home reports, and recipient queries.
  No inference of gender or person identity from names; pronouns
  refer to the bounded recent role candidates. Unknown antecedents
  are not invented. Ambiguity is solved by evaluating alternatives,
  not by selecting the most recent candidate as truth.
- Necessary possession requirements and explicit possession or
  absence. A missing required item can rule out an action; possessing
  all listed items cannot establish sufficiency. The action grammar
  recognizes literal action names and a small explicit nominalization
  map, rather than inferring arbitrary verb meanings.
- The relative clause "X that covered Y was removed" binds removal to
  X, not Y. It does not establish that Y stayed unless the scenario
  explicitly supports that conclusion. The model does not assume all
  unspecified events are false.

A maximum of 12 premise clauses, 1,500 normalized context characters
and 32 distinct interpretations prevents unbounded enumeration. On
overflow the evaluator withholds a conclusion; it does not truncate
the candidate interpretations and present an unjustified answer.
A missing or disputed fact is not automatically a negative fact.
The evaluator uses deterministic typed bindings and equality/constraint
updates; it is not a general parser, physical simulator, learned
language model or general-intelligence test.

## Integration and verification

Compound scenario questions flow through the existing Universal
semantic entry point for default chat, connected chat, CLI, and
receipt-bound unified semantic missions. A scenario-specific result
is replayed from its immutable question during checkpoint loading;
the ordinary receipt and the structured scenario proof must agree.
This detects rehashed inconsistent outputs, not arbitrary whole-history
rewrites. No additional scheduler lane, external execution authority,
or new learned fact is created. Existing associative memory and
runtime state semantics remain unchanged. Connected chat reads the
same committed unified snapshot but scenario context stays in its own
conversation and does not pollute general knowledge.

Run the targeted regression checks:

```powershell
python -B -m unittest -v scenario_tests universal_tests dialogue_tests
python -B verify_bundled.py
```

The optional neural population is unchanged (999 default units).
No subjective emotion, autonomous background cognition, or claim of
human-level comprehension is introduced.
