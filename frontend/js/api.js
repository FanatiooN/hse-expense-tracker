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

// API отвечает по-английски, интерфейс переводит известные сообщения
const MESSAGES = {
  "Category already exists": "Такая категория уже есть",
  "Category is in use": "Категория используется в записях или платежах",
  "Category not found": "Категория не найдена",
  "Group not found": "Группа не найдена",
  "Incorrect login or password": "Неверный логин или пароль",
  "Invalid input data": "Недопустимое значение",
  "Invalid token": "Сессия недействительна, войдите снова",
  "Login already taken": "Этот логин уже занят",
  "Member not found": "Участник не найден",
  "New password must differ from the old one": "Новый пароль должен отличаться от текущего",
  "Not authenticated": "Нужно войти",
  "Nothing to update": "Нечего сохранять: ничего не изменилось",
  "Notification not found": "Уведомление не найдено",
  "Old password is incorrect": "Текущий пароль указан неверно",
  "Only the group owner can do this": "Это может сделать только владелец группы",
  "Owner cannot leave the group, delete it instead": "Владелец не может выйти из группы, её можно только удалить",
  "Password must contain a letter and a digit": "В пароле должна быть хотя бы одна буква и одна цифра",
  "Refresh token revoked": "Сессия завершена, войдите снова",
  "Regular payment must use an expense category": "Для регулярного платежа нужна категория расходов",
  "Regular payment not found": "Платёж не найден",
  "System categories cannot be changed": "Системные категории изменить нельзя",
  "Transaction not found": "Запись не найдена",
  "User is already a member": "Пользователь уже в группе",
  "User not found": "Пользователь не найден",
  "date_from must not be later than date_to": "Начальная дата позже конечной",
  "min_amount must not exceed max_amount": "Сумма «от» больше суммы «до»",
  "next_date must not be in the past": "Дата платежа не может быть в прошлом",
};

const FIELDS = {
  amount: "Сумма",
  category_id: "Категория",
  date: "Дата",
  date_from: "С даты",
  date_to: "По дату",
  first_name: "Имя",
  group_id: "Группа",
  last_name: "Фамилия",
  login: "Логин",
  max_amount: "Сумма до",
  min_amount: "Сумма от",
  name: "Название",
  new_password: "Новый пароль",
  next_date: "Дата платежа",
  old_password: "Текущий пароль",
  password: "Пароль",
  title: "Описание",
};

// «больше/короче N …»: родительный падеж, 1, 21, 31 — единственное число
const genitive = (n, one, many) => `${n} ${n % 10 === 1 && n % 100 !== 11 ? one : many}`;

const PATTERNS = [
  [/^Field required$/, () => "обязательное поле"],
  [/^String should have at least (\d+) characters?$/, (n) => (n === "1" ? "не может быть пустым" : `не короче ${genitive(Number(n), "символа", "символов")}`)],
  [/^String should have at most (\d+) characters?$/, (n) => `не длиннее ${genitive(Number(n), "символа", "символов")}`],
  [/^Input should be greater than (\S+)$/, (n) => `должно быть больше ${n}`],
  [/^Input should be greater than or equal to (\S+)$/, (n) => `не меньше ${n}`],
  [/^Input should be less than or equal to (\S+)$/, (n) => `не больше ${n}`],
  [/^Decimal input should have no more than (\d+) digits? in total$/, (n) => `не больше ${genitive(Number(n), "цифры", "цифр")}`],
  [/^Decimal input should have no more than (\d+) decimal places?$/, (n) => `не больше ${genitive(Number(n), "знака", "знаков")} после запятой`],
  [/^Input should be a valid (number|decimal|date|integer).*$/, () => "неверный формат"],
  // единственный pattern в API — логин
  [/^String should match pattern .*$/, () => "от 3 до 32 символов: латинские буквы, цифры, точка, дефис, подчёркивание"],
  [/^Value error, (.*)$/, (text) => translate(text)],
];

function translate(text) {
  if (MESSAGES[text]) return MESSAGES[text];
  for (const [re, fn] of PATTERNS) {
    const m = re.exec(text);
    if (m) return fn(...m.slice(1));
  }
  return text;
}

// FastAPI отдаёт detail строкой или списком ошибок валидации
function formatDetail(detail) {
  if (Array.isArray(detail)) {
    return detail
      .map((e) => {
        const name = (e.loc || []).filter((p) => !["body", "query", "path"].includes(p)).at(-1);
        const msg = translate(e.msg);
        return name ? `${FIELDS[name] ?? name}: ${msg}` : msg;
      })
      .join("; ");
  }
  return typeof detail === "string" ? translate(detail) : "Неизвестная ошибка";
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
