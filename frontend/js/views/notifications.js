// Уведомления: список, отметка прочитанными; новые приходят по WebSocket.

import { api } from "../api.js";
import { setUnread } from "../store.js";
import { empty, fmtDateTime, h, pageHead, pager, segmented, showError, toast } from "../ui.js";

export async function renderNotifications(page) {
  const state = { page: 1, size: 20, filter: "" };
  const box = h("div");

  page.append(
    pageHead("Уведомления", "Напоминания о регулярных платежах. Новые появляются сразу, без перезагрузки страницы.", [
      segmented(
        [
          ["", "Все"],
          ["false", "Непрочитанные"],
          ["true", "Прочитанные"],
        ],
        "",
        (v) => {
          state.filter = v;
          state.page = 1;
          return load();
        },
        "Показать",
      ),
      h("button", { class: "btn", onclick: readAll }, "Прочитать все"),
    ]),
    h("section", { class: "panel" }, box),
  );

  async function load() {
    const data = await api.get("/notifications", { is_read: state.filter, page: state.page, size: state.size });
    if (!data.items.length && state.page > 1) {
      state.page -= 1;
      return load();
    }
    if (!data.items.length) {
      box.replaceChildren(empty("Уведомлений нет", "Они появятся накануне даты регулярного платежа."));
      return;
    }
    box.replaceChildren(
      h("ul", { class: "list" }, data.items.map(item)),
      pager(data, (n) => {
        state.page = n;
        load().catch(showError);
      }),
    );
  }

  function item(n) {
    return h(
      "li",
      { class: n.is_read ? "" : "unread" },
      h(
        "div",
        { class: "main" },
        h("div", { class: "notice-text" }, n.is_read ? null : h("span", { class: "unread-dot", "aria-label": "не прочитано" }), n.message),
        h("div", { class: "sub" }, fmtDateTime(n.created_at)),
      ),
      n.is_read ? null : h("div", { class: "side" }, h("button", { class: "btn quiet sm", onclick: () => read(n) }, "Прочитано")),
    );
  }

  async function read(n) {
    try {
      await api.post(`/notifications/${n.id}/read`);
      setUnread((await api.get("/notifications", { is_read: false, size: 1 })).total);
      await load();
    } catch (err) {
      showError(err);
    }
  }

  async function readAll() {
    try {
      const { updated } = await api.post("/notifications/read-all");
      toast(updated ? `Отмечено прочитанными: ${updated}` : "Непрочитанных нет");
      setUnread(0);
      await load();
    } catch (err) {
      showError(err);
    }
  }

  // новое уведомление по WebSocket — обновляем список, если экран открыт
  const onNote = () => (page.isConnected ? load().catch(showError) : window.removeEventListener("notification", onNote));
  window.addEventListener("notification", onNote);

  await load();
}
