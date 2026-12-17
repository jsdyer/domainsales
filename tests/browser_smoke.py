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
                page.add_init_script("Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})")
                page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(
                    f"http://127.0.0.1:{server.server_port}/{ROOT.name}/") else route.abort())
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}/{ROOT.name}/")
                page.locator("#extension-results tbody tr").first.wait_for()
                exercise(page)
                exercise_editions(page)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                assert not errors, errors
                page.screenshot(path=str(screenshots / "mobile.png"), full_page=True)
                page.goto(page.url.split("?")[0] + "?extensions=.org,.ca&period=3m")
                page.locator("#extension-results tbody tr").first.wait_for()
                assert page.locator("#period").input_value() == "3m"
                assert 'period=3m' in page.locator("#almanac").get_attribute("href")
                page.goto(page.url.split("?")[0] + "?extensions=.org,.ca&period=constructor")
                page.locator("#extension-results tbody tr").first.wait_for()
                assert page.locator("#period").input_value()=='1y'
                assert page.locator("#extension-results tbody tr").count() == 2
                assert ".org" in page.locator("#extension-results").inner_text()
                page.set_viewport_size({"width": 1280, "height": 840})
                delayed = []
                page.route("**/data/extensions.json", lambda route: delayed.append(route))
                with page.expect_request("**/data/extensions.json"):
                    page.goto(page.url.split("?")[0] + "?keyword=linux&extensions=.org&period=3m", wait_until="commit")
                page.wait_for_function("document.querySelector('#period')?.value==='3m'")
                page.fill("#keyword", "cloud")
                page.fill("#extension-list", ".ca")
                page.select_option("#period", "1y")
                delayed[0].continue_()
                page.locator("#keyword-results tbody tr").first.wait_for()
                assert page.locator("#keyword-status").inner_text() == "Retail keyword: cloud"
                assert page.locator("#extension-list").input_value() == ".ca"
                assert page.locator("#period").input_value() == "1y"
                assert ".ca" in page.locator("#extension-results").inner_text()
                exercise_editions(page)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                assert not errors, errors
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


def exercise_editions(page):
    saved = json.loads((ROOT / "web/data/extensions.json").read_text())
    date = json.loads((ROOT / "web/data/index.json").read_text())["retrieved"]
    counts = {"sale_count": 2, "price_avg": 250, "price_max": 400, "price_sum": 500}
    none = {key: 0 for key in counts}
    periods = {p: none if p in {"all_wholesale", "1w"} else counts
               for p in page.locator("#period option").evaluate_all("list=>list.map(x=>x.value)")}
    response = dict(checked_at=date, attribution="Prices in US dollars.",
                    download_url="https://api.namebio.com/tldstats-download",
                    source_sha256="e"*64, source_rows=2,
                    records=[dict(extension=ext, periods=periods) for ext in (".ca", ".extra-example")])
    url = "**/domainalmanac/data/market.json"
    requests = []
    page.route(url, lambda route: requests.append(route))
    page.fill("#extension-list", ".ca")
    page.select_option("#period", "1y")
    button = page.locator("#compare-editions")
    table = page.locator("#extension-results")
    assert not requests
    with page.expect_request(url):
        button.click()
    page.wait_for_function("document.querySelector('#compare-editions').disabled")
    requests[0].fulfill(status=503, body="Unavailable")
    page.wait_for_function("document.querySelector('#edition-status').textContent.includes('still available')")
    assert table.locator("tbody tr").count() == 1
    assert table.locator("tbody td").first.inner_text() == f"{saved['.ca']['1y'][0]:,}"
    with page.expect_request(url):
        button.click()
    page.fill("#extension-list", ".extra-example, .ca, .com")
    page.select_option("#period", "1w")
    assert len(requests) == 2
    for call in requests:
        assert call.request.url.endswith("/domainalmanac/data/market.json")
        assert "referer" not in call.request.headers
    requests[1].fulfill(json=response)
    page.wait_for_function("document.querySelector('#extension-results').classList.contains('paired')")
    rows = table.locator("tbody tr")
    assert rows.count() == 6
    assert table.evaluate("table=>table.parentNode.scrollWidth <= table.parentNode.clientWidth")
    assert "Not listed" in rows.nth(0).inner_text()
    assert "Not listed" in rows.nth(5).inner_text()
    assert rows.nth(1).locator("td").first.inner_text() == "0"
    assert "same date" in page.locator("#edition-status").inner_text()
    assert "tld=.extra-example&compare=.ca&also=&period=1w" in page.locator("#almanac").get_attribute("href")
    page.select_option("#period", "all_retail")
    assert rows.nth(3).locator("td").first.inner_text() == "2"
    assert "rolling" not in page.locator("#edition-status").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    button.click()
    assert rows.count() == 2
    page.unroute(url)


if __name__ == "__main__":
    main()
