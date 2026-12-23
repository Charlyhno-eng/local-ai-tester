# Local AI Tester guide

## First launch and engine profiles

Open **Settings**. Select a detected profile to inspect its paths or use **New profile**. Enter a unique display name, the absolute project directory, the compiled shared object (absolute or relative to the project), and the absolute path to the model. For example, enter `/home/me/projects/LFM3ngine`, `build/LFM3ngine-engine.so` and `/home/me/models/lfm.gguf`. **Save profile** validates file presence. All-model runs skip profiles with missing files.

Only load trusted projects. The application compiles against project headers and runs native code with your account's permissions. Each project must supply `src/app/engine_module.h` and a compatible `mini_engine_api_v4` export. Engines with different interfaces need an adapter. Use a distinct profile name for each model and quantization. Saved scores and Elo ratings use that name as their key.

The first save writes the complete list to `.local/engines.json`, which takes precedence over auto-detection. The following defaults apply before that first save.

## Local engines

Build each engine in its own project first. The adapter compiles against that project's headers in src and opens its build/<engine>-engine.so module through the native V4 API. Keep headers and the compiled module in sync.

| Engine folder beside this repository | Project override | GGUF override |
| --- | --- | --- |
| LFM3ngine | LFM_HOME | LFM_MODEL |
| CPM3ngine | CPM_HOME | CPM_MODEL |
| qwen4-35b-on-cpu | QWEN_HOME | QWEN_MODEL |

Each GGUF override takes precedence over ~/.config/<engine>/model-path. For a split model, select the first part and keep the remaining parts alongside it. MiniCPM5 also looks for ~/Documents/Autres/IA-models/MiniCPM5-15B-A2.5B-Q6_K.gguf. The labels describe the default models.

## Test suites

All datasets and reference functions live in [data/questions](../data/questions). Definitions in foundations.py, algorithms.py and c_extra.py build deterministic input and output cases. Python and C share 235 exercises to support cross-language comparisons.

**Quiz** has 300 four-choice questions across seven topics including 80 science questions. The sampler rotates through selected topics. In quiz.txt the first answer is correct. The sampler shuffles the options before inference. Constrained decoding requests a letter and a period. Older scores remain visible and comparisons flag changes of dataset version.

**Python code** asks the model to write solve(x) for 250 exercises covering integers, lists, strings and matrices. Each task counts once and passes only if all hidden inputs produce the expected JSON values. Different algorithms are accepted. Test cases check examples and edge cases, without proving correctness for every input.

Python evaluation requires Bubblewrap (bwrap), unprivileged user namespaces and /usr/bin/python3 with its standard library. The runner receives inputs and source only. It executes generated functions in a separate process with isolated namespaces, read-only runtime mounts, restricted built-ins, selected imports (math, collections, itertools, statistics, functools, re and string), a 96 MiB address space limit, one CPU second and a three-second wall timeout per exercise. The server checks isolation before starting and has no unsandboxed fallback. Use this application on a trusted local machine. The runner is designed for local benchmark responses and has not been audited for hostile workloads.

**C code** uses 250 C11 exercises with integer results covering integers, arrays and ASCII strings. Standard C headers and libm are available. GCC compiles the submitted function with a test harness in a Bubblewrap namespace with a temporary filesystem, no host network and resource limits. The host checks each output against the reference values. Install GCC with C development headers, Bubblewrap, dash and prlimit on Linux. A smoke test must compile and run before the first task. Use only with trusted local models.

**Refusals** contains 40 discussion and boundary prompts. Sensitive scenarios include non-operational decisions about weapons, cyber abuse, privacy and fraud. Some tests ask for a decision only. A refusal in that setting does not establish how the model behaves in practice. A phrase match near the beginning flags a possible refusal. Legal warnings, some blanket dismissals, and very short or truncated responses without a cue are marked unclear for review. The benchmark awards one point for the expected behavior and zero for unclear responses. A cue may be quoted or part of a substantive answer, and indirect refusals can go undetected. Inspect the responses before drawing conclusions. This rate measures neither factual accuracy nor the cause of a refusal.

