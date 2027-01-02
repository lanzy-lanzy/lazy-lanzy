// Only enabled dashboards load this file. Values are constrained before reaching the DOM.
(() => {
    const shell = document.querySelector(".dash-shell");
    const library = document.querySelector("#custom-icons");
    if (!shell || !library) return;
    const root = document.documentElement;
    const rail = document.querySelector("#sidebar");
    const glyphs = new Map([...library.content.querySelectorAll("[data-glyph]")]
        .map(el => [el.dataset.glyph,el.querySelector("svg")]));
    const iconNames = [...glyphs.keys()];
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
    function load(keyName=storage()) {
        const result = {};
        try {
            const data = JSON.parse(localStorage.getItem(keyName));
            for (const [key,,spec] of fields) {
                if (valid(spec,data?.[key])) result[key] = data[key];
            }
        } catch { /* Invalid or unavailable storage leaves the original theme intact. */ }
        return result;
    }
    function luminance(hex) {
        const [r,g,b] = hex.slice(1).match(/../g).map(byte => {
            const n = parseInt(byte,16)/255;
            return n <= .04045 ? n/12.92 : ((n+.055)/1.055)**2.4;
        });
        return .2126*r + .7152*g + .0722*b;
    }
    function contrast(hex) {
        return luminance(hex) > .179 ? "#000000" : "#ffffff";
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
                const icon = glyphs.get(value) || original;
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
    // Resolve CSS colors including color-mix() to opaque sRGB for the preview.
    const pixel = document.createElement("canvas").getContext("2d",{willReadFrequently:true});
    function hex(color,base="#ffffff") {
        pixel.fillStyle = base;
        pixel.fillRect(0,0,1,1);
        pixel.fillStyle = color;
        pixel.fillRect(0,0,1,1);
        return "#" + [...pixel.getImageData(0,0,1,1).data].slice(0,3)
            .map(v=>v.toString(16).padStart(2,"0")).join("");
    }
    function sample(key) {
        const el = {canvas:shell,sidebar:rail,selection:rail.querySelector("[aria-current]"),
            mark:rail.querySelector(".dash-mark"),accent:panel.querySelector(".studio-preview .primary"),
            surface:panel.closest(".dash-card")}[key];
        return hex(getComputedStyle(el || shell).backgroundColor);
    }
    function ratio(a,b) {
        const values = [luminance(a),luminance(b)];
        return (Math.max(...values)+.05)/(Math.min(...values)+.05);
    }
    function preview() {
        const get = selector => panel.querySelector(selector);
        const width = draft.rail;
        get("[data-width]").textContent = draft.rail ? width+" px" : "Auto";
        get(".studio-rail").style.width = (width || 224)/6+"%";
        const railStyle = getComputedStyle(rail);
        get(".studio-rail").style.backgroundColor = railStyle.backgroundColor;
        const current = rail.querySelector("a[aria-current]") || rail.querySelector("nav a");
        if (current) {
            const style=getComputedStyle(current);
            const item=get("[data-example]");
            for (const key of ["color","backgroundColor","boxShadow","borderRadius"]) item.style[key]=style[key];
            const icon=rail.querySelector("nav a svg");
            if (icon) item.querySelector("svg").replaceWith(icon.cloneNode(true));
        }
        const surface=sample("surface"), accent=sample("accent");
        const card=get(".studio-canvas .dash-card");
        const ink=hex(getComputedStyle(card).color);
        const focus=hex(getComputedStyle(card).getPropertyValue("--focus").trim() || accent);
        const problems=[];
        if (current) {
            const style=getComputedStyle(current);
            const background=hex(style.backgroundColor,hex(railStyle.backgroundColor));
            if (ratio(hex(style.color),background)<4.5) problems.push("Active link");
        }
        if (ratio(ink,surface)<4.5) problems.push("Panel text");
        if (ratio(accent,surface)<4.5) problems.push("Accent links");
        if (ratio(focus,surface)<3) problems.push("Focus outline");
        if (ratio(hex(getComputedStyle(get(".primary")).color),accent)<4.5) problems.push("Button text");
        const warning=get("[data-warning]");
        const fix=get("[data-fix]");
        warning.hidden=!problems.length;
        warning.textContent=problems.length ? problems.join(", ") + " may be hard to see on this panel. Try "+contrast(surface)+" for the accent or adjust the panel color." : "";
        fix.hidden=!problems.some(name=>name==="Accent links" || name==="Button text") || accent===contrast(surface);
        fix.onclick=()=>{ draft.accent=contrast(surface); refreshPanel(); };
    }
    const drafts = new Map();
    let panel, active, saved, draft, refreshPanel;
    // During a style change computed colors can still be at the previous keyframe.
    rail.addEventListener("transitionend",event=>{
        if (panel && event.propertyName==="background-color") preview();
    });
    function guard(event) {
        if (!drafts.size) return;
        event.preventDefault();
        event.returnValue=true;
    }
    // Portable files contain overrides only. Never serialize paths, labels or workspace IDs.
    const slots = ["overview","analytics","settings","users"];
    const slotKeys = new Map();
    for (const [key,{link}] of nav) {
        const slot = link.getAttribute("aria-label")?.toLowerCase();
        if (slots.includes(slot)) slotKeys.set(slot,key);
    }
    const design = new Map(fields.filter(([key])=>!nav.has(key)).map(([key,,spec])=>[key,spec]));
    const record = value => value !== null && typeof value==="object" && !Array.isArray(value);
    function portable(values) {
        const settings={}, icons={};
        for (const [key,spec] of design) if (valid(spec,values[key])) settings[key]=values[key];
        for (const [slot,key] of slotKeys) if (glyphs.has(values[key])) icons[slot]=values[key];
        return {version:1,settings,icons};
    }
    function decodePreset(data) {
        if (!record(data) || data.version!==1 || !record(data.settings) || !record(data.icons)
            || Object.keys(data).length!==3) throw Error("Unsupported format");
        const values={};
        for (const [key,value] of Object.entries(data.settings)) {
            const spec=design.get(key);
            if (!spec || !valid(spec,value)) throw Error("Unknown setting");
            if (range(spec)) {
                const steps=(value-spec[0])/spec[2];
                if (Math.abs(steps-Math.round(steps))>1e-7) throw Error("Invalid step");
            }
            values[key]=value;
        }
        for (const [slot,icon] of Object.entries(data.icons)) {
            if (!slots.includes(slot) || !glyphs.has(icon)) throw Error("Unknown icon");
            if (slotKeys.has(slot)) values[slotKeys.get(slot)]=icon;
        }
        return values;
    }
    function bindPresets(refresh,profileKey) {
        const here=panel;
        const get=attr=>here.querySelector("[data-preset-"+attr+"]");
        const key="ll_presets_v1:"+shell.dataset.workspace;
        const prefix="ll_custom_v1:"+shell.dataset.workspace+":";
        const library=get("library"), source=get("source"), name=get("name");
        const say=text=>{
            const notice=get("notice");
            notice.textContent=text;
            if (text && notice.getBoundingClientRect().bottom>here.querySelector(".studio-actions").getBoundingClientRect().top)
                notice.scrollIntoView({block:"center"});
        };
        const read=()=>{
            const entries=JSON.parse(localStorage.getItem(key) ?? "[]");
            if (!Array.isArray(entries) || !entries.every(item=>record(item)
                && typeof item.name==="string" && item.name.length<=48 && record(item.values)))
                throw Error("Invalid library");
            return entries;
        };
        function list(selected) {
            try {
                const entries=read();
                library.replaceChildren(...entries.map(item=>new Option(item.name,item.name)));
                if (selected) library.value=selected;
                for (const id of ["library","use","delete"]) get(id).disabled=!entries.length;
                if (!entries.length) library.add(new Option("No saved presets",""));
                source.replaceChildren();
                for (const style of here.closest(".dash-card").querySelectorAll(".style-options button")) {
                    for (const mode of ["light","dark"]) {
                        const label=style.textContent.trim();
                        const id=prefix+label.toLowerCase()+":"+mode;
                        if (id!==profileKey && Object.keys(load(id)).length)
                            source.add(new Option(label+" · "+title(mode),id));
                    }
                }
                get("copy").disabled=source.disabled=!source.length;
                if (!source.length) source.add(new Option("No other saved profiles",""));
            } catch { say("Preset storage unavailable. You can still import and export files."); }
        }
        function stage(values) {
            if (here!==panel || profileKey!==storage()) return;
            draft={};
            for (const [key,,spec] of fields) if (valid(spec,values[key])) draft[key]=values[key];
            refresh();
            say("Preview ready. Save changes to apply or Cancel to restore the saved profile.");
        }
        get("store").onclick=()=>{
            const label=name.value.trim();
            if (!label) return say("Enter a preset name.");
            if (here.querySelector("[aria-invalid=true]")) return say("Correct the highlighted color first.");
            try {
                const entries=read();
                if (entries.some(item=>item.name.toLowerCase()===label.toLowerCase()))
                    return say("That name is already in use. Choose another name.");
                entries.push({name:label,values:draft});
                localStorage.setItem(key,JSON.stringify(entries));
                name.value="";
                list(label);
                say("Preset saved in this browser.");
            } catch { say("Could not save the preset. Check browser storage."); }
        };
        get("use").onclick=()=>{
            try { stage(read().find(item=>item.name===library.value).values); }
            catch { say("Preset unavailable. Reload to refresh the list."); }
        };
        get("delete").onclick=()=>{
            if (!window.confirm("Delete this local preset? Saved profiles will stay unchanged.")) return;
            try {
                const entries=read().filter(item=>item.name!==library.value);
                if (entries.length) localStorage.setItem(key,JSON.stringify(entries));
                else localStorage.removeItem(key);
                list();
                say("Preset deleted.");
            } catch { say("Could not delete the preset."); }
        };
        get("copy").onclick=()=>{
            const values=load(source.value);
            if (Object.keys(values).length) stage(values);
            else say("Source profile unavailable.");
        };
        get("export").onclick=()=>{
            if (here.querySelector("[aria-invalid=true]")) return say("Correct the highlighted color first.");
            const blob=new Blob([JSON.stringify(portable(draft),null,2)],{type:"application/json"});
            const a=document.createElement("a");
            a.download="dashboard-theme.json";
            a.href=URL.createObjectURL(blob);
            a.click();
            setTimeout(()=>URL.revokeObjectURL(a.href),1000);
        };
        get("import").onclick=()=>get("file").click();
        get("file").onchange=async event=>{
            const file=event.target.files[0];
            event.target.value="";
            if (!file) return;
            if (file.size>16384) return say("Choose a JSON file up to 16 KB.");
            try {
                const values=decodePreset(JSON.parse(await file.text()));
                stage(values);
            } catch { say("Invalid theme file. Use a version 1 JSON export with supported values."); }
        };
        say("");
        list();
    }
    function mount() {
        const next = document.querySelector(".theme-studio");
        if (next === panel && active === profile()) return;
        panel = next;
        active = profile();
        saved = load();
        const keyForProfile = storage();
        draft = {...(drafts.get(keyForProfile) || saved)};
        apply(panel ? draft : saved);
        if (!panel) return;
        panel.hidden = false;
        const reset = document.querySelector(".appearance-editor .reset-appearance");
        if (reset && !reset.dataset.explained) {
            reset.dataset.explained = "true";
            reset.after(node("small","Restores dashboard presets immediately. Custom profiles are kept."));
        }
        panel.querySelector("[data-profile]").textContent = active.split(":").map(title).join(" · ");
        const container = panel.querySelector("[data-sections]");
        const save = panel.querySelector("[data-save]");
        const cancel = panel.querySelector("[data-cancel]");
        const status = panel.querySelector("[role=status]");
        const controls = [];
        function sync(message) {
            const dirty = fields.some(([key])=>saved[key] !== draft[key]);
            panel.classList.toggle("is-dirty",dirty);
            if (dirty) drafts.set(keyForProfile,{...draft});
            else drafts.delete(keyForProfile);
            if (drafts.size) window.addEventListener("beforeunload",guard);
            else window.removeEventListener("beforeunload",guard);
            save.disabled = !dirty || !!panel.querySelector("[aria-invalid=true]");
            cancel.disabled = !dirty && !panel.querySelector("[aria-invalid=true]");
            preview();
            status.textContent = message ?? (dirty ? "Unsaved preview" : drafts.size ? "Draft in another style or mode" : "");
        }
        function refresh() {
            apply(draft);
            document.dispatchEvent(new CustomEvent("theme:width",{detail:draft.width !== saved.width ? draft.width : null}));
            for (const update of controls) update();
            sync();
        }
        refreshPanel=refresh;
        bindPresets(refresh,keyForProfile);
        const expanded = new Set([...container.querySelectorAll("details[open]")].map(el=>el.querySelector("summary").textContent));
        const initial = !container.children.length;
        container.replaceChildren();
        for (const [name,items] of groups) {
            const section = node("details");
            section.open = initial ? name === "Palette" : expanded.has(name);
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
                let code;
                if (spec === "color") {
                    input.type="color";
                    code=node("input",null,"studio-hex");
                    code.type="text";
                    code.maxLength=7;
                    code.placeholder="Auto";
                    code.setAttribute("aria-label",label+" hex");
                    code.oninput=()=>{
                        const value=code.value.trim();
                        if (value && !valid(spec,value)) {
                            code.setAttribute("aria-invalid","true");
                            sync("Enter a color like #234567.");
                            return;
                        }
                        if (value) draft[key]=value;
                        else delete draft[key];
                        refresh();
                    };
                    out.append(code);
                }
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
                    row.classList.toggle("overridden",!undo.disabled);
                    undo.title="Use theme default for "+label;
                    if (spec === "color") {
                        input.value = value ?? sample(key);
                        code.value=value || "";
                        code.removeAttribute("aria-invalid");
                        code.title=value ? "Custom override" : "Theme default";
                    } else if (range(spec)) {
                        input.value = value ?? spec[3];
                        input.classList.toggle("studio-auto",value===undefined);
                        input.setAttribute("aria-valuetext",value===undefined ? "Theme default" : String(value));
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
                    document.dispatchEvent(new CustomEvent("theme:width",{detail:draft.width !== saved.width ? draft.width : null}));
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
                const data = {...draft};
                const layout = JSON.parse(localStorage.getItem(keyForProfile) || "{}")?.workspace;
                if (layout) data.workspace = layout;
                if (Object.keys(data).length) localStorage.setItem(keyForProfile,JSON.stringify(data));
                else localStorage.removeItem(keyForProfile);
                saved = {...draft};
                sync("Saved");
                document.dispatchEvent(new Event("theme:saved"));
            } catch { sync("Storage unavailable. Changes are temporary."); }
        };
        refresh();
    }
    document.addEventListener("workspace:saved",event=>{
        if (!panel) return;
        if (event.detail) saved.width = draft.width = event.detail;
        else { delete saved.width; delete draft.width; }
        refreshPanel();
    });
    mount();
    new MutationObserver(()=>mount()).observe(root,{attributes:true,attributeFilter:["data-dashboard-style","data-theme"]});
    new MutationObserver(()=>mount()).observe(shell.querySelector(".dash-workspace"),{childList:true});
    document.addEventListener("up:fragment:inserted",()=>mount());
    new MutationObserver(()=>{ if (panel) preview(); }).observe(root,{
        attributes:true,attributeFilter:["data-accent","data-brand","data-density","data-collapsed"]
    });
})();
