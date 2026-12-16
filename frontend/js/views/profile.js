// Профиль: имя и фамилия, смена пароля.

import { api, tokens } from "../api.js";
import { store } from "../store.js";
import { field, fmtDate, h, readForm, sectionHead, toast } from "../ui.js";

export async function renderProfile(page) {
  const me = store.me;

  const nameFields = [
    { name: "first_name", label: "Имя", value: me.first_name, required: true },
    { name: "last_name", label: "Фамилия", value: me.last_name, required: true },
  ];
  const pwdFields = [
    { name: "old_password", label: "Текущий пароль", type: "password", required: true, autocomplete: "current-password" },
    { name: "new_password", label: "Новый пароль", type: "password", required: true, autocomplete: "new-password" },
  ];

  page.append(
    sectionHead("Профиль", `@${me.login} · с нами с ${fmtDate(me.created_at)}`),
    h(
      "div",
      { class: "grid cols-2" },
      h("section", { class: "card" }, h("h3", {}, "Данные"), form(nameFields, "Сохранить", saveName)),
      h(
        "section",
        { class: "card" },
        h("h3", {}, "Смена пароля"),
        h("p", { class: "hint" }, "После смены пароля все сессии завершатся, войдите заново."),
        form(pwdFields, "Сменить пароль", changePassword),
      ),
    ),
  );

  async function saveName(data) {
    store.me = await api.patch("/users/me", data);
    toast("Профиль сохранён", "success");
    document.querySelector(".whoami strong").textContent = `${store.me.first_name} ${store.me.last_name}`;
  }

  async function changePassword(data) {
    await api.post("/auth/change-password", data);
    toast("Пароль изменён. Войдите с новым паролем.", "success");
    tokens.clear();
    setTimeout(() => location.reload(), 1200);
  }
}

function form(fields, label, onSubmit) {
  const error = h("p", { class: "form-error", hidden: true });
  const el = h("form", { class: "form" }, fields.map(field), error, h("div", { class: "actions" }, h("button", { class: "btn primary", type: "submit" }, label)));
  el.addEventListener("submit", async (e) => {
    e.preventDefault();
    error.hidden = true;
    try {
      await onSubmit(readForm(el, fields));
    } catch (err) {
      error.textContent = err.message;
      error.hidden = false;
    }
  });
  return el;
}
