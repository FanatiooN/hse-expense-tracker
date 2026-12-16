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

export function categoryOptions(list, kind) {
  return list
    .filter((c) => !kind || c.kind === kind)
    .map((c) => [c.id, `${c.name}${kind ? "" : c.kind === "income" ? " · доход" : " · расход"}`]);
}
