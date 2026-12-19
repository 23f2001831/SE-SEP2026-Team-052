import { Eye } from "lucide-react";
import { useLogoUrl } from "../studio/useImageUrl";
import { logoUrl, type Kit, type KitFields } from "./api";
import { textOn } from "./colour";
import { bodyOf, headingOf } from "./FontsCard";

/** A sample post drawn with the kit as it is being edited: logo, colours, fonts and hashtags. */
export function KitPreview({ kit, draft }: { kit: Kit; draft: KitFields }) {
  const logo = useLogoUrl(kit.logos[0] ? logoUrl(kit.id, kit.logos[0].id) : null);
  const [main = "#6D4AFF", accent = "#C6FF3D", third] = draft.palette;
  const ink = textOn(main).ink;
  const heading = headingOf(draft.fonts) || "Plus Jakarta Sans";
  const body = bodyOf(draft.fonts) || heading;
  const cta = textOn(accent).ink;

  return (
    <div className="glass rounded-3xl p-4">
      <p className="mb-3 flex items-center gap-2 text-sm font-semibold">
        <Eye className="h-4 w-4 text-grape" /> How a post looks
      </p>
      <div className="overflow-hidden rounded-2xl border-2 border-fg shadow-pop-sm">
        <div className="relative flex aspect-square flex-col justify-end gap-3 p-5" style={{ background: main, color: ink }}>
          {third && <span className="absolute -right-10 -top-10 h-40 w-40 rounded-full opacity-90" style={{ background: third }} />}
          {logo && <img src={logo} alt="" className="absolute left-4 top-4 max-h-10 max-w-[45%] object-contain" />}
          {!logo && <span className="absolute left-4 top-4 text-sm font-bold" style={{ fontFamily: `"${heading}", system-ui` }}>{draft.name}</span>}
          <p className="relative text-[28px] font-bold leading-[1.05]" style={{ fontFamily: `"${heading}", system-ui` }}>
            New season, new colours
          </p>
          <p className="relative text-sm opacity-90" style={{ fontFamily: `"${body}", system-ui` }}>
            Every piece made in small batches.
          </p>
          <span className="relative w-fit rounded-full px-4 py-1.5 text-sm font-bold" style={{ background: accent, color: cta, fontFamily: `"${body}", system-ui` }}>
            Shop the drop
          </span>
        </div>
        <div className="bg-card p-3 text-xs" style={{ fontFamily: `"${body}", system-ui` }}>
          <p>
            <b>{draft.name || "Your brand"}</b> {draft.tone ? `· ${draft.tone}` : ""}
          </p>
          {draft.hashtags.length > 0 && <p className="mt-1 font-semibold text-grape-700 dark:text-grape-100">{draft.hashtags.join(" ")}</p>}
        </div>
      </div>
      {draft.palette.length > 0 && (
        <div className="mt-3 flex h-3 overflow-hidden rounded-full border border-line">
          {draft.palette.map((c, i) => (
            <span key={i} className="flex-1" style={{ background: c }} />
          ))}
        </div>
      )}
    </div>
  );
}
