# U2 Paper Cards functional-design clarification questions

All 14 answers in `u2_paper_cards-functional-design-plan.md` are filled in. Most are clear. The points below are conflicts between answers, or gaps an answer opens. Each needs a decision before the design artifacts are written.

## Conflict 1: Thinking mode for card calls (Q1, Q11)
Q1 says "keep thinking off", and Q11 says card calls use thinking off "by default" and "it is also possible to switch to on in other stages". But thinking is one setting in `.env` (FR-15), and US-29 compares runs with thinking on and off. If card calls ignore that setting, a thinking-on comparison would not cover cards.

### Clarification Question 1
How should card calls treat the thinking setting?

A) Card calls follow the `.env` thinking setting, which defaults to off. Turning it on slows cards too, and US-29 comparisons include cards. (Recommended)

B) Card calls always run with thinking off, whatever the setting. The setting affects only U3 and U4 calls, and US-29 comparisons do not cover cards.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Card calls follow the .env setting, default off, so the US-29 comparison covers cards too.

## Ambiguity 1: Where the zero-findings reason lives (Q3)
Q3 requires a short reason when a card has no findings. `CardOutput` and `Card` have no field for it, so a field must be added to the shared `models.py`. That needs review from every unit that uses `Card` (U3, U4, U5). U3 still decides the paper's label on its own. The reason explains the empty card only.

### Clarification Question 2
What shape should the reason take?

A) Add a `no_findings_reason` field. It is required when there are no findings and must be empty when there are findings. The card shows it in place of the findings. (Recommended)

B) Add a `no_findings_reason` field. It is required when there are no findings and allowed but optional otherwise.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. A reason is only needed when there are no findings, and showing it in place of findings keeps the card clear.

## Gap 1: Methods and limitations (Q3 "all other card rules stay the same")
FR-4.2 and US-09 list methods and limitations as card contents, but `Metadata` lets both be missing and turns "unavailable" into a missing value. So "all other card rules stay the same" does not settle whether they are required.

### Clarification Question 3
Are methods and limitations required?

A) Optional. When missing they show as "unavailable", like title, authors and year. This matches the current code, and suits short or off-topic papers. (Recommended)

B) Required. A card without methods or limitations fails as invalid output.

C) Other (please describe after [Answer]: tag below)

[Answer]: C. Required, as FR-4.2 and the Vision list them as card contents. If the paper doesn't state them, the model writes "Not stated in the paper" instead of leaving them empty, so the card is still valid.

## Conflict 2: Which characters Q6 removes (Q5, Q6)
Q5 (B) turns curly dashes into plain ones, and Q6 (C) then removes all remaining hyphens. Read together, that also removes en dashes, em dashes and minus signs. For example, "-5%" would match "5%", so a quote with the wrong sign could be verified. Also, "1990–2000" becomes "19902000".

### Clarification Question 4
Which characters should the hyphen removal in Q6 cover?

A) Only hyphens between two letters, such as "self-report" and "state-of-the-art". Dashes, minus signs and number ranges are kept, as plain "-". (Recommended)

B) Every hyphen-like character, including en dashes, em dashes and minus signs (the literal reading of Q6).

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Only remove hyphens between two letters, so minus signs and number ranges still have to match.

## Conflict 3: Replacement fallback on a card with no findings (Q3, Q8)
Q8 falls back to "the chunks the card's findings cite" when the quote's page number is out of range. Q3 now allows cards with no findings, which leaves that fallback empty.

### Clarification Question 5
What happens when the page is out of range and the card has no findings?

A) Skip the replacement request. The quote stays `not_found` and shows "Not verified". This case should be rare, and quote failures are warnings. (Recommended)

B) Send the first chunks of the paper that fit in the request instead.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Rare case, and quote failures are only warnings, so skip the replacement and show "Not verified".

## Gap 2: A returned replacement that also fails (Q9)
Q9 covers a replacement request that fails outright. It does not cover a replacement quote that comes back but also fails the check. US-10 says "the quote is kept", but not which quote, or what `replaced` then means.

### Clarification Question 6
Which quote is saved when the replacement also fails?

A) The replacement, with its own status and `replaced=True`. So `replaced=True` always means "the saved text is the model's replacement". The FR-17.7 stored-data check can then confirm that replacements were re-checked. (Recommended)

B) The original, with `replaced=True` meaning "a replacement was attempted".

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Saving the replacement keeps what's displayed and what's stored identical, so the FR-17.7 re-check tests the same text the user sees.

## Gap 3: Notes too large for the synthesis call (Q1, Q2)
With Q2's larger budget, a 20-page paper needs about 6 notes calls, and their combined notes should fit one synthesis call. Nothing yet guarantees this, though. A dense paper could produce more notes than fit.

### Clarification Question 7
How should the design make sure the collected notes fit?

A) Cap each notes call's output (for example, at most 2 candidate findings and 1 candidate quote per batch, with short method and limitation notes). Set the caps so a 20-page paper always fits. The number of calls stays fixed. (Recommended)

B) Add merge rounds: combine notes in batches until they fit one synthesis call. Output is not capped, but there are more calls.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. A fixed number of calls keeps processing time predictable for testing and the demo, and capped notes still keep each batch's strongest findings.
