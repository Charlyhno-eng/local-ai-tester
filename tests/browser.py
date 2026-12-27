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

    ask.load = 0.1
    yield ask


# Use a fixed catalog independent of the local CPU-inference installation.
app.adapters.reload_profiles = lambda: None
app.profiles.clear()
app.profiles.update({name: {} for name in ("Alpha", "Beta", "Gamma")})
app.engines = {k: fake for k in app.profiles}
app.missing = lambda **cfg: []
app.scores.clear()
server = app.HTTPServer(("127.0.0.1", 0), app.Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    # Give the fake adapters reproducible weights and replaceable build files.
    header = Path(tmp) / "native/engine.h"
    header.parent.mkdir(parents=True)
    header.touch()
    module = Path(tmp) / app.adapters.cpu.MODULE
    module.parent.mkdir(parents=True)
    module.write_bytes(b"first build")
    for profile, variant in zip(app.profiles.values(), ("Q4_K_M", "Q6_K", "Q8_0")):
        weights = Path(tmp) / f"Test-7B-{variant}.gguf"
        weights.write_bytes(b"x" * 1048576)
        profile.update(root=tmp, module=app.adapters.cpu.MODULE, model=str(weights))
    # Simulate CPU counters without needing access to host RAPL.
    read_sensor = app.sensors.value
    app.sensors.packages = lambda: [Path(tmp)]
    app.sensors.value = lambda path, scale=1: (
        int(time.monotonic() * 10000000)
        if path.name == "energy_uj"
        else read_sensor(path, scale)
    )
    evaluate = app.evaluate

    def evaluate_build(row, suite, answer, limited):
        if suite == "Quiz":
            return module.read_bytes() == b"first build", "Fixture"
        return evaluate(row, suite, answer, limited)

    app.evaluate = evaluate_build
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
    page.click("[data-page=models]")
    page.wait_for_selector("#advice:has-text('Complete a benchmark')")
    assert not page.locator("#advice table").count()
    page.click("[data-page=questions]")
    assert not page.is_visible("#dock")
    page.wait_for_selector("#questionsList summary")
    assert page.locator("#questionsList summary").count() == 20
    page.select_option("#questionCategory", "C")
    page.wait_for_selector("#questionsList summary:has-text('#551')")
    page.click("#next")
    page.wait_for_selector("#questionsList summary:has-text('#571')")
    page.keyboard.press("/")
    assert page.evaluate("document.activeElement.id === 'search'")
    page.fill("#search", "#571")
    page.wait_for_function(
        "document.querySelectorAll('#questionsList summary').length === 1"
    )
    page.locator("#questionsList summary").press("Enter")
    assert "C11" in page.inner_text(".referencePrompt")
    page.click("text=Try in Arena")
    assert "C11" in page.input_value("#challenge")
    page.click("[data-page=questions]")
    assert page.is_visible("#questionsList details[open] .referencePrompt")
    page.fill("#search", "#999999")
    page.wait_for_selector("#questionsList h2")
    assert not page.is_visible("#next")
    page.click("#clearFilters")
    page.wait_for_selector("#questionPage")
    page.select_option("#questionPage", "2")
    page.wait_for_selector("#questionsList summary:has-text('#41')")
    page.click("#pageBack")
    page.wait_for_selector("#questionsList summary:has-text('#21')")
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
    assert page.evaluate("post('/rounds', {}).then(r => r.total)") == 0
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
    page.click("#roundHistory > summary")
    page.click("#savedRounds summary")
    page.wait_for_selector("#savedRounds h3")
    assert "1200 → 1216 Elo" in page.inner_text("#savedRounds")
    assert app.library.load(app.archive)["rounds"][0]["winner"] == 0
    real_questions = app.full.questions()
    app.full.questions = lambda: [
        next(row for row in real_questions if row["suite"] == suite)
        for suite in app.sizes
    ]
    page.reload()
    page.click("#configureRun")
    assert page.input_value("#budget") == "1024"
    assert page.locator("#budget option").all_text_contents() == ["1024", "2048", "3072"]
    page.select_option("#budget", "3072")
    assert page.input_value("#samplePercent") == "100"
    page.select_option("#samplePercent", "10")
    page.locator("#runModels input").last.uncheck()
    assert "155 questions each" in page.inner_text("#fullScope")
    assert "310 answers" in page.inner_text("#fullScope")
    page.locator("#runModels input").last.check()
    page.select_option("#samplePercent", "100")
    assert page.is_hidden("#runBadge")
    page.click("#fullRun")
    page.wait_for_selector("#runBadge[data-status=running]")
    assert page.title().startswith("🟠")
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("""() => {
        const badge = document.querySelector('#runBadge').getBoundingClientRect()
        const monitor = document.querySelector('#monitorToggle').getBoundingClientRect()
        return badge.right <= monitor.left && document.body.scrollWidth <= innerWidth
    }""")
    page.set_viewport_size({"width": 1280, "height": 800})
    page.click("[data-page=system]")
    page.wait_for_selector("#runBadge[data-status=ready]", timeout=12000)
    assert page.title().startswith("🟢")
    page.wait_for_timeout(3200)
    assert page.is_visible("#runBadge")
    page.reload()
    page.wait_for_selector("#runBadge[data-status=ready]")
    page.wait_for_selector("#fullScores tbody tr")
    page.wait_for_selector("#runBadge", state="hidden")
    assert page.title() == "Local AI Tester"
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
    assert page.is_hidden("#runBadge")
    assert len(reports) == 1
    assert all(score["budget"] == 3072 for score in reports[0]["scores"].values())
    assert reports[0]["energy"]["wh"] > 0
    assert not page.locator(
        "#energyPanel,#rankNote,#conditions,#compareModels,[data-page=regression]"
    ).count()
    assert page.locator(".metricBar").count() == 12
    assert not page.locator(
        "#signal-gpu,#extra,#radar,#sortPerformance,#folders"
    ).count()
    assert page.locator(".modelScore").count() == 3
    page.locator(".modelScore").first.press("Enter")
    assert page.locator('.metricBar[aria-pressed="true"]').count() == 4
    page.click("#inspectLatest")
    page.select_option("#outcome", "split")
    page.wait_for_selector("#questionsList h2:has-text('No questions found')")
    page.click("#clearFilters")
    page.locator("#questionsList summary").first.click()
    page.wait_for_selector("#questionsList article")
    assert page.locator("#questionsList article").count() == 3
    assert page.locator("#questionsList article:is(.passed,.failed)").count() == 3
    assert not page.locator("#questionsList article details").count()
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.click("#toggle")
    page.keyboard.press("Escape")
    assert not page.is_visible("#sidebar")
    page.set_viewport_size({"width": 1280, "height": 800})
    page.click("[data-page=models]")
    page.wait_for_selector("#advice .ranked tbody tr")
    assert page.locator("#advice tbody tr").count() == 3
    assert page.locator("#categoryRanking tbody tr").count() == 3

    def advisor_layout(selector):
        widths = page.locator(selector + " thead th").evaluate_all(
            "cells => cells.map(cell => cell.offsetWidth)"
        )
        assert len(widths) == 6
        assert page.locator(selector + " tbody strong").first.evaluate(
            "score => getComputedStyle(score).fontSize"
        ) == "15px"
        return widths

    layout = advisor_layout("#advice")
    assert advisor_layout("#categoryRanking") == layout
    page.select_option("#advisorCategory", "Refusals")
    assert advisor_layout("#categoryRanking") == layout
    assert "Refusals" in page.inner_text("#categoryRanking")
    page.select_option("#refusalFilter", "some")
    assert "No matching" in page.inner_text("#advice")
    page.select_option("#refusalFilter", "all")
    page.select_option("#advisorCategory", "C")
    assert advisor_layout("#categoryRanking") == layout
    assert page.locator("#categoryRanking .ranked tbody tr").count() == 3
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.set_viewport_size({"width": 1280, "height": 800})
    module.write_bytes(b"second build")
    page.click("[data-page=history]")
    page.locator("#historyList summary").first.click()
    page.wait_for_selector("#historyList .historyEnergy tbody tr")
    assert (
        page.locator("#historyList .historyTable tbody tr").count()
        == len(app.sizes) + 1
    )
    page.click("#historyList button:has-text('Build report')")
    assert page.input_value("#pdfReport") == reports[0]["id"]
    page.click("[data-page=home]")
    assert not page.locator("#dashboardReport").count()
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#configureRun")
    page.click("[data-scope=model]")
    page.click("#rerunModel")
    page.wait_for_function("state.full.reports[0]?.rerun", timeout=12000)
    assert page.locator("#changes tbody tr").count() == 3 * (len(app.sizes) + 1)
    page.click("#runBadge[data-status=ready]")
    assert page.is_hidden("#runBadge")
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
        expected = source["scores"][model]["breakdown"].copy()
        expected["Quiz"] = dict(expected["Quiz"], hits=0)
        assert score["breakdown"] == expected
        assert all(a["samples"] for a in app.full.answers(score, model))
    page.click("[data-page=reports]")
    page.click('[aria-label="Clear all sections"]')
    assert page.is_disabled("#generate")
    page.click('[aria-label="Select all sections"]')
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
