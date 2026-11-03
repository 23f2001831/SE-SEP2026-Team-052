import { TiltCard } from "../../components/motion/TiltCard";
import { roleLabel } from "../../lib/roles";
import type { Member } from "./api";

const avatarTone: Record<string, string> = {
  manager: "bg-grape text-white",
  approver: "bg-sky text-ink",
  creator: "bg-lime text-ink",
};

export function MemberCard({ m, isYou }: { m: Member; isYou: boolean }) {
  const handle = m.email.split("@")[0];
  return (
    <TiltCard className="glass h-full rounded-3xl p-5">
      <div className="flex items-center gap-3">
        <span
          aria-hidden
          className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border-2 border-fg font-display text-xl font-bold uppercase shadow-pop-sm ${avatarTone[m.role] || "bg-haze"}`}
        >
          {handle.replace(/^rishav\+/, "").charAt(0) || handle.charAt(0)}
        </span>
        <div className="min-w-0">
          <p className="truncate font-semibold">
            {handle} {isYou && <span className="text-xs text-grape">(you)</span>}
          </p>
          <p className="truncate text-xs text-muted">{m.email}</p>
        </div>
      </div>
      <p className="eyebrow mt-4">{roleLabel(m.role)}</p>
      <dl className="mt-3 grid grid-cols-3 gap-2 text-center">
        {(
          [
            ["campaigns", m.campaigns],
            ["pieces", m.pieces],
            ["reviews", m.reviews],
          ] as const
        ).map(([k, v]) => (
          <div key={k} className="glass-strong rounded-2xl py-2">
            <dd className="font-display text-lg font-bold">{v}</dd>
            <dt className="text-[11px] text-muted">{k}</dt>
          </div>
        ))}
      </dl>
    </TiltCard>
  );
}
