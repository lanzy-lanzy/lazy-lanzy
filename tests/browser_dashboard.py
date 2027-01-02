"""Run through test_integration with LAZY_LANZY_BROWSER=1 and its temporary owner."""

import json
import os
import secrets
import sys

from playwright.sync_api import expect, sync_playwright

from lazy_lanzy.audit import capture


def settled(page):
    """Wait for font layout, fragment animations and the following ResizeObserver pass."""
    page.wait_for_load_state("load")
    page.evaluate("""async () => {
        await document.fonts.ready;
        const frame = () => new Promise(requestAnimationFrame);
        await frame();
        const animations = document.getAnimations().filter(a =>
            a.playState === "running" && a.effect.getComputedTiming().endTime < 2000);
        await Promise.allSettled(animations.map(a => a.finished));
        await frame();
        await frame();
    }""")


def check_layout(owner, url):
    owner.locator(".customize summary").click()
    owner.get_by_role("link", name="Edit dashboard").click()
    grid = owner.locator("#preview-content .widget-grid")
    first = grid.locator('[data-widget="summary"]')
    second = grid.locator('[data-widget="recent"]')
    expect(first.locator(".layout-body")).to_have_attribute("inert", "")
    device = owner.locator("#layout-size")
    device.select_option("desktop")
    slider = first.locator(".layout-resize")
    expect(slider).to_have_attribute("aria-valuenow", "12")
    first.locator(".layout-move").drag_to(second.locator(".layout-move"))
    expect(grid.locator(".widget-slot").nth(1)).to_have_attribute("data-widget", "summary")

    def drag_width(columns, cancel=False):
        # Wait for reorder animation and cancelled pointer capture before taking coordinates.
        settled(owner)
        slider.hover()
        slider.click(trial=True)
        box = slider.bounding_box()
        step = (grid.bounding_box()["width"] + 16) / 12
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        owner.mouse.move(x, y)
        owner.mouse.down()
        owner.mouse.move(x + columns * step, y, steps=5)
        if cancel:
            owner.keyboard.press("Escape")
        owner.mouse.up()

    drag_width(-3, cancel=True)
    expect(slider).to_have_attribute("aria-valuenow", "12")
    drag_width(-2)
    expect(slider).to_have_attribute("aria-valuenow", "10")
    slider.press("ArrowLeft")
    expect(slider).to_have_attribute("aria-valuenow", "9")
    expect(slider).to_be_focused()
    device.select_option("tablet")
    expect(slider).to_have_attribute("aria-valuenow", "12")
    slider.press("Home")
    expect(slider).to_have_attribute("aria-valuenow", "1")
    slider.press("End")
    owner.set_viewport_size({"width": 320, "height": 740})
    device.select_option("mobile")
    # Exercise native touch input, including interrupted gestures, on the narrow layout.
    touch = owner.context.new_cdp_session(owner)
    touch.send("Emulation.setTouchEmulationEnabled", {"enabled": True})
    slider.evaluate("el => el.scrollIntoView({block:'center'})")
    bounds = slider.bounding_box()
    x, y = bounds["x"] + bounds["width"] / 2, bounds["y"] + bounds["height"] / 2
    for ending in ("touchCancel", "touchEnd"):
        for phase, offset in (("touchStart", 0), ("touchMove", -50), (ending, None)):
            points = [] if offset is None else [{"x": x + offset, "y": y}]
            touch.send("Input.dispatchTouchEvent", {"type": phase, "touchPoints": points})
        if ending == "touchCancel":
            expect(slider).to_have_attribute("aria-valuenow", "12")
        else:
            expect(slider).to_have_attribute("aria-valuenow", "10")
    touch.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
    touch.detach()
    slider.press("End")
    grip = owner.locator('#edit-list [data-widget="summary"] .layout-move')
    grip.press("ArrowDown")
    expect(grip).to_be_focused()
    expect(grid.locator(".widget-slot").nth(2)).to_have_attribute("data-widget", "summary")
    slider.press("ArrowLeft")
    expect(slider).to_have_attribute("aria-valuenow", "11")
    owner.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
    owner.locator("#edit-save").click()
    owner.wait_for_url(url + "/")
    owner.reload()
    saved = owner.locator(".widget-grid .widget-slot").nth(2)
    expect(saved).to_have_attribute("data-widget", "summary")
    for key, value in (("desktop", "9"), ("tablet", "12"), ("mobile", "11")):
        assert saved.evaluate("(el,k) => el.style.getPropertyValue('--'+k)", key) == value
    owner.set_viewport_size({"width": 1240, "height": 800})
    owner.locator(".customize summary").click()
    owner.get_by_role("link", name="Edit dashboard").click()
    first.locator(".layout-move").press("Home")
    slider.press("End")
    device.select_option("mobile")
    slider.press("End")
    owner.locator("#edit-save").click()
    owner.wait_for_url(url + "/")