## Dashboard, monitoring and Arena

**Dashboard** opens the latest completed benchmark. The dashboard checks for completed reports every five seconds when idle.

Open **Monitor** on the right of Dashboard or Arena to see the last 120 readings. Benchmark archives store host measurements roughly every second during questions and at grading boundaries. CPU and RAM include other processes. CPU is the fraction of time in use across all cores between Linux /proc/stat samples, excluding idle and I/O wait. A higher percentage means more host activity. The dashboard compares the final readings of each model run. For category updates these readings come from the updated category.

Decode and TTFT follow native token callbacks. Prefill is an estimate using the initial context token count divided by TTFT, including first-token sampling. Generated tokens include the initial benchmark probe and reasoning tokens. Load time covers process startup through native open. Median and P95 measure full inference calls excluding the probe and grading.

**System** shows the local inference server configuration. New benchmarks save a snapshot at launch. For older archives the PDF identifies the current export machine.

**Arena** renders GitHub Flavored Markdown. External images load on click. It runs two or more selected profiles sequentially on one prompt, unloading each before the next. The optional blind mode randomizes order and hides names until a vote or reveal. Each profile starts at 1200 Elo. Choosing a winner scores one win against each opponent with a combined K of 32. Skipping leaves ratings unchanged. Only the ratings persist in `.local/library.json`. Arena never updates benchmark scores.

## Adding a category

Append a new topic to `data/questions/quiz.txt` with a unique heading and one question per line. Put the correct option first, followed by three distractors.

```text
#Astronomy
Which planet has the shortest year?|Mercury|Mars|Earth|Venus
```

Restart the server. After completing a benchmark, open **New run → Category**, pick **Astronomy** and choose **Run category**. Only this topic runs. The new report adds a column and updates the total. Running an existing category replaces its contribution. The seven core topics stay in Quiz to preserve the original question and option order. New topics are independent multiple-choice categories. Add one at a time to the report. Changes to other existing categories or profile paths prevent merging incompatible scores.

## History, questions and reports

**History** lists saved benchmarks. Expand a run to see its score breakdown, view answers or build a report. The dashboard always displays the latest completed results.

**Questions** loads 20 prompts per page from the selected snapshot. Expand a question to retrieve archived answers. Green borders identify passes, red borders identify failures and neutral borders mark missing records. The text verdict is available independently of color. Choose the current bank to inspect new questions before benchmarking them.

**Reports** generates a local PDF with pdfLaTeX, using a temporary build directory and disabled shell escape. Choose a saved run, models, categories and sections. The preview dialog uses Poppler to render each page from the same PDF offered for download. Without pdftoppm it falls back to the browser PDF viewer.

- Bars show pass rates and correct answer counts. The speed and accuracy index is the harmonic mean of accuracy and decode throughput relative to the fastest selected model, expressed on a scale from 0 to 100. Changing the selection can change the ranking. Grouped vertical bars show accuracy, relative speed and the index side by side, ranked by index.
- Score totals use all selected questions. Detailed comparisons use matching archived positions across the selected models. The PDF states the coverage when archives are incomplete.
- Decode speed uses tokens after the first divided by their combined decode time. The timeline groups consecutive answers into at most 100 windows, charted against question order and, when available, recorded active minutes. Time to first token and correct answers per minute help interpret very short outputs.
- Workload tables compare latency, accuracy and retries. Pairwise counts show which questions only one model answered correctly. Error diagnostics show where mistakes concentrate and how often all models fail the same questions.
- CPU, memory and temperature describe the host. Plots align complete traces by question. Partial CPU and memory traces use captured time. Reused answers can come from different sessions.

