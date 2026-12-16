// Категории: системные только для чтения, свои — создание, переименование, удаление.

import { api } from "../api.js";
import { categories } from "../store.js";
import { confirmDialog, empty, formDialog, h, sectionHead, showError, toast } from "../ui.js";

export async function renderCategories(page) {
  const lists = h("div", { class: "grid cols-2" });

  page.append(
    sectionHead(
      "Категории",
      "Системные категории общие для всех. Свои можно переименовать или удалить, если они нигде не используются.",
      h("button", { class: "btn primary", onclick: () => create() }, "+ Своя категория"),
    ),
    lists,
  );

  async function load(force = false) {
    const all = await categories(force);
    lists.replaceChildren(column("Расходы", all.filter((c) => c.kind === "expense")), column("Доходы", all.filter((c) => c.kind === "income")));
  }

  function column(title, items) {
    return h(
      "section",
      { class: "card" },
      h("h3", {}, title),
      items.length
        ? h(
            "ul",
            { class: "members" },
            items.map((c) =>
              h(
                "li",
                {},
                h("span", {}, c.name, " ", c.is_system ? h("span", { class: "tag" }, "системная") : h("span", { class: `tag ${c.kind}` }, "своя")),
                c.is_system
                  ? null
                  : h(
                      "span",
                      {},
                      h("button", { class: "btn ghost small", onclick: () => rename(c) }, "Переименовать"),
                      " ",
                      h("button", { class: "btn ghost small", onclick: () => remove(c) }, "Удалить"),
                    ),
              ),
            ),
          )
        : empty("Нет категорий"),
    );
  }

  function create() {
    formDialog(
      "Новая категория",
      [
        { name: "name", label: "Название", required: true },
        { name: "kind", label: "Тип", type: "select", options: [["expense", "Расход"], ["income", "Доход"]] },
      ],
      async (data) => {
        await api.post("/categories", data);
        toast("Категория создана", "success");
        await load(true);
      },
    );
  }

  function rename(c) {
    formDialog("Переименовать категорию", [{ name: "name", label: "Название", value: c.name, required: true }], async (data) => {
      await api.patch(`/categories/${c.id}`, data);
      await load(true);
    });
  }

  async function remove(c) {
    if (!(await confirmDialog(`Удалить категорию «${c.name}»?`))) return;
    try {
      await api.del(`/categories/${c.id}`);
      toast("Категория удалена", "success");
      await load(true);
    } catch (err) {
      showError(err);
    }
  }

  await load();
}
