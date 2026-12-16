// Уведомления: список, отметка прочитанными; новые приходят по WebSocket.

import { api } from "../api.js";
import { setUnread } from "../store.js";
import { empty, fmtDateTime, h, pager, sectionHead, showError, toast } from "../ui.js";
import { tabs } from "./dashboard.js";

export async function renderNotifications(page) {
  const state = { page: 1, size: 20, filter: "" };
  const box = h("div", { class: "grid" });

  page.append(
    sectionHead(
      "Уведомления",
      "Напоминания о регулярных платежах. Новые появляются здесь сразу, без перезагрузки.",
      tabs(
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
      ),
      h("button", { class: "btn ghost", onclick: readAll }, "Прочитать все"),
    ),
    box,
  );

  async function load() {
    const data = await api.get("/notifications", { is_read: state.filter, page: state.page, size: state.size });
    const children = data.items.length ? data.items.map(item) : [empty("Уведомлений нет")];
    if (data.total > state.size) {
      children.push(
        pager(data, (n) => {
          state.page = n;
          load().catch(showError);
        }),
      );
    }
    box.replaceChildren(...children);
  }

  function item(n) {
    return h(
      "article",
      { class: `note ${n.is_read ? "read" : ""}` },
      h("div", {}, h("p", {}, n.message), h("span", { class: "note-time mono" }, fmtDateTime(n.created_at))),
      n.is_read ? h("span", { class: "muted" }, "прочитано") : h("button", { class: "btn ghost small", onclick: () => read(n) }, "Прочитано"),
    );
  }

  async function read(n) {
    try {
      await api.post(`/notifications/${n.id}/read`);
      await syncUnread();
      await load();
    } catch (err) {
      showError(err);
    }
  }

  async function readAll() {
    try {
      const { updated } = await api.post("/notifications/read-all");
      toast(`Отмечено прочитанными: ${updated}`, "success");
      setUnread(0);
      await load();
    } catch (err) {
      showError(err);
    }
  }

  async function syncUnread() {
    setUnread((await api.get("/notifications", { is_read: false, size: 1 })).total);
  }

  // новое уведомление по WebSocket — обновляем список, если экран открыт
  const onNote = () => (page.isConnected ? load().catch(showError) : window.removeEventListener("notification", onNote));
  window.addEventListener("notification", onNote);

  await load();
}
