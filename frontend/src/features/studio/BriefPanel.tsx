import { useEffect } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { createPortal } from "react-dom";
import { AnimatePresence, motion } from "motion/react";
import { AlertTriangle, NotebookPen, X } from "lucide-react";
import { errMsg } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";
import { campaignKey, updateCampaign, type CampaignDetail } from "./api";
import { useLogoUrl } from "./useImageUrl";

/**
 * The whole brief in a panel that slides in from the right, so it can be read properly without pushing the
 * studio down. Opened from the "brief" button in the studio header.
 */
const helperList = (c: CampaignDetail, role: "creator" | "approver") =>
  (c.helpers ?? []).filter((h) => h.role === role).map((h) => h.email).join(", ") || "none";

export function BriefPanel({ campaign: c, open, onClose }: { campaign: CampaignDetail; open: boolean; onClose: () => void }) {
  useEffect(() => {
    if (!open) return;
    const fn = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", fn);
    return () => window.removeEventListener("keydown", fn);
  }, [open, onClose]);

  const details: [string, string | undefined | null][] = [
    ["Goal", c.objectives],
    ["Audience", c.audience],
    ["Offer", c.offer],
    ["Call to action", c.cta],
    ["Brand kit", c.brand_kit?.name],
    ["Creator assigned", c.owner_email],
    ["Approver assigned", c.approver_email || "None yet: the Managers review its posts"],
    ["Helping creators", helperList(c, "creator")],
    ["Helping approvers", helperList(c, "approver")],
  ];
  const missing = c.can_edit && c.brief_check && !c.brief_check.ready ? c.brief_check.messages.filter((m) => m.startsWith("Add ")) : [];

  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-label="Campaign brief">
          <motion.div className="absolute inset-0 bg-ink/30 backdrop-blur-[2px]" onClick={onClose} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} />
          <motion.aside
            className="no-scrollbar absolute inset-y-0 right-0 w-full max-w-md overflow-y-auto border-l-2 border-fg bg-card p-6 shadow-pop"
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 380, damping: 36 }}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="eyebrow">Campaign brief</p>
                <h2 className="font-display text-2xl font-bold tracking-tight">{c.title}</h2>
              </div>
              <button type="button" onClick={onClose} aria-label="Close" className="rounded-full p-1.5 text-muted hover:bg-haze hover:text-fg">
                <X className="h-5 w-5" />
              </button>
            </div>

            <p className="mt-4 text-[15px] leading-relaxed">{c.brief}</p>

            {c.notes && (
              <div className="mt-4 rounded-2xl border border-grape/30 bg-grape/5 p-3 text-sm">
                <p className="flex items-center gap-1.5 text-xs font-semibold text-grape-700 dark:text-grape-100">
                  <NotebookPen className="h-3.5 w-3.5" /> Note from the Manager
                </p>
                <p className="mt-1">{c.notes}</p>
              </div>
            )}

            {missing.length > 0 && (
              <p className="mt-4 flex items-start gap-1.5 rounded-2xl border border-tang/40 bg-tang-50 p-3 text-xs font-medium text-tang-700">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> Before generating: {missing.join(" ")}
              </p>
            )}

            <dl className="mt-5 divide-y divide-line border-y border-line text-sm">
              {details.map(([label, value]) => (
                <div key={label} className="grid grid-cols-[120px_1fr] gap-3 py-2">
                  <dt className="text-muted">{label}</dt>
                  <dd>{value || <span className="text-muted">not set</span>}</dd>
                </div>
              ))}
            </dl>

            <LogoPicker campaign={c} />

            {c.core_message && (
              <div className="mt-5">
                <p className="eyebrow mb-1">Core message</p>
                <p className="font-display text-lg font-bold">{c.core_message.headline}</p>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                  {c.core_message.key_points.map((k) => (
                    <li key={k}>{k}</li>
                  ))}
                </ul>
                <p className="mt-2 text-sm text-muted">Closes on “{c.core_message.cta}”</p>
              </div>
            )}
          </motion.aside>
        </div>
      )}
    </AnimatePresence>,
    document.body
  );
}

/** The brand kit's logos; the campaign's own is ringed. With several, a Manager picks one (the brief check asks for it). */
function LogoPicker({ campaign: c }: { campaign: CampaignDetail }) {
  const qc = useQueryClient();
  const isManager = useAuth().user?.role === "manager"; // the brief, logo included, is the Manager's
  const pick = useMutation({
    mutationFn: (logoId: string) => updateCampaign(c.id, { logo_id: logoId }),
    onSuccess: (data) => qc.setQueryData(campaignKey(c.id), data),
  });
  const logos = c.brand_kit?.logos ?? [];
  if (!c.brand_kit || !logos.length) return null;
  const chosen = c.logo_id ?? (logos.length === 1 ? logos[0].id : null);
  return (
    <div className="mt-5">
      <p className="eyebrow mb-2">Logo</p>
      <div className="flex flex-wrap gap-2">
        {logos.map((l) => (
          <LogoChoice
            key={l.id}
            url={`/brand-kits/${c.brand_kit!.id}/logos/${l.id}`}
            label={l.label}
            on={String(chosen) === String(l.id)}
            disabled={!isManager || pick.isPending}
            onPick={() => pick.mutate(l.id)}
          />
        ))}
      </div>
      {pick.error && <p className="mt-1 text-xs text-bubble-700">{errMsg(pick.error)}</p>}
    </div>
  );
}

function LogoChoice({ url, label, on, disabled, onPick }: { url: string; label: string; on: boolean; disabled: boolean; onPick: () => void }) {
  const src = useLogoUrl(url);
  return (
    <button
      type="button"
      onClick={onPick}
      disabled={disabled || on}
      aria-pressed={on}
      className={`flex w-24 flex-col items-center gap-1 rounded-2xl border-2 p-2 text-xs font-semibold disabled:cursor-default ${on ? "border-grape bg-grape/5" : "border-line hover:border-grape/50"}`}
    >
      <span className="checker flex h-12 w-full items-center justify-center rounded-xl">
        {src && <img src={src} alt="" className="max-h-10 max-w-[80px] object-contain" />}
      </span>
      {label}
    </button>
  );
}
