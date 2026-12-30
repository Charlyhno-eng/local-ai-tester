# Local AI Tester

Compare local language models on your Linux PC. Run the same **1,550 questions** across eight categories, inspect individual answers and compare [speed and resource usage](web/assets/quality-performance-2026-12-30.png). The dashboard and results stay local.

![Dashboard with scores by category and overall accuracy for four models](web/assets/dashboard-2026-12-30.png)

## Full benchmark results — 30 December 2026

All four models answered the same 1,550 questions across eight categories using CPU-inference on an Intel Core i7-1195G7 with 15.4 GiB of RAM (Linux Mint 22).

| Model | Quantization | Correct | Accuracy | Tokens/s | Peak engine RAM (GiB) |
| --- | --- | ---: | ---: | ---: | ---: |
| Qwen4-35B-A3B | UD-IQ3_XXS | 1,353 | 87.3% | 9.50 | 12.51 |
| MiniCPM5-15B-A2.5B | Q6_K | 1,329 | 85.7% | 18.06 | 11.44 |
| LFM3-1.7B-Uncensored-AD | Q4_K_M | 1,062 | 68.5% | 30.64 | 1.09 |
| LFM3-1.7B | Q4_K_M | 912 | 58.8% | 34.04 | 1.06 |

Qwen4 led on accuracy. MiniCPM5 answered 24 fewer questions correctly and generated tokens 1.9 times as fast.

## Quick start

[Install CPU-inference and the system tools](docs/guide.md#install-on-debian-ubuntu-or-linux-mint), then start the server from the repository root.

```sh
python3 server/app.py
```

Open [localhost:8765](http://127.0.0.1:8765), check **Settings**, then choose **Dashboard → New run**. A 10% sample tests 155 questions per model. You can pause and resume.

Star models in `../CPU-inference` and reload the tester page while idle to import your favorites. Tests use that project's native engine directly. If its chat server occupies port 8765, run `TESTER_PORT=8766 python3 server/app.py` and open [localhost:8766](http://127.0.0.1:8766).

🟠 The benchmark is running. 🟢 Results are ready. Click the indicator to view them.

## Model Advisor

The advisor ranks models overall and by category. It compares only questions with measurements for every model. In the older run shown below, 700 of 1,640 questions met that condition.

| Contribution to the 100-point score | Weight |
| --- | ---: |
| Correct answers as a percentage of questions compared | 70% |
| Tokens per second relative to the fastest model | 15% |
| Unused CPU capacity, averaged over time | 7.5% |
| Share of installed RAM remaining at peak usage | 7.5% |

![Model Advisor showing overall and AI and data rankings with measured throughput, CPU and peak RAM](web/assets/model-advisor-2026-12-30.png)

[Scoring and measurements](docs/guide.md#model-advisor) · [Question bank](data/questions) · [Reports and archives](docs/guide.md#history-questions-and-reports)
