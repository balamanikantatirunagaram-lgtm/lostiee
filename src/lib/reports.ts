export const ITEM_CATEGORIES = [
  "Electronics", "ID Cards", "Wallets", "Books", "Clothing", "Bags", "Accessories", "Keys", "Other",
];

export function localDateTimeValue() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}
