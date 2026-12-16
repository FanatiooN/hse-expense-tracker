// Регулярные платежи: напоминание приходит накануне даты платежа.

import { api } from "../api.js";
import { categories, categoryOptions } from "../store.js";
import {
  confirmDialog,
  empty,
  fmtDate,
  formDialog,
  h,
  money,
  pager,
  PERIOD_LABEL,
  sectionHead,
  showError,
  toast,
  today,
} from "../ui.js";

export async function renderPayments(page) {
  const cats = await categories();
  const state = { page: 1, size: 15 };
  const box = h("div");

  page.append(
    sectionHead(
      "Регулярные платежи",
      "Подписки, аренда, связь. Накануне даты платежа придёт уведомление; после этого дата сдвинется на период.",
      h("button", { class: "btn primary", onclick: () => edit() }, "+ Новый платёж"),
    ),
    box,
  );

  async function load() {
    const data = await api.get("/regular-payments", { page: state.page, size: state.size });
    if (!data.items.length) {
      box.replaceChildren(empty("Регулярных платежей нет"));
      return;
    }
    box.replaceChildren(
      h(
        "div",
        { class: "table-wrap" },
        h(
          "table",
          { class: "ledger" },
          h(
            "thead",
            {},
            h("tr", {}, h("th", {}, "Следующий платёж"), h("th", {}, "Название"), h("th", {}, "Категория"), h("th", {}, "Период"), h("th", {}, "Статус"), h("th", { class: "num" }, "Сумма"), h("th", {})),
          ),
          h(
            "tbody",
            {},
            data.items.map((p) =>
              h(
                "tr",
                { class: p.is_active ? "expense" : "" },
                h("td", { class: "mono" }, fmtDate(p.next_date)),
                h("td", {}, p.title),
                h("td", {}, h("span", { class: "tag expense" }, p.category.name)),
                h("td", {}, PERIOD_LABEL[p.period]),
                h(
                  "td",
                  {},
                  h(
                    "button",
                    { class: `tag ${p.is_active ? "income" : ""}`, style: "cursor:pointer", title: "Переключить", onclick: () => toggle(p) },
                    p.is_active ? "● активен" : "○ на паузе",
                  ),
                ),
                h("td", { class: "num neg" }, money(p.amount)),
                h(
                  "td",
                  { class: "actions-cell" },
                  h("button", { class: "btn ghost small", onclick: () => edit(p) }, "Изменить"),
                  " ",
                  h("button", { class: "btn ghost small", onclick: () => remove(p) }, "Удалить"),
                ),
              ),
            ),
          ),
        ),
      ),
      pager(data, (n) => {
        state.page = n;
        load().catch(showError);
      }),
    );
  }

  function edit(p) {
    const fields = [
      { name: "title", label: "Название", value: p?.title, required: true, placeholder: "Интернет" },
      { name: "amount", label: "Сумма", type: "number", step: "0.01", min: "0.01", value: p?.amount, required: true },
      { name: "category_id", label: "Категория (только расходы)", type: "select", options: categoryOptions(cats, "expense"), value: p?.category.id },
      { name: "period", label: "Период", type: "select", options: Object.entries(PERIOD_LABEL), value: p?.period ?? "monthly" },
      { name: "next_date", label: "Дата платежа", type: "date", min: today(), value: p?.next_date ?? today(), required: true },
    ];
    formDialog(p ? "Изменить платёж" : "Новый регулярный платёж", fields, async (data) => {
      data.category_id = Number(data.category_id);
      if (p) {
        // дату отправляем, только если её поменяли: прошедшую дату API не примет
        if (data.next_date === p.next_date) delete data.next_date;
        await api.patch(`/regular-payments/${p.id}`, data);
        toast("Платёж обновлён, напоминание переставлено", "success");
      } else {
        await api.post("/regular-payments", data);
        toast("Платёж создан, напоминание запланировано", "success");
      }
      await load();
    });
  }

  async function toggle(p) {
    try {
      await api.patch(`/regular-payments/${p.id}`, { is_active: !p.is_active });
      toast(p.is_active ? "Напоминания приостановлены" : "Напоминания включены", "success");
      await load();
    } catch (err) {
      showError(err);
    }
  }

  async function remove(p) {
    if (!(await confirmDialog(`Удалить платёж «${p.title}»?`))) return;
    try {
      await api.del(`/regular-payments/${p.id}`);
      toast("Платёж удалён", "success");
      await load();
    } catch (err) {
      showError(err);
    }
  }

  // воркер после напоминания сдвигает дату платежа — перечитываем список
  const onNote = () => (page.isConnected ? load().catch(showError) : window.removeEventListener("notification", onNote));
  window.addEventListener("notification", onNote);

  await load();
}
