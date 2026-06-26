import { cn } from "@/lib/utils";

interface TactileButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  children: React.ReactNode;
  variant?: "default" | "primary";
}

export function TactileButton({
  className,
  children,
  variant = "default",
  ...props
}: TactileButtonProps) {
  return (
    <button
      className={cn("btn-tactile", className)}
      style={
        variant === "primary"
          ? { background: "linear-gradient(135deg, rgba(183,155,255,.4), rgba(38,230,192,.3))" }
          : undefined
      }
      {...props}
    >
      {children}
    </button>
  );
}
