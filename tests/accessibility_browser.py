"""Run the local WCAG A/AA automated checks with axe-core 4.10.3 and Playwright."""
import hashlib
import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

axe = Path(sys.argv[1]).read_bytes()
if hashlib.sha256(axe).hexdigest() != "880970c081707360e64f34cea25ff91892f5bc95675b0776925b9709dd8a68bb":
    raise ValueError("Expected axe-core 4.10.3 from jsDelivr")


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory="web"))
Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/"
failures = 0
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "msedge"))
    page = browser.new_page(reduced_motion="reduce")
    for route, ready in [
        ("", "#guide[open]"), ("?mix=items#mix", "#mix-category"), ("#dashboard", "#cards strong"),
        ("simulation.html#copilot", "#btn-triage"), ("simulation.html#spikes", ".page-title"),
        ("simulation.html#exec", ".page-title"), ("simulation.html#sla", ".page-title"),
        ("simulation.html#ml", ".page-title")
    ]:
        page.goto(base + route)
        page.wait_for_selector(ready)
        if route == "#dashboard":
            page.click("#theme")
        if route.endswith("#copilot"):
            page.click("#btn-triage")
        page.add_script_tag(content=axe.decode())
        issues = page.evaluate("""async () => (await axe.run({
          runOnly: {type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}
        })).violations.map(v=>[v.id,v.nodes.length,v.nodes[0].target,v.nodes[0].failureSummary])""")
        print(route or "guide", issues)
        failures += len(issues)
        page.set_viewport_size({"width":320,"height":800})
        page.wait_for_timeout(400)
        overflow = page.evaluate("document.documentElement.scrollWidth-innerWidth")
        if overflow > 0:
            print(route, "overflow", overflow)
            failures += 1
        page.set_viewport_size({"width":1280,"height":800})
    browser.close()
server.shutdown()
sys.exit(int(bool(failures)))
