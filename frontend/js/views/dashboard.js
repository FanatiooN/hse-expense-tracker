// Обзор: метрики за период, структура расходов, динамика, рекомендации.

import { api } from "../api.js";
import { bars, donut } from "../charts.js";
import { empty, fmtDate, h, money, monthBounds, sectionHead, showError, signedMoney } from "../ui.js";

const MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];

const DYNAMICS = [
  { key: "month", label: "6 месяцев", from: () => monthBounds(-5)[0], label_of: (d) => MONTHS[Number(d.slice(5, 7)) - 1] },
  { key: "week", label: "3 месяца", from: () => monthBounds(-2)[0], label_of: (d) => `${d.slice(8, 10)}.${d.slice(5, 7)}` },
  { key: "day", label: "Месяц", from: () => monthBounds(0)[0], label_of: (d) => d.slice(8, 10) },
];

export async function renderDashboard(page) {
  let [dateFrom, dateTo] = monthBounds(0);
  let kind = "expense";
  let dynamics = DYNAMICS[0];

  const metrics = h("div", { class: "metrics" });
  const structure = h("div");
  const dynamicsBox = h("div");
  const adviceBox = h("div", { class: "advice" }, h("p", { class: "muted" }, "Считаю…"));
  const recent = h("div");

  const fromInput = h("input", { type: "date", value: dateFrom });
  const toInput = h("input", { type: "date", value: dateTo });
  const quick = (label, offset) =>
    h(
      "button",
      {
        class: "btn ghost small",
        onclick: () => {
          [fromInput.value, toInput.value] = monthBounds(offset);
          apply();
        },
      },
      label,
    );

  const kindTabs = tabs(
    [
      ["expense", "Расходы"],
      ["income", "Доходы"],
    ],
    kind,
    (v) => {
      kind = v;
      loadStructure();
    },
  );
  const dynTabs = tabs(
    DYNAMICS.map((d) => [d.key, d.label]),
    dynamics.key,
    (v) => {
      dynamics = DYNAMICS.find((d) => d.key === v);
      loadDynamics();
    },
  );

  page.append(
    sectionHead(
      "Обзор",
      "Личные доходы и расходы. Общие траты групп — на странице группы.",
      h(
        "div",
        { class: "period-bar" },
        h("label", { class: "field" }, h("span", {}, "С"), fromInput),
        h("label", { class: "field" }, h("span", {}, "По"), toInput),
        h("button", { class: "btn primary small", onclick: apply }, "Показать"),
        quick("Этот месяц", 0),
        quick("Прошлый", -1),
      ),
    ),
    metrics,
    h(
      "div",
      { class: "grid cols-3" },
      h("section", { class: "card" }, h("div", { class: "card-head" }, h("h3", {}, "Структура"), kindTabs), structure),
      h("section", { class: "card" }, h("div", { class: "card-head" }, h("h3", {}, "Динамика"), dynTabs), dynamicsBox),
    ),
    h(
      "div",
      { class: "grid cols-2" },
      h(
        "section",
        { class: "card" },
        h("div", { class: "card-head" }, h("h3", {}, "Советы на этот месяц"), h("span", { class: "tag", id: "advice-source" }, "…")),
        adviceBox,
      ),
      h(
        "section",
        { class: "card" },
        h("div", { class: "card-head" }, h("h3", {}, "Последние записи"), h("a", { href: "#/transactions" }, "все →")),
        recent,
      ),
    ),
  );

  function apply() {
    dateFrom = fromInput.value;
    dateTo = toInput.value;
    Promise.all([loadSummary(), loadStructure()]).catch(showError);
  }

  async function loadSummary() {
    const s = await api.get("/analytics/summary", { date_from: dateFrom, date_to: dateTo });
    const balanceClass = Number(s.balance) < 0 ? "neg" : "pos";
    metrics.replaceChildren(
      metric("Доходы", money(s.income), "pos"),
      metric("Расходы", money(s.expense), "neg"),
      metric("Баланс", money(s.balance), balanceClass),
      metric("Сбережения", s.savings_rate === null ? "—" : `${s.savings_rate}%`, s.savings_rate !== null && s.savings_rate < 10 ? "neg" : ""),
    );
  }

  async function loadStructure() {
    const data = await api.get("/analytics/by-category", { kind, date_from: dateFrom, date_to: dateTo });
    structure.replaceChildren(
      data.items.length
        ? donut(data.items, [money(data.total), kind === "expense" ? "расходы" : "доходы"])
        : empty("За период нет записей"),
    );
  }

  async function loadDynamics() {
    const data = await api.get("/analytics/by-period", {
      period: dynamics.key,
      date_from: dynamics.from(),
      date_to: monthBounds(0)[1],
    });
    dynamicsBox.replaceChildren(data.items.length ? bars(data.items, dynamics.label_of) : empty("Пока нечего показать"));
  }

  async function loadAdvice() {
    const data = await api.get("/analytics/recommendations");
    page.querySelector("#advice-source").textContent = data.source === "llm" ? "LLM" : "правила";
    const items = data.recommendations.map((r) =>
      h("div", { class: `advice-item ${r.severity}` }, h("div", {}, h("strong", {}, r.title), h("p", {}, r.message))),
    );
    if (data.source === "llm") items.push(h("p", { class: "advice-text" }, data.advice_text));
    adviceBox.replaceChildren(...items);
  }

  async function loadRecent() {
    const data = await api.get("/transactions", { size: 6 });
    recent.replaceChildren(
      data.items.length
        ? h(
            "div",
            { class: "bars-scroll" },
            h(
            "table",
            { class: "ledger" },
            h(
              "tbody",
              {},
              data.items.map((t) =>
                h(
                  "tr",
                  { class: t.kind },
                  h("td", { class: "mono muted" }, fmtDate(t.date)),
                  h("td", {}, t.title, h("br"), h("small", { class: "muted" }, t.category.name)),
                  h("td", { class: `num ${t.kind === "income" ? "pos" : "neg"}` }, signedMoney(t.amount, t.kind)),
                ),
              ),
            ),
            ),
          )
        : empty("Записей пока нет — добавьте первую на странице «Транзакции»"),
    );
  }

  await Promise.all([loadSummary(), loadStructure(), loadDynamics(), loadRecent()]);
  // советы могут ждать ответа LLM — не задерживаем ими отрисовку
  loadAdvice().catch((err) => adviceBox.replaceChildren(h("p", { class: "form-error" }, err.message)));
}

function metric(label, value, cls = "") {
  return h("div", { class: "metric" }, h("div", { class: "metric-label" }, label), h("div", { class: `metric-value ${cls}` }, value));
}

export function tabs(options, current, onChange) {
  const box = h("div", { class: "tabs", role: "tablist" });
  for (const [value, label] of options) {
    box.append(
      h(
        "button",
        {
          type: "button",
          class: value === current ? "on" : "",
          onclick: (e) => {
            box.querySelectorAll("button").forEach((b) => b.classList.remove("on"));
            e.currentTarget.classList.add("on");
            Promise.resolve(onChange(value)).catch(showError);
          },
        },
        label,
      ),
    );
  }
  return box;
}
