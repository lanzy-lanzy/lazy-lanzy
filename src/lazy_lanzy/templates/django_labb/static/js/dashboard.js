if (document.querySelector(".dash-shell")) {
    if (window.up) up.history.config.restoreTargets = ["#dashboard-main"];
    const reduce = matchMedia("(prefers-reduced-motion: reduce)");
    function syncMotion() {
        if (!window.up) return;
        const root = document.documentElement;
        up.motion.config.enabled = root.dataset.motion === "system" && !reduce.matches;
        up.motion.config.duration = parseFloat(getComputedStyle(root).getPropertyValue("--motion-dialog")) || 180;
    }
    const shell = document.querySelector(".dash-shell");
    let pending = null;
    function loading() {
        if (!shell.querySelector(".up-loading")) {
            clearTimeout(pending);
            pending = null;
            shell.removeAttribute("data-waiting");
        } else if (pending === null) {
            const delay = parseFloat(getComputedStyle(shell).getPropertyValue("--motion-delay"));
            pending = setTimeout(() => shell.setAttribute("data-waiting", ""), delay || 300);
        }
    }
    new MutationObserver(loading).observe(shell, {subtree:true, childList:true, attributeFilter:["class"]});
    syncMotion();
    reduce.addEventListener("change", syncMotion);
    document.addEventListener("alpine:init", () => {
        const { initial, update, system, apply } = window.dashboardPreferences;
        const narrow = matchMedia("(max-width: 959px)");
        Alpine.data("dashboardShell", () => ({
            prefs: { ...initial },
            get collapsed() { return this.prefs.collapsed === "true"; },
            mobile: narrow.matches, open: false,
            init() {
                document.documentElement.dataset.enhanced = "true";
                system.addEventListener("change", () => apply("mode", this.prefs.mode));
                narrow.addEventListener("change", () => {
                    this.mobile = narrow.matches;
                    this.open = false;
                });
                if (!window.up) return;
                // A session may expire while the dashboard shell is still open.
                const loginPath = this.$root.dataset.loginUrl;
                up.on("up:fragment:loaded", event => {
                    const url = new URL(event.response.url, location.href);
                    if (url.origin === location.origin && url.pathname === loginPath) {
                        event.preventDefault();
                        location.replace(url.href);
                    }
                });
                up.on("up:fragment:inserted", "#dashboard-main", (event, main) => {
                    if (main.closest("up-modal")) return;
                    main.classList.add("page-enter");
                    document.getElementById("section-name").textContent = main.dataset.section;
                    for (const link of document.querySelectorAll("#sidebar a")) {
                        if (link.getAttribute("href") === main.dataset.activeUrl) link.setAttribute("aria-current", "page");
                        else link.removeAttribute("aria-current");
                    }
                    this.open = false;
                    this.$nextTick(() => main.focus({preventScroll: true}));
                });
            },
            choose(name, value) {
                update(this.prefs, name, value);
                if (name === "motion") syncMotion();
                if (name === "density") document.dispatchEvent(new CustomEvent("density:changed",{detail:this.prefs.density}));
            },
            resetAppearance() {
                for (const key of Object.keys(initial)) this.choose(key);
            },
            toggleSidebar() {
                this.choose("collapsed", String(!this.collapsed));
            },
            showDrawer() {
                this.open = true;
                this.$nextTick(() => document.querySelector("#sidebar button").focus());
            },
            closeDrawer() {
                if (!this.open) return;
                this.open = false;
                this.$nextTick(() => document.getElementById("menu-trigger").focus());
            },
            trap(event) {
                if (!this.open) return;
                const links = document.getElementById("sidebar").querySelectorAll("button.mobile-only, a");
                const first = links[0], last = links[links.length - 1];
                if (event.shiftKey ? event.target === first : event.target === last) {
                    event.preventDefault();
                    (event.shiftKey ? last : first).focus();
                }
            },
        }));
    });
}

