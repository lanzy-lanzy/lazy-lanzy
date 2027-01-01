// Only enabled dashboards load this file. Values are constrained before reaching the DOM.
(() => {
    const shell = document.querySelector(".dash-shell");
    const library = document.querySelector("#custom-icons");
    if (!shell || !library) return;
    const root = document.documentElement;
    const rail = document.querySelector("#sidebar");
    const iconNames = "home grid folder layers book calendar tag trend bag receipt people chart settings pulse lock palette sliders".split(" ");
    const glyphs = [...library.content.querySelectorAll("svg")];
    const nav = new Map();
    for (const link of rail.querySelectorAll("nav a")) {
        const svg = link.querySelector("svg");
        if (svg) nav.set("link:" + link.pathname, {link, original:svg.cloneNode(true)});
    }
    const groups = [
        ["Palette", [
            ["canvas","Workspace","color"], ["surface","Panels","color"],
            ["accent","Actions & links","color"], ["sidebar","Sidebar","color"],
            ["selection","Active page","color"], ["mark","Project mark","color"]
        ]],
        ["Sidebar & navigation", [
            ["rail","Expanded width",[200,320,8,224]],
            ["row","Item height",[36,56,2,40]],
            ["navRadius","Item corners",[0,28,2,8]],
            ["indicator","Active indicator",["stripe","outline","plain"]],
            ["groups","Section labels",["visible","hidden"]],
            ["header","Top bar",["standard","sticky"]]
        ]],
        ["Icons", [
            ["icon","Icon size",[14,24,1,18]],
            ["stroke","Line weight",[1,3,0.2,1.8]],
            ["ends","Line ends",["round","square"]],
            ...[...nav].map(([key,{link}]) => [key,link.getAttribute("aria-label"),iconNames])
        ]],
        ["Typography & layout", [
            ["font","Typeface",["system","humanist","serif","monospace"]],
            ["body","Body size",[13,18,1,14]],
            ["heading","Heading size",[20,36,1,24]],
            ["width","Content width",[880,1600,40,1120]],
            ["padding","Panel padding",[12,32,2,20]],
            ["radius","Panel corners",[0,24,2,10]],
            ["controls","Button corners",[0,24,2,6]],
            ["depth","Panel depth",["flat","soft","raised"]]
        ]]
    ];
    const fields = groups.flatMap(([,items]) => items);
    const fonts = {system:"system-ui, sans-serif",humanist:"Trebuchet MS, sans-serif",
        serif:"Georgia, serif",monospace:"Consolas, monospace"};
    const profile = () => root.dataset.dashboardStyle + ":" + root.dataset.theme;
    const storage = () => "ll_custom_v1:" + shell.dataset.workspace + ":" + profile();
    const title = value => value.charAt(0).toUpperCase() + value.slice(1);
    const range = spec => typeof spec[0] === "number";
    function valid(spec,value) {
        if (spec === "color") return typeof value === "string" && /^#[0-9a-f]{6}$/i.test(value);
        if (range(spec)) return Number.isFinite(value) && value >= spec[0] && value <= spec[1];
        return spec.includes(value);
    }
    function load() {
        const result = {};
        try {
            const data = JSON.parse(localStorage.getItem(storage()));
            for (const [key,,spec] of fields) {
                if (valid(spec,data?.[key])) result[key] = data[key];
            }
        } catch { /* Invalid or unavailable storage leaves the original theme intact. */ }
        return result;
    }
    function contrast(hex) {
        const [r,g,b] = hex.slice(1).match(/../g).map(byte => {
            const n = parseInt(byte,16)/255;
            return n <= .04045 ? n/12.92 : ((n+.055)/1.055)**2.4;
        });
        return .2126*r + .7152*g + .0722*b > .179 ? "#000000" : "#ffffff";
    }
    const units = new Set(["rail","row","navRadius","icon","body","heading","width","padding","radius","controls"]);
    const cssKey = key => "--custom-" + key.toLowerCase();
    function apply(data) {
        for (const [key,,spec] of fields) {
            const value = data[key];
            if (nav.has(key)) {
                const entry = nav.get(key);
                if (entry.current === value) continue;
                entry.current = value;
                const {link,original} = entry;
                const icon = glyphs[iconNames.indexOf(value)] || original;
                link.querySelector("svg").replaceWith(icon.cloneNode(true));
                continue;
            }
            const attr = "data-custom-" + key.toLowerCase();
            const prop = cssKey(key);
            if (!valid(spec,value)) {
                root.removeAttribute(attr);
                root.style.removeProperty(prop);
                root.style.removeProperty(prop+"-text");
                continue;
            }
            root.setAttribute(attr, spec === "color" || range(spec) ? "" : value);
            root.style.setProperty(prop, key === "font" ? fonts[value] : value + (units.has(key) ? "px" : ""));
            if (spec === "color") root.style.setProperty(prop+"-text",contrast(value));
        }
    }
    function node(tag,text,cls) {
        const el = document.createElement(tag);
        if (text) el.textContent = text;
        if (cls) el.className = cls;
        return el;
    }
    function sample(key) {
        const el = {canvas:shell,sidebar:rail,selection:rail.querySelector("[aria-current]"),
            mark:rail.querySelector(".dash-mark"),accent:document.querySelector(".studio-actions .primary"),
            surface:document.querySelector(".appearance-editor")?.closest(".dash-card")}[key];
        const rgb = getComputedStyle(el || shell).backgroundColor.match(/\d+/g);
        return rgb ? "#" + rgb.slice(0,3).map(v=>Number(v).toString(16).padStart(2,"0")).join("") : "#888888";
    }
    let panel, active, saved, draft;
    function mount() {
        const next = document.querySelector(".theme-studio");
        if (next === panel && active === profile()) return;
        panel = next;
        active = profile();
        saved = load();
        draft = {...saved};
        apply(saved);
        if (!panel) return;
        panel.hidden = false;
        panel.querySelector("[data-profile]").textContent = active.split(":").map(title).join(" · ");
        const container = panel.querySelector("[data-sections]");
        const save = panel.querySelector("[data-save]");
        const cancel = panel.querySelector("[data-cancel]");
        const status = panel.querySelector("[role=status]");
        const controls = [];
        function sync(message) {
            const dirty = fields.some(([key])=>saved[key] !== draft[key]);
            save.disabled = cancel.disabled = !dirty;
            status.textContent = message ?? (dirty ? "Unsaved preview" : "");
        }
        function refresh() {
            apply(draft);
            for (const update of controls) update();
            sync();
        }
        container.replaceChildren();
        for (const [name,items] of groups) {
            const section = node("details");
            section.open = name === "Palette";
            const summary = node("summary",name);
            const grid = node("div",null,"studio-grid");
            section.append(summary,grid);
            container.append(section);
            for (const [key,label,spec] of items) {
                const row = node("div",null,"studio-field");
                const caption = node("label",label);
                const input = node(spec === "color" || range(spec) ? "input" : "select");
                caption.htmlFor = input.id = "custom-" + controls.length;
                const out = node("span",null,"studio-value");
                const undo = node("button","↺","studio-undo");
                undo.type = "button";
                undo.title = "Restore " + label;
                undo.setAttribute("aria-label",undo.title);
                if (spec === "color") input.type = "color";
                else if (range(spec)) {
                    input.type = "range";
                    [input.min,input.max,input.step] = spec;
                } else {
                    input.add(new Option("Theme default",""));
                    for (const option of spec) input.add(new Option(title(option),option));
                }
                function update() {
                    const value = draft[key];
                    undo.disabled = value === undefined;
                    if (spec === "color") {
                        input.value = value ?? sample(key);
                        out.textContent = value || "Auto";
                    } else if (range(spec)) {
                        input.value = value ?? spec[3];
                        out.textContent = value === undefined ? "Auto" : value + (units.has(key) ? " px" : "");
                    } else {
                        input.value = value || "";
                        if (nav.has(key)) out.replaceChildren(nav.get(key).link.querySelector("svg").cloneNode(true));
                    }
                }
                controls.push(update);
                input.oninput = () => {
                    const v = range(spec) ? input.valueAsNumber : input.value;
                    if (valid(spec,v)) draft[key] = v;
                    else delete draft[key];
                    apply(draft);
                    update();
                    sync();
                };
                undo.onclick = () => { delete draft[key]; refresh(); input.focus(); };
                row.append(caption,out,input,undo);
                grid.append(row);
            }
        }
        panel.querySelector("[data-reset]").onclick = () => { draft = {}; refresh(); };
        cancel.onclick = () => { draft = {...saved}; refresh(); };
        save.onclick = () => {
            try {
                if (Object.keys(draft).length) localStorage.setItem(storage(),JSON.stringify(draft));
                else localStorage.removeItem(storage());
                saved = {...draft};
                sync("Saved");
            } catch { sync("Storage unavailable. Changes are temporary."); }
        };
        refresh();
    }
    mount();
    new MutationObserver(()=>mount()).observe(root,{attributes:true,attributeFilter:["data-dashboard-style","data-theme"]});
    new MutationObserver(()=>mount()).observe(shell.querySelector(".dash-workspace"),{childList:true});
    document.addEventListener("up:fragment:inserted",()=>mount());
    // The standard appearance reset must also restore the underlying preset.
    document.addEventListener("click",event => {
        if (!event.target.closest(".reset-appearance")) return;
        try { localStorage.removeItem(storage()); } catch { return; }
        active = null;
        mount();
    },true);
})();
