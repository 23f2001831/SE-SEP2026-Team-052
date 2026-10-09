import type { ButtonHTMLAttributes } from "react";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "ink" | "ghost" | "outline" | "danger";
  size?: "sm" | "md";
}

export function Button({ variant = "primary", size = "md", className = "", ...rest }: Props) {
  const base =
    "inline-flex items-center justify-center gap-2 font-medium rounded-md transition-colors disabled:opacity-45 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-accent/40";
  const sizes = { sm: "text-xs px-3 py-1.5", md: "text-sm px-4 py-2" };
  const variants: Record<string, string> = {
    primary: "bg-accent text-white hover:bg-blue-700",
    ink: "bg-ink text-paper hover:bg-black",
    ghost: "text-ink hover:bg-black/5",
    outline: "border border-line text-ink hover:border-ink",
    danger: "bg-red-700 text-white hover:bg-red-800",
  };
  return <button className={`${base} ${sizes[size]} ${variants[variant]} ${className}`} {...rest} />;
}