def check_metrics(page):
    toggle = page.locator("#metric-library summary")
    toggle.click()
    grid = page.locator("#metric-examples .metric-grid")
    expect(grid.locator(".metric-value").first).to_have_text("₱14,700,000.00")
    expect(grid.locator("progress").first).to_have_attribute("aria-valuetext", "50.68%")
    audit = """grid => {
        const failures = new Set();
        if (document.documentElement.scrollWidth > innerWidth) failures.add('page');
        for (const card of grid.children) {
            const value = card.querySelector('.metric-value');
            const rect = value.getBoundingClientRect();
            const icon = card.querySelector('svg').getBoundingClientRect();
            if (icon.bottom > rect.top && icon.top < rect.bottom && icon.left < rect.right && icon.right > rect.left) failures.add('overlap');
            if (value.scrollWidth > value.clientWidth || rect.right > card.getBoundingClientRect().right+1) failures.add('clipped');
            const range = document.createRange();
            range.selectNodeContents(value);
            // Font fallback may produce adjacent runs for a currency sign and its digits.
            // Only vertically separated runs indicate a second line.
            const runs = [...range.getClientRects()].filter(run => run.width && run.height);
            if (runs.some(run => run.top >= runs[0].bottom || run.bottom <= runs[0].top))
                failures.add('split');
        }
        return [...failures];
    }"""
    original = page.viewport_size
    # Exercise the public probe against the real authenticated components on every style.
    report = {"measurements": [], "findings": []}
    capture(page, report, False)
    assert report["measurements"][0]["metrics"] >= 5
    assert not [item for item in report["findings"] if item["severity"] == "error"], report
    for width in (320, 360, 375, 768, 959, 960, 1024, 1199, 1200, 1366, 1440, 1920, 2560, 3440):
        page.set_viewport_size({"width": width, "height": 850})
        page.evaluate(
            "async()=>{await document.fonts.ready; await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}"
        )
        assert not grid.evaluate(audit), (width, grid.evaluate(audit))
        assert page.evaluate("""() => {
            const rect = selector => document.querySelector(selector).getBoundingClientRect();
            const area = rect('.dash-workspace'), main = rect('#dashboard-main'), head = rect('.dash-top');
            const cap = innerWidth<=1920?1440:innerWidth===2560?1600:1800;
            const target = Math.min(cap,area.width-2*Math.max(16,area.width*(innerWidth>=1200?.03:.04)));
            return Math.abs(main.width-target)<=1 && Math.abs(main.x-head.x)<=1 &&
                Math.abs(main.right-head.right)<=1 && Math.abs(main.x-area.x-area.right+main.right)<=1;
        }"""), width
        if width == 1440:
            # Resetting appearance in the optional editor collapses the rail.
            # At 1440px that puts the grid on the other side of the 1280px breakpoint.
            columns = "5" if grid.bounding_box()["width"] >= 1280 else "3"
            expect(grid).to_have_attribute("data-columns", columns)
            expect(grid.locator("svg").first).to_be_visible()
    # Exercise the live grid in each theme, then restore preferences by reloading.
    for index, style_name in enumerate(
        ("grove", "paper", "midnight", "atelier", "blueprint", "minimalist", "glass", "neumorphic")
    ):
        for mode in ("light", "dark"):
            page.evaluate(
                """([style,mode,index])=>{
                Object.assign(document.documentElement.dataset, {
                    dashboardStyle:style,theme:mode,density:index%2?"compact":"comfortable",
                    collapsed:String(index%2===0)
                });
                document.body.style.zoom = index===2?"2":"";
            }""",
                [style_name, mode, index],
            )
            page.set_viewport_size({"width": 360 if mode == "light" else 1440, "height": 850})
            page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
            assert not grid.evaluate(audit), (style_name, mode, grid.evaluate(audit))
    page.evaluate("document.body.style.zoom=''")
    grid.evaluate("""el => {
        el.firstElementChild.querySelector('.metric-value').textContent='₱1,250,000,000.00';
        el.firstElementChild.querySelector('h2').textContent='Autorisations budgétaires disponibles';
    }""")
    for count in range(6, 0, -1):
        grid.evaluate(
            """(el,n) => {
            if(n===6) el.append(el.firstElementChild.cloneNode(true));
            else el.lastElementChild.remove();
        }""",
            count,
        )
        page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        assert not grid.evaluate(audit), count
    grid.evaluate(
        "el=>el.firstElementChild.querySelector('.metric-value').textContent='₱14,700,000.00'"
    )
    page.set_viewport_size({"width": 360, "height": 800})
    value = grid.locator(".metric-value").first
    value.evaluate("el=>el.textContent='₱'+'8'.repeat(120)+'.00'")
    expect(value).to_have_attribute("data-fit", "full")
    settled(page)
    value.focus()
    page.keyboard.press("End")
    expect(value).to_be_focused()
    assert value.evaluate("el=>el.scrollWidth>el.clientWidth")
    value.evaluate("el=>el.textContent='₱14,700,000.00'")
    expect(value).not_to_have_attribute("data-fit", "full")
    page.set_viewport_size({"width": 1440, "height": 800})
    page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
    # Seed each failure independently to guard against a vacuous audit.
    for rule, css in {
        "overlap": ".metric-card header svg{transform:translateY(32px)}",
        "clipped": ".metric-value{width:20px;white-space:nowrap!important}",
        "split": ".metric-value{word-break:break-all;width:95px;white-space:normal!important}",
        "page": "body{min-width:3000px}",
    }.items():
        style = page.add_style_tag(content=css)
        assert rule in grid.evaluate(audit), rule
        style.evaluate("el=>el.remove()")
    assert not grid.evaluate(audit)
    page.set_viewport_size(original)
    page.reload()
    expect(toggle).to_be_visible()
    if toggle.evaluate("el=>el.parentElement.open"):
        toggle.click()


