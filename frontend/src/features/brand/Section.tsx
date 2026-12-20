import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

/** One card on the Brand page: a title with an icon, a line on what it's for, then its contents. */
export function Section({ icon: Icon, title, hint, children, action }: { icon: LucideIcon; title: string; hint: string; children: ReactNode; action?: ReactNode }) {
  return (
    <section className="glass rounded-3xl p-4 md:p-5" aria-label={title}>
      <div className="mb-3 flex items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 font-display text-lg font-bold">
            <Icon className="h-4 w-4 text-grape" /> {title}
          </h2>
          <p className="text-xs text-muted">{hint}</p>
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
