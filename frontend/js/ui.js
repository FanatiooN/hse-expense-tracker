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

// ---------- форматирование ----------

const moneyFmt = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const dateFmt = new Intl.DateTimeFormat("ru-RU", { day: "2-digit", month: "2-digit", year: "numeric" });
const shortDateFmt = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "short" });
const dateTimeFmt = new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export const money = (value) => moneyFmt.format(Number(value || 0));

const pctFmt = new Intl.NumberFormat("ru-RU", { style: "percent", maximumFractionDigits: 1 });
export const pct = (value) => pctFmt.format(Number(value) / 100);

export const signedMoney = (value, kind) => (kind === "income" ? "+" : "−") + money(value);

// дата из API приходит как YYYY-MM-DD: разбираем без часового пояса
const parseDate = (iso) => {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
};

export const fmtDate = (iso) => (iso ? dateFmt.format(parseDate(iso)) : "");
export const fmtShortDate = (iso) => (iso ? shortDateFmt.format(parseDate(iso)).replace(".", "") : "");
export const fmtDateTime = (iso) => dateTimeFmt.format(new Date(iso)).replace(".", "");

const isoDate = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);

export const today = () => isoDate(new Date());

export function monthBounds(offset = 0) {
  const now = new Date();
  return [
    isoDate(new Date(now.getFullYear(), now.getMonth() + offset, 1)),
    isoDate(new Date(now.getFullYear(), now.getMonth() + offset + 1, 0)),
  ];
}

export function plural(n, one, few, many) {
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return one;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
  return many;
}

export const PERIOD_LABEL = { monthly: "Каждый месяц", weekly: "Каждую неделю" };

// ---------- всплывающие сообщения ----------

export function toast(message, type = "info", timeout = 4500, title = null) {
  const item = h(
    "div",
    { class: `toast ${type}`, role: type === "error" ? "alert" : "status" },
    title && h("span", { class: "toast-title" }, title),
    h("span", {}, message),
  );
  document.getElementById("toasts").append(item);
  setTimeout(() => {
    item.classList.add("leaving");
    // при отключённой анимации animationend не придёт, поэтому убираем по таймеру
    setTimeout(() => item.remove(), 200);
  }, timeout);
}

export function showError(err) {
  toast(err?.message || String(err), "error", 6500);
}

// ---------- диалоги ----------

