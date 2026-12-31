"""Run with Playwright after installing Chromium or Edge."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import sync_playwright

server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory="web"))
Thread(target=server.serve_forever, daemon=True).start()
url = os.getenv("CHECK_URL", f"http://127.0.0.1:{server.server_port}/")
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL","msedge"))
    page = browser.new_page(viewport={"width":1440,"height":960})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    page.wait_for_selector("#guide[open]")
    assert page.get_attribute("#step-link", "href") == "simulation.html#copilot"
    page.click("#step-next")
    assert "drivers" in page.inner_text("#step-title")
    page.keyboard.press("Escape")
    page.reload()
    page.wait_for_selector(".card", timeout=12000)
    assert not page.is_visible("#guide")
    page.click("#guide-launch")
    for _ in range(4):
        page.click("#step-next")
    assert not page.is_visible("#guide")
    page.click("a[href='#method']")
    page.wait_for_selector("#method[open]", timeout=5000)
    page.goto(url)
    page.wait_for_selector(".card")
    assert not page.is_visible("#guide")
    assert "99,441" in page.locator("#cards").inner_text()
    print("Navigation ms",page.evaluate("performance.getEntriesByType('navigation')[0].duration"))
    if os.getenv("CAPTURE"):
        page.wait_for_timeout(1200)
        page.screenshot(path="web/overview.png")
    page.select_option("#month","2018-01")
    assert page.locator("#trend div").count()==1
    page.select_option("#endMonth","2018-03")
    assert page.locator("#trend div").count()==3
    for metric in ["orders","payments","merchandise","reviews","canceled","late"]:
        page.select_option("#measure",metric)
        assert page.locator("#trend .track").count()==3
    page.select_option("#endMonth","")
    for option in page.locator("#dimension option").all():
        page.select_option("#dimension",option.get_attribute("value"))
        assert page.locator("tbody tr").count()>0
    page.reload()
    page.wait_for_selector("tbody tr")
    assert page.input_value("#dimension")=="segments"
    page.fill("#search","impossible-value")
    assert page.is_disabled("#download")
    page.click("#reset")
    page.select_option("#grain","items")
    page.wait_for_selector("#mix-category")
    assert "112,650 items" in page.inner_text("#mix-total")
    page.select_option("#mix-customer_state","SP")
    page.select_option("#mix-category","health_beauty")
    page.select_option("#mix-seller_city","sao paulo")
    page.select_option("#mix-year","2018")
    page.select_option("#mix-quarter","Q1")
    comparison = page.inner_text("#mix-total")
    assert "items" in comparison and page.locator("#mix-bars div").count() == 3, (page.url,comparison,page.inner_text("#mix-bars"),errors)
    page.reload()
    page.wait_for_selector("#mix-bars div")
    assert page.inner_text("#mix-total") == comparison
    with page.expect_download() as export:
        page.click("#mix-download")
    assert "health_beauty" in export.value.path().read_text()
    page.click("#mix-clear")
    page.select_option("#mix-seller","Seller 0001")
    assert "items" in page.inner_text("#mix-total")
    page.select_option("#grain","orders")
    page.select_option("#mix-delivery","Late")
    assert "6,534 orders" in page.inner_text("#mix-total")
    page.select_option("#mix-order_status","canceled")
    assert page.is_disabled("#mix-download")
    page.click("#reset")
    assert page.input_value("#grain") == ""
    for question in page.locator("#question option").all():
        page.select_option("#question",question.get_attribute("value"))
        assert page.locator("#answer").inner_text()
    page.fill("#spend","0")
    assert "Unavailable" in page.locator("#economics").inner_text()
    page.fill("#spend","1000")
    assert page.locator("#signals button").count()
    page.click("#next")
    page.click("#back")
    for selector in ["#download","#export","#benefitsCSV","#incidentCSV","[href$='.xlsx']","[href$='.zip']"]:
        with page.expect_download() as result:
            page.click(selector)
        assert result.value.path().stat().st_size>0
    assert page.is_visible("#theme .moon") and not page.is_visible("#theme .sun")
    page.get_by_role("button", name="Switch to dark mode").click()
    page.reload()
    page.wait_for_selector("html.dark")
    for width in [320,390,768,1024,1440]:
        page.set_viewport_size({"width":width,"height":900})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),width
        assert page.is_visible("#theme .sun") and not page.is_visible("#theme .moon")
        page.get_by_role("button", name="Switch to light mode").press("Enter")
        assert page.is_visible("#theme .moon") and not page.is_visible("#theme .sun")
        page.get_by_role("button", name="Switch to dark mode").click()
    page.set_viewport_size({"width":320,"height":800})
    page.click("#launch")
    page.click("#btn-triage")
    assert page.inner_text("#draft-text").strip()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.click(".sim-route [href='#spikes']")
    page.wait_for_selector(".nav-btn.active[data-view=spikes]", state="attached")
    page.reload()
    page.wait_for_selector(".nav-btn.active[data-view=spikes]", state="attached")
    page.click(".sim-route [href='./#dashboard']")
    page.wait_for_selector(".card")
    page.set_viewport_size({"width":1440,"height":900})
    page.click("text=Support simulation")
    page.wait_for_selector(".js-plotly-plot")
    page.emulate_media(reduced_motion="reduce")
    page.goto(url)
    page.wait_for_selector(".card")
    assert not page.locator("canvas").count()
    page.route("**/olist-monthly.json",lambda route:route.abort())
    page.reload()
    page.wait_for_selector("#status:has-text('unavailable')")
    assert not errors, errors
    browser.close()
server.shutdown()
