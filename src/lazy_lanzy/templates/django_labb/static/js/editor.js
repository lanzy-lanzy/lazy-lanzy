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

    function message(text, error = false) {
        status.textContent = text;
        status.toggleAttribute("data-error", error);
    }
    function dirty() { return JSON.stringify(page) !== original; }
    function updateSave() {
        save.disabled = !!byId("read-only") || saving || !dirty() || !!editor.querySelector(".edit-controls :invalid");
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
            if (action === "save") {
                leaving = true;
                location.replace(result.url);
                return;
            }
            // The server returns escaped, permission-checked widget markup.
            byId("preview-content").innerHTML = result.html;
            byId("preview-title").textContent = page.title;
            message(dirty() ? "Unsaved changes" : "Up to date");
        } catch (error) {
            if (seq !== revision || error.name === "AbortError") return;
            message(error.name === "Error" ? error.message : "Connection failed. Check your session and retry.", true);
        } finally {
            if (action === "save" && !leaving) {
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
            const summary = document.createElement("summary");
            summary.textContent = widget.title;
            item.append(summary);
            const fields = document.createElement("div");
            fields.className = "edit-fields";
            item.append(fields);
            list.append(item);
            field(fields, "Widget title", widget.title, value => {
                widget.title = value;
                summary.textContent = value || widget.type;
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
            const sizes = typeof widget.span === "number" ?
                {mobile:12, tablet:widget.span, desktop:widget.span} : widget.span;
            const widths = row(fields);
            for (const key of ["mobile","tablet","desktop"]) {
                field(widths, key[0].toUpperCase() + key.slice(1), sizes[key], value => {
                    sizes[key] = value;
                    widget.span = sizes;
                }, null, {type:"number", min:1, max:12, required:true});
            }
            const buttons = row(fields);
            for (const [label, delta] of [["Move up",-1],["Move down",1],["Remove",0]]) {
                const button = document.createElement("button");
                button.className = "dash-action";
                button.textContent = label;
                button.disabled = !page.widgets[i + delta];
                button.onclick = () => {
                    page.widgets.splice(i, 1);
                    if (delta) page.widgets.splice(i + delta, 0, widget);
                    draw(widget);
                    (list.querySelector("details[open] summary") || byId("edit-add")).focus();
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
    save.onclick = () => {
        clearTimeout(timer);
        saving = true;
        save.disabled = true;
        editor.querySelector(".edit-controls").inert = true;
        byId("edit-cancel").inert = true;
        message("Saving…");
        send("save", ++revision);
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
