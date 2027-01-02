// Forms and links still work as full pages when JavaScript is unavailable.
(() => {
    const storage = (store, key, value) => {
        try {
            if (value !== undefined) window[store].setItem(key, JSON.stringify(value));
            return JSON.parse(window[store].getItem(key) || "{}") || {};
        } catch { return {}; }
    };

    const narrow = matchMedia("(max-width: 760px)");
    function configureFilters(root) {
        const trigger = root.querySelector("[data-filters]");
        if (!trigger || !window.HTMLDialogElement) return;
        const options = root.querySelector(".advanced-options");
        const columns = root.querySelector(".column-menu");
        const sheet = root.querySelector("dialog.filter-sheet");
        if (!narrow.matches) {
            if (!sheet) return;
            sheet.close();
            sheet.replaceWith(options);
            options.querySelector(".filter-submit button").lastChild.textContent = "Filter";
            root.querySelector(".panel-head .record-actions").prepend(columns);
            trigger.hidden = true;
            return;
        }
        if (sheet) return;
        const dialog = document.createElement("dialog");
        dialog.className = "ui-overlay ui-sheet filter-sheet";
        dialog.setAttribute("aria-label", "Filters and display");
        dialog.innerHTML = '<header><strong>Filters and display</strong><button class="dash-action" type="button" autofocus>Cancel</button></header>';
        options.replaceWith(dialog);
        dialog.append(options, columns);
        options.querySelector(".filter-submit button").lastChild.textContent = "Apply";
        const close = dialog.querySelector("button");
        close.onclick = () => dialog.close();
        trigger.hidden = false;
        trigger.onclick = () => {
            const original = [...options.querySelectorAll("input,select")].map(el => [el, el.value]);
            dialog.onclose = () => {
                for (const [el, value] of original) el.value = value;
                columns.open = false;
                if (!trigger.hidden) trigger.focus();
            };
            dialog.showModal();
        };
    }
    narrow.addEventListener("change", () => document.querySelectorAll(".workspace-table").forEach(configureFilters));

    // Match a return to the same signed result scope and exact list URL.
    function listLocation() {
        // Django drops empty parameters when constructing the return URL.
        const params = new URLSearchParams([...new URLSearchParams(location.search)].filter(([,v])=>v));
        params.sort();
        return location.pathname+"?"+params;
    }
    const returnKey = root => "return:" + root.dataset.module;
    document.addEventListener("click", event => {
        const link = event.target.closest("tr[data-record] a, tr[data-record] summary");
        if (!link || event.ctrlKey || event.metaKey || event.shiftKey) return;
        const root = link.closest(".workspace-table");
        const row = link.closest("tr");
        storage("sessionStorage",returnKey(root),{
            scope:root.dataset.scope, url:listLocation(),
            id:row.dataset.record, index:[...row.querySelectorAll("a,summary")].indexOf(link),
            y:window.scrollY, x:root.querySelector(".grid-scroll").scrollLeft
        });
    },true);
    function restore(root) {
        const state = storage("sessionStorage",returnKey(root));
        storage("sessionStorage",returnKey(root),{});
        if (state.scope !== root.dataset.scope || state.url !== listLocation()) {
            // Storage may be blocked or the edit may have changed the result scope.
            const notice = root.querySelector(".notice");
            if (notice) {
                notice.tabIndex = -1;
                requestAnimationFrame(()=>notice.focus());
            }
            return;
        }
        const row = [...root.querySelectorAll("tr[data-record]")].find(el=>el.dataset.record === state.id);
        requestAnimationFrame(()=>{
            if (!root.isConnected) return;
            const region = root.querySelector(".grid-scroll");
            if (region) region.scrollLeft = state.x;
            window.scrollTo(0,state.y);
            const target = row?.querySelectorAll("a,summary")[state.index] || region || root.querySelector("input[type=search],button:not([hidden])");
            target?.focus({preventScroll:true});
            target?.scrollIntoView({block:"nearest",inline:"nearest"});
        });
        return state.id;
    }
    function setup(root) {
        configureFilters(root);
        if (root.dataset.bound) return;
        root.dataset.bound = "yes";
        const returning = restore(root);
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
        let selected = previous.scope === scope && (returning || !root.querySelector(".notice")) ? previous.selected || {} : {};
        // Never replace a signed snapshot with a newer version without re-selection.
        if (returning && root.querySelector(".notice")) delete selected[returning];
        const picks = all("[name=pick]:enabled");
        const page = root.querySelector("[data-page]");
        const count = batch.querySelector("[data-count]");
        const clear = batch.querySelector("[data-clear]");
        const full = batch.querySelector("[data-all]");
        const toggle = batch.querySelector("[data-actions]");
        toggle.hidden = false;
        function expand(open) {
            toggle.setAttribute("aria-expanded", String(open));
            batch.classList.toggle("expanded", open);
        }
        toggle.onclick = () => expand(!batch.classList.contains("expanded"));
        batch.addEventListener("keydown", event => {
            if (event.key === "Escape" && batch.classList.contains("expanded")) {
                expand(false);
                toggle.focus();
            }
        });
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
            batch.classList.toggle("has-selection", n > 0);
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
        clear.onclick = () => { selected = {}; sync(); expand(false); toggle.focus(); };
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

    function init() {
        document.querySelectorAll(".workspace-table").forEach(setup);
        const invalid = document.querySelector("up-modal [aria-invalid=true], .record-editor [aria-invalid=true], .account-form [aria-invalid=true]");
        if (invalid) requestAnimationFrame(()=>invalid.focus());
        else {
            const errors = document.querySelector(".record-editor .errorlist, .account-form [role=alert]");
            if (errors) {
                errors.tabIndex = -1;
                requestAnimationFrame(()=>errors.focus());
            }
        }
        // Old generated detail templates can also point to a complex edit form.
        document.querySelectorAll("[data-complex-form] .record-actions a[href*='/edit/']")
            .forEach(link => link.removeAttribute("up-follow"));
    }
    document.addEventListener("click", async event => {
        const button = event.target.closest("[data-copy]");
        if (!button) return;
        const code = button.previousElementSibling;
        try {
            await navigator.clipboard.writeText(code.textContent);
            button.nextElementSibling.textContent = "Copied";
        } catch {
            window.getSelection().selectAllChildren(code);
            button.nextElementSibling.textContent = "Example selected. Copy with Ctrl+C or Cmd+C.";
        }
    });
    const dirty = ".record-editor[data-dirty]";
    document.addEventListener("input", event => {
        const form = event.target.closest(".record-editor");
        if (form) form.dataset.dirty = "true";
    });
    document.addEventListener("submit", event => {
        const form = event.target;
        if (form.matches(dirty) && !form.closest("up-modal") && !event.defaultPrevented)
            delete form.dataset.dirty;
    });
    window.addEventListener("beforeunload", event => {
        if (document.querySelector(dirty)) {
            event.preventDefault();
            event.returnValue = true;
        }
    });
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

    up.on("up:layer:dismissed",()=>{
        document.querySelectorAll(".workspace-table").forEach(root=>storage("sessionStorage",returnKey(root),{}));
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
    up.on("up:link:follow", event => {
        if (document.querySelector("#dashboard-main " + dirty)
            && !confirm("Discard unsaved changes?")) event.preventDefault();
    });
    up.on("up:layer:dismiss", event => {
        if (event.layer.element.querySelector(".record-editor:is([data-dirty], :has(.errorlist))")
            && !confirm("Discard unsaved changes?")) event.preventDefault();
    });
})();
