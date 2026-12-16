// Категории: системные только для чтения, свои — создание, переименование, удаление.

import { api } from "../api.js";
import { categories } from "../store.js";
import { confirmDialog, empty, formDialog, h, pageHead, panel, showError, toast } from "../ui.js";

export async function renderCategories(page) {
  const lists = h("div", { class: "cols" });

  page.append(
    pageHead(
      "Категории",
      "Системные категории есть у всех. Свои можно переименовать, а удалить — пока они не используются в записях.",
      [h("button", { class: "btn primary", onclick: create }, "Новая категория")],
    ),
    lists,
  );

  async function load(force = false) {
    const all = await categories(force);
    lists.replaceChildren(column("Расходы", all.filter((c) => c.kind === "expense")), column("Доходы", all.filter((c) => c.kind === "income")));
  }

  function column(title, items) {
    // свои категории — сверху, их чаще ищут
    const sorted = [...items].sort((a, b) => a.is_system - b.is_system || a.name.localeCompare(b.name, "ru"));
    return panel(
      { title, count: items.length, body: false },
      sorted.length
        ? h(
            "ul",
            { class: "list" },
            sorted.map((c) =>
              h(
                "li",
                {},
                h("div", { class: "main" }, h("div", {}, c.name), h("div", { class: "sub" }, c.is_system ? "системная" : "своя")),
                c.is_system
                  ? null
                  : h(
                      "div",
                      { class: "side" },
                      h("button", { class: "btn quiet sm", onclick: () => rename(c), "aria-label": `Переименовать «${c.name}»` }, "Переименовать"),
                      h("button", { class: "btn quiet sm danger-text", onclick: () => remove(c), "aria-label": `Удалить «${c.name}»` }, "Удалить"),
                    ),
              ),
            ),
          )
        : empty("Категорий нет"),
    );
  }

  function create() {
    formDialog(
      "Новая категория",
      [
        { name: "name", label: "Название", required: true, maxlength: 64, placeholder: "Например, хобби" },
        { name: "kind", label: "Тип", type: "select", options: [["expense", "Расход"], ["income", "Доход"]] },
      ],
      async (data) => {
        await api.post("/categories", data);
        toast(`Категория «${data.name}» создана`);
        await load(true);
      },
      "Создать",
    );
  }

  function rename(c) {
    formDialog("Переименовать категорию", [{ name: "name", label: "Название", value: c.name, required: true, maxlength: 64 }], async (data) => {
      await api.patch(`/categories/${c.id}`, data);
      toast("Категория переименована");
      await load(true);
    });
  }

  async function remove(c) {
    if (!(await confirmDialog("Удалить категорию?", `«${c.name}» исчезнет из списка. Действие нельзя отменить.`))) return;
    try {
      await api.del(`/categories/${c.id}`);
      toast("Категория удалена");
      await load(true);
    } catch (err) {
      showError(err);
    }
  }

  await load();
}
