# U3 Comparison functional-design clarification questions

All 18 answers in `u3_comparison-functional-design-plan.md` are filled in and consistent with each other. Two answers need one more detail before the design can state an exact rule.

## Ambiguity 1: Where the seed's one-line methods summary comes from

Your answer to Q3 (D) adds "a one-line methods summary" to each compact seed. U2 cards store `methods` as "a short summary of the methods" with no length limit, so it may be several sentences. Making a new summary with the model would cost extra calls, so the line has to come from the stored text.

### Clarification Question 1
How should code produce the one-line methods summary for each seed?

A) Take the card's `methods` text up to the end of its first sentence, cut at a word boundary to at most 200 characters, with "…" added if cut. "Not stated in the paper" is shown as is. No model call. (Recommended: about 200 bytes per seed, so 3 seeds still fit easily.)

B) Show the full `methods` text, cut at a word boundary to at most 300 characters. Keeps more detail, may run past one sentence.

C) Show the full `methods` text with no limit.

D) Other (please describe after [Answer]: tag below)

[Answer]: B. The first sentence often leaves out the population or setting, which is what the model needs to judge whether studies are comparable. Up to 300 characters keeps that detail and still fits easily with 3 seeds.

## Ambiguity 2: When messy JSON counts as "frequent"

Your answer to Q2 (A) says to switch to option C if the Question 17 check shows messy JSON is frequent. Check (2) needs a pass or fail threshold, so the code-generation stage knows when to stop and bring the result back (Q17 A).

### Clarification Question 2
How should live check (2) decide that messy JSON is too frequent?

A) Run the classification turn 10 times in each thinking mode. Count a run as messy only if the lenient parser cannot read it (fences and surrounding text are not counted). If more than 2 of 10 runs in either mode are messy, the check fails, and the result comes back for a decision on switching to C. (Recommended)

B) Same as A, but the threshold is more than 1 of 10.

C) Same as A, with 5 runs per mode and a threshold of more than 1 of 5, to keep the live run short.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. Ten runs per mode gives a more reliable read on how often the JSON is messy than five, and costs only a few extra minutes of live testing.