// Use the latest server-filtered fragment, including after partial navigation.
if (document.querySelector("#command-dialog")) {
    const shell = document.querySelector(".dash-shell");
    const dialog = document.querySelector("#command-dialog");
    const trigger = document.querySelector("#command-open");
    const query = dialog.querySelector("input");
    const results = dialog.querySelector("[role=listbox]");
    const status = dialog.querySelector("[role=status]");
    const prefix = "workspace:" + shell.dataset.workspace + ":";
    let current = 0;
    let previous;

    function read(key) {
        try { return Number(localStorage.getItem(prefix + key)) || 0; }
        catch { return 0; }
    }
    function save(key, value) {
        try { localStorage.setItem(prefix + key, String(value)); }
        catch { /* Preferences are optional. */ }
    }
    function refresh() {
        const checklist = document.querySelector("[data-checklist]");
        if (checklist) checklist.hidden = !!read("dismissed");
        const links = document.querySelector("[data-module-links]");
        if (links) {
            const items = Array.from(links.children);
            items.sort((a, b) => read(b.dataset.destination) - read(a.dataset.destination));
            links.append(...items);
        }
    }
    document.addEventListener("click", event => {
        if (event.target.closest("[data-dismiss]")) {
            save("dismissed", 1);
            event.target.closest("[data-checklist]").hidden = true;
        }
        const link = event.target.closest("a[href]");
        if (!link) return;
        const target = link.getAttribute("href");
        const source = document.querySelector("#command-source");
        if (source && Array.from(source.content.querySelectorAll("a[data-group=Workspace]"))
            .some(a => a.getAttribute("href") === target)) save(target, read(target) + 1);
    }, true);
    refresh();
    if (window.up) up.on("up:fragment:inserted", "#dashboard-main", () => {
        if (dialog.open) dialog.close();
        refresh();
    });

    function choose(index) {
        const items = results.children;
        if (!items.length) {
            query.removeAttribute("aria-activedescendant");
            return;
        }
        current = (index + items.length) % items.length;
        for (const option of items) option.setAttribute("aria-selected", String(option === items[current]));
        query.setAttribute("aria-activedescendant", items[current].id);
        items[current].scrollIntoView({block: "nearest"});
    }
    function search() {
        results.replaceChildren();
        const term = query.value.trim().toLocaleLowerCase();
        const source = document.getElementById("command-source");
        for (const a of source.content.querySelectorAll("a")) {
            if (!(a.textContent + " " + a.dataset.group).toLocaleLowerCase().includes(term)) continue;
            const option = a.cloneNode(true);
            option.id = "command-" + results.childElementCount;
            option.setAttribute("role", "option");
            option.tabIndex = -1;
            const group = document.createElement("small");
            group.textContent = option.dataset.group;
            option.append(group);
            results.append(option);
        }
        status.textContent = results.childElementCount ? "↑ ↓ Navigate    Enter Open    Esc Close" : "No matches. Try a different search.";
        choose(0);
    }
    function open() {
        if (dialog.open || document.querySelector("up-modal, dialog[open], #sidebar.is-open")) return;
        previous = document.activeElement;
        query.value = "";
        dialog.showModal();
        query.focus();
        search();
    }
    if (/Mac|iPhone|iPad/.test(navigator.platform)) trigger.querySelector("kbd").textContent = "⌘ K";
    trigger.addEventListener("click", open);
    dialog.querySelector("button").addEventListener("click", () => dialog.close());
    dialog.addEventListener("close", () => {
        (previous && previous.isConnected && previous !== document.body ? previous : trigger).focus();
    });
    document.addEventListener("keydown", event => {
        if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
            event.preventDefault();
            open();
        }
    });
    query.addEventListener("input", search);
    query.addEventListener("keydown", event => {
        if (event.key === "Enter") {
            event.preventDefault();
            results.children[current]?.click();
        } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            choose(current + (event.key === "ArrowDown" ? 1 : -1));
        }
    });
}
