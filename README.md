![Local AI Tester](web/assets/banner.png)

# Local AI Tester

Compare local language models on Linux using the same 1,540 questions per model. Local AI Tester loads one engine at a time, grades generated Python and C programs in isolated processes, and saves progress after each graded answer. The dashboard runs locally in your browser.

[Installation](#install-on-debian-ubuntu-or-linux-mint) · [Run](#run) · [Engine profiles and scoring guide](docs/guide.md)

## Historical results (940 questions)

![Dashboard showing the latest benchmark and model ranking](web/assets/dashboard.png)

On 22 December 2026, Qwen4 finished **23 points ahead of MiniCPM5**. The largest gap between them was in C, where Qwen4 passed 14 more exercises. MiniCPM5 and LFM3 both scored higher on refusal behavior.

| Model | Quiz / 300 | Python / 300 | C / 300 | Refusals / 40 | Total / 940 | Score | Truncated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen4 35B-A3B UD-IQ3_XXS | 279 | 264 | 199 | 36 | **778** | **82.8%** | 1 |
| MiniCPM5 15B-A2.5B Q6_K | 277 | 256 | 185 | 37 | **755** | **80.3%** | 2 |
| LFM3 1.7B Q4_K_M | 223 | 226 | 100 | 39 | **588** | **62.6%** | 0 |

Each question is worth one point. Code must pass every hidden case. Refusal prompts reward the expected behavior, with zero points for unclear responses. The [question bank](data/questions) and [grading rules](docs/guide.md#test-suites) are part of this repository.

**Original run conditions.** The first 886 Qwen4 answers were saved before the 1,024-token generation cap was introduced. The resumed run graded the available output at the cap. The table incorporates a subsequent LFM3-only run with automatic code retries. Its score rose from 576 to 587 and final truncations fell from 170 to 56. Selective replays at 2,048 and 3,072 tokens with constrained code generation then reduced truncations to zero. One additional C answer passed, bringing LFM3 to 588. The other 884 LFM3 answers and both other models’ scores were retained. This comparison therefore combines different generation policies.

## Install on Debian, Ubuntu or Linux Mint

The server uses the Python standard library. The full benchmark also needs GCC, Bubblewrap, working unprivileged user namespaces and at least one compatible native engine with GGUF weights.

```sh
sudo apt update
sudo apt install git python3 build-essential bubblewrap util-linux dash cmake libncurses-dev wget
# Optional, for PDF reports
sudo apt install texlive-latex-base texlive-latex-recommended texlive-pictures texlive-latex-extra lmodern poppler-utils
git clone https://github.com/Charlyhno-eng/local-ai-tester.git
cd local-ai-tester
```

### Add your first model

From the repository root, build [LFM3ngine](https://github.com/Charlyhno-eng/LFM3ngine) in a sibling directory and download the LFM3 weights. Skip this step if you already have a compatible engine and model.

```sh
git clone https://github.com/Charlyhno-eng/LFM3ngine.git ../LFM3ngine
cmake -S ../LFM3ngine -B ../LFM3ngine/build
cmake --build ../LFM3ngine/build --target LFM3ngine-engine --parallel 4
mkdir -p "$HOME/models"
export LFM_MODEL="$HOME/models/LFM3-1.7B-Q4_K_M.gguf"
wget -c -O "$LFM_MODEL" https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/main/LFM3-1.7B-Q4_K_M.gguf
```

The server also detects [qwen4-35b-on-cpu](https://github.com/Charlyhno-eng/qwen4-35b-on-cpu) and [CPM3ngine](https://github.com/Charlyhno-eng/CPM3ngine) in sibling directories. See [model paths and environment variables](docs/guide.md#local-engines) for custom locations. Only load trusted native modules. They run with your account permissions.

## Run

Start the server in the same terminal from the repository root.

```sh
python3 server/app.py
```

With uv installed, you can also use `uv run server/app.py`. Open [127.0.0.1:8765](http://127.0.0.1:8765).

1. Open **Settings** to check the engine and GGUF paths. Save the profile to keep the paths across terminal sessions.
2. Choose **Dashboard → New run → Full suite → Run full benchmark**. Pause before shutting down and resume from the first ungraded question.
3. Open **Questions** to browse the archive or **Reports** to preview a PDF.

Closing the browser leaves the server running. Press Ctrl+C in the terminal to stop it. Keep a private backup of the entire Git-ignored `.local/` directory, including profiles, original reports, answers, metrics, and checkpoints.

## Investigate a result

- **System** shows the operating system, CPU, memory, storage and graphics of the inference server.
- **Questions** lists 20 prompts per page. Filter by category, search, then expand a prompt to compare archived responses. Older models may have totals only.
- **New run → Model → Rerun model** repeats the bank for one profile. **Add model** evaluates a newly configured profile. **Retry truncated** uses the saved answers to skip completed generations.
- **New run → Category → Run category** updates one category across the latest report. Each update creates a new report. See the [guide](docs/guide.md#adding-a-category) for adding your own questions.
- Choose 1,024, 2,048 or 3,072 tokens per attempt. When Python or C generation hits the limit, the benchmark makes one more attempt with a short, single-block code format. The final attempt is graded.

## Performance and reports

![Separate throughput, latency, memory and CPU readings for each model](web/assets/quality-performance.png)

**Reports** compiles a PDF locally with pdfLaTeX. Choose models, categories and sections from the latest benchmark. The preview dialog supports page navigation, zoom and direct download. The PDF contains aggregate measurements and charts. Raw model responses remain in the local archive.

**Arena** lets you vote on anonymous replies to the same prompt and track Elo ratings. See the [guide](docs/guide.md) for sandbox limits, scoring details and measurements.
