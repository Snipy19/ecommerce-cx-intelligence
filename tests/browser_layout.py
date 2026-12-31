"""Optional UI smoke test. Start the static and Streamlit servers before running."""
import os

from playwright.sync_api import sync_playwright, expect


def chart_width(page):
    return page.locator(".js-plotly-plot").first.bounding_box()["width"]


def check_resize(page, close, reopen):
    width = chart_width(page)
    close.click()
    page.wait_for_function(
        "w => document.querySelector('.js-plotly-plot').getBoundingClientRect().width > w + 100",
        arg=width,
    )
    reopen.click()
    page.wait_for_function(
        "w => Math.abs(document.querySelector('.js-plotly-plot').getBoundingClientRect().width - w) < 5",
        arg=width,
    )


if __name__ == "__main__":
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "msedge"))
        page = browser.new_page(viewport={"width": 1600, "height": 960})
        page.goto(os.getenv("STATIC_URL", "http://127.0.0.1:8000").rstrip("/") + "/simulation.html", wait_until="domcontentloaded")
        menu = page.locator("#menu-btn")
        expect(page.locator(".js-plotly-plot").first).to_be_visible()
        check_resize(page, menu, menu)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        for button in page.locator(".nav-btn").all():
            button.click()
            expect(button).to_have_class("nav-btn active")
        page.set_viewport_size({"width": 390, "height": 844})
        expect(menu).to_have_attribute("aria-expanded", "false")
        menu.click()
        page.locator('[data-view="exec"]').click()
        expect(menu).to_have_attribute("aria-expanded", "false")
        assert not errors, errors

        page.set_viewport_size({"width": 1600, "height": 960})
        page.goto(os.getenv("STREAMLIT_URL", "http://127.0.0.1:8501"))
        chart = page.locator(".js-plotly-plot").first
        expect(chart).to_be_visible(timeout=30000)
        sidebar = page.get_by_test_id("stSidebar")
        labels = sidebar.locator('[class*="st-key-nav_"] button p')
        expect(labels).to_have_count(5)
        assert [text.split(" | ")[0] for text in labels.all_text_contents()] == ["01", "02", "03", "04", "05"]
        starts = labels.evaluate_all("""nodes => nodes.map(node => {
            const range = document.createRange();
            range.selectNodeContents(node);
            return range.getClientRects()[0].left;
        })""")
        assert max(starts) - min(starts) < 2, starts
        sidebar.hover()
        check_resize(page, page.get_by_test_id("stSidebarCollapseButton").locator("button"),
                     page.get_by_test_id("stExpandSidebarButton"))
        for number in range(1, 6):
            sidebar.get_by_role("button", name=f"{number:02d} |", exact=False).click()
            expect(page.get_by_test_id("stException")).to_have_count(0)
        browser.close()
        print("Both dashboards passed navigation and chart resize checks.")
