"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard, Upload, Receipt, PiggyBank,
  RefreshCcw, BarChart3, Target, Lightbulb, Settings,
} from "lucide-react";

const NAV = [
  { href: "/",              label: "Overview",      icon: LayoutDashboard },
  { href: "/transactions",  label: "Transactions",  icon: Receipt },
  { href: "/budget",        label: "Budget",        icon: PiggyBank },
  { href: "/subscriptions", label: "Subscriptions", icon: RefreshCcw },
  { href: "/insights",      label: "Insights",      icon: BarChart3 },
  { href: "/goals",         label: "Goals",         icon: Target },
  { href: "/savings-plan",  label: "Savings Plan",  icon: Lightbulb },
  { href: "/upload",        label: "Upload",        icon: Upload },
  { href: "/settings",      label: "Settings",      icon: Settings },
] as const;

const S = {
  aside: {
    width: 220,
    minWidth: 220,
    flexShrink: 0,
    height: "100vh",
    position: "sticky" as const,
    top: 0,
    zIndex: 10,
    display: "flex",
    flexDirection: "column" as const,
    background: "#0D0D14",
    borderRight: "1px solid #1F2937",
    overflowY: "auto" as const,
  },
  header: {
    padding: "16px 16px 14px",
    borderBottom: "1px solid #1F2937",
  },
  logo: {
    fontSize: 15,
    fontWeight: 600,
    color: "#fafafa",
    letterSpacing: "-0.01em",
  },
  nav: {
    padding: 8,
    display: "flex",
    flexDirection: "column" as const,
    gap: 1,
    flex: 1,
  },
  link: (active: boolean): React.CSSProperties => ({
    display: "flex",
    alignItems: "center",
    gap: 9,
    padding: "7px 10px",
    borderRadius: 6,
    fontSize: 13,
    fontWeight: active ? 500 : 400,
    color: active ? "#b79bff" : "#6b7280",
    background: active ? "rgba(183,155,255,0.1)" : "transparent",
    textDecoration: "none",
    transition: "background 0.1s, color 0.1s",
  }),
};

export function Sidebar() {
  const path = usePathname();

  return (
    <aside style={S.aside}>
      <div style={S.header}>
        <span style={S.logo}>SpendLens</span>
      </div>
      <nav style={S.nav}>
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = path === href;
          return (
            <Link
              key={href}
              href={href}
              style={S.link(active)}
              onMouseEnter={(e) => {
                if (!active) {
                  (e.currentTarget as HTMLElement).style.background = "#1F2937";
                  (e.currentTarget as HTMLElement).style.color = "#e5e7eb";
                }
              }}
              onMouseLeave={(e) => {
                if (!active) {
                  (e.currentTarget as HTMLElement).style.background = "transparent";
                  (e.currentTarget as HTMLElement).style.color = "#6b7280";
                }
              }}
            >
              <Icon size={15} strokeWidth={active ? 2 : 1.75} />
              {label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
