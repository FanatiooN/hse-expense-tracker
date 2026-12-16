// Обзор: итоги за период, расходы по категориям, динамика, советы, последние записи.

import { api } from "../api.js";
import { bars, rank } from "../charts.js";
import { empty, fmtShortDate, h, money, monthBounds, pageHead, panel, pct, segmented, showError, signedMoney } from "../ui.js";

const MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];

const DYNAMICS = [
  { key: "month", label: "Полгода", from: () => monthBounds(-5)[0], labelOf: (d) => MONTHS[Number(d.slice(5, 7)) - 1] },
  { key: "week", label: "3 месяца", from: () => monthBounds(-2)[0], labelOf: (d) => `${d.slice(8, 10)}.${d.slice(5, 7)}` },
  { key: "day", label: "Месяц", from: () => monthBounds(0)[0], labelOf: (d) => String(Number(d.slice(8, 10))) },
];

const PRESETS = [
  ["0", "Этот месяц", () => monthBounds(0)],
  ["-1", "Прошлый", () => monthBounds(-1)],
  ["-2", "3 месяца", () => [monthBounds(-2)[0], monthBounds(0)[1]]],
];

const SEVERITY = {
  critical: ["expense", "Важно"],
  warning: ["warn", "Внимание"],
  info: ["", "Совет"],
};

export async function renderDashboard(page) {
  let [dateFrom, dateTo] = monthBounds(0);
  let kind = "expense";
  let dynamics = DYNAMICS[0];

  const metrics = h("div", { class: "metrics" });
  const structure = h("div");
  const dynamicsBox = h("div");
  const adviceSource = h("span", { class: "chip" }, "…");
  const adviceBox = h("div", {}, h("p", { class: "muted" }, "Считаю…"));
  const recent = h("div");

  const fromInput = h("input", { type: "date", value: dateFrom, "aria-label": "С даты", onchange: onDates });
  const toInput = h("input", { type: "date", value: dateTo, "aria-label": "По дату", onchange: onDates });
  const presets = segmented(
    PRESETS.map(([key, label]) => [key, label]),
    "0",
    (key) => {
      [fromInput.value, toInput.value] = PRESETS.find(([k]) => k === key)[2]();
      return apply();
    },
    "Период",
  );

  page.append(
    pageHead("Обзор", "Личные доходы и расходы. Общие траты групп — на странице группы.", [
      h("div", { class: "period" }, presets, fromInput, h("span", { class: "dash" }, "–"), toInput),
    ]),
    metrics,
    h(
      "div",
      { class: "cols" },
      panel(
        {
          title: "По категориям",
          extra: segmented(
            [
              ["expense", "Расходы"],
              ["income", "Доходы"],
            ],
            kind,
            (v) => {
              kind = v;
              return loadStructure();
            },
            "Тип",
          ),
        },
        structure,
      ),
      panel(
        {
          title: "Динамика",
          extra: segmented(
            DYNAMICS.map((d) => [d.key, d.label]),
            dynamics.key,
            (v) => {
              dynamics = DYNAMICS.find((d) => d.key === v);
              return loadDynamics();
            },
            "Шаг",
          ),
        },
        dynamicsBox,
      ),
    ),
    h(
      "div",
      { class: "cols" },
      panel({ title: "Советы на этот месяц", extra: adviceSource }, adviceBox),
      panel({ title: "Последние записи", extra: h("a", { href: "#/transactions" }, "Все транзакции"), body: false }, recent),
    ),
  );

  // при вводе с клавиатуры change приходит на каждую часть даты (месяц, день, год),
  // поэтому ждём паузу: иначе уходит запрос и ошибка на каждую промежуточную дату
  let datesTimer;
  function onDates() {
    for (const b of presets.children) b.setAttribute("aria-pressed", "false");
    clearTimeout(datesTimer);
    datesTimer = setTimeout(() => {
      if (fromInput.value && toInput.value) apply().catch(showError);
    }, 500);
  }

  function apply() {
    dateFrom = fromInput.value;
    dateTo = toInput.value;
    return Promise.all([loadSummary(), loadStructure()]);
  }

  async function loadSummary() {
    const s = await api.get("/analytics/summary", { date_from: dateFrom, date_to: dateTo });
    const balance = Number(s.balance);
    metrics.replaceChildren(
      metric("Баланс", (balance > 0 ? "+" : balance < 0 ? "−" : "") + money(Math.abs(balance)), balance < 0 ? "neg" : "", "доходы минус расходы"),
      metric("Доходы", money(s.income), "pos"),
      metric("Расходы", money(s.expense), "neg"),
      metric(
        "Норма сбережений",
        s.savings_rate === null ? "—" : pct(s.savings_rate),
        "",
        s.savings_rate === null ? "нет доходов за период" : "доля дохода, которая осталась",
      ),
    );
  }

  async function loadStructure() {
    const data = await api.get("/analytics/by-category", { kind, date_from: dateFrom, date_to: dateTo });
    structure.replaceChildren(
      data.items.length
        ? rank(data.items, kind, data.total)
        : empty(kind === "expense" ? "Расходов за период нет" : "Доходов за период нет", "Выберите другой период или добавьте запись."),
    );
  }

  async function loadDynamics() {
    const data = await api.get("/analytics/by-period", {
      period: dynamics.key,
      date_from: dynamics.from(),
      date_to: monthBounds(0)[1],
    });
    dynamicsBox.replaceChildren(
      data.items.length ? bars(data.items, dynamics.labelOf, `Доходы и расходы: ${dynamics.label.toLowerCase()}`) : empty("Пока нечего показать"),
    );
  }

  async function loadAdvice() {
    const data = await api.get("/analytics/recommendations");
    adviceSource.textContent = data.source === "llm" ? "LLM" : "по правилам";
    const items = [
      h(
        "ul",
        { class: "advice" },
        data.recommendations.map((r) => {
          const [cls, label] = SEVERITY[r.severity] ?? SEVERITY.info;
          return h("li", {}, h("span", { class: `chip ${cls}` }, label), h("div", {}, h("strong", {}, r.title), h("p", {}, r.message)));
        }),
      ),
    ];
    if (data.source === "llm" && data.advice_text) items.push(h("p", { class: "advice-llm" }, data.advice_text));
    adviceBox.replaceChildren(...items);
  }

  async function loadRecent() {
    const data = await api.get("/transactions", { size: 6 });
    recent.replaceChildren(
      data.items.length
        ? h(
            "ul",
            { class: "list" },
            data.items.map((t) =>
              h(
                "li",
                {},
                h("div", { class: "main" }, h("div", {}, t.title), h("div", { class: "sub" }, `${fmtShortDate(t.date)} · ${t.category.name}`)),
                h("span", { class: `num ${t.kind === "income" ? "pos" : ""}` }, signedMoney(t.amount, t.kind)),
              ),
            ),
          )
        : empty("Записей пока нет", "Добавьте первую в разделе «Транзакции»."),
    );
  }

  await Promise.all([loadSummary(), loadStructure(), loadDynamics(), loadRecent()]);
  // советы могут ждать ответа LLM — не задерживаем ими отрисовку
  loadAdvice().catch((err) => adviceBox.replaceChildren(h("p", { class: "form-error" }, err.message)));
}

function metric(label, value, cls = "", note = null) {
  return h(
    "div",
    { class: "metric" },
    h("div", { class: "metric-label" }, label),
    h("div", { class: `metric-value ${cls}`, title: value }, value),
    note && h("div", { class: "metric-note" }, note),
  );
}

export { metric };
