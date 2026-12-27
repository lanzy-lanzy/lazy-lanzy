"""Run through test_integration with LAZY_LANZY_BROWSER=1 and its temporary owner."""

import os
import secrets
import sys

from playwright.sync_api import expect, sync_playwright


def verify(browser, url, initial):
    errors = []
    page = browser.new_page(color_scheme="light", reduced_motion="reduce")
    page.set_default_timeout(4500)
    page.on("pageerror", lambda error: errors.append(str(error)))

    def local_only(route):
        if route.request.url.startswith(url + "/"):
            route.continue_()
        else:
            errors.append(route.request.url)
            route.abort()

    page.route("**/*", local_only)
    page.goto(url)
    username = "sample-" + secrets.token_hex(5)
    password = secrets.token_urlsafe(24)

    def sign_in(tab):
        expect(tab.locator("h1")).to_have_text("Sign in")
        tab.locator("#id_username").fill(username)
        tab.locator("#id_password").fill(password)
        tab.get_by_role("button", name="Sign in").click()

    expect(page.locator("h1")).to_have_text("Sign in")
    page.get_by_role("link", name="Forgot password?").click()
    expect(page.locator("h1")).to_have_text("Reset password")
    page.get_by_role("link", name="Back to sign in").click()
    page.get_by_role("link", name="Create an account").click()
    page.locator("#id_username").fill(username)
    page.locator("#id_email").fill(username + "@example.com")
    page.locator("#id_password1").fill(password)
    page.locator("#id_password2").fill(password)
    page.get_by_role("button", name="Create account").click()
    expect(page.locator("h1")).to_have_text("Workspace overview")
    for link in ("Users", "Analytics", "Django Admin", "Products", "Suppliers"):
        expect(page.get_by_role("link", name=link, exact=True)).to_have_count(0)
    for path in ("/users/", "/analytics/", "/products/"):
        assert page.request.get(url + path).status == 403
    owner = browser.new_page()
    owner.goto(url)
    owner.fill("#id_username", "test-owner")
    owner.fill("#id_password", os.environ["DJANGO_SUPERUSER_PASSWORD"])
    owner.get_by_role("button", name="Sign in").click()
    nav = owner.locator("#sidebar")
    for label in ("Components", "Health", "Django Admin"):
        expect(nav.get_by_role("link", name=label)).to_have_count(0)
    expect(owner.locator(".account-dropdown a[href='/admin/']")).to_have_count(1)
    expect(nav.locator(".dash-sidebar-footer a")).to_have_text(["Users", "Settings"])
    owner.get_by_role("link", name="Users", exact=True).click()
    row = owner.locator("tbody tr").filter(has_text=username)
    row.locator("summary").click()
    expect(owner.locator("up-modal select")).to_have_value("Viewer")
    owner.locator("up-modal select").select_option(label="Analyst")
    owner.locator("up-modal").get_by_role("button", name="Save").click()
    expect(owner.locator("up-modal")).to_have_count(0)
    expect(row.locator("select")).to_have_value("Analyst")
    owner.set_viewport_size({"width": 360, "height": 740})
    owner.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
    owner.set_viewport_size({"width": 1240, "height": 800})
    owner.get_by_role("link", name="Overview", exact=True).click()
    expect(owner.locator(".dash-stat strong").first).to_have_text("2")
    owner.locator("#sidebar").get_by_role("link", name="Products", exact=True).click()
    expect(owner.locator("h1")).to_have_text("Products")
    owner.get_by_role("link", name="Add product").click()
    expect(owner.locator("up-modal")).to_be_visible()
    expect(owner.get_by_role("dialog", name="Add product")).to_be_visible()
    owner.get_by_label("Name:").fill("   ")
    owner.get_by_role("button", name="Save product").click()
    expect(owner.locator("up-modal .errorlist")).to_be_visible()
    owner.get_by_label("Name:").fill("Coffee")
    owner.get_by_label("Description").fill("Single origin")
    owner.get_by_role("button", name="Save product").click()
    expect(owner.locator("tbody")).to_contain_text("Coffee")
    owner.get_by_role("link", name="Coffee", exact=True).click()
    expect(owner.locator("up-modal .record-notes")).to_have_text("Single origin")
    owner.keyboard.press("Escape")
    expect(owner.locator("up-modal")).to_have_count(0)
    owner.locator("tbody input[name=pick]").check()
    owner.get_by_role("button", name="Deactivate", exact=True).click()
    expect(owner.locator("up-modal")).to_be_visible()
    owner.get_by_role("button", name="Confirm deactivate", exact=True).click()
    expect(owner.locator("up-modal")).to_have_count(0)
    expect(owner.locator("tbody")).to_contain_text("Inactive")
    actions = owner.locator("tbody .table-actions .dash-action")
    expect(actions).to_have_count(3)
    expect(actions.locator("svg")).to_have_count(3)
    ys = actions.evaluate_all("els => els.map(el => el.getBoundingClientRect().y)")
    assert max(ys) - min(ys) <= 2, f"Row action buttons stacked vertically: {ys}"
    owner.get_by_role("link", name="Edit", exact=True).click()
    owner.get_by_label("Name:").fill("Espresso")
    owner.once("dialog", lambda dialog: dialog.dismiss())
    owner.keyboard.press("Escape")
    expect(owner.locator("up-modal")).to_be_visible()
    expect(owner.get_by_label("Name:")).to_have_value("Espresso")
    owner.get_by_role("button", name="Save product").click()
    expect(owner.locator("tbody")).to_contain_text("Espresso")
    owner.get_by_role("searchbox").fill("Espresso")
    owner.get_by_role("button", name="Filter", exact=True).click()
    expect(owner.locator("tbody")).to_contain_text("Espresso")
    owner.set_viewport_size({"width": 360, "height": 740})
    expect(owner.get_by_role("button", name="Open navigation")).to_be_visible()
    owner.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
    mobile_ys = owner.locator("tbody .table-actions .dash-action").evaluate_all(
        "els => els.map(el => el.getBoundingClientRect().y)"
    )
    assert max(mobile_ys) - min(mobile_ys) <= 2, f"Mobile row action buttons stacked: {mobile_ys}"
    owner.get_by_role("link", name="Delete", exact=True).click()
    owner.get_by_role("button", name="Delete product").click()
    expect(owner.locator("up-modal")).to_have_count(0)
    expect(owner.get_by_role("searchbox")).to_have_value("Espresso")
    expect(owner.locator("main")).to_contain_text("No matches")
    owner.get_by_role("link", name="Clear", exact=True).click()
    expect(owner.locator("main")).to_contain_text("No products yet.")
    owner.get_by_role("link", name="Add product").click()
    owner.get_by_label("Name:").fill("Detailed")
    owner.get_by_label("Description").fill("x" * 321)
    owner.get_by_role("button", name="Save product").click()
    owner.get_by_role("link", name="Detailed").click()
    expect(owner.locator("main .record-notes")).to_have_text("x" * 321)
    expect(owner.locator("up-modal")).to_have_count(0)
    owner.get_by_role("link", name="Delete", exact=True).click()
    owner.get_by_role("button", name="Delete product").click()
    expect(owner.locator("up-modal")).to_have_count(0)
    expect(owner.locator("main")).to_contain_text("No products yet.")
    owner.close()
    page.get_by_label("Account menu").click()
    expect(page.locator(".account-menu strong")).to_have_text(username)
    page.get_by_role("button", name="Sign out").click()
    expect(page.locator("h1")).to_have_text("Sign in")
    page.goto(url + "/analytics/?q=Retail")
    sign_in(page)
    expect(page.get_by_role("searchbox")).to_have_value("Retail")
    page.goto(url)
    # An expired session must replace the entire authenticated shell.
    page.context.clear_cookies()
    page.get_by_role("link", name="Analytics", exact=True).click()
    expect(page.locator("h1")).to_have_text("Sign in")
    expect(page.locator("#sidebar")).to_have_count(0)
    sign_in(page)
    expect(page.locator("h1")).to_have_text("Analytics")
    page.goto(url)
    root = page.locator("html")
    main = page.locator("main")
    sidebar = page.locator("#sidebar")

    def button(name):
        return page.get_by_role("button", name=name)

    expect(root).to_have_attribute("data-dashboard-style", initial)
    expect(root).to_have_attribute("data-theme", "light")
    expect(sidebar).to_have_css("position", "fixed")
    page.emulate_media(color_scheme="dark")
    expect(root).to_have_attribute("data-theme", "dark")
    button("Appearance").click()
    other = "minimalist" if initial == "glass" else "glass"
    button(other).click()
    button("Light").click()
    page.keyboard.press("Escape")
    expect(root).to_have_attribute("data-collapsed", "true")
    button("Toggle sidebar").click()
    page.reload()
    expect(root).to_have_attribute("data-collapsed", "false")
    expect(root).to_have_attribute("data-theme", "light")
    expect(root).to_have_attribute("data-dashboard-style", other)
    sidebar.evaluate("(el) => el.dataset.mounted = 'yes'")

    def check(name):
        expect(main.locator("h1")).to_have_text(name)
        expect(page.locator("#section-name")).to_have_text(name)
        expect(sidebar.locator("[aria-current]")).to_have_attribute("aria-label", name)
        expect(sidebar).to_have_attribute("data-mounted", "yes")
        assert page.title().startswith(name + " |")

    sidebar.get_by_role("link", name="Analytics").click()
    check("Analytics")
    expect(main).to_contain_text("No modules available")
    sidebar.get_by_role("link", name="Overview").click()
    expect(main.locator("h1")).to_have_text("Workspace overview")
    expect(sidebar).to_have_attribute("data-mounted", "yes")
    for name in ["Analytics", "Settings"]:
        sidebar.get_by_role("link", name=name).click()
        check(name)
    button("System").click()
    expect(root).to_have_attribute("data-theme", "dark")
    button(initial).click()
    expect(root).to_have_attribute("data-dashboard-style", initial)
    page.go_back()
    check("Analytics")
    page.go_forward()
    check("Settings")
    page.evaluate("localStorage.setItem('unrelated','keep')")
    for label in ("Neumorphic", "Bento", "Teal brand", "Violet accent", "Compact"):
        main.get_by_role("button", name=label, exact=True).click()
    page.reload()
    for key, value in {
        "dashboard-style": "neumorphic",
        "dashboard-layout": "bento",
        "brand": "teal",
        "accent": "violet",
        "density": "compact",
    }.items():
        expect(root).to_have_attribute(f"data-{key}", value)
    button("Appearance").click()
    expect(page.locator(".dash-options").get_by_role("button", name="Bento")).to_have_attribute(
        "aria-pressed", "true"
    )
    page.keyboard.press("Escape")
    sidebar.get_by_role("link", name="Overview").click()
    expect(main.locator("h1")).to_have_text("Workspace overview")
    expect(page.locator(".dash-stat").first).to_have_css("border-top-style", "solid")
    expect(page.locator(".dash-panel").first).not_to_have_css("box-shadow", "none")
    page.goto(url + "/components/")
    expect(main.locator("h1")).to_have_text("Components")
    button("Open dialog").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    button("Confirm").click()
    expect(page.locator(".demo-notice")).to_contain_text("Example confirmed")
    button("Dismiss notification").click()
    main.locator("summary").click()
    button("Select example").click()
    expect(page.locator(".demo-notice")).to_contain_text("Example selected")
    button("Validate").click()
    expect(page.locator("#email-result")).to_contain_text("Enter a valid email")
    page.get_by_label("Email address").fill("preview@example.com")
    button("Validate").click()
    expect(page.locator("#email-result")).to_have_text("Valid email format.")
    button("Next").click()
    expect(main.locator("tbody tr:visible")).to_have_count(2)
    expect(main.locator("tbody tr:visible").first).to_contain_text("Wholesale")
    button("Previous").click()
    expect(main.locator("tbody tr:visible").first).to_contain_text("Online")
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    button("Appearance").click()
    reset = button("Reset to defaults")
    assert reset.evaluate("el=>parseFloat(getComputedStyle(el).fontSize)") >= 12
    reset.click()
    page.keyboard.press("Escape")
    page.reload()
    for key, value in {
        "dashboard-style": initial,
        "dashboard-layout": "standard",
        "brand": "graphite",
        "accent": "graphite",
        "density": "comfortable",
        "collapsed": "true",
        "theme": "dark",
    }.items():
        expect(root).to_have_attribute(f"data-{key}", value)
    assert page.evaluate("localStorage.getItem('unrelated')") == "keep"
    assert page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('ll_'))") == []
    sidebar.evaluate("(el) => el.dataset.mounted = 'yes'")
    expect(button("Toggle sidebar")).to_be_hidden()
    trigger = button("Open navigation")
    trigger.click()
    close = button("Close navigation")
    expect(close).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(sidebar.get_by_role("link", name="Settings")).to_be_focused()
    page.keyboard.press("Tab")
    expect(close).to_be_focused()
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    trigger.click()
    page.locator(".dash-overlay").click(position={"x": 355, "y": 400})
    expect(trigger).to_be_focused()
    trigger.click()
    sidebar.get_by_role("link", name="Analytics").click()
    check("Analytics")
    expect(sidebar).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("searchbox").fill("absent")
    button("Filter").click()
    expect(main).to_contain_text("No matches")
    page.evaluate("localStorage.setItem('ll_dashboard_style','unknown')")
    page.evaluate("localStorage.setItem('ll_dashboard_layout','unknown')")
    page.reload()
    expect(root).to_have_attribute("data-dashboard-style", initial)
    expect(root).to_have_attribute("data-dashboard-layout", "standard")
    page.add_init_script(
        "Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})"
    )
    page.goto(url + "/settings/")
    button(other).click()
    expect(root).to_have_attribute("data-dashboard-style", other)
    page.get_by_label("Account menu").click()
    page.get_by_role("button", name="Sign out").click()
    expect(page.locator("h1")).to_have_text("Sign in")
    assert not errors, errors
    plain = browser.new_page(java_script_enabled=False, viewport={"width": 375, "height": 812})
    plain.goto(url)
    sign_in(plain)
    plain.get_by_role("link", name="Settings").click()
    expect(plain.locator("h1")).to_have_text("Settings")
    expect(plain.get_by_role("link", name="Django Admin")).to_have_count(0)
    expect(plain.get_by_role("link", name="Users")).to_have_count(0)
    plain.goto(url + "/health/")
    expect(plain.locator("body")).to_contain_text('"status": "ok"')


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("PLAYWRIGHT_CHANNEL"))
        verify(browser, sys.argv[1].rstrip("/"), sys.argv[2])
        browser.close()
        print("Dashboard browser checks passed")
