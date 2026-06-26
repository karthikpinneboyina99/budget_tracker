import { cn } from "@/lib/utils";

type PillStatus = "ok" | "caution" | "over" | "purple";

interface StatusPillProps {
  status: PillStatus;
  children: React.ReactNode;
  className?: string;
}

const variants: Record<PillStatus, string> = {
  ok:      "status-pill status-pill-ok",
  caution: "status-pill status-pill-caution",
  over:    "status-pill status-pill-over",
  purple:  "status-pill status-pill-purple",
};

export function StatusPill({ status, children, className }: StatusPillProps) {
  return (
    <span className={cn(variants[status], className)}>
      {children}
    </span>
  );
}
