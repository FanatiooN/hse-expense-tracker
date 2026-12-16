// Простые SVG-диаграммы без внешних библиотек.

import { h, money } from "./ui.js";

const NS = "http://www.w3.org/2000/svg";

function s(tag, attrs = {}, ...children) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  for (const child of children) el.append(child instanceof Node ? child : document.createTextNode(child));
  return el;
}

// Палитра «чернил»: от тёмного к светлому, хорошо различима на бумажном фоне
export const PALETTE = ["#1f4d3a", "#b4532a", "#2f5d8a", "#c59a2e", "#7a3b5c", "#4f7f5f", "#8a6a4f", "#5b6770", "#a33b3b", "#6f8f2f"];

/** Кольцевая диаграмма долей. items: [{name, total, share}] */
export function donut(items, centerLabel) {
  const size = 220;
  const r = 84;
  const stroke = 30;
  const c = 2 * Math.PI * r;
  const svg = s("svg", { viewBox: `0 0 ${size} ${size}`, class: "donut", role: "img" });
  svg.append(s("circle", { cx: size / 2, cy: size / 2, r, fill: "none", stroke: "var(--rule)", "stroke-width": stroke }));

  let offset = 0;
  items.forEach((item, i) => {
    const length = (item.share / 100) * c;
    const arc = s("circle", {
      cx: size / 2,
      cy: size / 2,
      r,
      fill: "none",
      stroke: PALETTE[i % PALETTE.length],
      "stroke-width": stroke,
      "stroke-dasharray": `${Math.max(length - 1.5, 0)} ${c}`,
      "stroke-dashoffset": -offset,
      transform: `rotate(-90 ${size / 2} ${size / 2})`,
      class: "arc",
      style: `animation-delay:${i * 70}ms`,
    });
    arc.append(s("title", {}, `${item.name}: ${money(item.total)} (${item.share}%)`));
    svg.append(arc);
    offset += length;
  });
  svg.append(
    s("text", { x: size / 2, y: size / 2 - 4, "text-anchor": "middle", class: "donut-value" }, centerLabel[0]),
    s("text", { x: size / 2, y: size / 2 + 18, "text-anchor": "middle", class: "donut-caption" }, centerLabel[1]),
  );

  const legend = h(
    "ul",
    { class: "legend" },
    items.map((item, i) =>
      h(
        "li",
        {},
        h("span", { class: "swatch", style: `background:${PALETTE[i % PALETTE.length]}` }),
        h("span", { class: "legend-name" }, item.name),
        h("span", { class: "mono legend-value" }, `${item.share}%`),
      ),
    ),
  );
  return h("div", { class: "donut-wrap" }, svg, legend);
}

/** Столбики доходов и расходов по периодам. points: [{period_start, income, expense}] */
export function bars(points, labelOf) {
  const height = 200;
  const pad = { top: 12, bottom: 28, left: 8, right: 8 };
  const group = 46;
  const width = Math.max(320, pad.left + pad.right + points.length * group);
  const max = Math.max(1, ...points.flatMap((p) => [Number(p.income), Number(p.expense)]));
  const scale = (v) => (Number(v) / max) * (height - pad.top - pad.bottom);
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, class: "bars", preserveAspectRatio: "xMinYMid meet" });
  // мало столбиков — растягиваем на ширину карточки, много — прокрутка
  svg.style.width = points.length > 8 ? `${width}px` : "100%";

  for (let i = 1; i <= 3; i++) {
    const y = pad.top + ((height - pad.top - pad.bottom) * i) / 4;
    svg.append(s("line", { x1: 0, x2: width, y1: y, y2: y, class: "gridline" }));
  }
  points.forEach((p, i) => {
    const x = pad.left + i * group + 8;
    const base = height - pad.bottom;
    const inc = scale(p.income);
    const exp = scale(p.expense);
    const incBar = s("rect", { x, y: base - inc, width: 13, height: inc, class: "bar income", style: `animation-delay:${i * 40}ms` });
    incBar.append(s("title", {}, `Доходы: ${money(p.income)}`));
    const expBar = s("rect", { x: x + 15, y: base - exp, width: 13, height: exp, class: "bar expense", style: `animation-delay:${i * 40 + 20}ms` });
    expBar.append(s("title", {}, `Расходы: ${money(p.expense)}`));
    svg.append(incBar, expBar, s("text", { x: x + 14, y: height - 9, "text-anchor": "middle", class: "axis" }, labelOf(p.period_start)));
  });
  svg.append(s("line", { x1: 0, x2: width, y1: height - pad.bottom, y2: height - pad.bottom, class: "baseline" }));
  return h(
    "div",
    { class: "bars-wrap" },
    h("div", { class: "bars-scroll" }, svg),
    h(
      "div",
      { class: "legend inline" },
      h("span", {}, h("span", { class: "swatch income" }), "доходы"),
      h("span", {}, h("span", { class: "swatch expense" }), "расходы"),
    ),
  );
}
