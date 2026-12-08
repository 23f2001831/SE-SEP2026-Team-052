import { useEffect, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { AlignCenter, AlignLeft, ImagePlus, Palette, Sparkles, Trash2, Wand2 } from "lucide-react";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { Textarea } from "../../components/ui/textarea";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { imageBackground, removeImage, uploadImage, type CampaignDetail, type PieceDetail } from "./api";
import { usePieceAction } from "./usePieceAction";
import { useImageSrc } from "./useImageSrc";
import { canvasSize, draw, loadImage, presets, toPng, type Align, type Place, type VisualSpec } from "./visual";

/** The post's picture, and (for its editors) a visual editor: a gradient or AI picture with the headline on it. */
export function PostVisual({ piece, campaign, editable }: { piece: PieceDetail; campaign: CampaignDetail; editable: boolean }) {
  const src = useImageSrc(piece.image_url);
  const [open, setOpen] = useState(false);
  const remove = usePieceAction(campaign.id, () => removeImage(piece.id));

  return (
    <div>
      <div className="flex items-center justify-between gap-2">
        <p className="eyebrow">Visual</p>
        {editable && !open && (
          <div className="flex gap-1.5">
            {piece.image_url && (
              <Button size="sm" variant="ghost" loading={remove.isPending} onClick={() => remove.mutate(undefined)} aria-label="Remove the visual">
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            )}
            <Button size="sm" variant="outline" onClick={() => setOpen(true)}>
              <ImagePlus className="h-3.5 w-3.5" /> {piece.image_url ? "redesign" : "design a visual"}
            </Button>
          </div>
        )}
      </div>
      {open ? (
        <VisualEditor piece={piece} campaign={campaign} onDone={() => setOpen(false)} />
      ) : src ? (
        <img src={src} alt={`Visual for the ${piece.channel} post`} className="mt-2 w-full rounded-2xl border-2 border-line" />
      ) : (
        <p className="mt-1 text-xs text-muted">{editable ? "No visual yet: put the headline on a gradient or an AI picture." : "No visual for this post."}</p>
      )}
      <ErrorNote message={remove.error ? errMsg(remove.error) : undefined} />
    </div>
  );
}

function VisualEditor({ piece, campaign, onDone }: { piece: PieceDetail; campaign: CampaignDetail; onDone: () => void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const size = canvasSize(piece.channel);
  const swatches = presets(campaign.brand_kit?.palette);
  const [spec, setSpec] = useState<VisualSpec>(() => ({
    from: swatches[0][0],
    to: swatches[0][1],
    angle: 35,
    picture: null,
    shade: 0.35,
    headline: campaign.core_message?.headline || piece.body.split("\n")[0].replace(/^#\s*/, "").slice(0, 90),
    subline: campaign.core_message?.cta || campaign.cta || "",
    textColor: "#ffffff",
    size: 1,
    align: "left",
    place: "bottom",
  }));
  const [style, setStyle] = useState("");
  const set = (changes: Partial<VisualSpec>) => setSpec((s) => ({ ...s, ...changes }));

  useEffect(() => {
    if (!canvas.current) return;
    draw(canvas.current, spec);
    // The display fonts may still be loading on the first draw; draw again once they're in.
    let live = true;
    document.fonts?.ready.then(() => live && canvas.current && draw(canvas.current, spec));
    return () => {
      live = false;
    };
  }, [spec]);

  const picture = useMutation({
    mutationFn: async () => loadImage(await imageBackground(piece.id, style.trim())),
    onSuccess: (img) => set({ picture: img }),
  });
  const save = usePieceAction(campaign.id, async () => uploadImage(piece.id, await toPng(canvas.current!)));
  const failed = picture.error ?? save.error;

  return (
    <div className="mt-2 grid gap-4 md:grid-cols-[minmax(0,1fr)_16rem]">
      <canvas
        ref={canvas}
        width={size.width}
        height={size.height}
        className="w-full rounded-2xl border-2 border-line"
        role="img"
        aria-label={`Visual preview: ${spec.headline}`}
      />
      <div className="space-y-4 text-xs">
        <fieldset className="space-y-2">
          <legend className="mb-1 flex items-center gap-1 font-semibold text-muted">
            <Palette className="h-3.5 w-3.5" /> Background
          </legend>
          <div className="flex flex-wrap gap-1.5">
            {swatches.map(([a, b]) => (
              <button
                key={a + b}
                type="button"
                aria-label={`Gradient ${a} to ${b}`}
                onClick={() => set({ from: a, to: b, picture: null })}
                className={`h-7 w-7 rounded-full border-2 ${!spec.picture && spec.from === a && spec.to === b ? "border-fg" : "border-line"}`}
                style={{ background: `linear-gradient(135deg, ${a}, ${b})` }}
              />
            ))}
          </div>
          <div className="flex items-center gap-2">
            <label className="flex items-center gap-1">
              from <input type="color" value={spec.from} onChange={(e) => set({ from: e.target.value, picture: null })} aria-label="Gradient start colour" />
            </label>
            <label className="flex items-center gap-1">
              to <input type="color" value={spec.to} onChange={(e) => set({ to: e.target.value, picture: null })} aria-label="Gradient end colour" />
            </label>
          </div>
          <label className="block">
            angle
            <input type="range" min={0} max={360} value={spec.angle} onChange={(e) => set({ angle: Number(e.target.value), picture: null })} className="w-full" />
          </label>
          <div className="space-y-1.5 rounded-2xl border-2 border-dashed border-line p-2">
            <Input value={style} onChange={(e) => setStyle(e.target.value)} placeholder="AI picture style, e.g. pastel illustration" aria-label="AI picture style" maxLength={300} />
            <Button size="sm" variant="outline" className="w-full" loading={picture.isPending} onClick={() => picture.mutate()}>
              <Sparkles className="h-3.5 w-3.5" /> {spec.picture ? "draw another AI picture" : "use an AI picture"}
            </Button>
            {spec.picture && (
              <label className="block">
                darken
                <input type="range" min={0} max={0.8} step={0.05} value={spec.shade} onChange={(e) => set({ shade: Number(e.target.value) })} className="w-full" />
              </label>
            )}
          </div>
        </fieldset>

        <fieldset className="space-y-2">
          <legend className="mb-1 flex items-center gap-1 font-semibold text-muted">
            <Wand2 className="h-3.5 w-3.5" /> Text
          </legend>
          <Textarea rows={2} value={spec.headline} onChange={(e) => set({ headline: e.target.value })} aria-label="Headline" maxLength={140} />
          <Input value={spec.subline} onChange={(e) => set({ subline: e.target.value })} placeholder="Second line, e.g. the call to action" aria-label="Second line" maxLength={120} />
          <div className="flex items-center justify-between gap-2">
            <label className="flex items-center gap-1">
              colour <input type="color" value={spec.textColor} onChange={(e) => set({ textColor: e.target.value })} aria-label="Text colour" />
            </label>
            <div className="flex gap-1" role="group" aria-label="Text alignment">
              {(["left", "center"] as Align[]).map((a) => (
                <button key={a} type="button" aria-pressed={spec.align === a} onClick={() => set({ align: a })} className={`rounded-full border-2 p-1 ${spec.align === a ? "border-fg" : "border-line"}`}>
                  {a === "left" ? <AlignLeft className="h-3.5 w-3.5" /> : <AlignCenter className="h-3.5 w-3.5" />}
                  <span className="sr-only">{a}</span>
                </button>
              ))}
            </div>
          </div>
          <div className="flex gap-1" role="group" aria-label="Text position">
            {(["top", "middle", "bottom"] as Place[]).map((p) => (
              <button key={p} type="button" aria-pressed={spec.place === p} onClick={() => set({ place: p })} className={`flex-1 rounded-full border-2 py-0.5 font-semibold ${spec.place === p ? "border-fg" : "border-line text-muted"}`}>
                {p}
              </button>
            ))}
          </div>
          <label className="block">
            size
            <input type="range" min={0.7} max={1.4} step={0.05} value={spec.size} onChange={(e) => set({ size: Number(e.target.value) })} className="w-full" />
          </label>
        </fieldset>

        <ErrorNote message={failed ? errMsg(failed) : undefined} />
        <div className="flex gap-2">
          <Button size="sm" variant="ghost" onClick={onDone} disabled={save.isPending}>
            cancel
          </Button>
          <Button size="sm" className="flex-1" loading={save.isPending} onClick={() => save.mutate(undefined, { onSuccess: onDone })}>
            save visual
          </Button>
        </div>
      </div>
    </div>
  );
}
