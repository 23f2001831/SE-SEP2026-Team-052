import { AnimatePresence, motion } from "motion/react";
import { Crown } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { Input } from "../../components/ui/input";
import { TiltCard } from "../../components/motion/TiltCard";
import { fadeUp, spring, stagger } from "../../lib/motion";
import { Chips } from "./Chips";
import { Toggle } from "./Toggle";
import type { ApprovalMode, BrandKit, Social, WorkspaceSettings } from "./api";

const REGIONS = ["eu-west", "us-east", "ap-south"];

function Field({ label, id, children }: { label: string; id: string; children: React.ReactNode }) {
  return (
    <motion.div variants={fadeUp}>
      <label htmlFor={id} className="mb-1.5 block text-sm font-semibold">
        {label}
      </label>
      {children}
    </motion.div>
  );
}

export function WorkspaceSection({ value, onChange, readOnly }: { value: WorkspaceSettings; onChange: (v: WorkspaceSettings) => void; readOnly: boolean }) {
  const modes: { id: ApprovalMode; label: string; hint: string }[] = [
    { id: "single", label: "single", hint: "one approval is enough" },
    { id: "vote", label: "vote", hint: "most reviewers must approve" },
  ];
  return (
    <motion.div variants={stagger} initial="hidden" animate="show" className="grid gap-5 md:grid-cols-2">
      <Field label="workspace name" id="ws-name">
        <Input id="ws-name" value={value.name} disabled={readOnly} onChange={(e) => onChange({ ...value, name: e.target.value })} />
      </Field>
      <Field label="region" id="ws-region">
        <select id="ws-region" className="field" value={value.region} disabled={readOnly} onChange={(e) => onChange({ ...value, region: e.target.value })}>
          {REGIONS.map((r) => (
            <option key={r}>{r}</option>
          ))}
        </select>
      </Field>
      <motion.div variants={fadeUp}>
        <p className="mb-1.5 text-sm font-semibold" id="ws-mode">approval mode</p>
        <div role="radiogroup" aria-labelledby="ws-mode" className="glass-strong relative inline-flex rounded-full p-1">
          {modes.map((m) => {
            const on = value.approval_mode === m.id;
            return (
              <button
                key={m.id}
                type="button"
                role="radio"
                aria-checked={on}
                disabled={readOnly}
                onClick={() => onChange({ ...value, approval_mode: m.id })}
                className="relative rounded-full px-4 py-1.5 text-sm font-semibold disabled:cursor-not-allowed"
              >
                {on && <motion.span layoutId="approval-pill" transition={spring} className="absolute inset-0 rounded-full bg-grape" />}
                <span className={`relative ${on ? "text-white" : ""}`}>{m.label}</span>
              </button>
            );
          })}
        </div>
        <p className="mt-1 text-xs text-muted">{modes.find((m) => m.id === value.approval_mode)?.hint}</p>
      </motion.div>
      <motion.div variants={fadeUp}>
        <p className="mb-1.5 text-sm font-semibold">plan</p>
        <TiltCard className="glass-strong inline-block rounded-2xl px-4 py-2">
          {/* TiltCard wraps its children in its own div, so the row's flex goes here. */}
          <span className="flex items-center gap-2">
            <Crown className="h-4 w-4 text-tang-700" />
            <span className="font-display font-bold">{value.plan}</span>
            <Badge tone="approved">active</Badge>
          </span>
        </TiltCard>
      </motion.div>
    </motion.div>
  );
}

export function BrandSection({ value, onChange, readOnly }: { value: BrandKit; onChange: (v: BrandKit) => void; readOnly: boolean }) {
  return (
    <motion.div variants={stagger} initial="hidden" animate="show" className="grid gap-5 md:grid-cols-2">
      <Field label="brand name" id="brand-name">
        <Input id="brand-name" value={value.name} disabled={readOnly} onChange={(e) => onChange({ ...value, name: e.target.value })} />
      </Field>
      <Field label="tone of voice" id="brand-tone">
        <Input id="brand-tone" value={value.tone} disabled={readOnly} onChange={(e) => onChange({ ...value, tone: e.target.value })} />
      </Field>
      <motion.div variants={fadeUp}>
        <Chips label="hashtags" values={value.hashtags} readOnly={readOnly} placeholder="#addone + enter" onChange={(hashtags) => onChange({ ...value, hashtags })} />
      </motion.div>
      <motion.div variants={fadeUp}>
        <Chips label="banned words" tone="bubble" values={value.banned_words} readOnly={readOnly} placeholder="word + enter" onChange={(banned_words) => onChange({ ...value, banned_words })} />
      </motion.div>
      <motion.div variants={fadeUp} className="md:col-span-2">
        <p className="mb-1.5 text-sm font-semibold">palette</p>
        <div className="flex flex-wrap gap-3">
          {value.palette.map((c, i) => (
            <motion.label key={i} whileHover={{ y: -4, rotate: -4 }} transition={spring} className="flex flex-col items-center gap-1 text-[11px] font-mono text-muted">
              <span className="relative h-12 w-12 overflow-hidden rounded-2xl border-2 border-fg shadow-pop-sm" style={{ background: c }}>
                {!readOnly && (
                  <input
                    type="color"
                    aria-label={`palette colour ${i + 1}`}
                    value={c}
                    onChange={(e) => onChange({ ...value, palette: value.palette.map((x, j) => (j === i ? e.target.value : x)) })}
                    className="absolute inset-0 cursor-pointer opacity-0"
                  />
                )}
              </span>
              {c}
            </motion.label>
          ))}
        </div>
      </motion.div>
    </motion.div>
  );
}

export function SocialsSection({ value, onToggle, readOnly, busyId }: { value: Social[]; onToggle: (id: string, connected: boolean) => void; readOnly: boolean; busyId?: string }) {
  return (
    <motion.ul variants={stagger} initial="hidden" animate="show" className="space-y-2">
      {value.map((s) => (
        <motion.li key={s.id} variants={fadeUp} layout className="glass-strong flex items-center justify-between gap-3 rounded-2xl p-3">
          <div className="flex items-center gap-3">
            <Badge tone={s.id} />
            <span className="text-sm font-semibold">{s.handle}</span>
          </div>
          <div className="flex items-center gap-3">
            <AnimatePresence mode="wait" initial={false}>
              <motion.span key={String(s.connected)} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} className="text-xs font-bold text-muted">
                {s.connected ? "connected" : "not linked"}
              </motion.span>
            </AnimatePresence>
            <Toggle label={`${s.connected ? "disconnect" : "connect"} ${s.id}`} checked={s.connected} disabled={readOnly || busyId === s.id} onChange={(v) => onToggle(s.id, v)} />
          </div>
        </motion.li>
      ))}
    </motion.ul>
  );
}
