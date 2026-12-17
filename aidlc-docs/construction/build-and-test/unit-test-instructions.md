# Unit test execution

The deterministic suite covers unit, property-based (Hypothesis), contract and route tests for U0 to U5. It uses a fake model, so it needs no Ollama.

## Run the tests

### 1. Run all deterministic tests

```sh
uv run pytest --hypothesis-seed=5940
```

`pyproject.toml` adds `-m 'not model'`, so the 18 live-model tests are deselected. The fixed seed (PBT-08) makes the property tests reproducible.

### 2. Review the results

- **Expected**: 720 passed, 2 skipped, 18 deselected, 0 failures (2026-12-16).
- **Skipped**: 2 real-store-only contract cases skipped for the fake store, by design.
- **Coverage**: no coverage tool is part of the project. Coverage is tracked by story and plan step in each unit's code-generation plan and verification summary.
- **Report**: pytest's terminal output. CI runs the same command on Ubuntu (blocking) and Windows (`continue-on-error: true`) in `.github/workflows/tests.yml`.

### 3. Run one unit's tests

```sh
uv run pytest tests/u5_interface_persistence --hypothesis-seed=5940
uv run pytest tests/contracts --hypothesis-seed=5940     # fake and real store
```

### 4. If tests fail

1. Re-run the failing test alone with `-x -q` and read the assertion.
2. For a Hypothesis failure, keep the seed. The printed falsifying example reproduces it.
3. Fix the code (or the test, if the test is wrong), then re-run the full suite three times. Each run must give the same counts.
4. Known watch item: the U1 Windows Chroma error "Nothing found on disk" in `test_preflight_is_read_only` was seen once and never reproduced.
