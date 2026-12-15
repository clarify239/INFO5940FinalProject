# U2 Paper Cards live-check decision

Code generation reached Step 7 (live model tests). Per the approved design (Q11), a failed live check stops implementation until a decision is made. Ollama 0.40.22 was installed in `~/.local/ollama` for these runs, with `research-tracker-qwen3` (qwen3:8b, `num_ctx 8192`) and `nomic-embed-text`.

## Results

| Live check | Result |
|---|---|
| Schema output, thinking off | Passed in 15 s. Valid JSON, no thinking text |
| Schema output, thinking on | Passed in 36 s. Valid JSON, no thinking text |
| Context size (A-4) | Passed. Ollama loaded the model with an 8192-token context, and a long prose request kept its first line |
| ÷ 3 budget estimate | **Failed**. Table-like text was 1556 real tokens against an estimate of 1094 |

Measured bytes per token, including the request overhead:

| Text | Bytes | ÷ 3 estimate | Real tokens | Bytes per token |
|---|---|---|---|---|
| Prose | 3044 | 1015 | 553 | 5.5 |
| Numbers and symbols, like a results table | 3280 | 1094 | 1557 | 2.11 |

## Why it matters

When a request is larger than the model's context, Ollama does not return an error. It silently cuts the start of the prompt. In the first run, a near-limit request of table-like text was really 8232 tokens, and Ollama cut it to 4098, removing the instructions at the start. A notes batch full of tables could lose its instructions the same way, and nothing would report it.

Prose is far below the estimate, so ordinary pages are safe. The risk is pages dominated by numbers, tables or symbols.

## Question 1
How should the chat request budget be estimated?

A) Divide bytes by 2 instead of 3. This covers the worst measured case (2.11 bytes per token). About 11 KB fits per request, so a 20-page paper needs about 8 to 9 notes calls instead of about 6. Simple, and safe for every text measured so far. (Recommended)

B) Keep ÷ 3, and after each call compare Ollama's reported prompt tokens with the estimate. Fail the step if the request was cut short. More calls succeed, but a dense batch is caught only after a slow call, and the Processor retries the same batch, which fails again.

C) Estimate by character type: count each digit, symbol and punctuation mark as one token, and letters at 4 per token. This is closer to the real count for both prose and tables, but is more code to test and still an estimate.

D) Other (please describe after [Answer]: tag below)

[Answer]: D. Combine a safer estimate with detect-and-split:

- Estimate chat requests as bytes divided by 2 (option A), so splits are rare.
- Put a short random check code at the start of each notes prompt, and add a `batch_code` field to the notes schema that the model must copy back. Ollama cuts the start of an over-long prompt, so a missing or wrong code means the request was cut short.
- Treat a reply that stops with `finish_reason` "length" the same way.
- When either happens, split that batch in half and redo each half, repeating as needed. A single chunk (at most 1200 bytes) plus the prompt always fits, even at 1 byte per token, so any paper can be processed. Dense parts just take more calls.
- Choose the notes caps again after a split, so the synthesis call still fits.
