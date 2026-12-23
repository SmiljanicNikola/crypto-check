const REFRESH_MINUTES = 5;
const main = document.getElementById("main");
const updated = document.getElementById("updated");
const openRows = new Set();
let data = null;

// --- Small helpers -------------------------------------------------------

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function svg(tag, attributes = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

const direction = change => change > 0 ? "up" : change < 0 ? "down" : "flat";

function percent(change) {
  if (change === null) return "n/a";
  const arrow = { up: "▲ +", down: "▼ −", flat: "" }[direction(change)];
  return `${arrow}${Math.abs(change).toFixed(2)}%`;
}

const changeText = (change, extra = "") =>
  el("span", { className: `${direction(change)} ${extra}`, textContent: percent(change) });

function money(price, section) {
  if (!section.currency) return price.toLocaleString("en-US", { maximumFractionDigits: 0 });
  const digits = price < 1 ? { maximumSignificantDigits: 4, minimumSignificantDigits: 4 }
    : { minimumFractionDigits: section.title === "Crypto" ? 2 : 4,
        maximumFractionDigits: section.title === "Crypto" ? 2 : 4 };
  return price.toLocaleString("en-US", { style: "currency", currency: section.currency, ...digits });
}

const priceLabel = section => section.currency ? "Price" : "Value";

function shortDate(iso, options = {}) {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB",
    { day: "numeric", month: "short", timeZone: "UTC", ...options });
}

function latestLabel(section) {
  const latest = section.assets[0].history.at(-1).date;
  const today = new Date().toISOString().slice(0, 10);
  return latest === today ? "Today" : shortDate(latest, { weekday: "short" });
}

// A bar with a rounded tip, growing up or down from the zero line.
function bar(x, zero, width, height, change) {
  const h = Math.max(height, 1), r = Math.min(4, width / 2, h), s = change < 0 ? 1 : -1;
  const d = `M${x},${zero} v${s * (h - r)} q0,${s * r} ${r},${s * r} h${width - 2 * r} ` +
            `q${r},0 ${r},${-s * r} v${-s * (h - r)} z`;
  return svg("path", { d, class: `bar fill-${direction(change)}` });
}

// --- The page ------------------------------------------------------------

function headline(section) {
  const byChange = [...section.assets].sort((a, b) => b.day_change - a.day_change);
  const up = byChange.filter(a => a.day_change > 0).length;
  const down = byChange.filter(a => a.day_change < 0).length;
  const line = el("p", { className: "headline" }, `${latestLabel(section)}: ${up} up, ${down} down.`);
  const best = byChange[0], worst = byChange.at(-1);
  if (up) line.append(` Biggest rise: ${best.name} `, changeText(best.day_change), ".");
  if (down) line.append(` Biggest fall: ${worst.name} `, changeText(worst.day_change), ".");
  return line;
}

// Names anything that moved far more than it usually does in a day.
function unusualLine(section) {
  const unusual = section.assets.filter(a => a.unusual).sort((a, b) => b.times_normal - a.times_normal);
  if (!unusual.length) return el("p", { className: "muted", textContent: "No unusually big moves." });
  const names = unusual.map(a => `${a.name} (${a.times_normal}× its normal day)`);
  return el("p", {}, el("span", { className: "mark", textContent: "Unusually big move" }), ` ${names.join(", ")}`);
}

function weekStrip(asset, largest) {
  const days = asset.history.slice(-7), half = 13;
  const label = days.map(d => `${shortDate(d.date)} ${percent(d.change)}`).join(", ");
  const strip = svg("svg", { width: 70, height: half * 2, class: "strip", role: "img", "aria-label": label },
    svg("title", {}, label),
    svg("line", { x1: 0, x2: 70, y1: half, y2: half, stroke: "var(--axis)" }));
  days.forEach((day, i) => {
    strip.append(bar(i * 10 + 1, half, 8, Math.abs(day.change) / largest * (half - 1), day.change));
  });
  return strip;
}

function assetRow(asset, section, largest) {
  const open = openRows.has(asset.symbol);
  const button = el("button", { id: `row-${asset.symbol}` },
    asset.name, el("span", { className: "symbol", textContent: asset.symbol }));
  button.setAttribute("aria-expanded", open);
  const row = el("tr", { className: open ? "asset open" : "asset" },
    el("td", {}, button),
    el("td", { textContent: money(asset.price, section) }),
    el("td", {}, changeText(asset.day_change, asset.unusual ? "day mark" : "day")),
    el("td", {}, changeText(asset.week_change)),
    el("td", { className: "wide" }, changeText(asset.month_change)),
    el("td", { className: "wide" }, weekStrip(asset, largest)));
  row.onclick = () => {
    open ? openRows.delete(asset.symbol) : openRows.add(asset.symbol);
    render();
  };
  return row;
}

function detailRow(asset, section) {
  const { history, best_day: best, worst_day: worst } = asset;
  // Currencies have no weekend prices, so they show fewer than 30 days.
  const period = history.length < 30 ? `${history.length} trading days in the last 30` : "the last 30 days";
  const summary = el("p", {}, `Up on ${asset.up_days} of ${period}. Best: ${shortDate(best.date)} `,
    changeText(best.change), `. Worst: ${shortDate(worst.date)} `, changeText(worst.change), ".");
  if (asset.normal_change !== null) {
    const latest = asset.day_change ? `; the latest was ${asset.times_normal}× that` : "";
    summary.append(` A normal day is about ${asset.normal_change.toFixed(2)}% either way${latest}.`);
  }
  const chart = el("div", { className: "chart" });
  const rows = [...history].reverse().map(day => el("tr", {},
    el("td", { textContent: shortDate(day.date, { weekday: "short" }) }),
    el("td", { textContent: money(day.price, section) }),
    el("td", {}, changeText(day.change))));
  const table = el("details", {}, el("summary", { textContent: "Show every day as a table" }),
    el("div", { className: "days" }, el("table", {},
      el("thead", {}, el("tr", {}, ...["Day", priceLabel(section), "Change"].map(t => el("th", { textContent: t })))),
      el("tbody", {}, ...rows))));
  const cell = el("td", { colSpan: 6 }, summary, chart, table);
  new ResizeObserver(() => drawChart(chart, asset, section)).observe(chart);
  return el("tr", { className: "detail" }, cell);
}

