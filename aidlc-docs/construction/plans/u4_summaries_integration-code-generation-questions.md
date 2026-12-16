# U4 code-generation questions

Answer before code generation starts. Each answer sets one detail the approved plan leaves open.

## Question 1: Implementation class names
The protocols in `processor.py` and `jobs.py` are named `PaperProcessor` and `JobRunner`. The implementations need different names, and U5 will import them.

A) `Processor` and `ThreadedJobRunner`, in the same two modules as the protocols. (Recommended: short, and the names say what each does.)

B) `PipelineProcessor` and `BackgroundJobRunner`.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Accept the recommendation, Processor and ThreadedJobRunner. Short names that say what each class does.

## Question 2: Label file before real labels exist
The evaluation reads `tests/fixtures/eval/labels.json`, but the team has not chosen papers or labels. Tests need a valid file to load.

A) Commit only a small example, `tests/fixtures/eval/labels.example.json`, with placeholder filenames, and use temporary label files inside tests. `labels.json` is added later by the team. `run` fails with a plain message if the default file is missing. (Recommended: no fake labels in the repo.)

B) Commit a placeholder `labels.json` now, replaced later.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Accept the recommendation, commit only labels.example.json with placeholder filenames. The team hasn't written real labels yet, and placeholders keep the format clear for whoever does.

## Question 3: Commits during code generation
U2 and U3 were committed once after approval. U4 has 12 steps.

A) One commit after you approve the generated code, as for U2 and U3. I do not commit or push while generating. (Recommended.)

B) A commit after each of Steps 1 to 10, pushed only on your instruction.

C) Other (please describe after [Answer]: tag below)

[Answer]: A. Accept the recommendation, one commit after I approve the generated code, consistent with U2 and U3. If code generation stops partway, commit what exists with a clear message so nothing is lost.

## Question 4: Optional live pipeline test (Step 10)
`test_model_pipeline.py` needs Ollama running with the model and embedding model installed, and one small PDF fixture. I cannot assume this laptop has them.

A) Write the test but do not run it. Report it as not run. You run `uv run pytest -m model` later. (Recommended.)

B) Write it and run it now. I first check that Ollama and both models are available and stop if they are not.

C) Skip the live test in U4 and leave it to Build and Test.

D) Other (please describe after [Answer]: tag below)

[Answer]: A. Accept the recommendation, write the live pipeline test but don't run it now. It runs during Build and Test on a laptop with Ollama and both models installed.
