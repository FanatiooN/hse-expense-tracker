// Транзакции: фильтры, сортировка, пагинация, CRUD и экспорт.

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
  KIND_LABEL,
  pager,
  sectionHead,
  showError,
  signedMoney,
  toast,
  today,
} from "../ui.js";

const SORTS = [
  ["-date", "Сначала новые"],
  ["date", "Сначала старые"],
  ["-amount", "Сначала крупные"],
  ["amount", "Сначала мелкие"],
  ["category", "По категории"],
];

export async function renderTransactions(page, presetGroupId) {
  const [cats, grps] = await Promise.all([categories(), groups()]);
  const state = { page: 1, size: 15 };

  const filterFields = [
    { name: "group_id", label: "Книга", type: "select", options: [["", "Личные"], ...grps.map((g) => [g.id, `Группа «${g.name}»`])], value: presetGroupId ?? "" },
    { name: "kind", label: "Тип", type: "select", options: [["", "Все"], ["expense", "Расходы"], ["income", "Доходы"]] },
    { name: "category_id", label: "Категория", type: "select", options: [["", "Все"], ...categoryOptions(cats)] },
    { name: "date_from", label: "С даты", type: "date" },
    { name: "date_to", label: "По дату", type: "date" },
    { name: "min_amount", label: "Сумма от", type: "number", step: "0.01", min: "0" },
    { name: "max_amount", label: "Сумма до", type: "number", step: "0.01", min: "0" },
    { name: "sort", label: "Сортировка", type: "select", options: SORTS, value: "-date" },
  ];

  const filters = h(
    "form",
    { class: "card filters" },
    filterFields.map(field),
    h(
      "div",
      { class: "actions" },
      h("button", { class: "btn primary small", type: "submit" }, "Применить"),
      h("button", { class: "btn ghost small", type: "reset" }, "Сбросить"),
      h("span", { style: "flex:1" }),
      h("button", { class: "btn ghost small", type: "button", onclick: () => exportAs("csv") }, "⇩ CSV"),
      h("button", { class: "btn ghost small", type: "button", onclick: () => exportAs("xlsx") }, "⇩ Excel"),
    ),
  );
  filters.addEventListener("submit", (e) => {
    e.preventDefault();
    state.page = 1;
    load().catch(showError);
  });
  filters.addEventListener("reset", () =>
    setTimeout(() => {
      state.page = 1;
      load().catch(showError);
    }),
  );

  const authorLogin = (userId) =>
    grps.flatMap((g) => g.members).find((m) => m.user_id === userId)?.login ?? `id ${userId}`;

  const tableBox = h("div");
  page.append(
    sectionHead(
      "Транзакции",
      "Тип записи (доход или расход) задаётся категорией.",
      h("button", { class: "btn primary", onclick: () => editDialog() }, "+ Новая запись"),
    ),
    filters,
    tableBox,
  );

  function params() {
    const data = Object.fromEntries(new FormData(filters));
    return { ...data, page: state.page, size: state.size };
  }

  async function load() {
    const data = await api.get("/transactions", params());
    const groupName = (id) => grps.find((g) => g.id === id)?.name;
    if (!data.items.length) {
      tableBox.replaceChildren(empty("Ничего не найдено"));
      return;
    }
    tableBox.replaceChildren(
      h(
        "div",
        { class: "table-wrap" },
        h(
          "table",
          { class: "ledger" },
          h(
            "thead",
            {},
            h("tr", {}, h("th", {}, "Дата"), h("th", {}, "Описание"), h("th", {}, "Категория"), h("th", {}, "Книга"), h("th", { class: "num" }, "Сумма"), h("th", {})),
          ),
          h(
            "tbody",
            {},
            data.items.map((t, i) =>
              h(
                "tr",
                { class: t.kind, style: `animation-delay:${i * 18}ms` },
                h("td", { class: "mono" }, fmtDate(t.date)),
                h("td", {}, t.title),
                h("td", {}, h("span", { class: `tag ${t.kind}` }, t.category.name)),
                h("td", {}, t.group_id ? h("span", { class: "tag gold" }, groupName(t.group_id) || `#${t.group_id}`) : h("span", { class: "muted" }, "личная")),
                h("td", { class: `num ${t.kind === "income" ? "pos" : "neg"}` }, signedMoney(t.amount, t.kind)),
                h(
                  "td",
                  { class: "actions-cell" },
                  t.user_id === store.me.id
                    ? [
                        h("button", { class: "btn ghost small", onclick: () => editDialog(t) }, "Изменить"),
                        " ",
                        h("button", { class: "btn ghost small", onclick: () => remove(t) }, "Удалить"),
                      ]
                    : h("span", { class: "muted mono", title: "Изменять запись может только автор" }, `@${authorLogin(t.user_id)}`),
                ),
              ),
            ),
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
      { name: "title", label: "Описание", value: t?.title, required: true },
      { name: "amount", label: "Сумма", type: "number", step: "0.01", min: "0.01", value: t?.amount, required: true },
      { name: "date", label: "Дата", type: "date", value: t?.date ?? today(), required: true },
      { name: "category_id", label: "Категория", type: "select", options: categoryOptions(cats), value: t?.category.id, required: true },
    ];
    if (!t) {
      fields.push({
        name: "group_id",
        label: "Книга",
        type: "select",
        options: [["", "Личная запись"], ...grps.map((g) => [g.id, `Общая: «${g.name}»`])],
        value: new FormData(filters).get("group_id") || "",
      });
    }
    formDialog(t ? "Изменить запись" : "Новая запись", fields, async (data) => {
      data.category_id = Number(data.category_id);
      if (t) {
        await api.patch(`/transactions/${t.id}`, data);
        toast("Запись обновлена", "success");
      } else {
        data.group_id = data.group_id ? Number(data.group_id) : null;
        const created = await api.post("/transactions", data);
        toast(`${KIND_LABEL[created.kind]} ${signedMoney(created.amount, created.kind)} добавлен`, "success");
      }
      await load();
    });
  }

  async function remove(t) {
    if (!(await confirmDialog(`Удалить запись «${t.title}» на ${signedMoney(t.amount, t.kind)}?`))) return;
    try {
      await api.del(`/transactions/${t.id}`);
      toast("Запись удалена", "success");
      await load();
    } catch (err) {
      showError(err);
    }
  }

  async function exportAs(format) {
    try {
      const { page: _p, size: _s, ...rest } = params();
      const response = await request("/transactions/export", { params: { ...rest, format }, raw: true });
      await downloadResponse(response, `transactions.${format}`);
    } catch (err) {
      showError(err);
    }
  }

  await load();
}
