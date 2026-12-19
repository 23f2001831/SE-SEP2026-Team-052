import { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImagePlus, Moon, Pipette, Shapes, Sun, Trash2, Upload } from "lucide-react";
import { Button } from "../../components/ui/button";
import { toast } from "../../components/Toaster";
import { errMsg } from "../../lib/api";
import { mainColours } from "../studio/editor/draw";
import { useLogoUrl } from "../studio/useImageUrl";
import { deleteLogo, KITS_KEY, logoUrl, uploadLogo, type Kit, type Logo } from "./api";
import { Section } from "./Section";

const LABELS = ["Primary", "White", "Icon", "Wordmark", "Monochrome"];

/** The kit's logo files: upload (pick or drop), see on light and dark, delete, and take colours from one. */
export function LogosCard({ kit, readOnly, onColours }: { kit: Kit; readOnly: boolean; onColours: (colours: string[]) => void }) {
  const qc = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [label, setLabel] = useState(() => LABELS.find((l) => !kit.logos.some((x) => x.label === l)) ?? "Primary");
  const [dark, setDark] = useState(false);
  const [over, setOver] = useState(false);

  const upload = useMutation({
    mutationFn: (file: File) => uploadLogo(kit.id, file, label.trim() || "Primary"),
    onSuccess: (logo) => {
      qc.invalidateQueries({ queryKey: KITS_KEY });
      toast(`${logo.label} logo added`);
      setLabel(LABELS.find((l) => l !== logo.label && !kit.logos.some((x) => x.label === l)) ?? "");
    },
  });
  const remove = useMutation({
    mutationFn: (logo: Logo) => deleteLogo(kit.id, logo.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: KITS_KEY }),
  });
  const send = (file: File | undefined) => file && upload.mutate(file);

  return (
    <Section
      icon={Shapes}
      title="Logos"
      hint="Used exactly as uploaded, never redrawn by AI. PNG, JPEG, WebP or SVG, up to 2 MB."
      action={
        kit.logos.length > 0 && (
          <button type="button" onClick={() => setDark(!dark)} className="flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full border-2 border-line px-2.5 py-1 text-xs font-semibold hover:border-grape" aria-pressed={dark}>
            {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />} {dark ? "light" : "dark"} background
          </button>
        )
      }
    >
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {kit.logos.map((logo) => (
          <LogoTile key={logo.id} kit={kit} logo={logo} dark={dark} readOnly={readOnly} busy={remove.isPending} onRemove={() => remove.mutate(logo)} onColours={onColours} />
        ))}
        {!readOnly && kit.logos.length < 10 && (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setOver(true);
            }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setOver(false);
              send(e.dataTransfer.files[0]);
            }}
            className={`flex flex-col gap-2 rounded-2xl border-2 border-dashed p-3 ${over ? "border-grape bg-grape/5" : "border-line"}`}
          >
            <input
              aria-label="logo label"
              list="logo-labels"
              value={label}
              maxLength={80}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="label, e.g. White"
              className="field !py-1.5 text-xs"
            />
            <datalist id="logo-labels">
              {LABELS.map((l) => (
                <option key={l} value={l} />
              ))}
            </datalist>
            <input
              ref={input}
              type="file"
              accept="image/png,image/jpeg,image/webp,image/svg+xml"
              className="hidden"
              aria-label="logo file"
              onChange={(e) => {
                send(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
            <Button size="sm" variant="outline" loading={upload.isPending} disabled={!label.trim()} onClick={() => input.current?.click()}>
              <Upload className="h-3.5 w-3.5" /> upload a logo
            </Button>
            <p className="text-center text-[11px] text-muted">or drop a file here</p>
          </div>
        )}
      </div>
      {kit.logos.length === 0 && readOnly && <p className="text-sm text-muted">No logos yet. A Manager can add them.</p>}
      {(upload.error || remove.error) && <p className="mt-2 text-xs font-medium text-bubble-700">{errMsg(upload.error ?? remove.error)}</p>}
    </Section>
  );
}

function LogoTile({ kit, logo, dark, readOnly, busy, onRemove, onColours }: {
  kit: Kit; logo: Logo; dark: boolean; readOnly: boolean; busy: boolean; onRemove: () => void; onColours: (c: string[]) => void;
}) {
  const src = useLogoUrl(logoUrl(kit.id, logo.id));
  const takeColours = () => {
    if (!src) return;
    const img = new Image();
    img.onload = () => {
      const found = mainColours(img, 5);
      if (found.length) onColours(found);
      else toast("No clear colours in that logo (it's all white, black or see-through)");
    };
    img.src = src;
  };
  return (
    <div className="glass-strong flex flex-col gap-2 rounded-2xl p-2">
      <div className={`${dark ? "checker-dark" : "checker"} flex h-24 items-center justify-center rounded-xl p-3`}>
        {src ? <img src={src} alt={`${logo.label} logo`} className="max-h-full max-w-full object-contain" /> : <ImagePlus className="h-5 w-5 text-muted" />}
      </div>
      <div className="flex items-center justify-between gap-1 px-1">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">{logo.label}</p>
          <p className="truncate text-[11px] text-muted" title={logo.filename}>
            {logo.content_type.replace("image/", "").replace("+xml", "").toUpperCase()} · {Math.max(1, Math.round(logo.size_bytes / 1024))} KB
          </p>
        </div>
        <div className="flex shrink-0">
          {!readOnly && (
            <button type="button" onClick={takeColours} title="Take colours from this logo" aria-label={`take colours from the ${logo.label} logo`} className="rounded-full p-1.5 text-muted hover:bg-grape/10 hover:text-grape">
              <Pipette className="h-4 w-4" />
            </button>
          )}
          {!readOnly && (
            <button
              type="button"
              disabled={busy}
              onClick={() => confirm(`Delete the ${logo.label} logo? Campaigns using it go back to no logo.`) && onRemove()}
              aria-label={`delete the ${logo.label} logo`}
              className="rounded-full p-1.5 text-muted hover:bg-bubble/15 hover:text-bubble-700"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
