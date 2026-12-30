# Reasoning in English

Run the [local chat](CHAT.md) and select **English help**. Send one problem at a time, with periods between statements. **Why?** shows the calculation, comparisons, observations or assumptions behind the latest answer. Start a new chat for an independent problem.

## Try these messages

- I had 31 washers and sold eight. I bought 4. How many remain?
- What time is 35 minutes after 11:45 pm?
- Ria is taller than Jin. Lou is shorter than Jin. Who is shortest?
- Every zorp is quiet. Uma is a zorp. Is Uma quiet?
- A striped key hums. A plain key clicks. A striped coin hums. A plain coin clicks. What does a striped bell do?

For a scene, send these lines separately.

1. Fay puts a tag in the box and leaves.
2. Mo moves it to the desk.
3. Where will Fay look for the tag?
4. Where is the tag?
5. Why?

The two questions use different records. Fay last saw the box as the tag's location. The current location is the desk.

## What the interpreter assumes

The chat matches hand-written English constructions in a fixed order. It uses the first applicable handler. It does not evaluate all possible sentence meanings or verify the truth of the user's premises. The dictionary and named concept commands remain separate. No pretrained language model runs in this path.

- Arithmetic accepts nonnegative integers of up to nine digits or number words through twenty, with up to twelve operations. Division uses fractions. Inventory stories need one owner, a stable unit and explicit changes. There is no unit conversion for goods.
- Clock offsets use one clock time and consecutive whole hours or minutes. A departure question with an explicit arrival deadline counts backward. Include am or pm for a twelve-hour clock. For speed comparisons, use a separate sentence for each option and join consecutive steps with “and”. Julius assumes each option works. Use the structured planner to check prerequisites.
- Comparisons require one measure and one unambiguous extreme among the named participants. A race represents a single ranking. Class proofs use matching spellings, including identical singular or plural forms. Premises supplied together with a class question stay local to that question.
- Scene names are single words. Moves link objects to places, with no distinction between on, under and inside. “It” refers to the last object moved and personal pronouns to the last mover. Newly introduced observers start with current locations. Present observers see all subsequent moves. Return alone supplies no information. A direct report such as “Mo told Fay the tag is on the desk” updates a known listener if the speaker’s view and scene agree. Julius assumes the listener believes it. Up to 48 located objects and 12 observers are tracked.
- Example learning aligns one to six words by position. Write parallel descriptions with the same number of properties and one to four words for each outcome. The [concept learner](CONCEPTS.md) fits the examples. A related follow-up can reuse the last table. This does not teach new grammar.
- Fit questions assume rigid objects and compare a named dimension. Spill questions use explicit contents or closure. Neither performs a physical simulation. Tone, quoted requests, repeated coincidence, list positions and some ambiguous references use narrow wording cues. Explicit feeling corrections can override a tone estimate. These cues can misread unfamiliar situations.

**Clear scene** removes scene records, recent examples, event and feeling cues, the pending pronoun question and the last class topic. Facts, named concepts, dictionary context and chat history remain. The original chat length and storage limits still apply. An unsupported phrasing may lead to clarification, a word interpretation or an incorrect answer. Check the explanation before relying on a result.
