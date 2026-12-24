import type { ButtonHTMLAttributes } from "react";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" };

export function Button({ variant = "primary", className = "", ...props }: Props) {
  const look = variant === "primary" ? "bg-teal-600 text-white" : "bg-neutral-800 text-neutral-100";
  return <button className={`rounded px-4 py-2 ${look} ${className}`} {...props} />;
}
