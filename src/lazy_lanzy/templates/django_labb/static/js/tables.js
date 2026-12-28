// Forms and links still work as full pages when JavaScript is unavailable.
(() => {
    const storage = (store, key, value) => {
        try {
            if (value !== undefined) window[store].setItem(key, JSON.stringify(value));
            return JSON.parse(window[store].getItem(key) || "{}");
        } catch { return {}; }
    };

    function setup(root) {
        if (root.dataset.bound) return;
        root.dataset.bound = "yes";
        const all = query => [...root.querySelectorAll(query)];
        const columns = all("[data-column]");
        const prefs = "columns:" + root.dataset.module + ":" + root.dataset.version;
        const hidden = storage("localStorage", prefs);
        for (const input of columns) {
            const name = input.dataset.column;
            input.checked = input.disabled || !hidden[name];
            function paint() {
                all("[data-cell=" + name + "]").forEach(cell => cell.hidden = !input.checked);
            }
            paint();
            input.onchange = () => {
                paint();
                hidden[name] = !input.checked;
                storage("localStorage", prefs, hidden);
            };
        }

        const batch = root.querySelector("[data-batch]");
        const key = "selection:" + root.dataset.module;
        if (!batch) {
            storage("sessionStorage", key, {});
            return;
        }
        const scope = root.dataset.scope;
        const previous = storage("sessionStorage", key);
        let selected = previous.scope === scope && !root.querySelector(".notice") ? previous.selected : {};
        const picks = all("[name=pick]:enabled");
        const page = root.querySelector("[data-page]");
        const count = batch.querySelector("[data-count]");
        const clear = batch.querySelector("[data-clear]");
        const full = batch.querySelector("[data-all]");
        const fields = mode => all("[name=fields]").forEach(el => {
            el.checked = mode === "all" || columns.some(c => c.dataset.column === el.value && c.checked);
        });
        fields("visible");
        all("[data-fields]").forEach(el => el.onclick = () => fields(el.dataset.fields));
        columns.forEach(el => el.addEventListener("change", () => fields("visible")));
        function sync() {
            const n = Object.keys(selected).length;
            const protectedCount = all("[name=pick]:disabled").length;
            count.textContent = n + " selected" + (protectedCount ? " · " + protectedCount + " protected on page" : "");
            storage("sessionStorage", key, {scope, selected});
            picks.forEach(p => p.checked = !!selected[p.dataset.id]);
            page.checked = picks.length > 0 && picks.every(p => p.checked);
            page.indeterminate = !page.checked && picks.some(p => p.checked);
            clear.hidden = !n;
            all("[data-batch] button[name=action]:not([value=export])").forEach(btn => btn.disabled = !n);
            batch.elements.selection.value = JSON.stringify(Object.values(selected));
        }
        function pick(input) {
            const id = input.dataset.id;
            if (input.checked) selected[id] ||= input.value;
            else delete selected[id];
        }
        picks.forEach(el => el.onchange = () => { pick(el); sync(); });
        if (page) {
            full.hidden = page.hidden = false;
            page.onchange = () => {
                picks.forEach(p => { p.checked = page.checked; pick(p); });
                sync();
            };
        }
        clear.onclick = () => { selected = {}; sync(); };
        full.onclick = async () => {
            full.disabled = true;
            try {
                const body = new FormData();
                body.set("action", "select");
                body.set("csrfmiddlewaretoken", batch.elements.csrfmiddlewaretoken.value);
                const response = await fetch(batch.action, {method:"POST",body});
                const result = await response.json();
                if (!response.ok) throw new Error(result.error);
                selected = result.tokens;
                sync();
                count.textContent = Object.keys(selected).length + " eligible selected, " +
                    result.protected + " protected across all pages";
            } catch (error) {
                count.textContent = error.message || "Refresh and try again";
            } finally { full.disabled = false; }
        };
        sync();
    }

    function init() { document.querySelectorAll(".workspace-table").forEach(setup); }
    init();
    document.addEventListener("up:fragment:inserted", init);
    if (!window.up) return;

    // Update the accessible name when a preview switches to an editor.
    up.on("up:layer:opened up:fragment:inserted", () => {
        for (const box of document.querySelectorAll("up-modal-box")) {
            const heading = box.querySelector("#record-layer h1, form[data-account] h2");
            if (!heading) continue;
            box.setAttribute("aria-label", heading.textContent.trim());
            heading.closest("header")?.setAttribute("role", "presentation");
        }
    });

    // Native links and POST forms remain usable without the enhancement.
    const refresh = () => up.reload("#dashboard-main", {layer: "root", cache: false});
    const modal = {
        layer: "new", mode: "modal", target: "#record-layer", history: false,
        cache: false, onAccepted: refresh
    };
    document.addEventListener("submit", event => {
        const form = event.target;
        if (!form.hasAttribute("data-batch") || !event.submitter || event.submitter.value === "export") return;
        event.preventDefault();
        up.submit(form, {...modal, submitButton: event.submitter});
    });
    document.addEventListener("click", event => {
        const reset = event.target.closest("[data-reset]");
        if (reset) storage("sessionStorage", "selection:" + reset.dataset.reset, {});
        const menu = event.target.closest(".row-menu > summary");
        const account = menu?.parentElement.querySelector("[data-account]");
        if (!account || event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault();
        const form = account.cloneNode(true);
        form.className = "record-editor crud";
        form.setAttribute("up-submit", "");
        form.setAttribute("up-disable", "");
        up.layer.open({mode: "modal", content: form, history: false, onAccepted: refresh});
    });
    document.addEventListener("input", event => {
        const editor = event.target.closest("up-modal .record-editor");
        if (editor) editor.dataset.dirty = "true";
    });
    up.on("up:layer:dismiss", event => {
        if (event.layer.element.querySelector(".record-editor:is([data-dirty], :has(.errorlist))")
            && !confirm("Discard unsaved changes?")) event.preventDefault();
    });
})();
