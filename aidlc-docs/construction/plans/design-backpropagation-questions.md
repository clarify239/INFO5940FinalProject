# Design back-propagation: questions for the team

While checking the designs against the code, two places were found where the app shows text that is not correct. The back-propagation plan rules out code changes, so each needs a decision. Both are one-line text changes with no effect on the model, the labels or the evaluation result. The documents already describe the correct behavior.

## Question 1
The evaluation's quote checklist (`eval-data/quote-checklist.md`) begins by telling the evaluator to start the app with `DATA_DIR=eval-data`. That variable does nothing. The working setting is `RESEARCH_TRACKER_DATA_DIR=eval-data`, so anyone following the checklist would open their normal tracker, and the PDF links would not find the evaluation papers. The text is in `research_tracker/evaluate/checklist.py`, line 40. What should be done?

A) Fix the one line of text to `RESEARCH_TRACKER_DATA_DIR=eval-data`, update any test that checks the header, and rerun the deterministic tests (recommended: the instruction is wrong as written and the fix touches no model behavior)

B) Leave the code and record it as a known issue in the README and the Build and Test summary

C) Other (please describe after [Answer]: tag below)

[Answer]: A. The checklist tells people to use a setting that does nothing, so following it opens the wrong tracker. It should be fixed

## Question 2
While a paper is processing, the progress line says "usually 6 to 11 minutes" (`research_tracker/web/static/poll.js`, line 25). That came from early thinking-off timings. Build and Test measured about 20 minutes per paper on a CPU-only laptop, and the GPU run's times were not kept. What should it say?

A) Remove the estimate and show only the elapsed time, because the time depends too much on the machine (recommended)

B) Change it to say that a paper takes several minutes with a GPU and about 20 minutes or more on a CPU-only laptop

C) Leave it as it is and record it as a known issue

D) Other (please describe after [Answer]: tag below)

[Answer]: A. The time depends too much on the laptop to give a range that's right for everyone, and the GPU timings weren't kept.
