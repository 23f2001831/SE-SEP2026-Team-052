import { motion } from "motion/react";

/** Pill switch with a springy knob. */
export function Toggle({ checked, onChange, label, disabled }: { checked: boolean; onChange: (v: boolean) => void; label: string; disabled?: boolean }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative flex h-7 w-12 shrink-0 items-center rounded-full border-2 border-fg px-0.5 transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${checked ? "justify-end bg-lime" : "justify-start bg-haze"}`}
    >
      <motion.span layout transition={{ type: "spring", stiffness: 600, damping: 30 }} className="h-5 w-5 rounded-full bg-ink" />
    </button>
  );
}
