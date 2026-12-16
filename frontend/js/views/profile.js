// Профиль: имя и фамилия, смена пароля.

import { api, tokens } from "../api.js";
import { store } from "../store.js";
import { field, fmtDate, h, pageHead, panel, readForm, toast } from "../ui.js";

export async function renderProfile(page) {
  const me = store.me;

  const nameFields = [
    { name: "first_name", label: "Имя", value: me.first_name, required: true, autocomplete: "given-name" },
    { name: "last_name", label: "Фамилия", value: me.last_name, required: true, autocomplete: "family-name" },
  ];
  const pwdFields = [
    { name: "old_password", label: "Текущий пароль", type: "password", required: true, autocomplete: "current-password" },
    {
      name: "new_password",
      label: "Новый пароль",
      type: "password",
      required: true,
      autocomplete: "new-password",
      hint: "Не короче 8 символов, хотя бы одна буква и одна цифра.",
    },
  ];

  page.append(
    pageHead("Профиль", `Логин @${me.login}, аккаунт создан ${fmtDate(me.created_at)}.`),
    h(
      "div",
      { class: "cols" },
      panel({ title: "Личные данные" }, form(nameFields, "Сохранить", saveName)),
      panel(
        { title: "Пароль" },
        h("p", { class: "small muted", style: "margin-bottom:16px" }, "После смены пароля все сессии завершатся, нужно будет войти заново."),
        form(pwdFields, "Сменить пароль", changePassword),
      ),
    ),
  );

  async function saveName(data) {
    store.me = await api.patch("/users/me", data);
    toast("Имя сохранено");
    document.getElementById("account-name").textContent = `${store.me.first_name} ${store.me.last_name}`;
  }

  async function changePassword(data) {
    await api.post("/auth/change-password", data);
    toast("Пароль изменён, войдите с новым паролем");
    tokens.clear();
    setTimeout(() => location.reload(), 1200);
  }
}

function form(fields, label, onSubmit) {
  const error = h("p", { class: "form-error", role: "alert", hidden: true });
  const submit = h("button", { class: "btn primary", type: "submit" }, label);
  const el = h("form", { class: "form" }, fields.map(field), error, h("div", { class: "actions" }, submit));
  el.addEventListener("submit", async (e) => {
    e.preventDefault();
    error.hidden = true;
    submit.disabled = true;
    try {
      await onSubmit(readForm(el, fields));
    } catch (err) {
      error.textContent = err.message;
      error.hidden = false;
    } finally {
      submit.disabled = false;
    }
  });
  return el;
}
