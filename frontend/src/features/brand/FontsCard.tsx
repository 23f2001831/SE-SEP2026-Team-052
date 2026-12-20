import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FileType2, LibraryBig, Trash2, Type, Upload } from "lucide-react";
import { Button } from "../../components/ui/button";
import { toast } from "../../components/Toaster";
import { errMsg } from "../../lib/api";
import { FONTS, loadFont, loadFontFile } from "../studio/editor/draw";
import { styleOf } from "../studio/editor/fontLibrary";
import { FontLibrary } from "./FontLibrary";
import { deleteFont, fontUrl, KITS_KEY, uploadFont, type Font, type Kit } from "./api";
import { Section } from "./Section";

export const headingOf = (fonts: Font[]) => fonts.find((f) => f.usage === "headings")?.name ?? fonts[0]?.name ?? "";
export const bodyOf = (fonts: Font[]) => fonts.find((f) => f.usage === "body")?.name ?? fonts[1]?.name ?? headingOf(fonts);

/** Loads every font the kit names (its own files first), and bumps a counter as each arrives so samples redraw. */
export function useKitFonts(kit: Kit, names: string[]) {
  const [, setReady] = useState(0);
  const key = names.join("|");
  useEffect(() => {
    kit.font_files.forEach((f) => loadFontFile(f.family, fontUrl(kit.id, f.id)).then(() => setReady((n) => n + 1)));
    names.forEach((n) => n && loadFont(n).then(() => setReady((x) => x + 1)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kit.id, kit.font_files, key]);
}

/**
 * A heading and a body font, from Google Fonts or the brand's own uploaded files, each with a live sample.
 * The image editor offers them first.
 */
export function FontsCard({ kit, fonts, readOnly, onChange }: { kit: Kit; fonts: Font[]; readOnly: boolean; onChange: (f: Font[]) => void }) {
  const heading = headingOf(fonts);
  const body = bodyOf(fonts);
  const [browsing, setBrowsing] = useState<"headings" | "body" | null>(null);
  useKitFonts(kit, [heading, body]);

  const set = (usage: "headings" | "body", name: string) => {
    const others = fonts.filter((f) => f.usage !== "headings" && f.usage !== "body");
    const next = { headings: heading, body, [usage]: name };
    onChange([
      ...(next.headings ? [{ name: next.headings, usage: "headings" }] : []),
      ...(next.body ? [{ name: next.body, usage: "body" }] : []),
      ...others,
    ]);
  };
  const choices = [...new Set([...kit.font_files.map((f) => f.family), ...FONTS])];

  return (
    <Section icon={Type} title="Fonts" hint="Browse the library of popular fonts, type any Google Font's name, or upload the brand's own file below.">
      <datalist id="brand-font-choices">
        {choices.map((f) => (
          <option key={f} value={f} />
        ))}
      </datalist>
      <div className="grid gap-3 sm:grid-cols-2">
        <FontSlot label="Headings" value={heading} readOnly={readOnly} onChange={(v) => set("headings", v)} onBrowse={() => setBrowsing("headings")}>
          <p className="font-bold leading-tight" style={{ fontFamily: `"${heading}", system-ui`, fontSize: 26 }}>
            New season, new colours
          </p>
        </FontSlot>
        <FontSlot label="Body" value={body} readOnly={readOnly} onChange={(v) => set("body", v)} onBrowse={() => setBrowsing("body")}>
          <p className="text-sm leading-relaxed" style={{ fontFamily: `"${body}", system-ui` }}>
            Lighter fabrics and bolder colours, every piece made in small batches.
          </p>
        </FontSlot>
      </div>
      <FontFiles kit={kit} readOnly={readOnly} />
      {browsing && (
        <FontLibrary
          open
          usage={browsing}
          current={browsing === "headings" ? heading : body}
          ownFonts={kit.font_files.map((f) => f.family)}
          onClose={() => setBrowsing(null)}
          onPick={(name) => {
            set(browsing, name);
            setBrowsing(null);
          }}
        />
      )}
    </Section>
  );
}

function FontSlot({ label, value, readOnly, onChange, onBrowse, children }: {
  label: string; value: string; readOnly: boolean; onChange: (v: string) => void; onBrowse: () => void; children: React.ReactNode;
}) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const commit = () => {
    const name = text.replace(/[^A-Za-z0-9 ]+/g, "").replace(/\s+/g, " ").trim().slice(0, 60);
    if (name !== value) onChange(name);
    setText(name);
  };
  return (
    <div className="glass-strong rounded-2xl p-3">
      <div className="mb-1 flex items-center justify-between">
        <label className="text-xs font-semibold text-muted" htmlFor={`font-${label}`}>
          {label} {styleOf(value) && <span className="font-normal">· {styleOf(value)!.label.toLowerCase()}</span>}
        </label>
        {!readOnly && (
          <button type="button" onClick={onBrowse} className="flex items-center gap-1 rounded-full bg-ink px-2.5 py-0.5 text-[11px] font-semibold text-white hover:bg-black">
            <LibraryBig className="h-3 w-3" /> browse fonts
          </button>
        )}
      </div>
      <input
        id={`font-${label}`}
        list="brand-font-choices"
        value={text}
        disabled={readOnly}
        placeholder="e.g. Inter"
        onChange={(e) => setText(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
        className="field mb-2 !py-1.5 text-sm"
      />
      {children}
    </div>
  );
}

/** The kit's uploaded font files: what's there, delete, and upload a new one (TTF, OTF, WOFF, WOFF2). */
function FontFiles({ kit, readOnly }: { kit: Kit; readOnly: boolean }) {
  const qc = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [family, setFamily] = useState("");
  const upload = useMutation({
    // Letters, digits and spaces only, so the name works the same in CSS, the canvas and the picker above.
    mutationFn: () => uploadFont(kit.id, file!, family.replace(/[^A-Za-z0-9 ]+/g, "").replace(/\s+/g, " ").trim(), ""),
    onSuccess: (f) => {
      qc.invalidateQueries({ queryKey: KITS_KEY });
      toast(`${f.family} added: pick it above for headings or body`);
      setFile(null);
      setFamily("");
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => deleteFont(kit.id, id),
    onSuccess: () => qc.invalidateQueries({ queryKey: KITS_KEY }),
  });
  if (readOnly && !kit.font_files.length) return null;

  return (
    <div className="mt-4">
      <p className="mb-2 text-xs font-semibold text-muted">The brand's own font files</p>
      <ul className="space-y-1.5">
        {kit.font_files.map((f) => (
          <li key={f.id} className="glass-strong flex items-center gap-3 rounded-xl px-3 py-2">
            <FileType2 className="h-4 w-4 shrink-0 text-grape" />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold" style={{ fontFamily: `"${f.family}", system-ui` }}>
                {f.family}
              </span>
              <span className="block truncate text-[11px] text-muted">
                {f.filename} · {Math.max(1, Math.round(f.size_bytes / 1024))} KB
              </span>
            </span>
            {!readOnly && (
              <button
                type="button"
                disabled={remove.isPending}
                onClick={() => confirm(`Delete the ${f.family} font file?`) && remove.mutate(f.id)}
                aria-label={`delete the ${f.family} font`}
                className="rounded-full p-1.5 text-muted hover:bg-bubble/15 hover:text-bubble-700"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            )}
          </li>
        ))}
      </ul>
      {!readOnly && kit.font_files.length < 6 && (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <input
            ref={input}
            type="file"
            accept=".ttf,.otf,.woff,.woff2"
            className="hidden"
            aria-label="font file"
            onChange={(e) => {
              const f = e.target.files?.[0] ?? null;
              setFile(f);
              if (f && !family) setFamily(f.name.replace(/\.(ttf|otf|woff2?)$/i, "").replace(/[-_]+/g, " ").replace(/[^A-Za-z0-9 ]+/g, "").trim().slice(0, 60));
              e.target.value = "";
            }}
          />
          <Button size="sm" variant="outline" onClick={() => input.current?.click()}>
            <Upload className="h-3.5 w-3.5" /> {file ? file.name : "choose a font file"}
          </Button>
          {file && (
            <>
              <input aria-label="font name" value={family} maxLength={60} onChange={(e) => setFamily(e.target.value)} placeholder="name to pick it by" className="field !w-44 !py-1.5 text-xs" />
              <Button size="sm" loading={upload.isPending} disabled={!family.trim()} onClick={() => upload.mutate()}>
                upload
              </Button>
            </>
          )}
        </div>
      )}
      {(upload.error || remove.error) && <p className="mt-2 text-xs font-medium text-bubble-700">{errMsg(upload.error ?? remove.error)}</p>}
    </div>
  );
}
