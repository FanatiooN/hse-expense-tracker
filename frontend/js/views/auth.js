// Вход и регистрация.

import { api } from "../api.js";
import { brand, h, toast } from "../ui.js";

export function renderAuth(root, onSuccess) {
  let mode = "login";
  const error = h("p", { class: "form-error", role: "alert", hidden: true });

  const input = (name, label, attrs = {}) =>
    h("label", { class: "field" }, h("span", {}, label), h("input", { name, ...attrs }));

  const nameFields = h(
    "div",
    { class: "row-2", hidden: true },
    input("first_name", "Имя", { autocomplete: "given-name" }),
    input("last_name", "Фамилия", { autocomplete: "family-name" }),
  );
  const hint = h("small", { class: "hint", hidden: true }, "Не короче 8 символов, хотя бы одна буква и одна цифра.");
  const password = input("password", "Пароль", { type: "password", required: true, autocomplete: "current-password" });
  password.append(hint);

  const loginHint = h("small", { class: "hint", hidden: true }, "От 3 до 32 символов: латинские буквы, цифры, точка, дефис, подчёркивание.");
  const submit = h("button", { class: "btn primary block", type: "submit" }, "Войти");
  const title = h("h1", {}, "Вход");
  const lead = h("p", { class: "lead" }, "Войдите, чтобы проверить API: записи, аналитику, группы и напоминания.");
  const switchText = h("span", {}, "Нет аккаунта? ");
  const switchBtn = h("button", { class: "link-btn", type: "button", onclick: toggle }, "Зарегистрироваться");

  const loginField = input("login", "Логин", { required: true, autocomplete: "username", spellcheck: "false", autocapitalize: "none" });
  loginField.append(loginHint);

  const form = h(
    "form",
    { class: "form", onsubmit: onSubmit },
    nameFields,
    loginField,
    password,
    error,
    submit,
  );

  function toggle() {
    mode = mode === "login" ? "register" : "login";
    const reg = mode === "register";
    nameFields.hidden = !reg;
    hint.hidden = !reg;
    loginHint.hidden = !reg;
    nameFields.querySelectorAll("input").forEach((i) => (i.required = reg));
    form.elements.password.autocomplete = reg ? "new-password" : "current-password";
    title.textContent = reg ? "Регистрация" : "Вход";
    lead.textContent = reg
      ? "Аккаунт создаётся в локальной базе этого стенда."
      : "Войдите, чтобы проверить API: записи, аналитику, группы и напоминания.";
    submit.textContent = reg ? "Создать аккаунт" : "Войти";
    switchText.textContent = reg ? "Уже есть аккаунт? " : "Нет аккаунта? ";
    switchBtn.textContent = reg ? "Войти" : "Зарегистрироваться";
    error.hidden = true;
    (reg ? form.elements.first_name : form.elements.login).focus();
  }

  async function onSubmit(e) {
    e.preventDefault();
    const f = form.elements;
    submit.disabled = true;
    submit.textContent = mode === "register" ? "Создание…" : "Вход…";
    error.hidden = true;
    try {
      if (mode === "register") {
        await api.post("/auth/register", {
          first_name: f.first_name.value,
          last_name: f.last_name.value,
          login: f.login.value,
          password: f.password.value,
        });
        toast("Аккаунт создан");
      }
      await api.login(f.login.value, f.password.value);
      onSuccess();
    } catch (err) {
      error.textContent = err.message;
      error.hidden = false;
    } finally {
      submit.disabled = false;
      submit.textContent = mode === "register" ? "Создать аккаунт" : "Войти";
    }
  }

  root.replaceChildren(
    h(
      "main",
      { class: "auth", id: "content", tabindex: "-1" },
      h(
        "div",
        { class: "auth-box" },
        brand("тестовый стенд API"),
        title,
        lead,
        h("div", { class: "auth-panel" }, form),
        h("p", { class: "auth-switch" }, switchText, switchBtn),
      ),
    ),
  );
  form.elements.login.focus();
}
