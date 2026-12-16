// Графики без внешних библиотек: рейтинг категорий и столбики по периодам.

import { h, money, pct } from "./ui.js";

const NS = "http://www.w3.org/2000/svg";
const compact = new Intl.NumberFormat("ru-RU", { notation: "compact", maximumFractionDigits: 1 });

function s(tag, attrs = {}, ...children) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  for (const child of children) el.append(child instanceof Node ? child : document.createTextNode(child));
  return el;
}

/**
 * Категории по убыванию суммы с долей от итога.
 * Вместо кольца — полосы: при десятке категорий их легче сравнивать.
 */
export function rank(items, kind, total, limit = 7) {
  let rows = items;
  if (items.length > limit) {
    const rest = items.slice(limit - 1);
    rows = [
      ...items.slice(0, limit - 1),
      {
        name: `Остальные (${rest.length})`,
        total: rest.reduce((sum, i) => sum + Number(i.total), 0),
        share: Math.round(rest.reduce((sum, i) => sum + Number(i.share), 0) * 10) / 10,
      },
    ];
  }
  return h(
    "div",
    {},
    h(
      "ul",
      { class: `rank ${kind}` },
      rows.map((item) =>
        h(
          "li",
          {},
          h("span", { class: "name", title: item.name }, item.name),
          h("span", { class: "num" }, money(item.total)),
          h("span", { class: "share num" }, pct(item.share)),
          h(
            "div",
            { class: "track", "aria-hidden": "true" },
            h("div", { class: "fill", style: `width:${Math.max(Number(item.share), 0.5)}%` }),
          ),
        ),
      ),
    ),
    h("div", { class: "rank-total" }, h("span", {}, "Итого"), h("span", { class: "num" }, money(total))),
  );
}

/**
 * Доходы и расходы по периодам. points: [{period_start, income, expense}]
 * SVG рисуется в реальную ширину панели, чтобы подписи не масштабировались.
 */
export function bars(points, labelOf, caption) {
  const scroll = h("div", { class: "chart-scroll" });
  let lastWidth = 0;
  const observer = new ResizeObserver(() => {
    // график убрали со страницы — наблюдать больше незачем
    if (lastWidth && !scroll.isConnected) return observer.disconnect();
    const width = Math.floor(scroll.clientWidth);
    if (width && width !== lastWidth) {
      lastWidth = width;
      scroll.replaceChildren(drawBars(points, labelOf, caption, width));
    }
  });
  observer.observe(scroll);
  return h(
    "div",
    {},
    scroll,
    h(
      "div",
      { class: "legend" },
      h("span", {}, h("i", { style: "background:var(--income)" }), "Доходы"),
      h("span", {}, h("i", { style: "background:var(--expense)" }), "Расходы"),
    ),
  );
}

function drawBars(points, labelOf, caption, available) {
  const height = 200;
  const max = niceMax(Math.max(1, ...points.flatMap((p) => [Number(p.income), Number(p.expense)])));
  // слева место под самую длинную подпись шкалы
  const pad = { top: 8, right: 4, bottom: 24, left: 14 + compact.format(max).length * 6.5 };
  // на каждый период не меньше 26px, иначе включается прокрутка
  const width = Math.max(available, pad.left + pad.right + points.length * 26);
  const slot = (width - pad.left - pad.right) / points.length;
  const plot = height - pad.top - pad.bottom;
  const y = (v) => pad.top + plot - (Number(v) / max) * plot;
  const barW = Math.max(4, Math.min(14, (slot - 8) / 2));
  // при узких столбцах подписываем не каждый период
  const every = Math.ceil(34 / slot);

  const svg = s("svg", { width, height, viewBox: `0 0 ${width} ${height}`, class: "bars", role: "img", "aria-label": caption });
  for (let i = 0; i <= 4; i++) {
    const value = (max * i) / 4;
    const yy = Math.round(y(value)) + 0.5;
    svg.append(
      s("line", { x1: pad.left, x2: width - pad.right, y1: yy, y2: yy, class: i === 0 ? "base-line" : "grid-line" }),
      s("text", { x: pad.left - 8, y: yy + 4, "text-anchor": "end", class: "scale" }, i === 0 ? "0" : compact.format(value)),
    );
  }
  points.forEach((p, i) => {
    const cx = pad.left + slot * i + slot / 2;
    const label = labelOf(p.period_start);
    for (const [key, x, cls, name] of [
      ["income", cx - barW - 1, "bar-income", "Доходы"],
      ["expense", cx + 1, "bar-expense", "Расходы"],
    ]) {
      const top = y(p[key]);
      const rect = s("rect", { x, y: top, width: barW, height: pad.top + plot - top, rx: 2, class: cls });
      rect.append(s("title", {}, `${label}. ${name}: ${money(p[key])}`));
      svg.append(rect);
    }
    if (i % every === 0) svg.append(s("text", { x: cx, y: height - 6, "text-anchor": "middle", class: "tick" }, label));
  });
  return svg;
}

// верхняя граница шкалы: 1, 2 или 5, умноженное на степень десяти
function niceMax(value) {
  const exp = 10 ** Math.floor(Math.log10(value));
  const step = [1, 2, 2.5, 5, 10].find((m) => m * exp >= value);
  return step * exp;
}
