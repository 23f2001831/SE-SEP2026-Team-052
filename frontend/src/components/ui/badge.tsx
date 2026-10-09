const tones: Record<string, string> = {
  draft: "bg-stone-100 text-stone-700 border-stone-200",
  in_review: "bg-amber-50 text-amber-800 border-amber-200",
  approved: "bg-emerald-50 text-emerald-800 border-emerald-200",
  scheduled: "bg-blue-50 text-blue-800 border-blue-200",
  published: "bg-neutral-800 text-white border-neutral-800",
  rejected: "bg-red-50 text-red-800 border-red-200",
  changes_requested: "bg-orange-50 text-orange-800 border-orange-200",
  blog: "bg-paper text-ink border-line",
  linkedin: "bg-[#0A66C2]/10 text-[#0A66C2] border-[#0A66C2]/30",
  facebook: "bg-[#1877F2]/10 text-[#1877F2] border-[#1877F2]/30",
  instagram: "bg-[#E1306C]/10 text-[#C13584] border-[#E1306C]/30",
};

export function Badge({ tone, children }: { tone: string; children: React.ReactNode }) {
  const cls = tones[tone] || "bg-stone-100 text-stone-700 border-stone-200";
  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${cls}`}>
      {children}
    </span>
  );
}
