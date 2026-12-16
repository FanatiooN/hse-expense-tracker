// Транзакции: фильтры, сортировка по столбцам, пагинация, CRUD и экспорт.

import { api, request } from "../api.js";
import { categories, categoryOptions, groups, store } from "../store.js";
import {
  confirmDialog,
  downloadResponse,
  empty,
  field,
  fmtDate,
  formDialog,
  h,
  pageHead,
  pager,
  showError,
  signedMoney,
  toast,
  today,
} from "../ui.js";

// столбец → [сортировка по возрастанию, по убыванию]; категория сортируется только по алфавиту
const SORTABLE = {
  date: ["date", "-date"],
  amount: ["amount", "-amount"],
  category: ["category", "category"],
};

/**
 * page — контейнер; presetGroupId — группа, если экран встроен в страницу группы;
 * onChange — что сделать после добавления, правки или удаления (на странице группы — пересчитать итоги).
 */
export async function renderTransactions(page, presetGroupId = null, onChange = null) {
  const embedded = presetGroupId !== null;
  const [cats, grps] = await Promise.all([categories(), groups()]);
  const state = { page: 1, size: 15, sort: "-date" };

  const filterFields = [
    {
      name: "group_id",
      label: "Чьи записи",
      type: "select",
      options: [["", "Личные"], ...grps.map((g) => [g.id, `Группа «${g.name}»`])],
      value: presetGroupId ?? "",
    },
    { name: "kind", label: "Тип", type: "select", options: [["", "Все"], ["expense", "Расходы"], ["income", "Доходы"]] },
    { name: "category_id", label: "Категория", type: "select", options: [["", "Все"], ...categoryOptions(cats)] },
    { name: "date_from", label: "С даты", type: "date" },
    { name: "date_to", label: "По дату", type: "date" },
    { name: "min_amount", label: "Сумма от", type: "number", step: "0.01", min: "0", placeholder: "0,00" },
    { name: "max_amount", label: "Сумма до", type: "number", step: "0.01", min: "0", placeholder: "без ограничения" },
  ];
  // на странице группы список уже отфильтрован по ней
  const shownFields = embedded ? filterFields.slice(1) : filterFields;

  const filters = h(
    "form",
    { class: "filters", "aria-label": "Фильтры" },
    shownFields.map(field),
    h(
      "div",
      { class: "actions" },
      h("button", { class: "btn quiet sm", type: "reset" }, "Сбросить"),
      h("button", { class: "btn sm", type: "submit" }, "Применить"),
    ),
  );
  filters.addEventListener("submit", (e) => {
    e.preventDefault();
    state.page = 1;
    load().catch(showError);
  });
  filters.addEventListener("reset", () =>
    setTimeout(() => {
      fillCategories();
      state.page = 1;
      load().catch(showError);
    }),
  );

  // в списке категорий — только подходящие к выбранному типу, иначе фильтр вернёт пустоту
  const categorySelect = filters.elements.category_id;
  function fillCategories() {
    const kind = filters.elements.kind.value;
    const current = categorySelect.value;
    const opts = categoryOptions(cats, kind || undefined);
    categorySelect.replaceChildren(
      h("option", { value: "" }, "Все"),
      ...opts.map((o) =>
        o.group
          ? h("optgroup", { label: o.group }, o.options.map(([v, l]) => h("option", { value: v }, l)))
          : h("option", { value: o[0] }, o[1]),
      ),
    );
    // выбранная категория осталась в списке — сохраняем выбор, иначе «Все»
    categorySelect.value = [...categorySelect.options].some((o) => o.value === current) ? current : "";
  }
  filters.elements.kind.addEventListener("change", fillCategories);

  const authorLogin = (userId) => grps.flatMap((g) => g.members).find((m) => m.user_id === userId)?.login ?? `id ${userId}`;
  const groupName = (id) => grps.find((g) => g.id === id)?.name ?? `#${id}`;

  const exportButtons = [
    h("button", { class: "btn", type: "button", onclick: () => exportAs("csv") }, "Экспорт CSV"),
    h("button", { class: "btn", type: "button", onclick: () => exportAs("xlsx") }, "Экспорт Excel"),
  ];
  const addButton = h("button", { class: "btn primary", onclick: () => editDialog() }, "Добавить запись");

  const tableBox = h("div");
  page.append(
    embedded
      ? h("div", { class: "section-head" }, h("h2", {}, "Общие записи"), h("div", { class: "actions" }, exportButtons, addButton))
      : pageHead("Транзакции", "Доход это или расход, определяет категория записи.", [exportButtons, addButton]),
    h("section", { class: "panel" }, filters, tableBox),
  );

  function params() {
    const data = Object.fromEntries(new FormData(filters));
    if (embedded) data.group_id = presetGroupId;
    return { ...data, sort: state.sort, page: state.page, size: state.size };
  }

  function sortHeader(key, label, cls = "") {
    const [asc, desc] = SORTABLE[key];
    const active = state.sort === asc || state.sort === desc;
    const isDesc = state.sort.startsWith("-");
    return h(
      "th",
      { class: cls, "aria-sort": active ? (isDesc ? "descending" : "ascending") : null },
      h(
        "button",
        {
          class: "sort-btn",
          type: "button",
          onclick: () => {
            state.sort = active && state.sort === desc ? asc : active ? desc : key === "category" ? asc : desc;
            state.page = 1;
            load().catch(showError);
          },
        },
        label,
        h("span", { class: "arrow", "aria-hidden": "true" }, active ? (isDesc ? "↓" : "↑") : ""),
      ),
    );
  }

  async function load() {
    const data = await api.get("/transactions", params());
    // удалили последнюю запись на странице — показываем предыдущую, а не пустоту
    if (!data.items.length && state.page > 1) {
      state.page -= 1;
      return load();
    }
    if (!data.items.length) {
      tableBox.replaceChildren(empty("Ничего не найдено", "Измените фильтры или добавьте запись."));
      return;
    }
    tableBox.replaceChildren(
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
              sortHeader("date", "Дата", "hide-sm"),
              h("th", {}, "Описание"),
              sortHeader("category", "Категория", "hide-md"),
              embedded ? h("th", { class: "hide-sm" }, "Автор") : h("th", { class: "hide-sm" }, "Чья"),
              sortHeader("amount", "Сумма", "r"),
              h("th", {}, h("span", { class: "sr-only" }, "Действия")),
            ),
          ),
          h(
            "tbody",
            {},
            data.items.map((t) => {
              const mine = t.user_id === store.me.id;
              return h(
                "tr",
                {},
                h("td", { class: "num muted hide-sm" }, fmtDate(t.date)),
                // на узком экране столбец категории скрыт, а на телефоне ещё и дата — они идут строкой под описанием
                h(
                  "td",
                  { class: "clip", title: t.title },
                  t.title,
                  h("span", { class: "sub show-md" }, h("span", { class: "show-sm-inline" }, `${fmtDate(t.date)} · `), t.category.name),
                ),
                h("td", { class: "hide-md" }, h("span", { class: `chip ${t.kind === "income" ? "income" : ""}` }, t.category.name)),
                h(
                  "td",
                  { class: "muted hide-sm" },
                  embedded ? (mine ? "вы" : `@${authorLogin(t.user_id)}`) : t.group_id ? groupName(t.group_id) : "личная",
                ),
                h("td", { class: `r num amount ${t.kind === "income" ? "pos" : ""}` }, signedMoney(t.amount, t.kind)),
                h(
                  "td",
                  { class: "row-actions" },
                  mine
                    ? [
                        h("button", { class: "btn quiet sm", onclick: () => editDialog(t), "aria-label": `Изменить «${t.title}»` }, "Изменить"),
                        h("button", { class: "btn quiet sm danger-text", onclick: () => remove(t), "aria-label": `Удалить «${t.title}»` }, "Удалить"),
                      ]
                    : h("span", { class: "small muted", title: "Изменять запись может только её автор" }, "только автор"),
                ),
              );
            }),
          ),
        ),
      ),
      pager(data, (p) => {
        state.page = p;
        load().catch(showError);
      }),
    );
  }

  function editDialog(t) {
    const fields = [
      { name: "title", label: "Описание", value: t?.title, required: true, maxlength: 128, placeholder: "Например, продукты на неделю" },
      { name: "amount", label: "Сумма, ₽", type: "number", step: "0.01", min: "0.01", value: t?.amount, required: true, placeholder: "0,00" },
      { name: "date", label: "Дата", type: "date", value: t?.date ?? today(), required: true },
      { name: "category_id", label: "Категория", type: "select", options: categoryOptions(cats), value: t?.category.id, required: true },
    ];
    if (!t && !embedded) {
      fields.push({
        name: "group_id",
        label: "Чья запись",
        type: "select",
        options: [["", "Личная"], ...grps.map((g) => [g.id, `Общая, группа «${g.name}»`])],
        value: new FormData(filters).get("group_id") || "",
      });
    }
    formDialog(t ? "Изменить запись" : "Новая запись", fields, async (data) => {
      data.category_id = Number(data.category_id);
      if (t) {
        await api.patch(`/transactions/${t.id}`, data);
        toast("Запись сохранена");
      } else {
        data.group_id = embedded ? presetGroupId : data.group_id ? Number(data.group_id) : null;
        const created = await api.post("/transactions", data);
        toast(`Добавлено: ${created.title}, ${signedMoney(created.amount, created.kind)}`);
      }
      await changed();
    }, t ? "Сохранить" : "Добавить");
  }

  async function remove(t) {
    const ok = await confirmDialog("Удалить запись?", `«${t.title}» на ${signedMoney(t.amount, t.kind)}. Действие нельзя отменить.`);
    if (!ok) return;
    try {
      await api.del(`/transactions/${t.id}`);
      toast("Запись удалена");
      await changed();
    } catch (err) {
      showError(err);
    }
  }

  // после изменений обновляем список, а на странице группы — ещё и итоги сверху
  async function changed() {
    if (onChange) onChange();
    else await load();
  }

  async function exportAs(format) {
    try {
      const { page: _p, size: _s, sort: _o, ...rest } = params();
      const response = await request("/transactions/export", { params: { ...rest, format }, raw: true });
      await downloadResponse(response, `transactions.${format}`);
    } catch (err) {
      showError(err);
    }
  }

  await load();
}
