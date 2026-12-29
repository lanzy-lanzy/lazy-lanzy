(() => {
    const byId = id => document.getElementById(id);
    const editor = byId("widget-editor");
    if (!editor) return;
    // Use full navigation so leaving a dirty draft triggers beforeunload.
    document.querySelectorAll("a[up-follow]").forEach(a => a.removeAttribute("up-follow"));
    const read = id => JSON.parse(byId(id).textContent);
    const page = read("editor-page");
    const types = read("editor-types");
    const modules = read("editor-modules");
    const list = byId("edit-list");
    const picker = byId("edit-type");
    const save = byId("edit-save");
    const status = byId("edit-status");
    const original = JSON.stringify(page);
    let revision = 0, timer, pending, saving = false, leaving = false;

    // Layout gestures only change the local draft. Keep the data preview inert.
    const canvas = byId("preview-content");
    const device = byId("layout-size");
    const announce = text => { byId("layout-notice").textContent = text; };
    const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
    const widgetFor = node => page.widgets.find(w => w.id === node.dataset.widget);
    const widthOf = widget => typeof widget.span === "number" ?
        {mobile:12, tablet:widget.span, desktop:widget.span} : widget.span;
    let drag = null, queued = null;
    device.value = innerWidth <= 760 ? "mobile" : innerWidth <= 960 ? "tablet" : "desktop";

    function handle(widget, action) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "layout-" + action;
        button.dataset.action = action;
        button.setAttribute("aria-describedby", "layout-help");
        const move = action === "move";
        button.title = move ? "Move · Arrow keys or Home / End" : "Resize · Left / Right or Home / End";
        button.setAttribute("aria-label", (move ? "Move " : "Resize ") + widget.title);
        if (!move) {
            button.setAttribute("role", "slider");
            button.setAttribute("aria-valuemin", 1);
            button.setAttribute("aria-valuemax", 12);
        }
        button.onkeydown = event => {
            if (saving || drag || event.altKey || event.ctrlKey || event.metaKey) return;
            const current = move ? page.widgets.indexOf(widget) : widthOf(widget)[device.value];
            const values = move ?
                {ArrowUp:current-1, ArrowLeft:current-1, ArrowDown:current+1,
                    ArrowRight:current+1, Home:0, End:page.widgets.length-1} :
                {ArrowUp:current+1, ArrowRight:current+1, ArrowDown:current-1,
                    ArrowLeft:current-1, Home:1, End:12};
            if (!Object.hasOwn(values, event.key)) return;
            event.preventDefault();
            if (move) reorder(widget, clamp(values[event.key], 0, page.widgets.length-1), button);
            else resize(widget, clamp(values[event.key], 1, 12));
        };
        button.onpointerdown = event => startDrag(event, widget, button);
        return button;
    }

    function paint(slot, width) {
        slot.style.gridColumn = "span " + width;
        const slider = slot.querySelector(".layout-resize");
        slider.setAttribute("aria-valuenow", width);
        slider.setAttribute("aria-valuetext", device.value + ", " + width + " of 12 columns");
        slot.querySelector(".layout-width").textContent = width + "/12";
    }

    function syncLayout() {
        canvas.dataset.size = device.value;
        const grid = canvas.querySelector(".widget-grid");
        if (!grid) return;
        const slots = new Map([...grid.children].map(slot => [slot.dataset.widget, slot]));
        for (const widget of page.widgets) {
            const slot = slots.get(widget.id);
            if (!slot) continue;
            grid.append(slot);
            paint(slot, widthOf(widget)[device.value]);
        }
    }

    function renderPreview(html) {
        if (drag) { queued = html; return; }
        const focus = document.activeElement;
        const id = focus.closest("[data-widget]")?.dataset.widget;
        const action = canvas.contains(focus) && focus.dataset.action;
        canvas.innerHTML = html;
        for (const slot of canvas.querySelectorAll(".widget-slot")) {
            const widget = widgetFor(slot);
            if (!widget) { slot.remove(); continue; }
            const body = document.createElement("div");
            body.className = "layout-body";
            body.inert = true;
            body.append(...slot.childNodes);
            const bar = document.createElement("div");
            bar.className = "layout-bar";
            const title = document.createElement("span");
            title.textContent = widget.title;
            const count = document.createElement("span");
            count.className = "layout-width";
            bar.append(handle(widget, "move"), title, count, handle(widget, "resize"));
            slot.append(bar, body);
        }
        syncLayout();
        if (action) canvas.querySelector('[data-widget="' + id + '"] [data-action="' + action + '"]')?.focus({preventScroll:true});
    }
    device.onchange = () => {
        if (drag) finish(false);
        syncLayout();
        announce("Editing " + device.value + " widths");
    };

    function changed() {
        updateSave();
        if (!status.hasAttribute("data-error")) message(dirty() ? "Unsaved changes" : "Up to date");
    }
    function reorder(widget, target, button) {
        const index = page.widgets.indexOf(widget);
        if (index < 0 || target === index) return;
        const fromList = list.contains(button);
        const top = button.getBoundingClientRect().top;
        const open = widgetFor(list.querySelector("details[open]")?.parentElement || list);
        page.widgets.splice(index, 1);
        page.widgets.splice(target, 0, widget);
        draw(open);
        syncLayout();
        changed();
        const next = fromList ? list.children[target].querySelector(".layout-move") : button;
        const entry = next.closest(".layout-entry") || next.parentElement;
        const offset = top - next.getBoundingClientRect().top;
        const ms = parseFloat(getComputedStyle(editor).getPropertyValue("--motion-reorder"));
        if (ms && entry.animate && document.documentElement.dataset.motion === "system"
            && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
            entry.getAnimations().forEach(animation => animation.cancel());
            entry.animate([{transform:"translateY(" + offset + "px)"}, {transform:"none"}],
                {duration:ms, easing:"ease-out"});
        }
        next.focus({preventScroll:true});
        next.scrollIntoView({block:"nearest"});
        announce(widget.title + ", position " + (target+1) + " of " + page.widgets.length);
    }
    function resize(widget, width) {
        if (width === widthOf(widget)[device.value]) return;
        widget.span = {...widthOf(widget), [device.value]:width};
        const row = list.children[page.widgets.indexOf(widget)];
        row.querySelector('[data-width="' + device.value + '"]').value = width;
        paint(canvas.querySelector('[data-widget="' + widget.id + '"]'), width);
        changed();
        announce(widget.title + ", " + device.value + ", " + width + " of 12 columns");
    }

    function startDrag(event, widget, button) {
        if (drag || saving || !event.isPrimary || event.button !== 0) return;
        const slot = button.closest("[data-widget]");
        const parent = slot.parentElement;
        const sizing = button.dataset.action === "resize";
        const gap = Math.min(page.layout.gap, parent.clientWidth * 0.03);
        const width = widthOf(widget)[device.value];
        button.setPointerCapture(event.pointerId);
        drag = {widget, button, slot, parent, sizing, id:event.pointerId, start:event.clientX,
            width, next:width, step:(parent.clientWidth + gap)/12, target:null};
        slot.classList.add("layout-active");
        save.disabled = true;
        button.onpointermove = moveDrag;
        button.onpointerup = e => {
            if (drag?.id !== e.pointerId) return;
            moveDrag(e);
            finish(true);
        };
        button.onpointercancel = button.onlostpointercapture = e => {
            if (drag?.id === e.pointerId) finish(false);
        };
    }

    function moveDrag(event) {
        if (!drag || drag.id !== event.pointerId) return;
        const {clientX:x, clientY:y} = event;
        if (drag.sizing) {
            drag.next = clamp(drag.width + Math.round((x-drag.start)/drag.step), 1, 12);
            paint(drag.slot, drag.next);
            return;
        }
        drag.target?.classList.remove("layout-target");
        const hit = document.elementFromPoint(x, y)?.closest("[data-widget]");
        drag.target = hit && hit !== drag.slot && hit.parentElement === drag.parent ? hit : null;
        drag.target?.classList.add("layout-target");
        drag.y = y;
        drag.x = x;
        if (!drag.frame) drag.frame = requestAnimationFrame(autoScroll);
    }

    function autoScroll() {
        if (!drag || drag.sizing) return;
        drag.frame = null;
        const pane = canvas.closest(".edit-preview");
        const scroller = canvas.contains(drag.slot) && pane.scrollHeight > pane.clientHeight ? pane : document.scrollingElement;
        const bounds = scroller === pane ? pane.getBoundingClientRect() : {top:0,bottom:innerHeight};
        const delta = drag.y < bounds.top + 32 ? -10 : drag.y > bounds.bottom - 32 ? 10 : 0;
        const before = scroller.scrollTop;
        scroller.scrollTop += delta;
        if (before !== scroller.scrollTop) moveDrag({pointerId:drag.id,clientX:drag.x,clientY:drag.y});
    }

    function finish(commit) {
        if (!drag) return;
        const {button, id, slot, target, sizing, widget, next, width, frame} = drag;
        drag = null;
        cancelAnimationFrame(frame);
        button.onpointermove = button.onpointerup = button.onlostpointercapture = button.onpointercancel = null;
        if (button.hasPointerCapture(id)) button.releasePointerCapture(id);
        slot.classList.remove("layout-active");
        target?.classList.remove("layout-target");
        if (sizing) {
            paint(slot, width);
            if (commit) resize(widget, next);
        } else if (commit && target) {
            reorder(widget, page.widgets.indexOf(widgetFor(target)), button);
        }
        if (!commit) announce("Drag cancelled");
        updateSave();
        if (queued !== null) {
            const html = queued;
            queued = null;
            renderPreview(html);
        }
    }
    window.addEventListener("keydown", event => {
        if (event.key === "Escape" && drag) { event.preventDefault(); finish(false); }
    });
    window.addEventListener("blur", () => finish(false));

    function message(text, error = false) {
        status.textContent = text;
        status.toggleAttribute("data-error", error);
    }
    function dirty() { return JSON.stringify(page) !== original; }
    function updateSave() {
        save.disabled = !!drag || !!byId("read-only") || saving || !dirty() || !!editor.querySelector(".edit-controls :invalid");
    }
    async function send(action, seq) {
        pending?.abort();
        pending = new AbortController();
        try {
            const response = await fetch(location.pathname, {
                method: "POST", signal: pending.signal, redirect: "error",
                headers: {"Content-Type":"application/json", "X-CSRFToken":editor.querySelector("[name=csrfmiddlewaretoken]").value},
                body: JSON.stringify({action, page, revision:editor.dataset.revision})
            });
            const result = await response.json();
            if (seq !== revision) return;
            if (!response.ok) throw new Error(result.error || "Request failed.");
            if (action !== "preview") {
                leaving = true;
                location.replace(result.url);
                return;
            }
            // The server returns escaped, permission-checked widget markup.
            renderPreview(result.html);
            byId("preview-title").textContent = page.title;
            message(dirty() ? "Unsaved changes" : "Up to date");
        } catch (error) {
            if (seq !== revision || error.name === "AbortError") return;
            message(error.name === "Error" ? error.message : "Connection failed. Check your session and retry.", true);
        } finally {
            if (action !== "preview" && !leaving) {
                saving = false;
                editor.querySelector(".edit-controls").inert = false;
                byId("edit-cancel").inert = false;
                updateSave();
            }
        }
    }
    function preview() {
        clearTimeout(timer);
        const seq = ++revision;
        updateSave();
        if (editor.querySelector(".edit-controls :invalid")) {
            message("Check the highlighted fields.", true);
            return;
        }
        message("Updating…");
        timer = setTimeout(() => send("preview", seq), 220);
    }
    function field(parent, label, value, change, choices, attrs = {}) {
        const wrap = document.createElement("label");
        wrap.textContent = label;
        const el = document.createElement(choices ? "select" : label === "Text" ? "textarea" : "input");
        Object.assign(el, attrs);
        if (choices) for (const [id, title] of choices) el.add(new Option(title, id));
        el.value = value;
        el.oninput = () => {
            change(el.type === "number" ? el.valueAsNumber : el.value);
            preview();
        };
        wrap.append(el);
        parent.append(wrap);
        return el;
    }
    function row(parent) {
        const node = document.createElement("div");
        node.className = "edit-row";
        parent.append(node);
        return node;
    }
    function draw(open) {
        list.replaceChildren();
        byId("edit-count").textContent = page.widgets.length + " / 64";
        byId("edit-add").disabled = page.widgets.length >= 64;
        for (const [i, widget] of page.widgets.entries()) {
            const item = document.createElement("details");
            item.open = widget === open;
            item.addEventListener("toggle", () => {
                if (item.open && document.activeElement === item.firstChild) announce("Editing " + widget.title);
            });
            const summary = document.createElement("summary");
            summary.textContent = widget.title;
            item.append(summary);
            const fields = document.createElement("div");
            fields.className = "edit-fields";
            item.append(fields);
            const entry = document.createElement("div");
            entry.className = "layout-entry";
            entry.dataset.widget = widget.id;
            entry.append(handle(widget, "move"), item);
            list.append(entry);
            field(fields, "Widget title", widget.title, value => {
                widget.title = value;
                summary.textContent = value || widget.type;
                entry.firstChild.setAttribute("aria-label", "Move " + summary.textContent);
                for (const control of fields.querySelectorAll("button")) {
                    control.setAttribute("aria-label", control.textContent + " " + summary.textContent);
                }
            }, null, {required:true, maxLength:120});
            const kind = widget.type;
            if (kind === "text") field(fields, "Text", widget.text || "", v => widget.text = v, null, {maxLength:4000});
            const source = widget.source || {};
            if (types[kind][1] !== "none") {
                field(fields, "Module", source.module || "", value => {
                    widget.source = source;
                    if (value) source.module = value;
                    else delete source.module;
                }, [["", "All permitted modules"], ...modules.map(k => [k,k])]);
            }
            if (kind === "bar-chart") {
                field(fields, "Chart", source.operation || "count-by-date", value => {
                    widget.source = source;
                    source.operation = value;
                }, [["count-by-date","Creation trend"],["distribution","Module distribution"]]);
            }
            if (kind === "recent-records" || kind === "data-table") {
                field(fields, "Record limit", source.limit ?? (kind === "data-table" ? 15 : 5), value => {
                    widget.source = source;
                    source.limit = value;
                }, null, {type:"number", min:1, max:50, required:true});
            }
            const widths = row(fields);
            for (const key of ["mobile","tablet","desktop"]) {
                field(widths, key[0].toUpperCase() + key.slice(1), widthOf(widget)[key], value => {
                    widget.span = {...widthOf(widget), [key]:value};
                }, null, {type:"number", min:1, max:12, required:true}).dataset.width = key;
            }
            const buttons = row(fields);
            for (const [label, delta] of [["Move up",-1],["Move down",1],["Remove",0]]) {
                const button = document.createElement("button");
                button.className = "dash-action";
                button.textContent = label;
                button.setAttribute("aria-label", label + " " + widget.title);
                button.disabled = !page.widgets[i + delta];
                button.onclick = () => {
                    page.widgets.splice(i, 1);
                    if (delta) page.widgets.splice(i + delta, 0, widget);
                    draw(widget);
                    const index = Math.min(i + delta, page.widgets.length - 1);
                    (list.children[index]?.querySelector("summary") || byId("edit-add")).focus();
                    announce(delta ? widget.title + ", position " + (index + 1) : "Removed " + widget.title);
                    preview();
                };
                buttons.append(button);
            }
        }
    }
    for (const type of Object.keys(types)) {
        picker.add(new Option(type[0].toUpperCase() + type.slice(1).replaceAll("-", " "), type));
    }
    byId("edit-add").onclick = () => {
        const type = picker.value;
        let n = 1;
        while (page.widgets.some(w => w.id === type + "-" + n)) n++;
        const widget = {id:type + "-" + n, type, title:types[type][0], span:12};
        page.widgets.push(widget);
        draw(widget);
        list.querySelector("details[open] input").select();
        preview();
    };
    const title = byId("edit-title"), gap = byId("edit-gap");
    title.value = page.title;
    gap.value = page.layout.gap;
    title.oninput = () => { page.title = title.value; preview(); };
    gap.oninput = () => { page.layout.gap = gap.valueAsNumber; preview(); };
    save.onclick = () => persist("save");
    if (byId("edit-reset")) byId("edit-reset").onclick = () => {
        if (confirm("Remove this saved layout and return to the default?")) persist("reset");
    };
    function persist(action) {
        clearTimeout(timer);
        if (drag || saving) return;
        saving = true;
        save.disabled = true;
        editor.querySelector(".edit-controls").inert = true;
        byId("edit-cancel").inert = true;
        message("Saving…");
        send(action, ++revision);
    };
    byId("edit-cancel").onclick = event => {
        event.preventDefault();
        if (saving) return;
        leaving = true;
        location.replace(event.currentTarget.href);
    };
    window.addEventListener("beforeunload", event => {
        if (dirty() && !leaving) { event.preventDefault(); event.returnValue = ""; }
    });
    draw();
    preview();
})();
