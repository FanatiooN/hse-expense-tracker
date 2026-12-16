// Группы: список, участники, общие транзакции и аналитика группы.

import { api } from "../api.js";
import { bars, donut } from "../charts.js";
import { groups, store } from "../store.js";
import { confirmDialog, empty, fmtDate, formDialog, h, money, monthBounds, sectionHead, showError, toast } from "../ui.js";
import { renderTransactions } from "./transactions.js";

export async function renderGroups(page) {
  const list = await groups(true);
  page.append(
    sectionHead(
      "Группы",
      "Общий бюджет: транзакции группы видят все её участники.",
      h(
        "button",
        {
          class: "btn primary",
          onclick: () =>
            formDialog("Новая группа", [{ name: "name", label: "Название", required: true, placeholder: "Семья" }], async (data) => {
              const g = await api.post("/groups", data);
              store.groups = null;
              location.hash = `#/groups/${g.id}`;
            }),
        },
        "+ Новая группа",
      ),
    ),
    list.length
      ? h(
          "div",
          { class: "cards" },
          list.map((g) =>
            h(
              "a",
              { class: "card group-card", href: `#/groups/${g.id}` },
              h("h3", {}, g.name),
              h("span", { class: "muted" }, `${g.members.length} ${plural(g.members.length, "участник", "участника", "участников")}`),
              h("span", {}, role(g) === "owner" ? h("span", { class: "tag gold" }, "вы владелец") : h("span", { class: "tag" }, "вы участник")),
            ),
          ),
        )
      : empty("Вы пока не состоите ни в одной группе"),
  );
}

export async function renderGroup(page, idText) {
  const id = Number(idText);
  const group = await api.get(`/groups/${id}`);
  const isOwner = role(group) === "owner";
  const [from, to] = monthBounds(0);
  const stats = await api.get(`/groups/${id}/analytics`, { date_from: monthBounds(-5)[0], date_to: to });
  const month = await api.get(`/groups/${id}/analytics`, { date_from: from, date_to: to });

  const ownerActions = isOwner
    ? [
        h("button", { class: "btn ghost", onclick: rename }, "Переименовать"),
        h("button", { class: "btn danger", onclick: removeGroup }, "Удалить группу"),
      ]
    : [h("button", { class: "btn ghost", onclick: leave }, "Выйти из группы")];

  page.append(
    sectionHead(group.name, `Создана ${fmtDate(group.created_at)} · ${isOwner ? "вы владелец" : "вы участник"}`, h("a", { class: "btn ghost", href: "#/groups" }, "← Все группы"), ownerActions),
    h(
      "div",
      { class: "metrics" },
      metric("Расходы за месяц", money(month.summary.expense), "neg"),
      metric("Доходы за месяц", money(month.summary.income), "pos"),
      metric("Расходы за 6 мес.", money(stats.summary.expense), "neg"),
      metric("Участников", group.members.length),
    ),
    h(
      "div",
      { class: "grid cols-3" },
      h(
        "section",
        { class: "card" },
        h("div", { class: "card-head" }, h("h3", {}, "Участники"), isOwner ? h("button", { class: "btn primary small", onclick: addMember }, "+ Добавить") : null),
        h(
          "ul",
          { class: "members" },
          group.members.map((m) => {
            const spent = month.by_member.find((x) => x.user_id === m.user_id);
            return h(
              "li",
              {},
              h(
                "span",
                {},
                h("strong", {}, `${m.first_name} ${m.last_name}`),
                " ",
                h("span", { class: "muted mono" }, `@${m.login}`),
                " ",
                m.role === "owner" ? h("span", { class: "tag gold" }, "владелец") : null,
                h("br"),
                h("small", { class: "muted" }, `за месяц: ${money(spent?.expense ?? 0)}`),
              ),
              isOwner && m.role !== "owner" ? h("button", { class: "btn ghost small", onclick: () => removeMember(m) }, "Исключить") : null,
            );
          }),
        ),
      ),
      h(
        "section",
        { class: "card" },
        h("h3", {}, "Расходы по категориям за 6 месяцев"),
        stats.by_category.length ? donut(stats.by_category, [money(stats.summary.expense), "расходы"]) : empty("Общих трат пока нет"),
      ),
    ),
    h(
      "section",
      { class: "card" },
      h("h3", {}, "По месяцам"),
      stats.by_month.length ? bars(stats.by_month, (d) => `${d.slice(5, 7)}.${d.slice(2, 4)}`) : empty("Пока нечего показать"),
    ),
  );

  // общие транзакции группы — тот же экран, что и личные, с выбранной группой
  const txBox = h("div", { class: "page" });
  await renderTransactions(txBox, id);
  txBox.querySelector(".section-head h2").textContent = "Общие транзакции";
  page.append(txBox);

  function rename() {
    formDialog("Переименовать группу", [{ name: "name", label: "Название", value: group.name, required: true }], async (data) => {
      await api.patch(`/groups/${id}`, data);
      store.groups = null;
      rerender();
    });
  }

  function addMember() {
    formDialog("Добавить участника", [{ name: "login", label: "Логин пользователя", required: true }], async (data) => {
      await api.post(`/groups/${id}/members`, data);
      toast(`@${data.login} добавлен в группу`, "success");
      rerender();
    }, "Добавить");
  }

  async function removeMember(m) {
    if (!(await confirmDialog(`Исключить @${m.login} из группы?`, "Исключить"))) return;
    await api.del(`/groups/${id}/members/${m.user_id}`).then(rerender, showError);
  }

  async function leave() {
    if (!(await confirmDialog("Выйти из группы? Общие записи останутся у группы.", "Выйти"))) return;
    try {
      await api.del(`/groups/${id}/members/${store.me.id}`);
      store.groups = null;
      location.hash = "#/groups";
    } catch (err) {
      showError(err);
    }
  }

  async function removeGroup() {
    if (!(await confirmDialog(`Удалить группу «${group.name}» вместе со всеми общими транзакциями?`))) return;
    try {
      await api.del(`/groups/${id}`);
      store.groups = null;
      toast("Группа удалена", "success");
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

function metric(label, value, cls = "") {
  return h("div", { class: "metric" }, h("div", { class: "metric-label" }, label), h("div", { class: `metric-value ${cls}` }, value));
}

function plural(n, one, few, many) {
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return one;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
  return many;
}
