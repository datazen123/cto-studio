// Display helpers only. All numbers are computed by the API, never in the browser.
export function money(value) {
  const n = Number(value);
  return Number.isFinite(n)
    ? n.toLocaleString("en-US", { style: "currency", currency: "USD" })
    : "—";
}
