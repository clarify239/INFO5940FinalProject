# Build and Test: GPU evaluation run, results to record

A teammate ran the real-paper evaluation on a borrowed computer with a GPU. Its results are not in this checkout yet: `eval-data/` has no `report.md` or quote checklist, and there are no new commits. Answer the questions below so the results can go into `build-and-test-summary.md`. Paste exact numbers from the run's output where you can.

**Easiest option:** copy that machine's `eval-data/report.md`, `eval-data/quote-checklist.md` and `eval-data/timing.jsonl` into a folder in this repo, for example `eval-data/gpu-run/`, which git ignores. Then answer only Questions 1, 2 and 7, and write "see files" for the rest.

## Question 1
Who ran the evaluation (the teammate's name, for the record)?

A) Nicole Lin

B) Claire Cheng (cqc6)

C) Monisha Bommu (mrb359)

D) Tianran Song (ts667)

E) Amber Wang

F) Other (please describe after [Answer]: tag below)

[Answer]: Claire Cheng, on her friend's computer with a 5070 TI GPU

## Question 2
Which chat model did the run use?

A) qwen3:8b through `research-tracker-qwen3`, which is what the committed `Modelfile` uses

B) qwen3:4b through `research-tracker-qwen3`

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Qwen3:8b as we originally planned.

## Question 3
Which papers and settings were used?

A) Five papers (no `6_vaswani.pdf`), thinking off

B) All six papers, thinking off

C) Thinking off and thinking on were both run (SC-3 comparison)

D) Other (please describe after [Answer]: tag below)

[Answer]: All six papers, thinking off.

## Question 4
What was the label result? Please give each paper's expected and actual label. Note: `5_kelly_copy.pdf` is byte-identical to `1_kelly.pdf`, so it should be rejected as a duplicate before any label is given.

A) I'll paste the per-paper table from `report.md` after the [Answer]: tag

B) Report files copied into the repo (give the folder after the [Answer]: tag)

C) Other (please describe after [Answer]: tag below)

[Answer]: C. Kelly copy was rejected. 1
Kelly 2019
New angle

Riehm 2019
Adds to

Coyne 2020
Adds to

Kelly 2019
Rejected 

Scott 2019
Adds to

Vaswani 2017
Not relevant



## Question 5
Were the 18 live-model tests (`uv run pytest -m model --hypothesis-seed=5940`) run on that machine?

A) Yes, all passed (give the pass count after the [Answer]: tag)

B) Yes, some failed (paste the failures after the [Answer]: tag)

C) Not run

D) Other (please describe after [Answer]: tag below)

[Answer]: C. Not run

## Question 6
Was the manual browser check (upload, progress, refresh during processing, citation, PDF link, export, notice dismissal, US-18 grouping) done on that machine?

A) Yes, every step passed

B) Yes, but some steps failed or were skipped (list them after the [Answer]: tag)

C) Not done

D) Other (please describe after [Answer]: tag below)

[Answer]: Yes, every step passed on this machine. We were able to test the product end-to-end.

## Question 7
Once the results are recorded, how should the Build and Test stage be closed?

A) Record the results and approve Build and Test. Anything not run stays listed as not run. This ends the workflow, because Operations is not required

B) Record the results, but keep Build and Test open until the missing checks are run

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Document our results and the changes. 

## Decision record

Recorded on 2026-12-17.

- The run was done by Claire Cheng (cqc6) on a friend's computer with an RTX 5070 Ti. It used qwen3:8b with thinking off, on all six papers.
- Labels: 4 of 5 labelled papers matched (Kelly, Riehm, Coyne, Vaswani). Scott was labelled Adds to, against a manual label of New angle. The Kelly copy was rejected as a duplicate and is left out of the score. Result: 80%, which meets SC-3 exactly.
- The 18 live-model tests were not run. The browser check passed every step.
- Build and Test is approved, and the checks that were not run stay listed as not run. All of this is recorded in `build-and-test/build-and-test-summary.md`.
