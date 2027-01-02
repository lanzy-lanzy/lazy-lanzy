// Keep layout preferences local to the same account and profile as the theme editor.
(() => {
    const shell = document.querySelector(".dash-shell");
    if (!shell) return;
    const area = shell.querySelector(".dash-workspace");
    const root = document.documentElement;
    const {pages, widths, custom} = JSON.parse(area.dataset.layouts);
    const project = area.dataset.workspaceDefault;
    const scope = () => "ll_custom_v1:" + shell.dataset.workspace + ":" +
        root.dataset.dashboardStyle + ":" + root.dataset.theme;
    const valid = n => Number.isInteger(n) && n >= custom.min && n <= custom.max &&
        (n-custom.min)%custom.step === 0;
    const density = value => ["comfortable","compact","spacious"].includes(value);
    // A malformed profile must never affect the layout of another account.
    function profile() {
        const raw = localStorage.getItem(scope());
        let data;
        try { data = JSON.parse(raw || "{}"); } catch { return {}; }
        return data && typeof data === "object" && !Array.isArray(data) ? data : {};
    }
    let main, form, draft, saved, active, editorWidth;
    const defaults = () => ({width:project === "legacy" ? "legacy" : "adaptive", alignment:"center", density:window.dashboardPreferences.initial.density});
    function load() {
        let data = {};
        try { data = profile(); } catch { /* Unavailable or malformed storage. */ }
        const settings = data.workspace;
        const state = defaults();
        if (typeof settings?.width === "string" && Object.hasOwn(widths,settings.width)) state.width = settings.width;
        if (settings?.alignment === "left") state.alignment = "left";
        if (density(settings?.density)) state.density = settings.density;
        if (valid(data.width)) Object.assign(state,{width:"custom",pixels:data.width});
        return state;
    }
    function render() {
        const kind = main.dataset.pageType || (main.querySelector(".workspace-table") ? "list" :
            main.querySelector(".record-editor") ? "form" : "");
        const explicit = main.dataset.workspaceWidth || main.querySelector("[data-workspace-width]")?.dataset.workspaceWidth;
        const personal = draft.width !== "adaptive" && draft.width !== "legacy";
        const legacy = draft.width === "legacy";
        const type = Object.hasOwn(pages,kind) && Object.hasOwn(widths,pages[kind]) && !legacy;
        const page = Object.hasOwn(widths,explicit);
        const choice = editorWidth ? "custom" : personal ? draft.width : page ? explicit :
            type ? pages[kind] : legacy ? "standard" : project;
        const source = editorWidth ? "Editor preview" : personal ? "Personal" : page ? "Page override" :
            type ? kind.charAt(0).toUpperCase()+kind.slice(1) + " default" : "Project default";
        const screen = window.innerWidth;
        const adaptive = screen <= 1920 ? 1440 : screen <= 2560 ? 1440+(screen-1920)/4 :
            Math.min(1800,1600+(screen-2560)*200/880);
        const cap = choice === "custom" ? editorWidth || draft.pixels :
            choice === "adaptive" ? Math.round(adaptive) : widths[choice];
        area.dataset.effective = choice;
        area.toggleAttribute("data-legacy",legacy);
        area.dataset.alignment = draft.alignment;
        area.style.setProperty("--cap",cap ? cap+"px" : "100%");
        if (root.dataset.density !== draft.density) root.dataset.density = draft.density;
        if (window.Alpine && shell._x_dataStack) Alpine.$data(shell).prefs.density = draft.density;
        if (!form) return;
        const actual = main.clientWidth;
        form.querySelector(".workspace-sample div").style.width = 100*actual/Math.max(1,area.clientWidth)+"%";
        form.querySelector("output").textContent = choice.charAt(0).toUpperCase()+choice.slice(1).replace("-"," ")+" · "+source+" · "+actual+" px now"+
            (cap ? " · "+cap+" px maximum"+(actual<cap ? " (limited by available space)" : "") : "");
    }
    function populate(message="") {
        if (form) {
            const fields = form.elements;
            fields.width.value = draft.width;
            fields.alignment.value = draft.alignment;
            fields.density.value = draft.density;
            fields.pixels.value = draft.pixels || 1120;
            fields.pixels.parentElement.hidden = fields.pixels.disabled = draft.width !== "custom";
            form.querySelector("[role=status]").textContent = message;
        }
        render();
    }
    function mount(force=false) {
        const next = area.querySelector("#dashboard-main");
        if (!next || (!force && next === main && active === scope())) return;
        main = next;
        active = scope();
        editorWidth = null;
        form = main.querySelector("#workspace-options");
        saved = load();
        draft = {...saved};
        if (form) {
            form.hidden = false;
            const fields = form.elements;
            if (project === "legacy" && !fields.width.querySelector("[value=legacy]"))
                fields.width.add(new Option("Project default (legacy)","legacy"));
            const status = form.querySelector("[role=status]");
            form.oninput = () => {
                const width = fields.width.value;
                fields.pixels.parentElement.hidden = fields.pixels.disabled = width !== "custom";
                if (!form.checkValidity()) {
                    status.textContent = "Choose 880–1600 px in steps of 40.";
                    return;
                }
                draft = {width,alignment:fields.alignment.value,density:fields.density.value};
                if (width === "custom") draft.pixels = fields.pixels.valueAsNumber;
                status.textContent = "Unsaved preview";
                render();
            };
            form.querySelector("[data-cancel-workspace]").onclick = () => { draft = {...saved}; populate(); };
            form.querySelector("[data-reset-workspace]").onclick = () => {
                draft = {...defaults(),density:"comfortable"};
                populate("Project defaults · Save to apply");
            };
            form.onsubmit = event => {
                event.preventDefault();
                if (document.querySelector(".theme-studio.is-dirty")) {
                    status.textContent = "Save or cancel the theme preview first.";
                    return;
                }
                try {
                    const data = profile();
                    const {pixels,...settings} = draft;
                    if (valid(pixels)) data.width = pixels;
                    else delete data.width;
                    data.workspace = settings;
                    localStorage.setItem(active,JSON.stringify(data));
                    saved = {...draft};
                    document.dispatchEvent(new CustomEvent("workspace:saved",{detail:pixels}));
                    populate("Workspace saved");
                } catch { status.textContent = "Storage unavailable. Your preview is still editable."; }
            };
        }
        populate();
    }
    mount();
    document.addEventListener("alpine:initialized",render);
    new ResizeObserver(render).observe(area);
    new MutationObserver(render).observe(area,{attributes:true,subtree:true,attributeFilter:["data-page-type","data-workspace-width"]});
    window.addEventListener("resize",render);
    new MutationObserver(()=>mount()).observe(area,{childList:true});
    new MutationObserver(()=>mount()).observe(root,{attributes:true,attributeFilter:["data-theme","data-dashboard-style"]});
    document.addEventListener("up:fragment:inserted",()=>mount());
    document.addEventListener("theme:width",event=>{
        editorWidth = valid(event.detail) ? event.detail : null;
        render();
    });
    document.addEventListener("theme:saved",()=>{
        const next = load();
        editorWidth = null;
        if (next.pixels !== saved.pixels) {
            draft.width = next.width;
            draft.pixels = next.pixels;
        }
        saved = next;
        populate();
    });
    document.addEventListener("density:changed",event=>{
        const previous = saved.density;
        try {
            const data = profile();
            if (data.workspace) {
                data.workspace.density = event.detail;
                localStorage.setItem(active,JSON.stringify(data));
            }
            saved.density = draft.density = event.detail;
            populate();
        } catch {
            saved.density = previous;
            draft.density = event.detail;
            populate("Storage unavailable. Your preview is still editable.");
        }
    });
})();
