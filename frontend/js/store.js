// Общие данные, которые нужны нескольким экранам.

import { api } from "./api.js";

export const store = {
  me: null,
  categories: null,
  groups: null,
  unread: 0,
};

export async function loadMe() {
  store.me = await api.get("/users/me");
  return store.me;
}

export async function categories(force = false) {
  if (force || !store.categories) store.categories = await api.get("/categories");
  return store.categories;
}

export async function groups(force = false) {
  if (force || !store.groups) store.groups = await api.get("/groups");
  return store.groups;
}

// счётчик непрочитанных: оболочка слушает событие и обновляет значок
export function setUnread(count) {
  store.unread = Math.max(0, count);
  window.dispatchEvent(new Event("unread"));
}

export function resetStore() {
  Object.assign(store, { me: null, categories: null, groups: null, unread: 0 });
}

// варианты для выпадающего списка; без kind — две группы: расходы и доходы
export function categoryOptions(list, kind) {
  const pick = (k) => list.filter((c) => c.kind === k).map((c) => [c.id, c.name]);
  if (kind) return pick(kind);
  return [
    { group: "Расходы", options: pick("expense") },
    { group: "Доходы", options: pick("income") },
  ];
}
