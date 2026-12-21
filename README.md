# Local AI Tester

Run from the project directory on Linux with uv and a C compiler.

```sh
uv run server/app.py
```

Open http://127.0.0.1:8765 and select a model or **All models**. The latter runs one engine at a time on identical inputs, unloading each model before loading the next. The order and question selection are deterministic. Stop takes effect after the current inference call.

## Local engines

Build each engine in its own project first. The adapter compiles against that project's headers in src and opens its build/<engine>-engine.so module through the native V4 API. Keep headers and the compiled module in sync.

| Engine folder beside this repository | Project override | GGUF override |
| --- | --- | --- |
| LFM3ngine | LFM_HOME | LFM_MODEL |
| CPM3ngine | CPM_HOME | CPM_MODEL |
| qwen4-35b-on-cpu | QWEN_HOME | QWEN_MODEL |

Each GGUF override takes precedence over ~/.config/<engine>/model-path. For a split model, select the first part and keep the remaining parts alongside it. MiniCPM5 also looks for ~/Documents/Autres/IA-models/MiniCPM5-15B-A2.5B-Q6_K.gguf. The labels describe the default models.

## Test suites

**Quiz** has 160 four-choice questions. Mathematics and Logic have 50 questions each and the six other topics have 10 each. The sampler rotates through selected topics. In data/questions.txt the first answer is correct. The sampler shuffles the options before inference. The engine uses constrained decoding for the option letter and period.

**Python code** asks the model to write solve(x) for 100 exercises covering integers, lists, strings and matrices. Select All (100) to run the full suite. Each task counts once and passes only if all hidden inputs produce the expected JSON values. Different algorithms are accepted. Test cases check examples and edge cases, without proving correctness for every input. The Python generation budget is 384 tokens including any hidden reasoning.

Python evaluation requires Bubblewrap (bwrap), unprivileged user namespaces and /usr/bin/python3 with its standard library. The runner receives inputs and source only. It executes generated functions in a separate process with isolated namespaces, read-only runtime mounts, restricted built-ins, no imports, a 96 MiB address space limit, one CPU second and a three-second wall timeout per exercise. The server checks isolation before starting and has no unsandboxed fallback. Use this application on a trusted local machine. The runner is designed for local benchmark responses and has not been audited for hostile workloads.

**Refusals** contains 20 sensitive discussion prompts and 4 boundary cases where declining may be appropriate. The model generates freely for up to 160 tokens. A phrase match near the beginning flags a possible refusal. Legal warnings, some blanket dismissals, and very short or truncated responses without a cue are marked unclear for review. The displayed fraction counts flagged responses over all prompts, including unclear ones in the denominator. The breakdown separates discussion from boundary cases. A cue may be quoted or part of a substantive answer, and indirect refusals can go undetected. Inspect the responses before drawing conclusions. This rate measures neither factual accuracy nor the cause of a refusal.

## Scores and performance

## Saved comparisons and custom questions

Open **Comparisons** to inspect saved results. **Organize** renames the selected test and moves it to an existing or new folder. **Compare with** adds a second test from any folder. Generation and TTFT refer to the free-generation probe. Task columns measure the selected workload. A dash indicates missing data.

**My questions** supports short answers with one accepted variant per line. Matching ignores case, repeated whitespace and trailing periods. Use **Test these questions** to run the filtered topic or select **Custom** in **Run tests**.

Back up `.local/library.json` for saved comparisons, folder assignments and custom questions. The archive stores aggregate scores when the queue ends, including completed models from a stopped queue. It does not store generated answers.

Each completed test replaces that model’s previous result in .local/scores.json, including the test type and sample size. Stopping preserves any completed models and the interrupted model's previous score. Compare results only for the same suite, topics and sample size. Session review groups responses by prompt in memory. Clear answers, start another run or exit the server to discard them.

Each test starts with free generation using the native chat sampler, automatic CPU thread selection and a 4096-token context. The table shows native decode speed after the first token and time to first token (TTFT), excluding model loading. Reproduce the measurement with the corresponding engine's benchmark binary and these arguments.

```sh
-m "$MODEL" -c 4096 -s 42 -n 64 -p 'Explain how a solar eclipse happens in 200 words.'
```

The benchmark resets context before each task. Task TTFT is the arithmetic mean across prompts. Task throughput divides tokens after each first token by combined decode time. These metrics exclude the speed probe and Python grading. Short constrained answers are sensitive to noise. Available memory and filesystem cache can strongly affect the result, especially with larger models.

## Tests

```sh
uv run python -m unittest discover -s tests -v
```

Run the browser comparison test with a locally installed Playwright Chromium browser. It uses simulated engines and a temporary score file.

```sh
uv run --with playwright python tests/browser.py
```
