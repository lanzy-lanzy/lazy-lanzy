// Measure real glyphs after font, density, sidebar and fragment changes.
(() => {
    const selector = ".metric-grid, .metric-card";
    const measure = document.createElement("canvas").getContext("2d");
    function arrange(el, width) {
        const cards = [...el.querySelectorAll(":scope > .metric-card")];
        const max = width < 480 ? 1 : width < 768 ? 2 : width < 1024 ? 3 : width < 1280 ? 4 : 6;
        let minimum = 216;
        for (const card of cards) {
            const value = card.querySelector(".metric-value");
            if (!value || card.dataset.format === "status") continue;
            const style = getComputedStyle(value);
            measure.font = style.fontWeight + " 18px " + style.fontFamily;
            const padding = card.offsetWidth - value.clientWidth;
            minimum = Math.max(minimum, card.dataset.format === "currency" ? 240 : 216,
                measure.measureText(value.textContent).width + padding);
        }
        const gap = parseFloat(getComputedStyle(el).columnGap) || 0;
        const capacity = Math.max(1, Math.min(max, Math.floor((width+gap)/(minimum+gap))));
        const columns = Math.ceil(cards.length / Math.ceil(cards.length/capacity)) || 1;
        el.dataset.columns = String(columns);
        el.style.setProperty("--columns", columns);
    }
    const observer = new ResizeObserver(entries => {
        for (const {target: el, contentRect: {width}} of entries) {
            if (!width || !el.isConnected) continue;
            if (el.matches(".metric-grid")) {
                arrange(el,width);
            } else fit(el);
        }
    });
    function fit(card) {
        const value = card.querySelector(".metric-value");
        if (!value) return;
        delete value.dataset.fit;
        value.removeAttribute("tabindex");
        if (card.dataset.format === "status") return;
        value.style.whiteSpace = "nowrap";
        if (value.scrollWidth > value.clientWidth) value.dataset.fit = "small";
        if (value.scrollWidth > value.clientWidth) {
            value.dataset.fit = "full";
            value.tabIndex = 0;
        }
        value.style.removeProperty("white-space");
    }
    function observe(node, add) {
        if (node.nodeType !== 1) return;
        const elements = [...node.querySelectorAll(selector)];
        if (node.matches(selector)) elements.push(node);
        for (const el of elements) add ? observer.observe(el) : observer.unobserve(el);
    }
    observe(document.body, true);
    new MutationObserver(records => {
        for (const record of records) {
            const grid = record.target.closest(".metric-grid");
            if (grid) arrange(grid, grid.clientWidth);
            const card = record.target.closest(".metric-card");
            if (card) fit(card);
            for (const node of record.removedNodes) observe(node, false);
            for (const node of record.addedNodes) observe(node, true);
        }
    }).observe(document.body, {childList:true, subtree:true});
    const refresh = () => {
        document.querySelectorAll(".metric-grid").forEach(el => arrange(el, el.clientWidth));
        document.querySelectorAll(".metric-card").forEach(fit);
    };
    document.fonts.ready.then(refresh);
    new MutationObserver(refresh).observe(document.documentElement, {attributes:true, attributeFilter:["data-dashboard-style","data-density","data-custom-font","data-custom-body"]});
})();
