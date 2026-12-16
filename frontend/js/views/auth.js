// Вход и регистрация.

import { api } from "../api.js";
import { h, toast } from "../ui.js";

export function renderAuth(root, onSuccess) {
  let mode = "login";
  const error = h("p", { class: "form-error", hidden: true });

  const loginFields = [
    h("label", { class: "field" }, h("span", {}, "Логин"), h("input", { name: "login", required: true, autocomplete: "username" })),
    h("label", { class: "field" }, h("span", {}, "Пароль"), h("input", { name: "password", type: "password", required: true, autocomplete: "current-password" })),
  ];
  const nameFields = h(
    "div",
    { class: "row two", hidden: true },
    h("label", { class: "field" }, h("span", {}, "Имя"), h("input", { name: "first_name", autocomplete: "given-name" })),
    h("label", { class: "field" }, h("span", {}, "Фамилия"), h("input", { name: "last_name", autocomplete: "family-name" })),
  );
  const hint = h("p", { class: "hint", hidden: true }, "Пароль: от 8 символов, хотя бы одна буква и одна цифра.");
  const submit = h("button", { class: "btn primary wide", type: "submit" }, "Войти");
  const switcher = h("button", { class: "link", type: "button", onclick: toggle }, "Нет аккаунта? Зарегистрироваться");

  const form = h("form", { class: "form auth-form", onsubmit: onSubmit }, nameFields, loginFields, hint, error, submit, switcher);

  function toggle() {
    mode = mode === "login" ? "register" : "login";
    const reg = mode === "register";
    nameFields.hidden = !reg;
    hint.hidden = !reg;
    nameFields.querySelectorAll("input").forEach((i) => (i.required = reg));
    form.elements.password.autocomplete = reg ? "new-password" : "current-password";
    submit.textContent = reg ? "Создать аккаунт" : "Войти";
    switcher.textContent = reg ? "Уже есть аккаунт? Войти" : "Нет аккаунта? Зарегистрироваться";
    title.textContent = reg ? "Новая книга учёта" : "Вход в книгу учёта";
    error.hidden = true;
  }

  async function onSubmit(e) {
    e.preventDefault();
    const f = form.elements;
    submit.disabled = true;
    error.hidden = true;
    try {
      if (mode === "register") {
        await api.post("/auth/register", {
          first_name: f.first_name.value,
          last_name: f.last_name.value,
          login: f.login.value,
          password: f.password.value,
        });
        toast("Аккаунт создан", "success");
      }
      await api.login(f.login.value, f.password.value);
      onSuccess();
    } catch (err) {
      error.textContent = err.status === 401 ? "Неверный логин или пароль" : err.message;
      error.hidden = false;
    } finally {
      submit.disabled = false;
    }
  }

  const title = h("h1", {}, "Вход в книгу учёта");
  root.replaceChildren(
    h(
      "main",
      { class: "auth" },
      h(
        "section",
        { class: "auth-intro" },
        h("p", { class: "eyebrow" }, "Expense Tracker · тестовый интерфейс"),
        h("p", { class: "auth-big" }, "Дебет", h("br"), h("em", {}, "и кредит"), h("br"), "без таблиц."),
        h(
          "ul",
          { class: "ledger-lines" },
          h("li", {}, h("span", {}, "Личные и семейные расходы"), h("span", { class: "mono" }, "01")),
          h("li", {}, h("span", {}, "Аналитика и советы"), h("span", { class: "mono" }, "02")),
          h("li", {}, h("span", {}, "Напоминания о платежах"), h("span", { class: "mono" }, "03")),
          h("li", {}, h("span", {}, "Экспорт в CSV и Excel"), h("span", { class: "mono" }, "04")),
        ),
      ),
      h("section", { class: "auth-card" }, title, form),
    ),
  );
  form.elements.login.focus();
}
