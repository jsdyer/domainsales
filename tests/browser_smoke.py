"""Exercise the built tool at its normal project subpath."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / "dist", Path(temporary) / ROOT.name)
        handler = partial(SimpleHTTPRequestHandler, directory=temporary)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get("COOLCODE_TEST_CHROMIUM"))
                page = browser.new_page(viewport={"width": 390, "height": 844})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}/{ROOT.name}/")
                page.locator("#extension-results tbody tr").first.wait_for()
                exercise(page)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                assert not errors, errors
                page.screenshot(path=str(screenshots / "mobile.png"), full_page=True)
                page.goto(page.url.split("?")[0] + "?extensions=.org,.ca&period=3m")
                page.wait_for_function("document.querySelector('#period').value==='3m'")
                assert 'period=3m' in page.locator("#almanac").get_attribute("href")
                page.goto(page.url.split("?")[0] + "?extensions=.org,.ca&period=constructor")
                page.locator("#extension-results tbody tr").first.wait_for()
                assert page.locator("#period").input_value()=='1y'
                assert page.locator("#extension-results tbody tr").count() == 2
                assert ".org" in page.locator("#extension-results").inner_text()
                browser.close()
        finally:
            server.shutdown()


def exercise(page):
    assert ".ca" in page.locator("#extension-results").inner_text()
    page.fill("#extension-list", ".app, .ca")
    page.select_option("#period","3m")
    assert page.locator("#almanac").get_attribute("href") == "https://coolcode.ca/domainalmanac/?tld=.app&compare=.ca&also=&period=3m"
    page.get_by_role("button", name="Compare extensions").click()
    assert ".app" in page.locator("#extension-results").inner_text()
    # A padded extension split across two source rows must be reachable
    # through the same normalized name in all periods.
    sales = json.loads((ROOT / "web/data/extensions.json").read_text())
    page.fill("#extension-list", ".BOT, .in.com")
    for period in ("all_retail", "5y", "all_wholesale"):
        page.select_option("#period", period)
        page.get_by_role("button", name="Compare extensions").click()
        rows = page.locator("#extension-results tbody tr")
        assert rows.count() == 2
        for index, key in enumerate((".bot", ".in.com")):
            cells = rows.nth(index).locator("td")
            assert cells.first.inner_text() == f"{sales[key].get(period, [0])[0]:,}"
    page.fill("#keyword", "cloud")
    page.get_by_role("button", name="Find keyword").click()
    page.locator("#keyword-results tbody tr").first.wait_for()
    assert "Whole name" in page.locator("#keyword-results").inner_text()
    page.fill("#keyword","linux")
    page.get_by_role("button", name="Find keyword").click()
    page.locator("#impact strong").first.wait_for()
    assert "totalling" in page.inner_text("#impact")
    page.select_option("#position","start")
    assert "position=start" in page.locator("#permalink").get_attribute("href")
    page.fill("#keyword","another")
    assert page.locator("#breakdown").is_hidden()
    assert page.locator("#keyword-results tbody tr").count() == 0
    page.fill("#extension-list",".ca,.com,.app,.games,unknown-example")
    assert "first three" in page.locator("#almanac").inner_text()
    assert "unknown-example" not in page.locator("#almanac").get_attribute("href")


if __name__ == "__main__":
    main()
