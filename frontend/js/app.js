// Точка входа: проверка входа, навигация по hash-маршрутам, WebSocket уведомлений.

import { api, setLogoutHandler, tokens, wsUrl } from "./api.js";
import { loadMe, resetStore, setUnread, store } from "./store.js";
import { h, showError, toast } from "./ui.js";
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
  ["#/", "Обзор", "§1"],
  ["#/transactions", "Транзакции", "§2"],
  ["#/categories", "Категории", "§3"],
  ["#/groups", "Группы", "§4"],
  ["#/payments", "Платежи", "§5"],
  ["#/notifications", "Уведомления", "§6"],
  ["#/profile", "Профиль", "§7"],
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

// ---------- WebSocket ----------

let socket = null;
let retryDelay = 1000;
let wsWanted = false;

function connectWs() {
  wsWanted = true;
  if (!tokens.get()) return;
  socket = new WebSocket(wsUrl());
  socket.addEventListener("open", () => {
    retryDelay = 1000;
    liveDot?.classList.add("on");
  });
  socket.addEventListener("message", (event) => {
    const note = JSON.parse(event.data);
    toast(`🔔 ${note.message}`, "note", 9000);
    setUnread(store.unread + 1);
    window.dispatchEvent(new CustomEvent("notification", { detail: note }));
  });
  socket.addEventListener("close", async (event) => {
    liveDot?.classList.remove("on");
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
  if (badge) {
    badge.textContent = store.unread > 99 ? "99+" : store.unread;
    badge.hidden = store.unread === 0;
  }
}

async function refreshUnread() {
  const page = await api.get("/notifications", { is_read: false, size: 1 });
  setUnread(page.total);
}

function renderShell() {
  badge = h("span", { class: "badge", hidden: true });
  liveDot = h("span", { class: "live-dot", title: "Уведомления в реальном времени" });
  main = h("main", { class: "content", id: "content", tabindex: "-1" });
  const me = store.me;
  root.replaceChildren(
    h(
      "div",
      { class: "shell" },
      h(
        "aside",
        { class: "sidebar" },
        h(
          "div",
          { class: "brand" },
          h("span", { class: "brand-mark" }, "₽"),
          h("div", {}, h("strong", {}, "Книга учёта"), h("small", { class: "mono" }, "expense-tracker")),
        ),
        h(
          "nav",
          { class: "nav" },
          NAV.map(([href, label, num]) =>
            h(
              "a",
              { href, dataset: { route: href } },
              h("span", { class: "nav-num mono" }, num),
              h("span", {}, label),
              href === "#/notifications" ? badge : null,
            ),
          ),
        ),
        h(
          "div",
          { class: "whoami" },
          liveDot,
          h("div", {}, h("strong", {}, `${me.first_name} ${me.last_name}`), h("small", { class: "mono" }, `@${me.login}`)),
          h("button", { class: "btn ghost small", onclick: logout }, "Выйти"),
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
  for (const link of root.querySelectorAll(".nav a")) {
    const r = link.dataset.route;
    link.classList.toggle("active", r === "#/" ? hash === "#/" || hash === "" : hash.startsWith(r));
  }
  main.replaceChildren(h("div", { class: "loading" }, "Загрузка…"));
  if (!match) {
    main.replaceChildren(h("p", {}, "Страница не найдена"));
    return;
  }
  const [m, view] = match;
  const container = h("div", { class: "page" });
  try {
    await view(container, ...m.slice(1));
    main.replaceChildren(container);
    main.focus({ preventScroll: true });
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

window.addEventListener("unread", renderBadge);
window.addEventListener("hashchange", route);
window.addEventListener("app:rerender", route);
start();