def verify(browser, url, initial):
    errors = []
    page = browser.new_page(color_scheme="light", reduced_motion="reduce")
    page.set_default_timeout(10000)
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
    owner.locator("#command-open").click()
    expect(owner.locator("#command-query")).to_be_focused()
    owner.locator("#command-query").fill("unmatched")
    expect(owner.locator("#command-dialog")).to_contain_text("No matches")
    owner.keyboard.press("Escape")
    expect(owner.locator("#command-open")).to_be_focused()
    owner.keyboard.press("Control+k")
    owner.locator("#command-query").fill("Products")
    owner.keyboard.press("ArrowDown")
    expect(owner.locator("#command-results [aria-selected=true]")).to_contain_text("Add product")
    owner.keyboard.press("ArrowUp")
    owner.keyboard.press("Enter")
    owner.wait_for_url(url + "/products/")
    owner.goto(url)
    owner.get_by_role("button", name="Dismiss checklist").click()
    owner.reload()
    expect(owner.locator("[data-checklist]")).to_be_hidden()
    owner.locator(".customize summary").click()
    owner.get_by_role("link", name="Personalize").click()
    # The deferred editor script populates this initially empty field and binds input.
    title = owner.locator("#edit-title")
    expect(title).to_have_value("Workspace overview", timeout=15000)
    title.fill("Personal view")
    owner.locator("#edit-save").click()
    owner.wait_for_url(url + "/")
    expect(owner.locator("h1")).to_have_text("Personal view")
    owner.locator(".customize summary").click()
    owner.get_by_role("link", name="Personalize").click()
    owner.once("dialog", lambda dialog: dialog.accept())
    owner.locator("#edit-reset").click()
    owner.wait_for_url(url + "/")
    expect(owner.locator("h1")).to_have_text("Workspace overview")
    check_layout(owner, url)
    owner.locator(".customize summary").click()
    owner.get_by_role("link", name="Edit dashboard").click()
    owner.locator("#edit-type").select_option("text")
    owner.locator("#edit-add").click()
    owner.get_by_label("Widget title", exact=True).last.fill("Status note")
    owner.get_by_label("Text", exact=True).fill("Preview only")
    expect(owner.locator("#preview-content")).to_contain_text("Preview only")
    owner.locator("#edit-cancel").click()
    owner.wait_for_url(url + "/")
    expect(owner.locator(".widget-grid")).not_to_contain_text("Status note")
    owner.locator(".customize summary").click()
    owner.get_by_role("link", name="Edit dashboard").click()
    owner.locator("#edit-type").select_option("heading")
    owner.locator("#edit-add").click()
    owner.locator("details[open] input").first.fill("Latest updates")
    owner.locator("details[open]").get_by_text("Move up", exact=True).click()
    expect(owner.locator("#preview-content")).to_contain_text("Latest updates")
    owner.set_viewport_size({"width": 320, "height": 740})
    owner.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
    owner.set_viewport_size({"width": 1240, "height": 800})
    owner.locator("#edit-save").click()
    owner.wait_for_url(url + "/")
    expect(owner.locator(".widget-heading")).to_have_text("Latest updates")
    owner.reload()
    expect(owner.locator(".widget-heading")).to_have_text("Latest updates")
    owner.locator(".customize summary").click()
    owner.get_by_role("link", name="Edit dashboard").click()
    owner.get_by_text("Latest updates", exact=True).first.click()
    owner.locator("details[open]").get_by_text("Remove", exact=True).click()
    owner.locator("#edit-save").click()
    owner.wait_for_url(url + "/")
    expect(owner.locator(".module-list .shortcut")).to_have_count(4)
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
    expect(owner.locator(".module-list .shortcut")).to_have_count(4)
    owner.locator("#sidebar").get_by_role("link", name="Products", exact=True).click()
    expect(owner.locator("h1")).to_have_text("Products")
    owner.get_by_role("link", name="Add product").click()
    expect(owner.locator("up-modal")).to_be_visible()
    expect(owner.get_by_role("dialog", name="Add product")).to_be_visible()
    owner.get_by_label("Name:").fill("   ")
    owner.get_by_role("button", name="Save product").click()
    expect(owner.locator("up-modal .errorlist")).to_be_visible()
    settled(owner)
    owner.get_by_label("Name:").fill("Coffee")
    owner.get_by_label("Description").fill("Single origin")
    owner.get_by_role("button", name="Save product").click()
    expect(owner.locator("up-modal")).to_have_count(0)
    expect(owner.locator("tbody")).to_contain_text("Coffee")
    settled(owner)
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
    settled(owner)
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
    expect(owner.locator("up-modal")).to_have_count(0)
    owner.get_by_role("searchbox").fill("Espresso")
    owner.get_by_role("searchbox").press("Enter")
    expect(owner.locator(".filter-summary")).to_contain_text("Espresso")
    expect(owner.locator("tbody")).to_contain_text("Espresso")
    owner.set_viewport_size({"width": 360, "height": 740})
    expect(owner.get_by_role("button", name="Open navigation")).to_be_visible()
    owner.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
    settled(owner)
    mobile_ys = owner.locator("tbody .table-actions .dash-action").evaluate_all(
        "els => els.map(el => el.getBoundingClientRect().y)"
    )
    assert max(mobile_ys) - min(mobile_ys) <= 2, f"Mobile row action buttons stacked: {mobile_ys}"
    owner.get_by_role("link", name="Delete", exact=True).click()
    owner.get_by_role("button", name="Delete product").click()
    expect(owner.locator("up-modal")).to_have_count(0)
    expect(owner.get_by_role("searchbox")).to_have_value("Espresso")
    expect(owner.locator("main")).to_contain_text("No matches")
    filters = owner.locator("[data-filters]")
    filters.click()
    expect(owner.get_by_role("dialog", name="Filters and display")).to_be_visible()
    owner.keyboard.press("Escape")
    expect(filters).to_be_focused()
    filters.press("Enter")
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
    owner.add_init_script("Storage.prototype.getItem = () => { throw Error('blocked') }")
    owner.emulate_media(color_scheme="dark")
    owner.emulate_media(reduced_motion="reduce")
    owner.goto(url + "/tickets/")
    assert not owner.evaluate("up.motion.config.enabled")
    owner.get_by_role("link", name="Add ticket").focus()
    owner.keyboard.press("Enter")
    expect(owner.locator("#dashboard-main")).to_have_attribute("data-page-type", "form")
    assert owner.locator(".record-editor").bounding_box()["width"] <= 721
    owner.locator("#id_subject").fill("Keyboard review")
    owner.locator("#id_priority").select_option("high")
    owner.get_by_role("button", name="Save ticket").click()
    expect(owner.locator("main")).to_contain_text("Keyboard review")
    expect(owner.locator(".dash-workspace")).to_have_attribute("data-effective", "wide")
    expect(owner.locator(".grid-scroll[role=region][tabindex='0']")).to_be_visible()
    expect(owner.locator("button[value=activate]")).to_have_count(0)
    for width in (320, 360, 1280):
        owner.set_viewport_size({"width": width, "height": 800})
        expect(owner.get_by_role("link", name="Keyboard review")).to_be_visible()
        assert owner.evaluate("document.documentElement.scrollWidth <= innerWidth")
    owner.locator("[name=filter_priority]").select_option("high")
    owner.get_by_role("button", name="Filter", exact=True).click()
    expect(owner.locator(".filter-summary")).to_contain_text("high")
    edit = owner.get_by_role("link", name="Edit", exact=True)
    edit.click()
    owner.get_by_role("button", name="Save ticket").click()
    # With session storage unavailable we can announce the save, but have no row bookmark.
    expect(owner.locator(".notice")).to_be_focused()
    stored = browser.new_page(storage_state=owner.context.storage_state())
    stored.goto(owner.url)
    edit = stored.get_by_role("link", name="Edit", exact=True)
    edit.click()
    stored.get_by_role("button", name="Save ticket").click()
    expect(edit).to_be_focused()
    expect(stored.locator("[name=filter_priority]")).to_have_value("high")
    stored.close()
    expect(owner.locator("[name=filter_priority]")).to_have_value("high")
    fallback = browser.new_context(
        java_script_enabled=False, storage_state=owner.context.storage_state()
    )
    plain_table = fallback.new_page()
    plain_table.goto(url + "/tickets/")
    plain_table.locator("[name=filter_priority]").select_option("high")
    plain_table.get_by_role("button", name="Filter", exact=True).click()
    plain_table.get_by_role("link", name="Keyboard review").click()
    expect(plain_table.locator("main")).to_contain_text("high")
    fallback.close()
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
    for mode in ("Light", "Dark"):
        button(mode).click()
        palettes = set()
        for style in ("Midnight", "Paper", "Grove", "Blueprint", "Atelier"):
            button(style).click()
            expect(root).to_have_attribute("data-dashboard-style", style.lower())
            palettes.add(sidebar.evaluate("(el) => getComputedStyle(el).backgroundColor"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert len(palettes) == 5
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
    workspace = main.locator("#workspace-options")
    area = page.locator(".dash-workspace")
    expect(area).to_have_attribute("data-effective", "standard")
    page.evaluate(
        """()=>{window.saveOriginal=Storage.prototype.setItem;Storage.prototype.setItem=()=>{throw Error('full')}}"""
    )
    workspace.get_by_role("button", name="Save workspace").click()
    expect(workspace).to_contain_text("Storage unavailable")
    page.evaluate("()=>{Storage.prototype.setItem=window.saveOriginal}")
    workspace.get_by_label("Workspace width").select_option("extra-wide")
    expect(area).to_have_attribute("data-effective", "extra-wide")
    workspace.get_by_label("Content alignment").select_option("left")
    workspace.get_by_label("Content density").select_option("spacious")
    expect(root).to_have_attribute("data-density", "spacious")
    workspace.get_by_role("button", name="Cancel").click()
    expect(area).to_have_attribute("data-alignment", "center")
    expect(area).to_have_attribute("data-effective", "standard")
    workspace.get_by_label("Workspace width").select_option("custom")
    workspace.get_by_label("Maximum pixels").fill("1801")
    assert not workspace.evaluate("form=>form.checkValidity()")
    workspace.get_by_label("Maximum pixels").fill("1200")
    workspace.get_by_role("button", name="Save workspace").click()
    expect(workspace.locator("output")).to_contain_text("1200 px maximum")
    page.reload()
    expect(area).to_have_attribute("data-effective", "custom")
    expect(workspace.get_by_label("Maximum pixels")).to_have_value("1200")
    workspace.get_by_role("button", name="Reset workspace").click()
    workspace.get_by_role("button", name="Save workspace").click()
    expect(area).to_have_attribute("data-effective", "standard")
    page.evaluate("""()=>{const k=Object.keys(localStorage).find(k=>k.startsWith('ll_custom_v1:'));
        const data=JSON.parse(localStorage.getItem(k));
        if(data.width || data.workspace.width!=="adaptive") throw new Error("Reset failed");
        localStorage.removeItem(k)}""")
    sidebar.evaluate("(el) => el.dataset.mounted = 'yes'")
    main.get_by_role("group", name="Color mode").get_by_role("button", name="System").click()
    motion = main.get_by_role("group", name="Motion")
    for choice in ("Off", "Reduced", "System"):
        motion.get_by_role("button", name=choice, exact=True).click()
        expect(root).to_have_attribute("data-motion", choice.lower())
        assert not page.evaluate("up.motion.config.enabled")
    expect(root).to_have_attribute("data-theme", "dark")
    button(initial).click()
    expect(root).to_have_attribute("data-dashboard-style", initial)
    page.go_back()
    check("Analytics")
    page.go_forward()
    check("Settings")
    studio = main.locator(".theme-studio")
    if initial == "grove":
        expect(studio).to_be_visible()
        code = studio.get_by_label("Sidebar hex", exact=True)
        code.fill("#123456")
        studio.get_by_text("Theme presets", exact=True).click()
        studio.locator("[data-preset-name]").fill("Local look")
        studio.locator("[data-preset-store]").click()
        expect(studio.locator("[data-preset-notice]")).to_contain_text("Preset saved")
        with page.expect_download() as download:
            studio.locator("[data-preset-export]").click()
        payload = download.value.path().read_bytes()
        assert json.loads(payload) == {
            "version": 1,
            "settings": {"sidebar": "#123456"},
            "icons": {},
        }
        studio.locator("[data-cancel]").click()
        studio.locator("[data-preset-use]").click()
        expect(code).to_have_value("#123456")
        page.once("dialog", lambda dialog: dialog.accept())
        studio.locator("[data-preset-delete]").click()
        studio.locator("[data-save]").click()
        page.emulate_media(color_scheme="light")
        expect(code).to_have_value("")
        assert studio.locator("[data-copy]").count() == 0
        studio.locator("[data-preset-copy]").click()
        expect(code).to_have_value("#123456")
        studio.locator("[data-cancel]").click()
        page.emulate_media(color_scheme="dark")
        expect(code).to_have_value("#123456")
        studio.locator("[data-reset]").click()
        studio.locator("[data-save]").click()

        def upload(data):
            studio.locator("[data-preset-file]").set_input_files(
                {"name": "theme.json", "mimeType": "application/json", "buffer": data}
            )

        upload(payload)
        expect(code).to_have_value("#123456")
        for bad in (
            b"{",
            payload.replace(b"#123456", b"url(https://example.com)"),
            payload.replace(b'"version": 1', b'"version": 2'),
            payload.replace(b'"icons": {}', b'"icons":{"overview":"unknown"}'),
            payload.replace(b'"sidebar"', b'"__proto__"'),
        ):
            upload(bad)
            expect(studio.locator("[data-preset-notice]")).to_contain_text("Invalid theme")
            expect(code).to_have_value("#123456")
        upload(b"x" * 16385)
        expect(studio.locator("[data-preset-notice]")).to_contain_text("16 KB")
        studio.get_by_text("Theme presets", exact=True).click()
        expect(sidebar).to_have_css("background-color", "rgb(18, 52, 86)")
        page.emulate_media(color_scheme="light")
        expect(code).to_have_value("")
        page.emulate_media(color_scheme="dark")
        expect(code).to_have_value("#123456")
        sidebar.get_by_role("link", name="Analytics").click()
        check("Analytics")
        page.go_back()
        check("Settings")
        expect(code).to_have_value("#123456")
        code.fill("#xyz")
        expect(studio.locator("[data-save]")).to_be_disabled()
        studio.locator("[data-cancel]").click()
        for width in (360, 768, 1440):
            page.set_viewport_size({"width": width, "height": 800})
            for scheme in ("light", "dark"):
                page.emulate_media(color_scheme=scheme)
                for style in (
                    "Midnight",
                    "Paper",
                    "Minimalist",
                    "Neumorphic",
                    "Glass",
                    "Blueprint",
                    "Atelier",
                    "Grove",
                ):
                    main.get_by_role("button", name=style, exact=True).click()
                    expect(studio.locator("[data-profile]")).to_have_text(
                        style + " · " + scheme.title()
                    )
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                        width,
                        style,
                    )
        page.evaluate("document.body.style.zoom='2'")
        expect(code).to_be_visible()
        page.evaluate("document.body.style.zoom=''")
        studio.get_by_label("Panels hex").fill("#ffffff")
        studio.get_by_label("Actions & links hex").fill("#eeeeee")
        expect(studio.locator("[data-warning]")).to_be_visible()
        studio.locator("[data-fix]").click()
        expect(studio.get_by_label("Actions & links hex")).to_have_value("#000000")
        studio.locator("[data-cancel]").click()
        studio.get_by_text("Icons", exact=True).click()
        studio.get_by_label("Overview", exact=True).select_option("calendar")
        icon = sidebar.locator("a[aria-label=Overview] svg rect")
        expect(icon).to_have_count(1)
        studio.locator("[data-cancel]").click()
        expect(icon).to_have_count(0)
        studio.get_by_label("Overview", exact=True).select_option("calendar")
        page.evaluate("""() => { window.originalWrite = Storage.prototype.setItem;
            Storage.prototype.setItem = () => { throw Error("Storage unavailable") }; }""")
        studio.locator("[data-save]").click()
        expect(studio.get_by_role("status")).to_contain_text("Storage unavailable")
        page.evaluate("() => { Storage.prototype.setItem = window.originalWrite }")
        studio.locator("[data-save]").click()
        main.locator(".reset-appearance").click()
        page.reload()
        expect(icon).to_have_count(1)
        studio.locator("[data-reset]").click()
        studio.locator("[data-cancel]").click()
        expect(icon).to_have_count(1)
        studio.locator("[data-reset]").click()
        studio.locator("[data-save]").click()
        expect(icon).to_have_count(0)
    else:
        expect(studio).to_have_count(0)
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
    expect(page.locator(".welcome-task")).to_contain_text("No modules available")
    expect(page.locator(".dash-panel").first).not_to_have_css("box-shadow", "none")
    page.goto(url + "/components/")
    expect(main.locator("h1")).to_have_text("Components")
    check_metrics(page)
    button("Open dialog").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    button("Confirm").click()
    expect(page.locator(".demo-notice")).to_contain_text("Example confirmed")
    button("Dismiss notification").click()
    main.locator(".showcase summary").click()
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
