if (document.querySelector(".dash-shell")) {
    if (window.up) up.history.config.restoreTargets = ["#dashboard-main"];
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
