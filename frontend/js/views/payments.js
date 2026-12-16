// Регулярные платежи: напоминание приходит накануне даты платежа.

import { api } from "../api.js";
import { categories, categoryOptions } from "../store.js";
import { confirmDialog, empty, fmtDate, formDialog, h, money, pageHead, pager, PERIOD_LABEL, showError, toast, today } from "../ui.js";

export async function renderPayments(page) {
  const cats = await categories();
  const state = { page: 1, size: 15 };
  const box = h("div");

  page.append(
    pageHead(
      "Регулярные платежи",
      "Подписки, аренда, связь. Накануне даты платежа придёт напоминание, после чего дата сдвинется на следующий период.",
      [h("button", { class: "btn primary", onclick: () => edit() }, "Новый платёж")],
    ),
    h("section", { class: "panel" }, box),
  );

  async function load() {
    const data = await api.get("/regular-payments", { page: state.page, size: state.size });
    if (!data.items.length && state.page > 1) {
      state.page -= 1;
      return load();
    }
    if (!data.items.length) {
      box.replaceChildren(empty("Регулярных платежей нет", "Добавьте платёж с датой «сегодня», чтобы увидеть напоминание через несколько секунд."));
      return;
    }
    box.replaceChildren(
      h(
        "div",
        { class: "table-scroll" },
        h(
          "table",
          { class: "data" },
          h(
            "thead",
            {},
            h(
              "tr",
              {},
              h("th", {}, "Платёж"),
              h("th", { class: "hide-md" }, "Периодичность"),
              h("th", { class: "hide-sm" }, "Следующая дата"),
              h("th", { class: "r" }, "Сумма"),
              h("th", { class: "hide-sm" }, "Напоминания"),
              h("th", {}, h("span", { class: "sr-only" }, "Действия")),
            ),
          ),
          h(
            "tbody",
            {},
            data.items.map((p) =>
              h(
                "tr",
                {},
                // на узком экране периодичность, а на телефоне ещё дата и переключатель — в этой же ячейке
                h(
                  "td",
                  { class: "clip" },
                  h("span", { title: p.title }, p.title),
                  h("span", { class: "sub" }, p.category.name),
                  h("span", { class: "sub show-md" }, PERIOD_LABEL[p.period]),
                  h("span", { class: "sub show-sm num" }, `след. ${fmtDate(p.next_date)}`),
                  h("span", { class: "show-sm", style: "margin-top:4px" }, reminderChip(p)),
                ),
                h("td", { class: "hide-md" }, PERIOD_LABEL[p.period]),
                h("td", { class: "num hide-sm" }, fmtDate(p.next_date)),
                h("td", { class: "r num amount" }, money(p.amount)),
                h("td", { class: "hide-sm" }, reminderChip(p)),
                h(
                  "td",
                  { class: "row-actions" },
                  h("button", { class: "btn quiet sm", onclick: () => edit(p), "aria-label": `Изменить «${p.title}»` }, "Изменить"),
                  h("button", { class: "btn quiet sm danger-text", onclick: () => remove(p), "aria-label": `Удалить «${p.title}»` }, "Удалить"),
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

  function reminderChip(p) {
    return h(
      "button",
      {
        class: `chip ${p.is_active ? "income" : ""}`,
        type: "button",
        "aria-pressed": String(p.is_active),
        title: p.is_active ? "Нажмите, чтобы приостановить" : "Нажмите, чтобы включить",
        onclick: () => toggle(p),
      },
      p.is_active ? "Включены" : "На паузе",
    );
  }

  function edit(p) {
    const fields = [
      { name: "title", label: "Название", value: p?.title, required: true, maxlength: 128, placeholder: "Например, интернет" },
      { name: "amount", label: "Сумма, ₽", type: "number", step: "0.01", min: "0.01", value: p?.amount, required: true, placeholder: "0,00" },
      { name: "category_id", label: "Категория", type: "select", options: categoryOptions(cats, "expense"), value: p?.category.id, hint: "Только категории расходов." },
      { name: "period", label: "Периодичность", type: "select", options: Object.entries(PERIOD_LABEL), value: p?.period ?? "monthly" },
      { name: "next_date", label: "Дата платежа", type: "date", min: today(), value: p?.next_date ?? today(), required: true },
    ];
    formDialog(
      p ? "Изменить платёж" : "Новый платёж",
      fields,
      async (data) => {
        data.category_id = Number(data.category_id);
        if (p) {
          // дату отправляем, только если её поменяли: прошедшую дату API не примет
          if (data.next_date === p.next_date) delete data.next_date;
          await api.patch(`/regular-payments/${p.id}`, data);
          toast("Платёж сохранён, напоминание переставлено");
        } else {
          await api.post("/regular-payments", data);
          toast("Платёж добавлен, напоминание запланировано");
        }
        await load();
      },
      p ? "Сохранить" : "Добавить",
    );
  }

  async function toggle(p) {
    try {
      await api.patch(`/regular-payments/${p.id}`, { is_active: !p.is_active });
      toast(p.is_active ? `Напоминания по «${p.title}» на паузе` : `Напоминания по «${p.title}» включены`);
      await load();
    } catch (err) {
      showError(err);
    }
  }

  async function remove(p) {
    if (!(await confirmDialog("Удалить платёж?", `«${p.title}» и его напоминания удалятся. Действие нельзя отменить.`))) return;
    try {
      await api.del(`/regular-payments/${p.id}`);
      toast("Платёж удалён");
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
