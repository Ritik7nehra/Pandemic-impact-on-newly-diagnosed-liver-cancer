"use strict";
(() => {
  const DATA = JSON.parse(document.getElementById("data").textContent);
  const ALL = DATA.meta.populations[0];
  const SMALL = DATA.meta.smallCell;
  const PERIODS = [["pre", "Before (Mar 2019 to Feb 2020)", "Before"], ["post", "During (Mar 2020 to Feb 2021)", "During"]];
  const TABS = [["overview", "Overview"], ["findings", "Findings"], ["diagnosis", "Diagnosis"], ["treatment", "Treatment and survival"],
    ["surveillance", "Surveillance"], ["patients", "Patients"], ["metrics", "All metrics"], ["about", "About"]];
  const BAR_TABS = ["diagnosis", "treatment", "surveillance", "patients"];
  const NAMES = { [ALL]: "All", HCC: "HCC", ICC: "ICC" };
  const LONG = { [ALL]: "primary liver cancer", HCC: "hepatocellular carcinoma (HCC)", ICC: "intrahepatic cholangiocarcinoma (ICC)" };
  const HIDDEN_WHY = `A count under ${SMALL}, or one that would reveal it`;

  const state = { tab: "overview", pop: ALL, pre: true, post: true, measure: "share", grain: "monthly", month: 9,
    search: "", sort: { key: "id", dir: 1 }, open: null, tables: new Set(), highlight: null };
  const panel = document.getElementById("panel");
  let playing = null;

  // ---------- small helpers ----------
  function setAttributes(node, attributes) {
    for (const [key, value] of Object.entries(attributes)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : value);
    }
    return node;
  }
  const add = (node, children) => { node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false)); return node; };
  const el = (tag, attributes = {}, ...children) => add(setAttributes(document.createElement(tag), attributes), children);
  const sv = (tag, attributes = {}, ...children) => add(setAttributes(document.createElementNS("http://www.w3.org/2000/svg", tag), attributes), children);
  const shownPeriods = () => PERIODS.filter(([key]) => state[key]);
  const later = (fn) => requestAnimationFrame(() => requestAnimationFrame(fn));
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  function fmt(value, unit) {
    if (value === null || value === undefined) return "hidden";
    if (unit === "%") return `${Math.round(value)}%`;
    if (unit === "count") return `${Math.round(value)}`;
    if (unit === "hazard ratio") return value.toFixed(2);
    if (unit === "p-value" || unit === "Cramer's V") return value.toFixed(3);
    return `${value.toFixed(1)} ${unit}`;
  }
  const signed = (value, digits = 1) => `${value > 0 ? "+" : ""}${value.toFixed(digits)}`;
  const pText = (p) => (p === null ? "" : p < 0.001 ? "<0.001" : p.toFixed(3));
  const metric = (id, population = state.pop) => DATA.metrics.find((m) => m.id === id && m.population === population);

  // ---------- tooltip ----------
  const tip = el("div", { class: "tip", role: "status" });
  document.body.append(tip);
  function showTip(x, y, title, rows) {
    tip.replaceChildren(el("div", { class: "tip-title", text: title }),
      ...rows.map(([label, value, period]) => el("div", { class: `tip-row ${period || ""}` }, el("i"), el("b", { text: value }), el("span", { text: label }))));
    tip.classList.add("on");
    const box = tip.getBoundingClientRect();
    tip.style.left = `${Math.max(8, Math.min(x + 14, innerWidth - box.width - 8))}px`;
    tip.style.top = `${y + 16 + box.height > innerHeight ? Math.max(8, y - box.height - 12) : y + 16}px`;
  }
  const hideTip = () => tip.classList.remove("on");
  function tipOn(node, content) {
    node.addEventListener("pointermove", (e) => showTip(e.clientX, e.clientY, ...content()));
    node.addEventListener("pointerleave", hideTip);
    node.addEventListener("focus", () => { const r = node.getBoundingClientRect(); showTip(r.left + r.width / 2, r.top, ...content()); });
    node.addEventListener("blur", hideTip);
    return node;
  }

  // ---------- state ----------
  function readHash() {
    const params = new URLSearchParams(location.hash.slice(1));
    if (TABS.some(([id]) => id === params.get("tab"))) state.tab = params.get("tab");
    if (DATA.meta.populations.includes(params.get("type"))) state.pop = params.get("type");
  }
  function writeHash() {
    try { history.replaceState(null, "", `#${new URLSearchParams({ tab: state.tab, type: state.pop })}`); } catch (error) { /* framed pages may refuse */ }
  }
  function go(changes, { scroll = false, animate = true } = {}) {
    Object.assign(state, changes);
    writeHash();
    render(animate);
    if (scroll) {
      const target = panel.getBoundingClientRect().top + scrollY - document.querySelector(".toolbar").offsetHeight;
      scrollTo({ top: Math.max(0, target), behavior: still ? "auto" : "smooth" });
    }
  }

  // ---------- toolbar ----------
  function renderToolbar() {
    document.getElementById("population").replaceChildren(...DATA.meta.populations.map((population) =>
      el("button", { type: "button", "aria-pressed": String(state.pop === population), text: NAMES[population], title: LONG[population], onclick: () => go({ pop: population }) })));
    document.getElementById("periods").replaceChildren(...PERIODS.map(([key, long, short]) =>
      el("button", { type: "button", class: "chip", "aria-pressed": String(state[key]), title: `Show or hide ${long} in the charts`,
        onclick: () => { const other = key === "pre" ? "post" : "pre"; if (state[key] && !state[other]) return; go({ [key]: !state[key] }, { animate: false }); } },
        el("span", { class: `swatch ${key}` }), short)));
    const measure = BAR_TABS.includes(state.tab) ? [["share", "Share %"], ["count", "Patients"]] : [];
    document.getElementById("measure").replaceChildren(...measure.map(([value, label]) =>
      el("button", { type: "button", "aria-pressed": String(state.measure === value), text: label, onclick: () => go({ measure: value }, { animate: false }) })));
    const tabs = document.getElementById("tabs");
    tabs.replaceChildren(...TABS.map(([id, label]) =>
      el("button", { type: "button", role: "tab", id: `tab-${id}`, "aria-selected": String(state.tab === id), tabindex: state.tab === id ? "0" : "-1", text: label, onclick: () => go({ tab: id, open: null }) })));
    const active = document.getElementById(`tab-${state.tab}`);
    tabs.scrollLeft = Math.max(0, active.offsetLeft - tabs.offsetLeft - 60);
    panel.setAttribute("aria-labelledby", `tab-${state.tab}`);
  }

  function renderHeadline() {
    const row = metric("M01");
    const kind = state.pop === ALL ? "liver cancer" : state.pop;
    let text = `Too few ${kind} referrals to show the change.`;
    if (row.pre && row.post && row.pre.value) {
      const change = Math.round((row.post.value / row.pre.value - 1) * 100);
      text = `New ${kind} referrals went from ${row.pre.value} to ${row.post.value} (${signed(change, 0)}%).`;
    }
    document.getElementById("headline").textContent = text;
  }

  // ---------- shared pieces ----------
  const legend = () => el("div", { class: "legend" }, shownPeriods().map(([key, long]) => el("span", {}, el("i", { class: `key-line ${key}` }), long)));
  const card = (title, { note, tags = [], actions = [], wide = false } = {}, ...body) =>
    el("section", { class: `card${wide ? " wide" : ""}` },
      el("div", { class: "card-head" }, el("h2", { text: title }), tags.filter(Boolean).map((t) => el("span", { class: "tag", text: t })), el("span", { class: "spacer" }), actions),
      note ? el("p", { class: "note", text: note }) : null, body);

  // ---------- KPI tiles ----------
  const TILE_LABELS = { M01: "New referrals", M02: "Came in with symptoms", M07: "Mean tumour size", M08: "Stage IV at diagnosis", M17: "Alive at 9 months", M18: "Median survival" };
  const TILE_TARGET = { M01: "overview", M02: "diagnosis", M07: "diagnosis", M08: "diagnosis", M17: "treatment", M18: "treatment" };
  function countUp(node, value, unit) {
    if (still) { node.textContent = fmt(value, unit); return; }
    const started = performance.now();
    const step = (now) => {
      const t = Math.min(1, (now - started) / 700);
      node.textContent = fmt(value * (1 - Math.pow(1 - t, 3)), unit);
      if (t < 1 && node.isConnected) requestAnimationFrame(step); else node.textContent = fmt(value, unit);
    };
    requestAnimationFrame(step);
  }
  function tile(id) {
    const row = metric(id);
    const [before, after] = [row.pre && row.pre.value, row.post && row.post.value];
    const known = before !== null && after !== null;
    const value = el("span", { class: "value", text: fmt(after, row.unit) });
    if (after !== null) countUp(value, after, row.unit);
    let delta = [HIDDEN_WHY];
    if (known && !(row.unit === "count" && !before)) {
      const difference = after - before;
      const amount = row.unit === "count" ? `${signed(difference / before * 100, 0)}%`
        : row.unit === "%" ? `${signed(Math.round(after) - Math.round(before), 0)} points` : `${signed(difference)} ${row.unit}`;
      delta = [el("b", { text: `${difference > 0 ? "▲" : difference < 0 ? "▼" : "•"} ${amount}` }), ` from ${fmt(before, row.unit)} the year before`];
    }
    const top = Math.max(before || 0, after || 0) || 1;
    const mini = el("span", { class: "mini" }, PERIODS.map(([key]) => {
      const amount = key === "pre" ? before : after;
      const bar = el("i", { class: key });
      bar.style.width = "0";
      later(() => { bar.style.width = `${(amount || 0) / top * 100}%`; });
      return bar;
    }));
    return el("button", { type: "button", class: "card tile", title: "Show the detail", onclick: () => go({ tab: TILE_TARGET[id] }, { scroll: true }) },
      el("span", { class: "label", text: TILE_LABELS[id] }), value, el("span", { class: "delta" }, delta), mini);
  }

  // ---------- line charts ----------
  // The axis has four intervals, so its top is four times a round step and every tick is a whole number.
  function niceMax(value) {
    const step = [1, 2, 5, 10, 15, 20, 25, 50, 100].find((s) => 4 * s >= value) || Math.ceil(value / 4);
    return 4 * step;
  }
  function axes(svg, width, height, m, max, labels, x, y) {
    for (let i = 0; i <= 4; i += 1) {
      const value = max * i / 4;
      svg.append(sv("line", { class: "gridline", x1: m.l, x2: width - m.r, y1: y(value), y2: y(value) }),
        sv("text", { x: m.l - 8, y: y(value) + 4, "text-anchor": "end", text: String(value) }));
    }
    const every = Math.ceil(labels.length / Math.max(1, Math.floor((width - m.l - m.r) / 44)));
    labels.forEach((label, i) => { if (i % every === 0) svg.append(sv("text", { x: x(i), y: height - 6, "text-anchor": "middle", text: label })); });
  }
  function segments(values, x, y) {
    let path = "", pen = "M";
    values.forEach((value, i) => {
      if (value === null) { pen = "M"; return; }
      path += `${pen}${x(i).toFixed(1)},${y(value).toFixed(1)} `;
      pen = "L";
    });
    return path;
  }
  function scrubber(svg, width, m, height, count, x, onIndex) {
    const line = sv("line", { class: "crosshair", y1: m.t, y2: height - m.b, visibility: "hidden" });
    const area = sv("rect", { x: m.l, y: m.t, width: width - m.l - m.r, height: height - m.t - m.b, fill: "transparent", tabindex: "0", role: "img", "aria-label": "Chart values. Use the arrow keys." });
    let index = 0;
    const at = (i, clientX, clientY) => {
      index = Math.max(0, Math.min(count - 1, i));
      setAttributes(line, { x1: x(index), x2: x(index), visibility: "visible" });
      onIndex(index, clientX, clientY);
    };
    const fromPointer = (e) => {
      const box = svg.getBoundingClientRect();
      const position = (e.clientX - box.left) * width / box.width;
      let best = 0;
      for (let i = 1; i < count; i += 1) if (Math.abs(x(i) - position) < Math.abs(x(best) - position)) best = i;
      at(best, e.clientX, e.clientY);
    };
    const leave = () => { line.setAttribute("visibility", "hidden"); hideTip(); };
    const byKey = (i) => { const box = svg.getBoundingClientRect(); at(i, box.left + x(Math.max(0, Math.min(count - 1, i))) * box.width / width, box.top + 40); };
    area.addEventListener("pointermove", fromPointer);
    area.addEventListener("pointerleave", leave);
    area.addEventListener("focus", () => byKey(index));
    area.addEventListener("blur", leave);
    area.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); byKey(index + (e.key === "ArrowRight" ? 1 : -1)); }
    });
    svg.append(line, area);
  }
  function draw(path) {
    if (still) return;
    later(() => {
      if (!path.isConnected) return;
      const length = path.getTotalLength();
      path.animate([{ strokeDasharray: `${length} ${length}`, strokeDashoffset: length }, { strokeDasharray: `${length} ${length}`, strokeDashoffset: 0 }], { duration: 900, easing: "ease-out" });
    });
  }
  // Charts are drawn to the width of their box, so they are drawn after the box is on the page and again when it changes.
  const redraws = [];
  function chartBox(build) {
    const box = el("div");
    redraws.push((animate) => box.replaceChildren(build(Math.max(280, box.clientWidth), animate)));
    return box;
  }

  function trendChart(labels, series) {
    return chartBox((width, animate) => {
      const height = 260, m = { l: 34, r: 14, t: 10, b: 26 };
      const max = niceMax(Math.max(1, ...series.flatMap((s) => s.values.filter((v) => v !== null))));
      const x = (i) => m.l + 12 + (width - m.l - m.r - 24) * i / (labels.length - 1);
      const y = (v) => height - m.b - (height - m.t - m.b) * v / max;
      const svg = sv("svg", { viewBox: `0 0 ${width} ${height}`, height });
      axes(svg, width, height, m, max, labels, x, y);
      series.forEach((s) => {
        const path = sv("path", { class: `series ${s.key}`, d: segments(s.values, x, y) });
        svg.append(path, ...s.values.map((v, i) => (v === null ? null : sv("circle", { class: `point ${s.key}`, cx: x(i), cy: y(v), r: 4 }))).filter(Boolean));
        if (animate) draw(path);
      });
      scrubber(svg, width, m, height, labels.length, x, (i, cx, cy) =>
        showTip(cx, cy, labels[i], series.map((s) => [s.name, s.values[i] === null ? "hidden" : `${s.values[i]} referrals`, s.key])));
      return svg;
    });
  }

  function trendCard() {
    const monthly = state.pop === ALL && state.grain === "monthly";
    const source = monthly ? DATA.time.monthly[state.pop] : DATA.time.quarterly[state.pop];
    const labels = monthly ? DATA.time.months : DATA.time.quarters;
    const series = shownPeriods().map(([key, , short]) => ({ key, name: short, values: source[key] }));
    const toggle = el("span", { class: "segmented", role: "group", "aria-label": "Time step" }, [["monthly", "Monthly"], ["quarterly", "Quarterly"]].map(([value, label]) =>
      el("button", { type: "button", text: label, "aria-pressed": String((monthly ? "monthly" : "quarterly") === value),
        disabled: value === "monthly" && state.pop !== ALL, title: value === "monthly" && state.pop !== ALL ? "Monthly counts for one cancer type are too small to show" : null,
        onclick: () => go({ grain: value }, { animate: false }) })));
    return card("Did referrals fall?", { note: "Referrals by date of first team discussion, March to February.", tags: ["M01"], actions: [toggle], wide: true },
      legend(), trendChart(labels, series));
  }

  // ---------- "what changed" plot ----------
  function forestCard() {
    const rows = DATA.metrics.filter((m) => m.population === state.pop && m.unit === "%" && m.compares === "difference (points)");
    const span = Math.ceil(Math.max(10, ...rows.filter((m) => m.change).flatMap((m) => [Math.abs(m.change.low), Math.abs(m.change.high)])) / 10) * 10;
    const at = (v) => 50 + v / span * 50;
    const list = rows.map((m) => {
      const track = el("span", { class: "track" }, el("span", { class: "zero" }));
      let value = "hidden";
      if (m.change) {
        const clear = m.change.low > 0 || m.change.high < 0;
        const ci = el("span", { class: "ci" });
        const dot = el("span", { class: clear ? "dot" : "dot open" });
        ci.style.left = dot.style.left = "50%";
        ci.style.width = "0";
        later(() => { ci.style.left = `${at(m.change.low)}%`; ci.style.width = `${at(m.change.high) - at(m.change.low)}%`; dot.style.left = `${at(m.change.value)}%`; });
        track.append(ci, dot);
        value = `${signed(m.change.value)} pts`;
      }
      const row = el("button", { type: "button", class: "row", onclick: () => go({ tab: "metrics", search: m.id, open: m.id }, { scroll: true }) },
        el("span", { text: m.name }), track, el("span", { class: "value", text: value }));
      return tipOn(row, () => [m.name, m.change
        ? [["before", fmt(m.pre && m.pre.value, "%"), "pre"], ["during", fmt(m.post && m.post.value, "%"), "post"], ["95% CI of the change", `${signed(m.change.low)} to ${signed(m.change.high)}`]]
        : [[HIDDEN_WHY, "hidden"]]]);
    });
    return card("What changed, in percentage points", { note: "Dot: change from before to during. Line: 95% interval. A hollow dot means the interval includes no change. Select a row for its definition.", wide: true },
      el("div", { class: "forest" }, list,
        el("div", { class: "row axis-row" }, el("span"), el("span", { class: "axis" }, el("span", { text: `-${span} (lower during)` }), el("span", { text: "0" }), el("span", { text: `+${span} (higher)` })), el("span"))));
  }

  // ---------- control chart ----------
  function controlCard() {
    const c = DATA.control;
    if (!c || state.pop !== ALL) return null;
    const chart = chartBox((width) => {
      const height = 280, narrow = width < 560, m = { l: 34, r: narrow ? 14 : 112, t: 10, b: 26 };
      const max = niceMax(Math.max(c.upper, ...c.counts));
      const x = (i) => m.l + 8 + (width - m.l - m.r - 16) * i / (c.counts.length - 1);
      const y = (v) => height - m.b - (height - m.t - m.b) * v / max;
      const svg = sv("svg", { viewBox: `0 0 ${width} ${height}`, height });
      axes(svg, width, height, m, max, c.labels.map((l) => l.replace(" 20", " '")), x, y);
      [["limit", "Upper", c.upper], ["centre", "Centre", c.centre], ["limit", "Lower", c.lower]].forEach(([kind, name, value]) => {
        svg.append(sv("line", { class: kind, x1: m.l, x2: width - m.r, y1: y(value), y2: y(value) }));
        if (!narrow) svg.append(sv("text", { x: width - m.r + 8, y: y(value) + 4, text: `${name} ${value.toFixed(1)}` }));
      });
      svg.append(sv("path", { class: "link-line", d: segments(c.counts, x, y) }));
      c.counts.forEach((v, i) => {
        const key = i < c.baseline ? "pre" : "post";
        if (!state[key]) return;
        const flagged = c.flagged.includes(i);
        svg.append(flagged
          ? sv("rect", { class: `point ${key}`, x: x(i) - 5.5, y: y(v) - 5.5, width: 11, height: 11, transform: `rotate(45 ${x(i)} ${y(v)})` })
          : sv("circle", { class: `point ${key}`, cx: x(i), cy: y(v), r: 4.5 }));
      });
      scrubber(svg, width, m, height, c.counts.length, x, (i, cx, cy) => showTip(cx, cy, c.labels[i], [
        [c.flagged.includes(i) ? "referrals, part of a signal" : "referrals", String(c.counts[i]), i < c.baseline ? "pre" : "post"],
        ["centre line", c.centre.toFixed(1)], ["limits", `${c.lower.toFixed(1)} to ${c.upper.toFixed(1)}`]]));
      return svg;
    });
    return card("Were monthly referrals outside the usual variation?", { note: "c-chart with limits from the 12 months before the pandemic. Diamonds mark a signal. A signal is not a cause.", tags: ["M01"], wide: true },
      legend(), chart, el("ul", { class: "note" }, (c.signals.length ? c.signals : ["No signals."]).map((s) => el("li", { text: s }))));
  }

  // ---------- breakdown bars ----------
  function breakdownRows(data) {
    const rows = data.categories.map((name, i) => ({ name, pre: data.pre.cells[i], post: data.post.cells[i] }));
    if (PERIODS.some(([key]) => data[key].rest !== null)) {
      const rest = (key) => (data[key].rest === null ? { n: 0, pct: 0 } : { pct: data[key].rest, n: Math.round(data[key].rest / 100 * data[key].total) });
      rows.push({ name: "Hidden categories, together", pre: rest("pre"), post: rest("post"), pooled: true });
    }
    return rows;
  }
  const amount = (cell) => (state.measure === "share" ? `${Math.round(cell.pct)}%` : String(cell.n));
  function bars(data) {
    const rows = breakdownRows(data);
    const field = state.measure === "share" ? "pct" : "n";
    const top = Math.max(1, ...rows.flatMap((r) => shownPeriods().map(([key]) => r[key][field] || 0)));
    return el("div", { class: "bars" }, rows.map((r) => {
      const stack = el("div", { class: "stack", tabindex: "0", "aria-label": `${r.name}. ${shownPeriods().map(([key, , short]) => `${short}: ${r[key].n === null ? "hidden" : `${r[key].n} patients, ${Math.round(r[key].pct)} percent`}`).join(". ")}` },
        shownPeriods().map(([key]) => {
          const cell = r[key];
          if (r.pooled && cell.n === 0) return el("div", { class: "bar" });  // nothing is hidden in this period
          if (cell.n === null) return el("div", { class: `bar ${key}` }, el("i", { class: "stub" }), el("span", { text: "hidden" }));
          const bar = el("i");
          later(() => { bar.style.width = `calc((100% - 4.2em) * ${cell[field] / top})`; });
          return el("div", { class: `bar ${key}` }, bar, el("span", { text: amount(cell) }));
        }));
      tipOn(stack, () => [r.name, shownPeriods().map(([key, , short]) => [short.toLowerCase(), r[key].n === null ? "hidden" : r.pooled && r[key].n === 0 ? "none hidden" : `${r[key].n} (${Math.round(r[key].pct)}%)`, key])]);
      return el("div", { class: "row" }, el("div", { class: "name", text: r.name }), stack);
    }));
  }
  function breakdownTable(data) {
    return el("div", { class: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, el("th", { text: "Category" }), shownPeriods().flatMap(([, , short]) => [el("th", { text: `${short}, patients` }), el("th", { text: `${short}, share` })]))),
      el("tbody", {}, breakdownRows(data).map((r) => el("tr", {}, el("td", { text: r.name }),
        shownPeriods().flatMap(([key]) => {
          const text = r[key].n === null ? ["hidden", "hidden"] : r.pooled && r[key].n === 0 ? ["none", "none"] : [String(r[key].n), `${Math.round(r[key].pct)}%`];
          return text.map((value) => el("td", { text: value }));
        }))))));
  }
  function breakdownCard(variable, data) {
    const asTable = state.tables.has(variable.key);
    const toggle = el("button", { type: "button", class: "link", text: asTable ? "Show chart" : "Show table",
      onclick: () => { if (asTable) state.tables.delete(variable.key); else state.tables.add(variable.key); render(false); } });
    const hidden = data.pre.cells.concat(data.post.cells).some((c) => c.n === null);
    const totals = shownPeriods().map(([key, , short]) => `${short}: ${data[key].total === null ? "too few" : data[key].total}`).join(" · ");
    return card(variable.title, { note: variable.note, tags: [variable.only && state.pop === ALL ? `${variable.only} only` : null, ...variable.metrics], actions: [toggle] },
      asTable ? breakdownTable(data) : bars(data),
      el("p", { class: "foot", text: `Patients. ${totals}.${hidden ? ` Hidden: ${HIDDEN_WHY.toLowerCase()}.` : ""}` }));
  }
  const breakdowns = (section) => DATA.variables.filter((v) => v.section === section && DATA.breakdowns[state.pop][v.key])
    .map((v) => breakdownCard(v, DATA.breakdowns[state.pop][v.key]));

  // ---------- wait and survival ----------
  function waitCard() {
    const row = metric("M14");
    const top = Math.max(row.pre ? row.pre.value : 0, row.post ? row.post.value : 0, 0.1);
    const list = el("div", { class: "bars" }, el("div", { class: "row" }, el("div", { class: "name", text: "Median months" }),
      el("div", { class: "stack" }, shownPeriods().map(([key]) => {
        const cell = row[key];
        const bar = el("i");
        if (cell) later(() => { bar.style.width = `calc((100% - 6em) * ${cell.value / top})`; });
        return el("div", { class: `bar ${key}` }, bar, el("span", { text: cell ? `${cell.value.toFixed(1)} months` : "hidden" }));
      }))));
    return card("How long was the wait to first treatment?", { note: "From team discussion to active treatment. Fewer referrals may explain a shorter wait.", tags: ["M14"] },
      list, el("p", { class: "foot", text: row.p === null ? "" : `Mann-Whitney p ${row.p < 0.001 ? "< 0.001" : `= ${row.p.toFixed(3)}`}.` }));
  }
  function survivalCard() {
    const curves = DATA.survival[state.pop];
    const last = Math.max(...PERIODS.map(([key]) => curves[key].length - 1));
    if (last < 1) return card("How long did patients live?", { note: "Too few patients to draw survival curves.", tags: ["M16-M22"], wide: true });
    const month = Math.min(state.month, last);
    let markers = null;
    const readouts = el("div", { class: "readouts" });
    const slider = el("input", { type: "range", min: "0", max: String(last), step: "1", value: String(month), "aria-label": "Months after team discussion" });
    const monthLabel = el("b");
    const setMonth = (month) => {
      state.month = month;
      slider.value = String(month);
      monthLabel.textContent = `${month} month${month === 1 ? "" : "s"}`;
      if (markers) markers(month);
      readouts.replaceChildren(...shownPeriods().map(([key, long]) => {
        const point = curves[key][month];
        return el("div", { class: `readout ${key}` }, el("span", { text: long }), el("b", { text: point ? `${Math.round(point.alive)}% alive` : "Not shown" }),
          el("span", { text: point ? `${point.atRisk} still followed at this month` : "Too few still followed this long" }));
      }));
    };
    const chart = chartBox((width, animate) => {
      const height = 300, m = { l: 34, r: 14, t: 10, b: 26 };
      const x = (v) => m.l + (width - m.l - m.r) * v / last;
      const y = (v) => height - m.b - (height - m.t - m.b) * v / 100;
      const svg = sv("svg", { viewBox: `0 0 ${width} ${height}`, height });
      axes(svg, width, height, m, 100, Array.from({ length: last + 1 }, (_, i) => String(i)), x, y);
      const dots = [];
      shownPeriods().forEach(([key]) => {
        const points = curves[key];
        const d = points.map((p, i) => (i === 0 ? `M${x(p.month)},${y(p.alive)}` : `H${x(p.month)}V${y(p.alive)}`)).join("");
        const path = sv("path", { class: `series ${key}`, d });
        const dot = sv("circle", { class: `point ${key}`, r: 5 });
        dots.push([dot, points]);
        svg.append(path, dot);
        if (animate) draw(path);
      });
      const rule = sv("line", { class: "limit", y1: m.t, y2: height - m.b });
      svg.append(rule);
      markers = (month) => {
        setAttributes(rule, { x1: x(month), x2: x(month) });
        dots.forEach(([dot, points]) => setAttributes(dot, points[month] ? { cx: x(month), cy: y(points[month].alive), visibility: "visible" } : { visibility: "hidden" }));
      };
      markers(Math.min(state.month, last));
      scrubber(svg, width, m, height, last + 1, x, (i) => { stop(); setMonth(i); });
      return svg;
    });
    const play = el("button", { type: "button", class: "button", text: "Play" });
    const stop = () => { clearInterval(playing); playing = null; play.textContent = "Play"; };
    play.addEventListener("click", () => {
      if (playing) { stop(); return; }
      let step = state.month >= last ? 0 : state.month;
      setMonth(step);
      play.textContent = "Pause";
      playing = setInterval(() => { if (step >= last || !play.isConnected) { stop(); return; } step += 1; setMonth(step); }, 220);
    });
    slider.addEventListener("input", () => { stop(); setMonth(Number(slider.value)); });
    setMonth(month);

    const summary = [["M16", "Alive at 6 months"], ["M17", "Alive at 9 months"], ["M18", "Median survival"]].map(([id, label]) => {
      const row = metric(id);
      return el("tr", {}, el("td", { text: label }), el("td", { text: fmt(row.pre && row.pre.value, row.unit) }), el("td", { text: fmt(row.post && row.post.value, row.unit) }));
    });
    const test = metric("M20"), hazard = metric("M21");
    return card("How long did patients live?", { note: `Kaplan-Meier estimate from first team discussion, censored ${DATA.meta.census}. Drag the slider, or move over the chart. Every living patient was followed for 9 months; after that the later group has less follow-up.`, tags: ["M16-M22"], wide: true },
      legend(), chart, el("div", { class: "controls" }, play, slider, monthLabel), readouts,
      el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, el("th", { text: "Measure" }), el("th", { text: "Before" }), el("th", { text: "During" }))), el("tbody", {}, summary))),
      el("p", { class: "foot", text: [
        test.p === null ? "" : `Log-rank p = ${pText(test.p)}.`,
        hazard.change && hazard.change.low !== null ? `Hazard ratio, during against before, adjusted for age and gender: ${hazard.change.value.toFixed(2)} (95% CI ${hazard.change.low.toFixed(2)} to ${hazard.change.high.toFixed(2)}).` : "",
      ].join(" ") }));
  }

  // ---------- panels ----------
  const BADGES = { excludes: "Interval excludes no change", includes: "Interval includes no change", mixed: "The two measures disagree", unknown: "No interval" };
  const PANELS = {
    overview: () => [
      el("div", { class: "tiles" }, (state.pop === "ICC" ? ["M01", "M08", "M18", "M17"] : ["M01", "M02", "M07", "M17"]).map(tile)),
      el("div", { class: "grid" }, trendCard(), forestCard(), controlCard()),
    ],
    findings: () => {
      const found = DATA.findings.filter((f) => state.pop === ALL || f.population === state.pop);
      return [el("p", { class: "note", text: `Exploratory, unadjusted comparisons from ${DATA.meta.tests} tests. Choose a cancer type above to narrow the list.` }),
        el("div", { class: "findings" }, found.map((f) => el("article", { class: "card finding" },
          el("div", { class: "card-head" }, el("h2", { text: f.title }), el("span", { class: "tag", text: f.population })),
          el("p", { text: f.text }),
          el("div", { class: "badges" }, el("span", { class: `badge${f.interval === "excludes" ? " strong" : ""}`, text: BADGES[f.interval] }),
            f.survives ? el("span", { class: "badge strong", text: "Holds after correction for many tests" }) : null),
          el("button", { type: "button", class: "link", text: "See the chart →", onclick: () => go({ tab: f.section, pop: f.population }, { scroll: true }) }))))];
    },
    diagnosis: () => [el("div", { class: "grid" }, breakdowns("diagnosis"))],
    treatment: () => [el("div", { class: "grid" }, breakdowns("treatment"), waitCard(), survivalCard())],
    surveillance: () => (state.pop === "ICC" ? [hccOnly("Surveillance fields")] : [el("div", { class: "grid" }, breakdowns("surveillance"))]),
    patients: () => [el("p", { class: "note", text: "Is the mix of patients comparable? Differences here can explain differences elsewhere." }), el("div", { class: "grid" }, breakdowns("patients"))],
    metrics: () => [metricsCard()],
    about: () => about(),
  };
  const hccOnly = (what) => el("div", { class: "card empty" }, el("h2", { text: `${what} are recorded for HCC only` }),
    el("p", {}, el("button", { type: "button", class: "button", text: "Show HCC", onclick: () => go({ pop: "HCC" }) })));

  function metricsCard() {
    const body = el("tbody");
    const search = el("input", { type: "search", class: "search", placeholder: "Search by name or ID, for example survival or M07", "aria-label": "Search metrics", value: state.search });
    const columns = [["id", "ID"], ["name", "Metric"], ["pre", "Before"], ["post", "During"], ["change", "Change (95% CI)"], ["p", "p"]];
    const sortValue = (m, key) => (key === "id" || key === "name" ? m[key] : key === "p" ? (m.p === null ? Infinity : m.p) : (m[key] ? m[key].value : -Infinity));
    const fill = () => {
      const words = state.search.trim().toLowerCase();
      const rows = DATA.metrics.filter((m) => m.population === state.pop && `${m.id} ${m.name} ${m.definition}`.toLowerCase().includes(words))
        .sort((a, b) => { const [x, y] = [sortValue(a, state.sort.key), sortValue(b, state.sort.key)]; return (x > y ? 1 : x < y ? -1 : 0) * state.sort.dir; });
      body.replaceChildren(...rows.flatMap((m) => {
        const plain = m.compares === "association" || m.compares === "test only" || m.compares === "hazard ratio";
        const value = (cell) => (plain ? "" : cell ? fmt(cell.value, m.unit) : m.hidden ? "hidden" : "");
        let change = m.hidden ? "hidden" : "";
        if (m.change && m.compares !== "test only") {
          change = `${m.change.value.toFixed(2)}${m.change.low === null ? "" : ` (${m.change.low.toFixed(2)} to ${m.change.high.toFixed(2)})`}`;
        }
        const toggle = () => { state.open = state.open === m.id ? null : m.id; fill(); };
        const row = el("tr", { class: "clickable", tabindex: "0", "aria-expanded": String(state.open === m.id), onclick: toggle,
          onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } } },
          el("td", { text: m.id }), el("td", { class: "text", text: m.name }), el("td", { text: value(m.pre) }), el("td", { text: value(m.post) }), el("td", { text: change }), el("td", { text: pText(m.p) }));
        if (state.open !== m.id) return [row];
        return [row, el("tr", { class: "detail" }, el("td", { colspan: "6", text: `${m.definition} Change column: ${m.compares}. Method: ${m.method}.${m.hidden ? ` Hidden: ${HIDDEN_WHY.toLowerCase()}.` : ""}` }))];
      }));
      if (!rows.length) body.replaceChildren(el("tr", {}, el("td", { colspan: "6", text: "No metric matches." })));
    };
    search.addEventListener("input", () => { state.search = search.value; fill(); });
    const head = el("tr", {}, columns.map(([key, label]) => el("th", { class: key === "name" ? "text" : null, "aria-sort": state.sort.key === key ? (state.sort.dir > 0 ? "ascending" : "descending") : null },
      el("button", { type: "button", text: `${label}${state.sort.key === key ? (state.sort.dir > 0 ? " ▲" : " ▼") : ""}`,
        onclick: () => { state.sort = { key, dir: state.sort.key === key ? -state.sort.dir : 1 }; render(false); } }))));
    fill();
    return card(`Every metric, ${NAMES[state.pop] === "All" ? "all cancer types together" : NAMES[state.pop]}`, { note: "Select a row for its definition and method. Column headings sort the table.", wide: true },
      el("div", { class: "controls" }, search), el("div", { class: "scroll" }, el("table", {}, el("thead", {}, head), body)));
  }

  function about() {
    const block = (title, lines) => card(title, {}, el("ul", {}, lines.map((line) => el("li", { text: line }))));
    return [el("div", { class: "grid" },
      block("What this is", [`${DATA.meta.records} newly diagnosed referrals to one regional team: the year before the pandemic against its first year.`,
        "A portfolio analysis of a published dataset. The interactive page holds aggregates only."]),
      block("How to read it", ["Choose a cancer type at the top. The Before and During switches show or hide a period in the charts.",
        "An interval that includes no change means the data cannot tell a rise from a fall.",
        "IDs such as M07 point to a definition in the repository's docs/lineage.md."]),
      block("Privacy", [`Counts from 1 to ${SMALL - 1} are hidden, and so are further counts that would reveal them.`,
        "No patient-level record is in this page.", "The published source rows are public; these rules limit casual disclosure and are not formal disclosure control."]),
      block("Limits", ["One centre and one baseline year, so existing trends are not measured.", "Referred patients only; people never referred are not seen.",
        "Pre-pandemic data were collected looking back, pandemic data as they happened.", "Nothing here shows that the pandemic caused a change. Not for clinical decisions."]))];
  }

  // ---------- page ----------
  function render(animate = true) {
    if (playing) { clearInterval(playing); playing = null; }
    hideTip();
    redraws.length = 0;
    renderToolbar();
    renderHeadline();
    panel.classList.toggle("enter", animate);
    panel.replaceChildren(...PANELS[state.tab]().flat().filter(Boolean));
    redraws.forEach((redraw) => redraw(animate));
  }

  document.getElementById("download").addEventListener("click", () => {
    const quote = (v) => `"${String(v === null || v === undefined ? "" : v).replace(/"/g, '""')}"`;
    const lines = [["metric_id", "metric", "population", "cohort", "value", "ci_low", "ci_high", "hidden"].join(",")];
    DATA.metrics.filter((m) => m.population === state.pop).forEach((m) => {
      [["Pre-pandemic", m.pre], ["Pandemic", m.post], ["Change", m.change]].forEach(([cohort, cell]) => {
        if (!cell && !m.hidden) return;
        lines.push([m.id, m.name, m.population, cohort, cell && cell.value, cell && cell.low, cell && cell.high, !cell].map(quote).join(","));
      });
    });
    const link = el("a", { href: URL.createObjectURL(new Blob([`${lines.join("\n")}\n`], { type: "text/csv" })), download: `liver_cancer_metrics_${NAMES[state.pop]}.csv` });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });

  const themeButton = document.getElementById("theme");
  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    themeButton.textContent = theme === "dark" ? "Light" : "Dark";
    themeButton.setAttribute("aria-label", `Switch to the ${theme === "dark" ? "light" : "dark"} theme`);
    try { localStorage.setItem("theme", theme); } catch (error) { /* storage may be blocked */ }
  }
  themeButton.addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));

  document.getElementById("tabs").addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const now = TABS.findIndex(([id]) => id === state.tab);
    const next = TABS[(now + (e.key === "ArrowRight" ? 1 : TABS.length - 1)) % TABS.length][0];
    go({ tab: next, open: null });
    document.getElementById(`tab-${next}`).focus();
  });

  let width = innerWidth, pending = null;
  addEventListener("resize", () => {
    clearTimeout(pending);
    pending = setTimeout(() => { if (innerWidth !== width) { width = innerWidth; redraws.forEach((redraw) => redraw(false)); } }, 150);
  });
  addEventListener("hashchange", () => { readHash(); render(); });
  addEventListener("scroll", hideTip, { passive: true });

  let saved = null;
  try { saved = localStorage.getItem("theme"); } catch (error) { /* storage may be blocked */ }
  setTheme(saved === "light" ? "light" : "dark");
  readHash();
  render();
})();
