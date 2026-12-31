// Apply saved preferences before the first stylesheet. Static files aren't templated.
window.dashboardPreferences = (() => {
    const root = document.documentElement.dataset;
    const system = matchMedia("(prefers-color-scheme: dark)");
    const colors = ["graphite", "blue", "teal", "violet", "rust"];
    // Storage key, generated default, accepted values.
    const options = {
        dashboardStyle: ["ll_dashboard_style", root.dashboardStyle, ["minimalist", "glass", "neumorphic", "midnight", "paper", "grove", "blueprint", "atelier"]],
        motion: ["ll_motion", "system", ["system", "reduced", "off"]],
        mode: ["ll_color_mode", "system", ["system", "light", "dark"]],
        collapsed: ["ll_sidebar_collapsed", "true", ["true", "false"]],
        dashboardLayout: ["ll_dashboard_layout", "standard", ["standard", "bento"]],
        density: ["ll_density", "comfortable", ["comfortable", "compact"]],
        brand: ["ll_brand", "graphite", colors],
        accent: ["ll_accent", "graphite", colors],
    };
    const initial = {};
    function apply(name, value) {
        if (name === "mode") {
            root.theme = value === "system" ? (system.matches ? "dark" : "light") : value;
        } else {
            root[name] = value;
        }
    }
    function update(state, name, value) {
        const [key, fallback, choices] = options[name];
        const next = choices.includes(value) ? value : fallback;
        state[name] = next;
        apply(name, next);
        try {
            if (value === undefined) localStorage.removeItem(key);
            else localStorage.setItem(key, next);
        } catch { /* Keep in-memory preferences when storage is unavailable. */ }
    }
    for (const [name, [key, fallback, choices]] of Object.entries(options)) {
        let value;
        try { value = localStorage.getItem(key); } catch { /* Use generated defaults. */ }
        initial[name] = choices.includes(value) ? value : fallback;
        apply(name, initial[name]);
    }
    return { initial, update, system, apply };
})();
