// Executed in an isolated test browser. Never return text, URLs, IDs or input values.
async ({pages, widths, rail}) => {
    const root = document.documentElement;
    const area = document.querySelector(".dash-workspace");
    const main = area.querySelector("#dashboard-main");
    const head = area.querySelector(":scope > header");
    if (rail) root.dataset.collapsed = String(rail === "collapsed");
    await document.fonts.ready;
    for (let i=0; i<3; i++) await new Promise(requestAnimationFrame);

    const rect = el => el.getBoundingClientRect();
    const visible = el => el && el.getClientRects().length && rect(el).width && rect(el).height &&
        getComputedStyle(el).visibility === "visible" && !el.closest("[inert]");
    const select = selector => [...main.querySelectorAll(selector)].filter(visible);
    const round = n => Math.round(n*10)/10;
    const issues = [];
    const fail = (rule, component, evidence) => issues.push([rule,component,evidence]);
    const a = rect(area), m = rect(main);
    const viewport = root.clientWidth;
    const sidebar = innerWidth < 960 ? "overlay" :
        root.dataset.collapsed === "true" ? "collapsed" : "expanded";
    const type = Object.hasOwn(pages,main.dataset.pageType) ? main.dataset.pageType : "unknown";
    const explicit = main.dataset.workspaceWidth || main.querySelector("[data-workspace-width]")?.dataset.workspaceWidth;
    const project = area.dataset.workspaceDefault;
    // Derive expected bounds independently. A broken data-effective must not mask a bad preset.
    let profile = {};
    try {
        const scope = document.querySelector(".dash-shell").dataset.workspace;
        const key = [scope,root.dataset.dashboardStyle,root.dataset.theme].join(":");
        profile = JSON.parse(localStorage.getItem("ll_custom_v1:"+key)) || {};
    } catch {}
    const pref = profile.workspace?.width;
    const legacy = project === "legacy" && !Object.hasOwn(widths,pref);
    const custom = Number.isInteger(profile.width) && profile.width>=880 && profile.width<=1600 && profile.width%40===0;
    const choice = custom ? "custom" : Object.hasOwn(widths,pref) && pref !== "adaptive" ? pref :
        Object.hasOwn(widths,explicit) ? explicit : legacy ? "standard" :
        Object.hasOwn(pages,type) ? pages[type] : Object.hasOwn(widths,project) ? project : "standard";
    const adaptive = Math.round(innerWidth<=1920 ? 1440 : innerWidth<=2560 ?
        1440+(innerWidth-1920)/4 : Math.min(1800,1600+(innerWidth-2560)*200/880));
    const cap = choice==="adaptive" ? adaptive : choice==="custom" ? profile.width : widths[choice];
    const gutter = !legacy && innerWidth>=1200 ? a.width*.03 : Math.max(16,a.width*.04);
    const expected = Math.min(a.width-2*gutter,cap ?? Infinity);
    const left = profile.workspace?.alignment==="left";
    const delta = Math.abs(m.left-a.left-(left ? gutter : (a.width-m.width)/2));
    if (root.scrollWidth>viewport+1)
        fail("page.overflow","document",{expected:viewport,actual:root.scrollWidth});
    if (!visible(head) || Math.max(Math.abs(rect(head).left-m.left),Math.abs(rect(head).right-m.right))>1)
        fail("workspace.header","dashboard_topbar",{expected:[round(m.left),round(m.right)],
            actual:visible(head)?[round(rect(head).left),round(rect(head).right)]:null});
    if (Math.abs(m.width-expected)>1)
        fail("workspace.width","dashboard-main",{preset:choice,expected:round(expected),actual:round(m.width)});
    if (delta>1) fail("workspace.alignment","dashboard-main",{expected:left?"left":"center",offset:round(delta)});
    if (m.width<a.width*.55 && ["dashboard","report","analytics","list"].includes(type))
        fail("workspace.whitespace","dashboard-main",{available:round(a.width),used:round(m.width)});

    const cards = select(".metric-card");
    let longest=0;
    cards.forEach((card,i)=>{
        const component = "dashboard.metric_card["+(i+1)+"]";
        const value = card.querySelector(".metric-value");
        const icon = card.querySelector("header svg");
        if (!visible(value)) {
            fail("metric.clipping",component,{expected:"visible value",actual:"missing"});
            return;
        }
        const v = rect(value), c = rect(card);
        longest = Math.max(longest,value.textContent.trim().length);
        if (visible(icon)) {
            const box = rect(icon);
            const x = Math.min(v.right,box.right)-Math.max(v.left,box.left);
            const y = Math.min(v.bottom,box.bottom)-Math.max(v.top,box.top);
            if (x>0 && y>0) fail("metric.overlap",component,{expected:0,intersection:[round(x),round(y)]});
        }
        const scrollable = el => el.tabIndex>=0 && ["auto","scroll"].includes(getComputedStyle(el).overflowX);
        for (const el of [value,card.querySelector("h2")].filter(visible)) {
            const box = rect(el);
            if (box.left<c.left-1 || box.right>c.right+1 || box.bottom>c.bottom+1 ||
                (el.scrollWidth>el.clientWidth+1 && !scrollable(el)) || el.scrollHeight>el.clientHeight+1)
                fail("metric.clipping",component,{part:el===value?"value":"heading",
                    available:[el.clientWidth,el.clientHeight],content:[el.scrollWidth,el.scrollHeight],
                    card:[round(c.left),round(c.right)],bounds:[round(box.left),round(box.right)]});
        }
        if (card.dataset.format==="currency") {
            const range=document.createRange();
            range.selectNodeContents(value);
            const runs=[...range.getClientRects()].filter(box=>box.width && box.height);
            const split=runs.some(box=>box.top>=runs[0].bottom || box.bottom<=runs[0].top);
            if (split || /^[A-Z]{3}$/.test(value.textContent.trim()))
                fail("metric.currency",component,{expected:"one complete line",actual:split?"wrapped":"isolated code"});
        }
    });
    const named = el => Boolean(el.getAttribute("aria-label")?.trim() ||
        el.getAttribute("aria-labelledby")?.split(/\s+/).some(id=>document.getElementById(id)?.textContent.trim()));
    const controls = [...area.querySelectorAll("button, input, select, textarea, a[href], [role=button]")]
        .filter(el=>visible(el) && !el.matches(":disabled,[aria-disabled=true]"));
    controls.forEach((el,i)=>{
        const box=rect(el);
        const component=el.tagName.toLowerCase()+"["+(i+1)+"]";
        const offscreen=box.right<=0 || box.left>=viewport;
        const scroller=el.closest(".grid-scroll,[role=region]");
        const unreachable = offscreen && !(scroller && scroller.scrollWidth>scroller.clientWidth &&
            ["auto","scroll"].includes(getComputedStyle(scroller).overflowX));
        if (unreachable || (el.getAttribute("role")==="button" && el.tabIndex<0 && !el.closest("[role=toolbar]")))
            fail("control.unreachable",component,{viewport,bounds:[round(box.left),round(box.right)]});
        if (!named(el) && !el.title && !el.textContent.trim() &&
            ![...el.labels||[]].some(label=>label.textContent.trim()) &&
            !el.querySelector("img[alt]") && !el.matches("input[type=submit],input[type=reset],input[type=button]"))
            fail("control.name",component,{expected:"accessible name",actual:"missing"});
    });
    const filters=select(".dash-filter,.metric-filters");
    filters.forEach((group,i)=>{
        const fields=[...group.querySelectorAll("input,select,button")].filter(visible).map(rect);
        for (const field of fields) {
            const other=fields.find(b=>Math.abs(b.top-field.top)<Math.min(field.height,b.height)/2 &&
                Math.abs(b.bottom-field.bottom)>4);
            if (other) {
                fail("filters.alignment","dashboard.filter_bar["+(i+1)+"]",{bottoms:[round(field.bottom),round(other.bottom)]});
                break;
            }
        }
    });
    const tables=select("table");
    tables.forEach((table,i)=>{
        const component="dashboard.data_table["+(i+1)+"]";
        const region=table.closest(".grid-scroll,[role=region]") || table.parentElement;
        const scrolling=region.scrollWidth>region.clientWidth+1;
        if (scrolling && (!named(region) || region.tabIndex<0 || !["auto","scroll"].includes(getComputedStyle(region).overflowX)))
            fail("table.scroll",component,{available:region.clientWidth,content:region.scrollWidth,
                named:named(region),tabIndex:region.tabIndex});
        const headers=[...table.querySelectorAll("thead th")].filter(visible);
        if (headers.some(el=>el.scrollWidth>el.clientWidth+1) || (headers.length>=4 && headers.length*72>rect(table).width && rect(table).width>=region.clientWidth-2))
            fail("table.compression",component,{columns:headers.length,width:round(rect(table).width)});
    });
    const forms=select(type==="form"?"form":".record-editor");
    forms.forEach((form,i)=>{
        if (rect(form).width>721) fail("form.width","record-editor["+(i+1)+"]",{expected:720,actual:round(rect(form).width)});
    });
    return {viewport:innerWidth,sidebar,page_type:type,preset:choice,workspace:round(a.width),
        effective_width:round(m.width),expected_width:round(expected),longest_value_length:longest,
        metrics:cards.length,filters:filters.length,tables:tables.length,controls:controls.length,forms:forms.length,issues};
}
