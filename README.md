# Local AI Tester

Compare local language models on your Linux PC. Run the same **1,550 questions** across eight categories, inspect individual answers and compare [speed and resource usage](web/assets/quality-performance.png). The dashboard and results stay local.

![Dashboard with scores by category and overall accuracy for three models](web/assets/dashboard.png)

## Quick start

[Install CPU-inference and the system tools](docs/guide.md#install-on-debian-ubuntu-or-linux-mint), then start the server from the repository root.

```sh
python3 server/app.py
```

Open [localhost:8765](http://127.0.0.1:8765), check **Settings**, then choose **Dashboard → New run**. A 10% sample tests 155 questions per model. You can pause and resume.

Star models in `../CPU-inference` and reload the tester page while idle to import your favorites. Tests use that project's native engine directly. If its chat server occupies port 8765, run `TESTER_PORT=8766 python3 server/app.py` and open [localhost:8766](http://127.0.0.1:8766).

🟠 The benchmark is running. 🟢 Results are ready. Click the indicator to view them.

## Model Advisor

The advisor ranks models overall and by category. It compares only questions with measurements for every model. In this archived run, 700 of 1,640 questions met that condition.

| Contribution to the 100-point score | Weight |
| --- | ---: |
| Correct answers as a percentage of questions compared | 70% |
| Tokens per second relative to the fastest model | 15% |
| Unused CPU capacity, averaged over time | 7.5% |
| Share of installed RAM remaining at peak usage | 7.5% |

![Model Advisor showing overall and AI and data rankings with measured throughput, CPU and peak RAM](web/assets/model-advisor.png)

[Scoring and measurements](docs/guide.md#model-advisor) · [Question bank](data/questions) · [Reports and archives](docs/guide.md#history-questions-and-reports)
