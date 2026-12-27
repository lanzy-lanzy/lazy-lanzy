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
        const prefs = "columns:" + root.dataset.module;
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

        const batch = root.querySelector("#batch");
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
            all("#batch button[name=action]:not([value=export])").forEach(btn => btn.disabled = !n);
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
                const response = await fetch(location.href, {method:"POST",body});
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
    document.addEventListener("click", async event => {
        const reset = event.target.closest("[data-reset]");
        if (reset) storage("sessionStorage", "selection:" + reset.dataset.reset, {});
        const link = event.target.closest("a[data-editor]");
        const menu = event.target.closest(".row-menu > summary");
        const account = menu?.parentElement.querySelector("[data-account]");
        if ((!link && !account) || event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault();
        const dialog = document.createElement("dialog");
        dialog.className = "record-drawer";
        const close = document.createElement("button");
        close.className = "dash-action";
        close.textContent = "Close";
        dialog.append(close);
        let form;
        if (account) {
            form = account.cloneNode(true);
            dialog.append(form);
        } else {
            try {
                const response = await fetch(link.href);
                if (!response.ok || response.redirected) throw new Error();
                const doc = new DOMParser().parseFromString(await response.text(), "text/html");
                form = doc.querySelector("main form.crud");
                form.action = link.href;
                dialog.append(doc.querySelector("main h1"), form);
            } catch { location.assign(link.href); return; }
        }
        dialog.setAttribute("aria-label", dialog.querySelector("h1,h2").textContent);
        document.querySelector(".dash-shell").append(dialog);
        let dirty = false;
        form.addEventListener("input", () => dirty = true);
        dialog.oncancel = e => {
            if (dirty && !confirm("Discard unsaved changes?")) e.preventDefault();
        };
        dialog.onclose = () => { dialog.remove(); (link || menu).focus(); };
        close.onclick = () => {
            if (!dirty || confirm("Discard unsaved changes?")) dialog.close();
        };
        form.querySelector("a")?.addEventListener("click", e => {
            e.preventDefault();
            close.click();
        });
        dialog.showModal();
        form.querySelector("input:not([type=hidden]),select")?.focus();
    });
})();
