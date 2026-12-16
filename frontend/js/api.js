// Клиент API: токены в localStorage, автоматическое обновление access-токена.

const BASE = "/api/v1";
const STORAGE_KEY = "expense-tracker.tokens";

export class ApiError extends Error {
  constructor(status, detail) {
    super(formatDetail(detail));
    this.status = status;
    this.detail = detail;
  }
}

// FastAPI отдаёт detail строкой или списком ошибок валидации
function formatDetail(detail) {
  if (Array.isArray(detail)) {
    return detail
      .map((e) => {
        const field = (e.loc || []).filter((p) => p !== "body" && p !== "query").join(".");
        return field ? `${field}: ${e.msg}` : e.msg;
      })
      .join("; ");
  }
  return typeof detail === "string" ? detail : "Неизвестная ошибка";
}

export const tokens = {
  get() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY));
    } catch {
      return null;
    }
  },
  set(pair) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(pair));
  },
  clear() {
    localStorage.removeItem(STORAGE_KEY);
  },
};

let onLogout = () => {};
export function setLogoutHandler(fn) {
  onLogout = fn;
}

let refreshing = null;

async function refresh() {
  // несколько параллельных запросов с 401 обновляют токен один раз
  refreshing ??= (async () => {
    const pair = tokens.get();
    if (!pair?.refresh_token) return false;
    const response = await fetch(`${BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: pair.refresh_token }),
    });
    if (!response.ok) return false;
    tokens.set(await response.json());
    return true;
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

function buildUrl(path, params) {
  const url = new URL(BASE + path, location.origin);
  for (const [key, value] of Object.entries(params || {})) {
    if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, value);
  }
  return url;
}

/**
 * Запрос к API. options: method, json, form, params, raw (вернуть Response), auth.
 */
export async function request(path, options = {}, retry = true) {
  const { method = "GET", json, form, params, raw = false, auth = true } = options;
  const headers = {};
  let body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    body = new URLSearchParams(form);
  }
  const pair = tokens.get();
  if (auth && pair) headers.Authorization = `Bearer ${pair.access_token}`;

  const response = await fetch(buildUrl(path, params), { method, headers, body });

  if (response.status === 401 && auth && retry) {
    if (await refresh()) return request(path, options, false);
    tokens.clear();
    onLogout();
  }
  if (!response.ok) {
    let detail = response.statusText;
    try {
      detail = (await response.json()).detail;
    } catch {
      /* тело не JSON */
    }
    throw new ApiError(response.status, detail);
  }
  if (raw) return response;
  if (response.status === 204) return null;
  return response.json();
}

export const api = {
  get: (path, params) => request(path, { params }),
  post: (path, json) => request(path, { method: "POST", json }),
  patch: (path, json) => request(path, { method: "PATCH", json }),
  del: (path) => request(path, { method: "DELETE" }),

  async login(login, password) {
    const pair = await request("/auth/login", {
      method: "POST",
      form: { username: login, password },
      auth: false,
    });
    tokens.set(pair);
  },
  async logout() {
    const pair = tokens.get();
    if (pair) {
      await request("/auth/logout", {
        method: "POST",
        json: { refresh_token: pair.refresh_token },
      }).catch(() => {});
    }
    tokens.clear();
  },
};

export function wsUrl() {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const token = encodeURIComponent(tokens.get()?.access_token || "");
  return `${scheme}://${location.host}${BASE}/ws/notifications?token=${token}`;
}
