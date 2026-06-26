import { formatPaise } from "@/lib/currency";

interface Props {
  amount: number;       // paise, negative = expense
  currency: string;
  amountInr?: number | null;
}

export function AmountCell({ amount, currency, amountInr }: Props) {
  const isExpense = amount < 0;
  const displayPaise = currency === "INR" ? amount : (amountInr ?? null);
  const color = isExpense ? "var(--coral)" : "var(--teal)";

  return (
    <div className="text-right tabular-nums">
      {displayPaise !== null ? (
        <span className="num font-medium" style={{ color }}>
          {isExpense ? "−" : "+"}{formatPaise(Math.abs(displayPaise))}
        </span>
      ) : (
        <span className="text-muted text-xs">—</span>
      )}
      {currency !== "INR" && (
        <span
          className="block text-xs mt-0.5"
          style={{ color: "var(--amber)", opacity: 0.85 }}
        >
          {currency} {(Math.abs(amount) / 100).toLocaleString()}
        </span>
      )}
    </div>
  );
}
