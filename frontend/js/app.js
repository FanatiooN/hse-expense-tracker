// Точка входа: проверка входа, навигация по hash-маршрутам, WebSocket уведомлений.

import { api, setLogoutHandler, tokens, wsUrl } from "./api.js";
import { loadMe, resetStore, setUnread, store } from "./store.js";
import { APP_NAME, brand, h, showError, toast } from "./ui.js";
import { renderAuth } from "./views/auth.js";
import { renderCategories } from "./views/categories.js";
import { renderDashboard } from "./views/dashboard.js";
import { renderGroup, renderGroups } from "./views/groups.js";
import { renderNotifications } from "./views/notifications.js";
import { renderPayments } from "./views/payments.js";
import { renderProfile } from "./views/profile.js";
import { renderTransactions } from "./views/transactions.js";

const root = document.getElementById("app");

const NAV = [
  ["#/", "Обзор"],
  ["#/transactions", "Транзакции"],
  ["#/categories", "Категории"],
  ["#/groups", "Группы"],
  ["#/payments", "Платежи"],
  ["#/notifications", "Уведомления"],
  ["#/profile", "Профиль"],
];

const ROUTES = [
  [/^#\/?$/, renderDashboard],
  [/^#\/transactions$/, renderTransactions],
  [/^#\/categories$/, renderCategories],
  [/^#\/groups$/, renderGroups],
  [/^#\/groups\/(\d+)$/, renderGroup],
  [/^#\/payments$/, renderPayments],
  [/^#\/notifications$/, renderNotifications],
  [/^#\/profile$/, renderProfile],
];

let main;
let badge;
let liveDot;
let liveText;

// ---------- WebSocket ----------

let socket = null;
let retryDelay = 1000;
let wsWanted = false;

function setLive(on) {
  liveDot?.classList.toggle("on", on);
  if (liveText) liveText.textContent = on ? "уведомления онлайн" : "нет связи";
}

function connectWs() {
  wsWanted = true;
  if (!tokens.get()) return;
  socket = new WebSocket(wsUrl());
  socket.addEventListener("open", () => {
    retryDelay = 1000;
    setLive(true);
  });
  socket.addEventListener("message", (event) => {
    const note = JSON.parse(event.data);
    toast(note.message, "info", 9000, "Напоминание");
    setUnread(store.unread + 1);
    window.dispatchEvent(new CustomEvent("notification", { detail: note }));
  });
  socket.addEventListener("close", async (event) => {
    setLive(false);
    socket = null;
    if (!wsWanted) return;
    // 1008 — токен истёк: обычный запрос к API обновит его
    if (event.code === 1008) await api.get("/users/me").catch(() => {});
    setTimeout(() => wsWanted && !socket && connectWs(), retryDelay);
    retryDelay = Math.min(retryDelay * 2, 30000);
  });
}

function disconnectWs() {
  wsWanted = false;
  socket?.close();
  socket = null;
}

// ---------- оболочка ----------

function renderBadge() {
  if (!badge) return;
  badge.textContent = store.unread > 99 ? "99+" : store.unread;
  badge.hidden = store.unread === 0;
}

async function refreshUnread() {
  const page = await api.get("/notifications", { is_read: false, size: 1 });
  setUnread(page.total);
}

function renderShell() {
  badge = h("span", { class: "badge", hidden: true, "aria-label": "непрочитанные" });
  liveDot = h("span", { class: "live", "aria-hidden": "true" });
  liveText = h("span", {}, "подключение…");
  main = h("main", { class: "content", id: "content", tabindex: "-1" });
  const me = store.me;
  root.replaceChildren(
    h(
      "div",
      { class: "shell" },
      h(
        "aside",
        { class: "sidebar" },
        brand("тестовый стенд API"),
        h(
          "nav",
          { class: "nav", "aria-label": "Разделы" },
          NAV.map(([href, label]) =>
            h("a", { href, dataset: { route: href } }, h("span", {}, label), href === "#/notifications" ? badge : null),
          ),
        ),
        h(
          "div",
          { class: "account" },
          h("div", { class: "account-name", id: "account-name" }, `${me.first_name} ${me.last_name}`),
          h("div", { class: "account-meta" }, `@${me.login}`),
          h("div", { class: "account-meta" }, liveDot, liveText),
          h("button", { class: "btn quiet sm", onclick: logout }, "Выйти"),
        ),
      ),
      main,
    ),
  );
}

async function route() {
  if (!main) return;
  const hash = location.hash || "#/";
  const match = ROUTES.map(([re, view]) => [hash.match(re), view]).find(([m]) => m);
  let title = "Страница не найдена";
  for (const link of root.querySelectorAll(".nav a")) {
    const r = link.dataset.route;
    const active = r === "#/" ? hash === "#/" : hash.startsWith(r);
    if (active) {
      link.setAttribute("aria-current", "page");
      title = link.firstChild.textContent;
    } else {
      link.removeAttribute("aria-current");
    }
  }
  document.title = `${title} · ${APP_NAME}`;
  main.replaceChildren(h("p", { class: "loading" }, "Загрузка…"));
  if (!match) {
    main.replaceChildren(h("div", { class: "page" }, h("h1", {}, "Страница не найдена"), h("a", { href: "#/" }, "На обзор")));
    return;
  }
  const [m, view] = match;
  const container = h("div", { class: "page" });
  try {
    await view(container, ...m.slice(1));
    main.replaceChildren(container);
  } catch (err) {
    main.replaceChildren(h("div", { class: "page" }, h("p", { class: "form-error" }, err.message)));
    if (err.status !== 401) showError(err);
  }
}

// ---------- вход и выход ----------

async function start() {
  if (!tokens.get()) {
    showAuth();
    return;
  }
  try {
    await loadMe();
  } catch {
    showAuth();
    return;
  }
  renderShell();
  await route();
  refreshUnread().catch(() => {});
  connectWs();
}

function showAuth() {
  disconnectWs();
  resetStore();
  main = null;
  document.title = `Вход · ${APP_NAME}`;
  renderAuth(root, () => {
    location.hash = "#/";
    start();
  });
}

async function logout() {
  disconnectWs();
  await api.logout();
  showAuth();
}

setLogoutHandler(() => {
  if (main) {
    toast("Сессия истекла, войдите снова", "error");
    showAuth();
  }
});

// ссылка «К содержимому» не должна менять hash: маршрутизатор принял бы её за страницу
document.querySelector(".skip-link").addEventListener("click", (e) => {
  e.preventDefault();
  document.getElementById("content")?.focus();
});

window.addEventListener("unread", renderBadge);
window.addEventListener("hashchange", route);
window.addEventListener("app:rerender", route);
start();