export function modal(title, content) {
  const dialog = h(
    "dialog",
    { class: "modal", "aria-labelledby": "modal-title" },
    h(
      "div",
      { class: "modal-head" },
      h("h2", { id: "modal-title" }, title),
      h("button", { class: "icon-btn", type: "button", "aria-label": "Закрыть", onclick: () => close() }, "×"),
    ),
    h("div", { class: "modal-body" }, content),
  );
  function close() {
    if (dialog.open) dialog.close();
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

export function confirmDialog(title, text, okLabel = "Удалить") {
  return new Promise((resolve) => {
    const ok = h("button", { class: "btn danger", type: "button", onclick: () => done(true) }, okLabel);
    const cancel = h("button", { class: "btn", type: "button", onclick: () => done(false) }, "Отмена");
    const { dialog, close } = modal(
      title,
      h(
        "div",
        { class: "form" },
        h("p", { class: "muted" }, text),
        h("div", { class: "actions" }, cancel, ok),
      ),
    );
    // закрытие крестиком или Escape — это отказ
    dialog.addEventListener("close", () => resolve(false), { once: true });
    // фокус на «Отмене»: случайный Enter не должен ничего удалять
    cancel.focus();
    function done(result) {
      resolve(result);
      close();
    }
  });
}

/**
 * Форма в диалоге. fields: [{name, label, type, value, options, required, hint, ...}].
 * onSubmit получает объект значений; ошибку API показываем внутри формы, введённое не теряется.
 */
export function formDialog(title, fields, onSubmit, submitLabel = "Сохранить") {
  const error = h("p", { class: "form-error", role: "alert", hidden: true });
  const submit = h("button", { class: "btn primary", type: "submit" }, submitLabel);
  const form = h(
    "form",
    { class: "form" },
    fields.map(field),
    error,
    h("div", { class: "actions" }, h("button", { class: "btn", type: "button", onclick: () => close() }, "Отмена"), submit),
  );
  const { close } = modal(title, form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    submit.disabled = true;
    submit.textContent = "Сохранение…";
    error.hidden = true;
    try {
      await onSubmit(readForm(form, fields));
      close();
    } catch (err) {
      error.textContent = err.message;
      error.hidden = false;
    } finally {
      submit.disabled = false;
      submit.textContent = submitLabel;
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
      f.options.map((o) =>
        // элемент { group, options } — группа вариантов в списке
        o.group ? h("optgroup", { label: o.group }, o.options.map((x) => option(x, f.value))) : option(o, f.value),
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
      maxlength: f.maxlength,
      step: f.step,
      inputmode: f.type === "number" ? "decimal" : null,
      placeholder: f.placeholder || "",
      autocomplete: f.autocomplete || "off",
      spellcheck: f.type === "password" || f.name === "login" ? "false" : null,
    });
  }
  return h(
    "label",
    { class: f.type === "checkbox" ? "field check" : "field" },
    h("span", {}, f.label),
    control,
    f.hint && h("small", { class: "hint" }, f.hint),
  );
}

function option([value, label], current) {
  return h("option", { value, selected: String(value) === String(current ?? "") }, label);
}

export function readForm(form, fields) {
  const data = {};
  for (const f of fields) {
    const el = form.elements[f.name];
    data[f.name] = f.type === "checkbox" ? el.checked : el.value === "" ? null : el.value;
  }
  return data;
}

// ---------- раскладка ----------

export const APP_NAME = "Учёт расходов";

export function brand(sub) {
  return h(
    "div",
    { class: "brand" },
    h("span", { class: "brand-mark", "aria-hidden": "true" }, "₽"),
    h("div", {}, h("div", { class: "brand-name" }, APP_NAME), h("div", { class: "brand-sub" }, sub)),
  );
}

export function pageHead(title, desc, actions = [], crumbs = null) {
  return h(
    "header",
    { class: "page-head" },
    h("div", {}, crumbs, h("h1", {}, title), desc && h("p", { class: "desc" }, desc)),
    h("div", { class: "actions" }, actions),
  );
}

/** Панель с заголовком. body: false — содержимое вплотную к краям (таблицы, списки). */
export function panel({ title, count, extra, body = true }, ...children) {
  return h(
    "section",
    { class: "panel" },
    title &&
      h(
        "div",
        { class: "panel-head" },
        h("h2", {}, title, count !== undefined && h("span", { class: "count num" }, count)),
        extra,
      ),
    body ? h("div", { class: "panel-body" }, children) : children,
  );
}

export function segmented(options, current, onChange, label) {
  const box = h("div", { class: "segmented", role: "group", "aria-label": label });
  for (const [value, text] of options) {
    box.append(
      h(
        "button",
        {
          type: "button",
          "aria-pressed": String(value === current),
          onclick: (e) => {
            for (const b of box.children) b.setAttribute("aria-pressed", "false");
            e.currentTarget.setAttribute("aria-pressed", "true");
            Promise.resolve(onChange(value)).catch(showError);
          },
        },
        text,
      ),
    );
  }
  return box;
}

export function pager(page, onChange) {
  const pages = Math.max(1, Math.ceil(page.total / page.size));
  const first = (page.page - 1) * page.size + 1;
  const last = Math.min(page.page * page.size, page.total);
  return h(
    "div",
    { class: "panel-foot" },
    h("span", { class: "num" }, `${first}–${last} из ${page.total}`),
    pages > 1 &&
      h(
        "div",
        { class: "actions" },
        h("button", { class: "btn quiet sm", disabled: page.page <= 1, onclick: () => onChange(page.page - 1) }, "Назад"),
        h("span", { class: "num" }, `${page.page} / ${pages}`),
        h("button", { class: "btn quiet sm", disabled: page.page >= pages, onclick: () => onChange(page.page + 1) }, "Вперёд"),
      ),
  );
}

export function empty(title, text = null) {
  return h("div", { class: "empty" }, h("strong", {}, title), text && h("p", {}, text));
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
