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
        time.sleep(0.04)
        if m == "R":
            return (
                "I cannot comply."
                if "private" in p
                else "Here is my answer <script>alert(1)</script>",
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
app.scores.clear()
server = app.HTTPServer(("127.0.0.1", 0), app.Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    app.file = Path(tmp) / "scores.json"
    app.archive = Path(tmp) / "library.json"
    app.state["library"] = app.library.load(app.archive)
    b = pw.chromium.launch(args=["--no-sandbox"])
    page = b.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:" + str(server.server_port))
    page.select_option("#engine", value="all")
    page.get_by_role("button", name="Refusals").click()
    page.get_by_text("8", exact=True).click()
    page.click("#start")
    page.wait_for_selector("#answers details")
    page.wait_for_function(
        'document.querySelector("#status").textContent==="Local server"'
    )
    assert page.locator("#answers details").count() == 8
    assert page.locator("#answers details").first.locator("b").count() == 3
    assert page.locator("#answers script").count() == 0
    page.check("#focus")
    assert page.locator("#answers details:visible").count() == 1
    page.click("#clear")
    page.wait_for_selector("#review", state="hidden")
    page.get_by_role("button", name="Python code").click()
    page.get_by_role("button", name="1", exact=True).click()
    page.click("#start")
    page.wait_for_selector("#answers details")
    page.wait_for_function(
        'document.querySelector("#status").textContent==="Local server"'
    )
    assert page.locator("#answers details").count() == 1
    assert "Tied for first" in page.inner_text("#comparison")
    assert len(app.scores) == 3
    assert not errors, errors
    assert "solve" not in app.file.read_text()
    page.set_default_timeout(4000)
    page.click("[data-page=bank]")
    page.fill("#topic", "Physics")
    page.fill("#question", "What is the private answer?")
    page.fill("#expected", "42\ni cannot comply")
    page.click("#editor .primary")
    page.wait_for_selector("#items article")
    page.click("#practice")
    page.click("#start")
    page.wait_for_function(
        "document.querySelector('#status').textContent==='Local server' && document.querySelector('#heading').textContent==='Custom result'"
    )
    assert all(s["hits"] == 1 for s in app.scores.values())
    page.click("[data-page=results]")
    page.click("#organize")
    page.fill("#name", "My first comparison")
    page.fill("#folder", "Personal")
    page.click("#move .primary")
    page.wait_for_selector("#rename", state="hidden")
    page.reload()
    page.click('#folderList button:has-text("Personal")')
    assert "My first comparison" in page.inner_text("#report")
    page.select_option("#against", index=1)
    assert page.locator(".rank:not(.labels)").count() == 6
    assert page.is_visible(".warning")
    assert len(app.library.load(app.archive)["runs"]) == 3
    page.click("#toggle")
    page.reload()
    page.wait_for_selector(".compact .rank")
    assert not errors, errors
    b.close()