function drawChart(box, asset, section) {
  const days = asset.history, width = box.clientWidth, height = 170;
  if (!width || box.dataset.width === String(width)) return;
  box.dataset.width = width;
  const left = 48, top = 8, bottom = height - 24;

  // Pick round numbers (1, 2 or 5 times a power of ten) for the axis.
  const high = Math.max(0, ...days.map(d => d.change)), low = Math.min(0, ...days.map(d => d.change));
  const rough = (high - low || 1) / 4, power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map(n => n * power).find(n => n >= rough);
  const first = Math.floor(low / step), last = Math.ceil(high / step);
  const y = value => top + (last * step - value) / ((last - first) * step) * (bottom - top);

  const label = `${asset.name}: daily change in percent over the last ${days.length} days with prices`;
  const chart = svg("svg", { width, height, role: "img", tabindex: 0, "aria-label": label });
  for (let i = first; i <= last; i++) {
    const text = (i * step).toFixed(Math.max(0, -Math.floor(Math.log10(step) + 1e-9)));
    chart.append(
      svg("line", { x1: left, x2: width, y1: y(i * step), y2: y(i * step), stroke: i ? "var(--grid)" : "var(--axis)" }),
      svg("text", { x: left - 8, y: y(i * step) + 4, "text-anchor": "end" }, `${text.replace("-", "−")}%`));
  }

  const slot = (width - left) / days.length, barWidth = Math.min(24, slot - 3);
  const tip = el("div", { className: "tip", hidden: true });
  const slots = days.map((day, i) => {
    const x = left + i * slot;
    const group = svg("g", { class: "slot" },
      svg("rect", { x, y: 0, width: slot, height: bottom, class: "hit" }),
      bar(x + (slot - barWidth) / 2, y(0), barWidth, Math.abs(y(day.change) - y(0)), day.change));
    group.onpointerenter = () => show(i);
    return group;
  });
  chart.append(...slots);
  for (const [i, anchor] of [[0, "start"], [Math.floor(days.length / 2), "middle"], [days.length - 1, "end"]]) {
    const x = left + (i + { start: 0, middle: .5, end: 1 }[anchor]) * slot;
    chart.append(svg("text", { x, y: height - 6, "text-anchor": anchor }, shortDate(days[i].date)));
  }

  let active = days.length - 1;
  function show(i) {
    slots[active].classList.remove("active");
    active = i;
    slots[i].classList.add("active");
    tip.replaceChildren(el("strong", {}, changeText(days[i].change)),
      `${shortDate(days[i].date, { weekday: "short" })}, ${money(days[i].price, section)}`);
    tip.hidden = false;
    const x = left + (i + .5) * slot;
    tip.style.left = `${x > width / 2 ? x - slot - tip.offsetWidth : x + slot}px`;
  }
  function hide() { tip.hidden = true; slots[active].classList.remove("active"); }
  chart.onpointerleave = hide;
  chart.onblur = hide;
  chart.onfocus = () => { if (chart.matches(":focus-visible")) show(active); };
  chart.onkeydown = event => {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!move) return;
    event.preventDefault();
    show(Math.min(days.length - 1, Math.max(0, active + move)));
  };
  box.replaceChildren(chart, tip);
}

function sectionCard(section) {
  const intro = el("div", { className: "intro" }, el("h2", { textContent: section.title }));
  const card = el("section", {}, intro);
  if (section.assets.length) intro.append(headline(section), unusualLine(section));
  intro.append(el("p", { className: "muted", textContent: section.note }));
  if (section.failed.length) {
    intro.append(el("p", { className: "error",
      textContent: `Couldn't load ${section.failed.join(", ")}. Check your connection, then press Refresh.` }));
  }
  if (!section.assets.length) return card;

  const largest = Math.max(.01, ...section.assets.flatMap(a => a.history.slice(-7).map(d => Math.abs(d.change))));
  const heads = ["Name", priceLabel(section), latestLabel(section), "7 days", "30 days", "Day by day"];
  const body = el("tbody");
  for (const asset of section.assets) {
    body.append(assetRow(asset, section, largest));
    if (openRows.has(asset.symbol)) body.append(detailRow(asset, section));
  }
  card.append(el("table", {},
    el("thead", {}, el("tr", {}, ...heads.map((text, i) =>
      el("th", { textContent: text, className: i > 3 ? "wide" : "" })))), body));
  return card;
}

function render() {
  const focused = document.activeElement?.id;
  main.replaceChildren(...data.sections.map(sectionCard));
  if (focused) document.getElementById(focused)?.focus();
}

async function load() {
  main.classList.add("loading");
  try {
    const response = await fetch("/api/markets");
    if (!response.ok) throw new Error(response.statusText);
    data = await response.json();
    render();
    const time = new Date(data.updated).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    updated.textContent = `Updated ${time}. Select a row to see its last 30 days.`;
  } catch (error) {
    console.error(error);
    updated.textContent = "Couldn't reach the Python program. Is it still running?";
  }
  main.classList.remove("loading");
}

document.getElementById("refresh").onclick = load;
setInterval(load, REFRESH_MINUTES * 60 * 1000);
load();
