import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

export function Section({ title, icon: Icon, action, children }: { title: string; icon: LucideIcon; action?: ReactNode; children: ReactNode }) {
  return (
    <section aria-label={title} className="min-w-0">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 font-display text-lg font-bold">
          <Icon className="h-5 w-5" /> {title}
        </h2>
        {action}
      </div>
      {children}
    </section>
  );
}
