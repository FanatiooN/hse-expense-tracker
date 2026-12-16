// Небольшие помощники для DOM. Пользовательские данные всегда идут через
// textContent, а не innerHTML, — так названия транзакций не станут разметкой.

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value === null || value === undefined) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key === "class") el.className = value;
    else if (key === "dataset") Object.assign(el.dataset, value);
    else if (key in el && typeof value !== "string") el[key] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

const moneyFmt = new Intl.NumberFormat("ru-RU", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export const money = (value) => moneyFmt.format(Number(value || 0));

export function signedMoney(value, kind) {
  return (kind === "income" ? "+" : "−") + money(value);
}

export function fmtDate(iso) {
  if (!iso) return "";
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

export function fmtDateTime(iso) {
  return new Date(iso).toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function today() {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export function monthBounds(offset = 0) {
  const now = new Date();
  const first = new Date(now.getFullYear(), now.getMonth() + offset, 1);
  const last = new Date(now.getFullYear(), now.getMonth() + offset + 1, 0);
  const iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  return [iso(first), iso(last)];
}

export const KIND_LABEL = { income: "Доход", expense: "Расход" };
export const PERIOD_LABEL = { monthly: "Ежемесячно", weekly: "Еженедельно" };

// ---------- уведомления на экране ----------

export function toast(message, type = "info", timeout = 4500) {
  const box = document.getElementById("toasts");
  const item = h("div", { class: `toast toast-${type}`, role: "status" }, message);
  box.append(item);
  setTimeout(() => {
    item.classList.add("leaving");
    item.addEventListener("animationend", () => item.remove());
  }, timeout);
}

export function showError(err) {
  toast(err?.message || String(err), "error", 6500);
}

// ---------- модальные окна ----------

export function modal(title, content, { wide = false } = {}) {
  const dialog = h(
    "dialog",
    { class: wide ? "modal wide" : "modal" },
    h(
      "header",
      { class: "modal-head" },
      h("h3", {}, title),
      h("button", { class: "icon-btn", type: "button", "aria-label": "Закрыть", onclick: () => close() }, "×"),
    ),
    h("div", { class: "modal-body" }, content),
  );
  function close() {
    dialog.close();
    dialog.remove();
  }
  dialog.addEventListener("cancel", (e) => {
    e.preventDefault();
    close();
  });
  document.body.append(dialog);
  dialog.showModal();
  return { dialog, close };
}

export function confirmDialog(text, okLabel = "Удалить") {
  return new Promise((resolve) => {
    const { close } = modal(
      "Подтверждение",
      h(
        "div",
        { class: "confirm" },
        h("p", {}, text),
        h(
          "div",
          { class: "actions" },
          h("button", { class: "btn ghost", type: "button", onclick: () => done(false) }, "Отмена"),
          h("button", { class: "btn danger", type: "button", onclick: () => done(true) }, okLabel),
        ),
      ),
    );
    function done(result) {
      close();
      resolve(result);
    }
  });
}

/**
 * Форма в модальном окне. fields: [{name, label, type, value, options, required, ...}].
 * onSubmit получает объект значений; ошибка API показывается внутри формы.
 */
export function formDialog(title, fields, onSubmit, submitLabel = "Сохранить") {
  const error = h("p", { class: "form-error", hidden: true });
  const form = h(
    "form",
    { class: "form" },
    fields.map(field),
    error,
    h("div", { class: "actions" }, h("button", { class: "btn primary", type: "submit" }, submitLabel)),
  );
  const { close } = modal(title, form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const button = form.querySelector("[type=submit]");
    button.disabled = true;
    error.hidden = true;
    try {
      await onSubmit(readForm(form, fields));
      close();
    } catch (err) {
      error.textContent = err.message;
      error.hidden = false;
    } finally {
      button.disabled = false;
    }
  });
  form.querySelector("input, select")?.focus();
  return close;
}

export function field(f) {
  let control;
  if (f.type === "select") {
    control = h(
      "select",
      { name: f.name, required: f.required },
      f.options.map(([value, label]) =>
        h("option", { value, selected: String(value) === String(f.value ?? "") }, label),
      ),
    );
  } else if (f.type === "checkbox") {
    control = h("input", { type: "checkbox", name: f.name, checked: Boolean(f.value) });
  } else {
    control = h("input", {
      type: f.type || "text",
      name: f.name,
      value: f.value ?? "",
      required: f.required,
      min: f.min,
      step: f.step,
      placeholder: f.placeholder || "",
      autocomplete: f.autocomplete || "off",
    });
  }
  return h("label", { class: f.type === "checkbox" ? "field check" : "field" }, h("span", {}, f.label), control);
}

export function readForm(form, fields) {
  const data = {};
  for (const f of fields) {
    const el = form.elements[f.name];
    if (f.type === "checkbox") data[f.name] = el.checked;
    else if (f.type === "number" && f.integer) data[f.name] = el.value === "" ? null : Number(el.value);
    else data[f.name] = el.value === "" ? null : el.value;
  }
  return data;
}

// ---------- прочее ----------

export function pager(page, onChange) {
  const pages = Math.max(1, Math.ceil(page.total / page.size));
  return h(
    "nav",
    { class: "pager" },
    h("button", { class: "btn ghost small", disabled: page.page <= 1, onclick: () => onChange(page.page - 1) }, "← Назад"),
    h("span", { class: "mono" }, `стр. ${page.page} из ${pages} · всего ${page.total}`),
    h("button", { class: "btn ghost small", disabled: page.page >= pages, onclick: () => onChange(page.page + 1) }, "Вперёд →"),
  );
}

export function empty(text) {
  return h("div", { class: "empty" }, h("span", { class: "empty-mark" }, "∅"), h("p", {}, text));
}

export function sectionHead(title, subtitle, ...actions) {
  return h(
    "header",
    { class: "section-head" },
    h("div", {}, h("h2", {}, title), subtitle && h("p", { class: "muted" }, subtitle)),
    h("div", { class: "actions" }, actions),
  );
}

export async function downloadResponse(response, fallbackName) {
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") || "";
  const name = /filename="?([^"]+)"?/.exec(disposition)?.[1] || fallbackName;
  const link = h("a", { href: URL.createObjectURL(blob), download: name });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