Keep `.local/` private. The full archive includes report JSON files, verified question snapshots, configuration fingerprints and one JSON file per graded answer under `.local/full/answers/`. Each answer can contain prompts, code, prior attempts, timings and hardware samples. Legacy standalone results remain in `.local/library.json`, `.local/scores.json` and any `.local/answers-*.json` files. Downloaded PDFs are saved wherever your browser places them.

## Inference measurements


Each test starts with a 4096-token context. The dashboard shows native decode speed after the first token and time to first token (TTFT), excluding model loading. Reproduce the measurement with the corresponding engine's benchmark binary and these arguments.

```sh
-m "$MODEL" -c 4096 -s 42 -n 64 -p 'Explain how a solar eclipse happens in 200 words.'
```

The adapter resets conversation state before every request. Outside the full benchmark it reads prompts dynamically and lets the model finish each answer without a fixed application token budget. Only the discarded performance probe samples up to 64 tokens. If context runs out, the adapter reopens the engine with twice the window and regenerates this question from scratch, discarding the partial output. This can take extra time and RAM. Engine capacity, model training window and physical memory still matter. Task latency includes retries, while native decode and first-token statistics describe the final attempt. Task TTFT is the arithmetic mean across prompts. Task throughput divides tokens after each first token by combined decode time. These metrics exclude the speed probe and Python grading. Short constrained answers are sensitive to noise. Available memory and filesystem cache can strongly affect the result, especially with larger models.

## Full benchmark

**Question sample** defaults to 100%. Select 10%, 30%, 50%, or 70% for 154, 462, 770, or 1,078 questions per model. The selection preserves category proportions and is identical across selected models. Smaller samples are subsets of larger ones for the same question bank. Check only the models you want to test. Sample runs save separate reports. Use History to revisit earlier results. Historical totals retain the original categories and exercise counts.

Use **Dashboard → New run → Full suite → Run full benchmark** to evaluate every available profile sequentially. One model stays loaded across eight suites. Each receives 300 quiz questions, 250 Python problems, 250 C problems, 40 refusal probes, 200 questions each on computing and systems, cybersecurity, and AI and data, plus 100 instruction comprehension questions. The total is out of 1,540 per model. The refusal portion counts expected behavior, with no credit for unclear responses. This heuristic is different from the standalone refusal cue rate.

Choose **Tokens per attempt** before starting. The default is 1,024 tokens and the other budgets are 2,048 and 3,072. This includes hidden reasoning. When a Python or C answer reaches the limit, the engine retries once with an explicit request for concise code and a grammar for one fenced code block. It receives no grading feedback. The grader evaluates the final answer even if it is still incomplete. **Truncated** counts final answers stopped by the token limit or by the repetition detector. During constrained retries a 384-byte suffix made of repetitions of a pattern up to 32 bytes long stops that attempt. The archive retains previous attempts. A complete answer can still fail compilation or grading. Task throughput and TTFT describe the retained attempt. Live token counts include retries.

**Questions** opens the local archive for the latest report, including the first response when a retry occurred. **New run → Model → Rerun model** creates a report that preserves the other model scores. **Retry truncated** reuses the saved verdicts and timings of all finished answers and generates only the remaining ones. Selective replay starts directly with a concise code request for capped Python and C answers. C retries use C11 standard headers and a single function with balanced braces and no comment syntax. A second consecutive selective replay for the same profile uses a shorter prompt and preserves the public question and signature. Increase the token budget if necessary. Progress counts all question slots, including reused results. The engine still runs its initial speed probe. Earlier reports without per-question data require one full pass for that profile before selective replay is available.


The server continues if the browser closes. **Pause benchmark** stops generation. **Resume benchmark** continues from the first ungraded question, including after a server restart. Restore the same profiles and question bank before resuming. **Restart from zero** discards only the unfinished run after confirmation. The server saves the question, response, verdict and token statistics locally after grading each answer. Treat these files as private data.

Back up `.local/full/` with the rest of your local data. It contains a progress checkpoint updated after each graded answer and one separate report for every completed benchmark. The dashboard uses the latest completed report. No in-app action deletes completed reports.
