const formatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});

/** Format a rupee float (e.g. 1234.56) → "₹1,234.56" (en-IN grouping) */
export function formatINR(rupees: number): string {
  return formatter.format(rupees);
}

/** Format paise integer (e.g. 123456) → "₹1,234.56" */
export function formatPaise(paise: number): string {
  return formatter.format(paise / 100);
}
