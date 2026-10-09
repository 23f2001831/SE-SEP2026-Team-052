import type { ReactNode } from "react";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-lg border border-line bg-white shadow-[0_1px_2px_rgba(17,18,16,0.06)] ${className}`}>
      {children}
    </div>
  );
}
