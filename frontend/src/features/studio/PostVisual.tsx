import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImagePlus, Palette, Sparkles, Trash2, Upload, Wand2 } from "lucide-react";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import {
  campaignKey,
  deletePieceImage,
  generatePieceBackground,
  generatePieceImage,
  uploadPieceImage,
  type CampaignDetail,
  type PieceDetail,
} from "./api";
import { useImageSrc } from "./useImageSrc";
import { canvasToPngBlob, renderVisualToCanvas, type VisualConfig } from "./visual";

const DEFAULT_PRESETS: [string, string][] = [
  ["#6D4AFF", "#FF4FA3"],
  ["#111827", "#6D4AFF"],
  ["#0F766E", "#C6FF3D"],
  ["#EA580C", "#FACC15"],
];

export function PostVisual({
  piece,
  campaign,
  editable,
}: {
  piece: PieceDetail;
  campaign: CampaignDetail;
  editable: boolean;
}) {
  const qc = useQueryClient();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const imgSrc = useImageSrc(piece.image_url);
  const [designerOpen, setDesignerOpen] = useState(false);

  const palette = campaign.brand_kit?.palette ?? [];
  const [cfg, setCfg] = useState<VisualConfig>(() => ({
    colorA: palette[0] || "#6D4AFF",
    colorB: palette[1] || "#FF4FA3",
    angle: 135,
    headline: campaign.core_message?.headline || campaign.title,
    subline: campaign.cta || campaign.core_message?.cta || "",
    textColor: "#FFFFFF",
    align: "left",
    place: "middle",
    darken: 20,
    backgroundDataUrl: null,
  }));

  useEffect(() => {
    if (!designerOpen || !canvasRef.current) return;
    renderVisualToCanvas(canvasRef.current, piece.channel, cfg);
  }, [designerOpen, piece.channel, cfg]);

  const applyPost = (updated: PieceDetail) => {
    qc.setQueryData<CampaignDetail>(campaignKey(campaign.id), (c) =>
      c ? { ...c, pieces: c.pieces.map((p) => (p.id === updated.id ? updated : p)) } : c
    );
    qc.invalidateQueries({ queryKey: ["content"] });
  };

  const autoGen = useMutation({
    mutationFn: () => generatePieceImage(piece.id),
    onSuccess: applyPost,
  });

  const bgGen = useMutation({
    mutationFn: () => generatePieceBackground(piece.id),
    onSuccess: (dataUrl) => setCfg((prev) => ({ ...prev, backgroundDataUrl: dataUrl })),
  });

  const saveCanvas = useMutation({
    mutationFn: async () => {
      if (!canvasRef.current) throw new Error("Canvas not ready");
      await renderVisualToCanvas(canvasRef.current, piece.channel, cfg);
      const blob = await canvasToPngBlob(canvasRef.current);
      return uploadPieceImage(piece.id, blob);
    },
    onSuccess: (updated) => {
      applyPost(updated);
      setDesignerOpen(false);
    },
  });

  const uploadFile = useMutation({
    mutationFn: (file: File) => uploadPieceImage(piece.id, file),
    onSuccess: applyPost,
  });

  const remove = useMutation({
    mutationFn: () => deletePieceImage(piece.id),
    onSuccess: applyPost,
  });

  const busy = autoGen.isPending || bgGen.isPending || saveCanvas.isPending || uploadFile.isPending || remove.isPending;
  const error = [autoGen, bgGen, saveCanvas, uploadFile, remove].find((m) => m.error)?.error;
  const presets = palette.length >= 2 ? [[palette[0], palette[1]], ...DEFAULT_PRESETS] : DEFAULT_PRESETS;

  return (
    <div className="mt-4 rounded-2xl border border-line bg-card/60 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-xs font-semibold">
          <ImagePlus className="h-3.5 w-3.5 text-bubble" /> Post image
        </p>
        {editable && (
          <div className="flex flex-wrap gap-1.5">
            <Button type="button" size="sm" variant="lime" loading={autoGen.isPending} disabled={busy} onClick={() => autoGen.mutate()}>
              <Sparkles className="h-3.5 w-3.5" /> generate image
            </Button>
            <Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => setDesignerOpen((o) => !o)}>
              <Palette className="h-3.5 w-3.5" /> {designerOpen ? "close designer" : "visual designer"}
            </Button>
            <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={() => fileRef.current?.click()}>
              <Upload className="h-3.5 w-3.5" /> upload
            </Button>
            {piece.image_url && (
              <Button type="button" size="sm" variant="ghost" loading={remove.isPending} disabled={busy} onClick={() => remove.mutate()} aria-label="Remove post image">
                <Trash2 className="h-3.5 w-3.5 text-bubble" />
              </Button>
            )}
            <input
              ref={fileRef}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) uploadFile.mutate(file);
                e.target.value = "";
              }}
            />
          </div>
        )}
      </div>

      <ErrorNote message={error ? errMsg(error) : undefined} />

      {imgSrc && !designerOpen && (
        <div className="mt-3 overflow-hidden rounded-xl border border-line bg-black/5">
          <img src={imgSrc} alt={`${piece.channel} post visual`} className="max-h-56 w-full object-contain" />
        </div>
      )}

      {!imgSrc && !designerOpen && (
        <p className="mt-2 text-xs text-muted">
          No image attached yet. Generate one or design a branded graphic so it publishes with the caption.
        </p>
      )}

      {designerOpen && editable && (
        <div className="mt-3 grid gap-4 border-t border-line pt-3 md:grid-cols-[minmax(0,1fr)_220px]">
          <div className="space-y-2.5 text-xs">
            <div>
              <label className="mb-1 block font-semibold">Headline</label>
              <Input value={cfg.headline} onChange={(e) => setCfg({ ...cfg, headline: e.target.value })} maxLength={120} />
            </div>
            <div>
              <label className="mb-1 block font-semibold">Call to action / subline</label>
              <Input value={cfg.subline} onChange={(e) => setCfg({ ...cfg, subline: e.target.value })} maxLength={140} />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">Presets:</span>
              {presets.map(([a, b], i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => setCfg({ ...cfg, colorA: a, colorB: b, backgroundDataUrl: null })}
                  className="h-6 w-10 rounded-lg border-2 border-fg"
                  style={{ background: `linear-gradient(135deg, ${a}, ${b})` }}
                  aria-label={`Gradient preset ${i + 1}`}
                />
              ))}
              <input type="color" aria-label="Primary gradient color" value={cfg.colorA} onChange={(e) => setCfg({ ...cfg, colorA: e.target.value })} className="h-6 w-8 cursor-pointer rounded border border-line" />
              <input type="color" aria-label="Secondary gradient color" value={cfg.colorB} onChange={(e) => setCfg({ ...cfg, colorB: e.target.value })} className="h-6 w-8 cursor-pointer rounded border border-line" />
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-1.5">
                <span>Darken</span>
                <input type="range" min={0} max={70} value={cfg.darken} onChange={(e) => setCfg({ ...cfg, darken: Number(e.target.value) })} />
              </label>
              <select className="field py-1 text-xs" value={cfg.align} onChange={(e) => setCfg({ ...cfg, align: e.target.value as "left" | "center" })}>
                <option value="left">Align left</option>
                <option value="center">Align center</option>
              </select>
              <select className="field py-1 text-xs" value={cfg.place} onChange={(e) => setCfg({ ...cfg, place: e.target.value as "top" | "middle" | "bottom" })}>
                <option value="top">Top</option>
                <option value="middle">Middle</option>
                <option value="bottom">Bottom</option>
              </select>
            </div>
            <div className="flex flex-wrap gap-2 pt-1">
              <Button type="button" size="sm" variant="outline" loading={bgGen.isPending} disabled={busy} onClick={() => bgGen.mutate()}>
                <Wand2 className="h-3.5 w-3.5" /> AI background
              </Button>
              <Button type="button" size="sm" variant="lime" loading={saveCanvas.isPending} disabled={busy} onClick={() => saveCanvas.mutate()}>
                save visual
              </Button>
            </div>
          </div>
          <div className="flex flex-col items-center">
            <canvas ref={canvasRef} className="w-full rounded-xl border-2 border-fg shadow-pop-sm" />
            <span className="mt-1 text-[10px] text-muted">
              {piece.channel === "instagram" ? "1080 × 1080" : "1200 × 628"} PNG
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
