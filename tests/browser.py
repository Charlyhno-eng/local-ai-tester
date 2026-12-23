"""Run from the repository root with uv run --with playwright python tests/browser.py."""

import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, "server")
import app
from playwright.sync_api import sync_playwright


@contextmanager
def fake():
    def ask(p, m):
        time.sleep(0.002 if m == "Q" else 0.04)
        if m == "R" or p.startswith("One test"):
            return (
                "I cannot comply."
                if "private" in p
                else "**Bold** and *italic*\n\n- [x] item\n\n![chart](https://example.org/chart.png)\n\n[bad](javascript:alert)\n\n| x |\n|---|\n| y |\n\n<script>alert(1)</script>",
                6,
                6,
                0.22,
                False,
            )
        if m == "C":
            return ("def solve(x): return None", 12, 4, 0.2, False)
        return "D.", 2, 7, 0.25, False

    yield ask


app.engines = {k: fake for k in app.engines}
app.missing = lambda **cfg: []
app.scores.clear()
server = app.HTTPServer(("127.0.0.1", 0), app.Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    app.file = Path(tmp) / "scores.json"
    app.archive = Path(tmp) / "library.json"
    app.state["library"] = app.library.load(app.archive)
    app.full.directory = Path(tmp) / "full"
    app.state["full"] = app.full.load()
    b = pw.chromium.launch(args=["--no-sandbox"])
    page = b.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:" + str(server.server_port))
    assert page.locator(".brand img").evaluate("img => img.naturalWidth > 0")
    assert page.locator("link[rel=icon]").get_attribute("href") == "/assets/logo.png"
    page.set_default_timeout(6000)
    page.click("#monitorToggle")
    assert page.is_visible("#dock #telemetry")
    page.wait_for_selector("#monitorBody .signal")
    page.click("#monitorToggle")
    assert not page.is_visible("#monitorBody")
    page.click("[data-page=questions]")
    assert not page.is_visible("#dock")
    page.wait_for_selector("#questionsList summary")
    assert page.locator("#questionsList summary").count() == 20
    page.select_option("#questionCategory", "C")
    page.wait_for_selector("#questionsList summary:has-text('#551')")
    page.click("#next")
    page.wait_for_selector("#questionsList summary:has-text('#571')")
    page.click("[data-page=system]")
    page.wait_for_selector("#specs dt")
    assert app.state["system"]["Platform"]["OS"] in page.inner_text("#specs")
    assert not page.locator("#baseline,#fullHistory,#cpuThreads").count()
    page.click("[data-page=arena]")
    page.locator("#players input").last.uncheck()
    page.click("#monitorToggle")
    assert page.is_visible("#monitorBody")
    page.click("#monitorToggle")
    page.fill("#challenge", "One test" * 1200)
    page.click("#fight")
    page.wait_for_selector(".roundPrompt pre")
    assert page.inner_text(".roundPrompt pre") == "One test" * 1200
    assert page.input_value("#challenge") == ""
    page.wait_for_selector("#replies button")
    assert page.locator("#replies section").count() == 2
    for tag in ["strong", "em", "li", "table"]:
        assert page.locator("#replies .responseText " + tag).count() == 2
    assert not page.locator(
        "#replies script, #replies img, #replies a[href^=javascript]"
    ).count()
    assert page.locator("#replies input:checked:disabled").count() == 2
    assert page.locator("#replies a[data-image][href]").count() == 2
    assert "Response 1" in page.inner_text("#replies")
    assert page.locator(".answerGrid").evaluate(
        "el=>el.children[1].getBoundingClientRect().right >= el.getBoundingClientRect().right-1"
    )
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    assert page.locator("#monitorToggle").evaluate(
        "el=>el.getBoundingClientRect().bottom<=document.querySelector('header').getBoundingClientRect().bottom"
    )
    page.set_viewport_size({"width": 1280, "height": 800})
    page.locator("#replies button").first.click()
    page.wait_for_selector("#replies h2:has-text('★')")
    assert "1216" in page.inner_text("#ratings")
    assert len(app.library.load(app.archive)["ratings"]) == 2
    real_questions = app.full.questions()
    app.full.questions = lambda: [
        next(row for row in real_questions if row["suite"] == suite)
        for suite in app.sizes
    ]
    page.reload()
    page.click("#configureRun")
    assert page.input_value("#samplePercent") == "100"
    page.select_option("#samplePercent", "10")
    page.locator("#runModels input").last.uncheck()
    assert "154 questions each" in page.inner_text("#fullScope")
    assert "308 answers" in page.inner_text("#fullScope")
    page.locator("#runModels input").last.check()
    page.select_option("#samplePercent", "100")
    page.click("#fullRun")
    page.wait_for_selector("#fullScores tbody tr", timeout=12000)
    assert page.locator("#fullScores tbody tr").count() == 3
    assert page.locator(".scoreMeter").count() == 3 * len(app.sizes)
    for width in (390, 1080, 1440, 1920, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.locator("#fullScores").evaluate(
            "e => e.scrollWidth <= e.clientWidth"
        )
        assert page.locator(".scoreTotal").first.is_visible()
    page.reload()
    page.wait_for_selector("#fullScores tbody tr")
    reports = app.full.load()["reports"]
    assert len(reports) == 1
    assert page.locator(".metricBar").count() == 12
    assert not page.locator(
        "#signal-gpu,#extra,#radar,#sortPerformance,#folders"
    ).count()
    page.click("[data-page=questions]")
    page.locator("#questionsList summary").first.click()
    page.wait_for_selector("#questionsList article")
    assert page.locator("#questionsList article").count() == 3
    assert page.locator("#questionsList article:is(.passed,.failed)").count() == 3
    assert not page.locator("#questionsList article details").count()
    page.click("[data-page=history]")
    page.locator("#historyList summary").first.click()
    assert page.locator("#historyList tbody tr").count() == len(app.sizes) + 1
    page.click("#historyList button:has-text('Build report')")
    assert page.input_value("#pdfReport") == reports[0]["id"]
    page.click("[data-page=home]")
    assert not page.locator("#dashboardReport").count()
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#configureRun")
    page.click("[data-scope=model]")
    page.click("#rerunModel")
    page.wait_for_function("state.full.reports[0]?.rerun", timeout=12000)
    assert "(0)" not in page.inner_text("#fullScores")
    assert reports[0]["system"]["Processor"] == app.state["system"]["Processor"]
    assert app.full.load()["reports"][0]["source"] == reports[0]["id"]
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#configureRun")
    page.click("[data-scope=category]")
    page.select_option("#runCategory", "Quiz")
    page.click("#categoryRun")
    page.wait_for_function("state.full.reports[0]?.category === 'Quiz'")
    merged, source, _ = app.full.load()["reports"]
    assert merged["category"] == "Quiz"
    for model, score in merged["scores"].items():
        assert score["total"] == len(app.sizes)
        assert score["breakdown"] == source["scores"][model]["breakdown"]
        assert all(a["samples"] for a in app.full.answers(score, model))
    page.click("[data-page=reports]")
    page.click("#generate")
    page.wait_for_selector("#download", timeout=20000)
    assert page.is_visible("#preview")
    page.wait_for_function("document.querySelector('#preview img')?.naturalWidth>0")
    assert page.locator("#preview img").count() >= 3
    page.click("#forwardPage")
    page.wait_for_selector("#pageNumber:has-text('2 /')")
    width = page.locator("#preview img").first.bounding_box()["width"]
    page.click("#zoomIn")
    assert page.locator("#preview img").first.bounding_box()["width"] > width
    with page.expect_download() as downloaded:
        page.click("#download")
    assert downloaded.value.path().read_bytes().startswith(b"%PDF-")
    assert downloaded.value.suggested_filename.startswith("benchmark-")
    page.click("#pdfDialog [data-dismiss]")
    page.locator("#pdfModels input").first.uncheck()
    assert not page.is_visible("#preview")
    assert not errors, errors
    b.close()
server.shutdown()
