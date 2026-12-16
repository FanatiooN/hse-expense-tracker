// Группы: список, участники, общие транзакции и аналитика группы.

import { api } from "../api.js";
import { bars, rank } from "../charts.js";
import { groups, store } from "../store.js";
import { confirmDialog, empty, fmtDate, formDialog, h, money, monthBounds, pageHead, panel, plural, showError, toast } from "../ui.js";
import { metric } from "./dashboard.js";
import { renderTransactions } from "./transactions.js";

const MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];

export async function renderGroups(page) {
  const list = await groups(true);
  page.append(
    pageHead("Группы", "Общий бюджет: записи группы видят и добавляют все её участники.", [
      h(
        "button",
        {
          class: "btn primary",
          onclick: () =>
            formDialog(
              "Новая группа",
              [{ name: "name", label: "Название", required: true, maxlength: 64, placeholder: "Например, семья" }],
              async (data) => {
                const g = await api.post("/groups", data);
                store.groups = null;
                location.hash = `#/groups/${g.id}`;
              },
              "Создать",
            ),
        },
        "Новая группа",
      ),
    ]),
    list.length
      ? h(
          "div",
          { class: "group-grid" },
          list.map((g) =>
            h(
              "a",
              { class: "panel group-tile", href: `#/groups/${g.id}` },
              h("span", { class: "name" }, g.name),
              h(
                "span",
                { class: "sub" },
                `${g.members.length} ${plural(g.members.length, "участник", "участника", "участников")} · ${role(g) === "owner" ? "вы владелец" : "вы участник"}`,
              ),
            ),
          ),
        )
      : h("section", { class: "panel" }, empty("Вы пока не в группе", "Создайте группу и добавьте участников по логину.")),
  );
}

export async function renderGroup(page, idText) {
  const id = Number(idText);
  const [from, to] = monthBounds(0);
  const [group, half, month] = await Promise.all([
    api.get(`/groups/${id}`),
    api.get(`/groups/${id}/analytics`, { date_from: monthBounds(-5)[0], date_to: to }),
    api.get(`/groups/${id}/analytics`, { date_from: from, date_to: to }),
  ]);
  const isOwner = role(group) === "owner";

  const actions = isOwner
    ? [h("button", { class: "btn", onclick: rename }, "Переименовать"), h("button", { class: "btn quiet danger-text", onclick: removeGroup }, "Удалить группу")]
    : [h("button", { class: "btn", onclick: leave }, "Выйти из группы")];

  page.append(
    pageHead(
      group.name,
      `Создана ${fmtDate(group.created_at)} · ${isOwner ? "вы владелец" : "вы участник"}`,
      actions,
      h("nav", { class: "crumbs", "aria-label": "Путь" }, h("a", { href: "#/groups" }, "Группы")),
    ),
    h(
      "div",
      { class: "metrics" },
      metric("Расходы за месяц", money(month.summary.expense), "neg"),
      metric("Доходы за месяц", money(month.summary.income), "pos"),
      metric("Расходы за полгода", money(half.summary.expense)),
      metric("Участники", String(group.members.length)),
    ),
    h(
      "div",
      { class: "cols" },
      panel(
        {
          title: "Участники",
          count: group.members.length,
          extra: isOwner && h("button", { class: "btn sm", onclick: addMember }, "Добавить"),
          body: false,
        },
        h(
          "ul",
          { class: "list" },
          group.members.map((m) => {
            const spent = month.by_member.find((x) => x.user_id === m.user_id);
            return h(
              "li",
              {},
              h(
                "div",
                { class: "main" },
                h("div", {}, `${m.first_name} ${m.last_name}`, m.user_id === store.me.id ? h("span", { class: "muted" }, " (вы)") : null),
                h("div", { class: "sub" }, `@${m.login}${m.role === "owner" ? " · владелец" : ""}`),
              ),
              h(
                "div",
                { class: "side" },
                // подпись видна сразу: без неё непонятно, что это за сумма
                h("span", { class: "member-spent" }, h("span", { class: "num small" }, money(spent?.expense ?? 0)), h("span", { class: "sub" }, "расходы за месяц")),
                isOwner && m.role !== "owner"
                  ? h("button", { class: "btn quiet sm danger-text", onclick: () => removeMember(m), "aria-label": `Исключить @${m.login}` }, "Исключить")
                  : null,
              ),
            );
          }),
        ),
      ),
      panel(
        { title: "Расходы по категориям за полгода" },
        half.by_category.length ? rank(half.by_category, "expense", half.summary.expense) : empty("Общих трат пока нет"),
      ),
    ),
    panel(
      { title: "По месяцам" },
      half.by_month.length
        ? bars(half.by_month, (d) => MONTHS[Number(d.slice(5, 7)) - 1], "Доходы и расходы группы по месяцам")
        : empty("Пока нечего показать"),
    ),
  );

  // общие транзакции группы — тот же экран, что и личные, но привязанный к группе
  await renderTransactions(page, id, rerender);

  function rename() {
    formDialog("Переименовать группу", [{ name: "name", label: "Название", value: group.name, required: true, maxlength: 64 }], async (data) => {
      await api.patch(`/groups/${id}`, data);
      store.groups = null;
      toast("Группа переименована");
      rerender();
    });
  }

  function addMember() {
    formDialog(
      "Добавить участника",
      [{ name: "login", label: "Логин пользователя", required: true, hint: "Пользователь должен быть уже зарегистрирован." }],
      async (data) => {
        await api.post(`/groups/${id}/members`, data);
        store.groups = null;
        toast(`@${data.login} добавлен в группу`);
        rerender();
      },
      "Добавить",
    );
  }

  async function removeMember(m) {
    if (!(await confirmDialog("Исключить участника?", `@${m.login} потеряет доступ к записям группы. Его записи останутся.`, "Исключить"))) return;
    try {
      await api.del(`/groups/${id}/members/${m.user_id}`);
      store.groups = null;
      toast(`@${m.login} исключён из группы`);
      rerender();
    } catch (err) {
      showError(err);
    }
  }

  async function leave() {
    if (!(await confirmDialog("Выйти из группы?", "Ваши общие записи останутся в группе.", "Выйти"))) return;
    try {
      await api.del(`/groups/${id}/members/${store.me.id}`);
      store.groups = null;
      location.hash = "#/groups";
    } catch (err) {
      showError(err);
    }
  }

  async function removeGroup() {
    if (!(await confirmDialog("Удалить группу?", `«${group.name}» удалится вместе со всеми общими записями. Действие нельзя отменить.`))) return;
    try {
      await api.del(`/groups/${id}`);
      store.groups = null;
      toast("Группа удалена");
      location.hash = "#/groups";
    } catch (err) {
      showError(err);
    }
  }
}

function rerender() {
  window.dispatchEvent(new Event("app:rerender"));
}

function role(group) {
  return group.members.find((m) => m.user_id === store.me.id)?.role;
}
