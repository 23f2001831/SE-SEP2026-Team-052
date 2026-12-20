import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Check, CheckCircle2, Download, Eye, ImageIcon, ImageOff, LayoutTemplate, Palette, PenTool, Sparkles, Upload, Wand2 } from "lucide-react";
import { Pipeline, type Frame, type Stage } from "./AiPipeline";
import { Scorecard } from "../review/Scorecard";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { ErrorNote } from "../../components/ui/error";
import { api, errMsg } from "../../lib/api";
import {
  campaignKey, makeAiImage, pickImage, removeImage, suggestImageIdeas, uploadImage,
  type CampaignDetail, type ImageCritique, type ImageStyle, type PieceDetail, type PostImage,
} from "./api";
import {
  POST_SIZES, canvasPng, drawGradient, drawTemplate, gradientPresets, loadImage,
  type GradientSpec, type GradientStyle, type Layout, type TemplateSpec,
} from "./imageArt";
import { usePieceAction } from "./usePieceAction";
import { useImageUrl } from "./useImageUrl";
import { ImageEditor, type EditorStart } from "./editor/ImageEditor";

/** What the image box needs from the campaign: the brand's name, colours and logo, and the words to start from. */
export interface ImageLook {
  brand: string;
  palette: string[];
  logoUrl: string | null; // the campaign's brand-kit logo, drawn exactly as uploaded
  headline: string;
  sub: string;
  cta: string;
  fonts?: string[]; // the brand kit's fonts, offered first in the image editor
  headingFont?: string; // the kit's font for headlines
  bodyFont?: string; // the kit's font for other text
  fontFiles?: { family: string; url: string }[]; // the brand's own font files, loaded before drawing
}

type Mode = "ai" | "gradient" | "template";
const MODES: { mode: Mode; label: string; icon: typeof Sparkles }[] = [
  { mode: "ai", label: "AI image", icon: Sparkles },
  { mode: "gradient", label: "Gradient", icon: Palette },
  { mode: "template", label: "Template", icon: LayoutTemplate },
];
const STYLES: { style: ImageStyle; label: string }[] = [
  { style: "illustration", label: "flat illustration" },
  { style: "photo", label: "photo" },
  { style: "3d", label: "3D" },
  { style: "minimal", label: "minimal" },
];
const LAYOUTS: { layout: Layout; label: string }[] = [
  { layout: "headline", label: "headline" },
  { layout: "stat", label: "big number" },
  { layout: "offer", label: "offer" },
  { layout: "quote", label: "quote" },
];

/**
 * The post's image, in its own box under the text: an AI picture you can keep changing, a gradient from the
 * brand colours, or a template with your words and logo over either. Every image is kept, so you can go back.
 */
export function ImageBox({ piece, campaignId, look }: { piece: PieceDetail; campaignId: string; look: ImageLook }) {
  const images = piece.images ?? [];
  const current = piece.image ?? null;
  // Opens on the tab the post's image came from; an edited image opens on the gradient tab.
  const [mode, setMode] = useState<Mode>(current && current.kind !== "edited" ? current.kind : "gradient");
  const presets = useMemo(() => gradientPresets(look.palette), [look.palette]);
  const [gradient, setGradient] = useState<GradientSpec>(
    (current?.kind === "gradient" && (current.spec as unknown as GradientSpec)) || { style: "linear", colors: presets.brand, angle: 135 }
  );
  const lastAi = [...images].reverse().find((i) => i.kind === "ai") ?? null;
  const [editing, setEditing] = useState<EditorStart | null>(null); // the image editor, open on this
  const upload = useRef<HTMLInputElement>(null);

  return (
    <div className="mt-4 rounded-2xl border border-sky/40 bg-sky-50 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-xs font-semibold text-sky-700 dark:text-sky">
          <ImageIcon className="h-3.5 w-3.5" /> Post image
        </p>
        <div className="flex flex-wrap gap-1.5">
          <Button size="sm" variant="outline" onClick={() => upload.current?.click()}>
            <Upload className="h-3.5 w-3.5" /> upload a photo
          </Button>
          <Button size="sm" variant="ink" onClick={() => setEditing(current ? { image: current } : { blank: true })}>
            <PenTool className="h-3.5 w-3.5" /> {current ? `edit image ${current.number}` : "open the editor"}
          </Button>
          <input ref={upload} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) setEditing({ file }); // a photo always goes through the editor, to be cropped to the network's size
          }} />
        </div>
      </div>
      <div className="mt-2 grid grid-cols-3 gap-1.5" role="tablist" aria-label="How to make the image">
        {MODES.map(({ mode: m, label, icon: Icon }) => (
          <button
            key={m}
            type="button"
            role="tab"
            aria-selected={mode === m}
            onClick={() => setMode(m)}
            className={`flex items-center justify-center gap-1.5 rounded-xl border-2 px-2 py-1.5 text-xs font-semibold transition-colors ${
              mode === m ? "border-fg bg-card shadow-pop-sm" : "border-line bg-card/60 text-muted hover:text-fg"
            }`}
          >
            <Icon className="h-3.5 w-3.5" /> {label}
          </button>
        ))}
      </div>

      {mode === "ai" && <AiImagePanel piece={piece} campaignId={campaignId} lastAi={lastAi} />}
      {mode === "gradient" && (
        <GradientPanel piece={piece} campaignId={campaignId} presets={presets} gradient={gradient} setGradient={setGradient} />
      )}
      {mode === "template" && (
        <TemplatePanel piece={piece} campaignId={campaignId} look={look} gradient={gradient} lastAi={lastAi} />
      )}

      <ImageHistory piece={piece} campaignId={campaignId} onEdit={(image) => setEditing({ image })} />
      {editing && <ImageEditor piece={piece} campaignId={campaignId} look={look} start={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

/** The image critic's stops: the image maker draws, a vision model checks, and the kept image is ready. */
const IMAGE_STAGES: Stage[] = [
  { label: "Image maker", icon: Wand2, tint: "bg-grape-50 text-grape-700 dark:text-grape-100" },
  { label: "Critic", icon: Eye, tint: "bg-tang-50 text-tang" },
  { label: "Ready", icon: CheckCircle2, tint: "bg-lime-50 text-lime-800 dark:text-lime" },
];

/** The rounds that really happened, as steps of the pipeline's replay. */
function critiqueFrames(c: ImageCritique): Frame[] {
  const frames: Frame[] = [];
  c.rounds.forEach((r, i) => {
    frames.push({ stage: 0, round: r.round, caption: `${r.maker} · ${r.maker_model}`, tone: "plain" });
    frames.push({
      stage: 1,
      round: r.round,
      caption: r.score !== null ? `${r.score}/100 · ${r.passed ? "passed" : "needs work"}` : "not checked",
      tone: r.passed ? "ok" : r.score === null ? "plain" : "warn",
    });
    if (i < c.rounds.length - 1) frames.push({ stage: 1, round: r.round, caption: "sent back to redraw", tone: "warn", loopBack: r.fix[0] ?? "draw it again" });
  });
  frames.push({
    stage: 2,
    round: c.rounds.length,
    caption: !c.checked ? "kept, not checked" : c.passed ? `passed in round ${c.kept_round}` : `kept round ${c.kept_round} (best score)`,
    tone: c.passed ? "ok" : "warn",
  });
  return frames;
}

/** The critique in the shape the shared scorecard shows. */
function critiqueCard(c: ImageCritique) {
  return {
    provider: !c.checked ? "fake" : c.critic_model?.startsWith("demo") ? "demo" : "openrouter",
    model: c.critic_model ?? "",
    scores: c.scores ?? null,
    score: c.score ?? null,
    passed: !!c.passed,
    fix: c.fix ?? [],
    flags: [],
    notes: c.notes ?? "",
  };
}

/** Puts an AI result into the cached campaign, like every other post change. */
function useAiImage(pieceId: string, campaignId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Parameters<typeof makeAiImage>[1]) => makeAiImage(pieceId, body),
    onSuccess: (res) => {
      qc.setQueryData<CampaignDetail>(campaignKey(campaignId), (c) =>
        c ? { ...c, pieces: c.pieces.map((p) => (p.id === res.post.id ? res.post : p)) } : c
      );
      qc.invalidateQueries({ queryKey: ["review"] });
    },
  });
}

const IDEA_LABELS = { people: "people", product: "up close", idea: "the idea" } as const;

function AiImagePanel({ piece, campaignId, lastAi }: { piece: PieceDetail; campaignId: string; lastAi: PostImage | null }) {
  const [description, setDescription] = useState("");
  const [style, setStyle] = useState<ImageStyle>("illustration");
  const [change, setChange] = useState("");
  const make = useAiImage(piece.id, campaignId);
  const suggest = useMutation({ mutationFn: () => suggestImageIdeas(piece.id) });
  const shown = make.data?.image ?? lastAi;
  const url = useImageUrl(shown);

  return (
    <div className="mt-3 space-y-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <Button type="button" size="sm" variant="outline" loading={suggest.isPending} disabled={suggest.isPending}
                onClick={() => suggest.mutate()}>
          <Sparkles className="h-3.5 w-3.5" /> {suggest.isPending ? "reading the post…" : "suggest from post"}
        </Button>
        <span className="text-[11px] text-muted">ideas from the post's text; pick one, then edit it if you like</span>
      </div>
      {suggest.data && (
        <ul className="space-y-1" aria-label="Picture ideas">
          {suggest.data.ideas.map((idea) => (
            <li key={idea.angle}>
              <button type="button" onClick={() => setDescription(idea.description)}
                      className={`w-full rounded-xl border px-2.5 py-1.5 text-left text-[11px] transition hover:border-grape ${
                        description === idea.description ? "border-grape bg-grape-50" : "border-line"}`}>
                <span className="font-semibold">{IDEA_LABELS[idea.angle]}:</span> {idea.description}
              </button>
            </li>
          ))}
        </ul>
      )}
      {suggest.data?.notice && <p className="text-[11px] text-tang">{suggest.data.notice}</p>}
      <ErrorNote message={suggest.error ? errMsg(suggest.error) : undefined} />
      <form
        className="space-y-2"
        onSubmit={(e) => {
          e.preventDefault();
          make.mutate({ description, style });
        }}
      >
        <Input
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          maxLength={600}
          placeholder="Describe the picture, e.g. a marketing team cheering at a laptop"
          aria-label="Describe the picture"
        />
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-muted">style:</span>
          {STYLES.map((s) => (
            <Chip key={s.style} on={style === s.style} onClick={() => setStyle(s.style)}>
              {s.label}
            </Chip>
          ))}
          <Button type="submit" size="sm" variant="lime" className="ml-auto" loading={make.isPending}
                  disabled={make.isPending || description.trim().length < 3}>
            <Wand2 className="h-3.5 w-3.5" /> {make.isPending ? "drawing…" : "make image"}
          </Button>
        </div>
      </form>
      <p className="text-[11px] text-muted">The picture has no words in it; add your headline with a template.</p>

      {(make.isPending || shown?.critique) && (
        <Pipeline
          title="Image maker + critic"
          stages={IMAGE_STAGES}
          frames={shown?.critique ? critiqueFrames(shown.critique) : []}
          runKey={make.isPending ? null : shown?.id ?? null}
          rounds={shown?.critique?.rounds.length ?? 0}
          pending={make.isPending}
          replay={!!make.data && make.data.image?.id === shown?.id}
          pendingText="drawing, then a vision model checks it… up to a minute"
          loopLabel={(round) => `Critic → Image maker, round ${round + 1}: `}
        />
      )}

      <Frame channel={piece.channel}>
        {make.isPending ? (
          <span className="animate-pulse text-xs font-semibold text-muted">drawing… this can take half a minute</span>
        ) : url ? (
          <img src={url} alt="The AI image" className="h-full w-full object-cover" />
        ) : (
          <span className="text-xs text-muted">Your AI image shows here</span>
        )}
      </Frame>

      {shown && !make.isPending && (
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            make.mutate({ change_of: shown.id, change }, { onSuccess: () => setChange("") });
          }}
        >
          <Input
            value={change}
            onChange={(e) => setChange(e.target.value)}
            maxLength={300}
            placeholder="Change it, e.g. make the background blue, add a coffee cup"
            aria-label="What to change in the image"
          />
          <Button type="submit" size="sm" variant="outline" className="shrink-0" disabled={change.trim().length < 3}>
            change it
          </Button>
        </form>
      )}
      {shown && (
        <p className="text-[11px] text-muted">
          image {shown.number} · made by {shown.provider} · {shown.model}
        </p>
      )}
      {shown?.critique && !make.isPending && (
        <Scorecard card={critiqueCard(shown.critique)} title={`Image critic on image ${shown.number}`} />
      )}
      {make.data?.notice && (
        <p className="flex items-start gap-1.5 rounded-xl border border-tang/40 bg-tang-50 px-2.5 py-1.5 text-[11px] text-tang">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {make.data.notice}
        </p>
      )}
      <ErrorNote message={make.error ? errMsg(make.error) : undefined} />
    </div>
  );
}

function GradientPanel({ piece, campaignId, presets, gradient, setGradient }: {
  piece: PieceDetail;
  campaignId: string;
  presets: Record<string, [string, string, string]>;
  gradient: GradientSpec;
  setGradient: (g: GradientSpec) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [w, h] = POST_SIZES[piece.channel];
  const save = usePieceAction(campaignId, async (blob: Blob) => uploadImage(piece.id, "gradient", blob, gradient));

  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    if (ctx) drawGradient(ctx, w, h, gradient);
  }, [gradient, w, h]);

  return (
    <div className="mt-3 space-y-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-[11px] text-muted">colours:</span>
        {Object.entries(presets).map(([name, colors]) => (
          <Chip key={name} on={gradient.colors.join() === colors.join()} onClick={() => setGradient({ ...gradient, colors })}>
            <span className="mr-1 inline-block h-2.5 w-6 rounded-full align-middle" style={{ background: `linear-gradient(90deg, ${colors.join(",")})` }} />
            {name}
          </Chip>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-[11px] text-muted">kind:</span>
        {(["linear", "radial", "mesh"] as GradientStyle[]).map((s) => (
          <Chip key={s} on={gradient.style === s} onClick={() => setGradient({ ...gradient, style: s })}>
            {s}
          </Chip>
        ))}
        <span className="ml-2 flex items-center gap-1">
          {gradient.colors.map((c, i) => (
            <input
              key={i}
              type="color"
              value={c}
              aria-label={`Colour ${i + 1}`}
              className="h-6 w-7 cursor-pointer rounded border border-line bg-transparent"
              onChange={(e) => {
                const colors = [...gradient.colors] as [string, string, string];
                colors[i] = e.target.value;
                setGradient({ ...gradient, colors });
              }}
            />
          ))}
        </span>
      </div>
      {gradient.style === "linear" && (
        <label className="flex items-center gap-2 text-[11px] text-muted">
          angle
          <input type="range" min={0} max={360} step={5} value={gradient.angle} className="flex-1"
                 onChange={(e) => setGradient({ ...gradient, angle: Number(e.target.value) })} />
          <span className="w-8 text-right">{gradient.angle}°</span>
        </label>
      )}
      <Frame channel={piece.channel}>
        <canvas ref={canvas} width={w} height={h} className="h-full w-full" aria-label="Gradient preview" />
      </Frame>
      <UseButton saving={save.isPending} onClick={async () => canvas.current && save.mutate(await canvasPng(canvas.current))}>
        use this gradient
      </UseButton>
      <ErrorNote message={save.error ? errMsg(save.error) : undefined} />
    </div>
  );
}

function TemplatePanel({ piece, campaignId, look, gradient, lastAi }: {
  piece: PieceDetail;
  campaignId: string;
  look: ImageLook;
  gradient: GradientSpec;
  lastAi: PostImage | null;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [w, h] = POST_SIZES[piece.channel];
  const saved = piece.image?.kind === "template" ? (piece.image.spec as unknown as TemplateSpec) : null;
  const [spec, setSpec] = useState<TemplateSpec>(
    saved ?? {
      layout: "headline", headline: look.headline, sub: look.sub, cta: look.cta, background: "gradient",
      gradient, imageId: lastAi?.id ?? null, brand: look.brand, logo: true,
    }
  );
  const set = (changes: Partial<TemplateSpec>) => setSpec((s) => ({ ...s, ...changes }));
  const picture = useImageUrl(spec.background === "image" ? lastAi : null);
  const logo = useQuery({
    queryKey: ["logo", look.logoUrl],
    queryFn: async () => URL.createObjectURL((await api.get<Blob>(look.logoUrl!, { responseType: "blob" })).data),
    enabled: !!look.logoUrl,
    staleTime: Infinity,
    retry: false,
  });
  // "The gradient" means the one picked on the Gradient tab, so it's read from there when drawing and saving.
  const drawn = useMemo(() => ({ ...spec, gradient: spec.background === "gradient" ? gradient : spec.gradient }), [spec, gradient]);
  const save = usePieceAction(campaignId, async (blob: Blob) => uploadImage(piece.id, "template", blob, drawn));

  useEffect(() => {
    let live = true;
    (async () => {
      const ctx = canvas.current?.getContext("2d");
      if (!ctx) return;
      const [pic, mark] = await Promise.all([
        picture ? loadImage(picture).catch(() => null) : null,
        logo.data ? loadImage(logo.data).catch(() => null) : null,
        document.fonts?.ready,
      ]);
      if (live) drawTemplate(ctx, w, h, drawn, pic, mark);
    })();
    return () => {
      live = false;
    };
  }, [drawn, picture, logo.data, w, h]);

  return (
    <div className="mt-3 space-y-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-[11px] text-muted">layout:</span>
        {LAYOUTS.map((l) => (
          <Chip key={l.layout} on={spec.layout === l.layout} onClick={() => set({ layout: l.layout })}>
            {l.label}
          </Chip>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-[11px] text-muted">background:</span>
        <Chip on={spec.background === "gradient"} onClick={() => set({ background: "gradient" })}>
          the gradient
        </Chip>
        <Chip on={spec.background === "image"} onClick={() => lastAi && set({ background: "image", imageId: lastAi.id })}>
          {lastAi ? `AI image ${lastAi.number}` : "AI image (make one first)"}
        </Chip>
        <label className="ml-auto flex items-center gap-1 text-[11px] text-muted">
          <input type="checkbox" checked={spec.logo} onChange={(e) => set({ logo: e.target.checked })} />
          {look.logoUrl ? "logo" : "brand name"}
        </label>
      </div>
      <div className="grid gap-1.5 sm:grid-cols-3">
        <Input value={spec.headline} onChange={(e) => set({ headline: e.target.value })} maxLength={90} placeholder="Headline" aria-label="Headline" />
        <Input value={spec.sub} onChange={(e) => set({ sub: e.target.value })} maxLength={120} placeholder="Line under it" aria-label="Line under the headline" />
        <Input value={spec.cta} onChange={(e) => set({ cta: e.target.value })} maxLength={40} placeholder="Button text" aria-label="Button text" />
      </div>
      <Frame channel={piece.channel}>
        <canvas ref={canvas} width={w} height={h} className="h-full w-full" aria-label="Template preview" />
      </Frame>
      <UseButton
        saving={save.isPending}
        disabled={!spec.headline.trim()}
        onClick={async () => canvas.current && save.mutate(await canvasPng(canvas.current))}
      >
        use this design
      </UseButton>
      <ErrorNote message={save.error ? errMsg(save.error) : undefined} />
    </div>
  );
}

/** Every image made for the post: pick an earlier one, or send the post without an image. */
function ImageHistory({ piece, campaignId, onEdit }: { piece: PieceDetail; campaignId: string; onEdit: (image: PostImage) => void }) {
  const images = [...(piece.images ?? [])].reverse();
  const pick = usePieceAction(campaignId, (id: string) => pickImage(piece.id, id));
  const remove = usePieceAction(campaignId, () => removeImage(piece.id));
  const currentUrl = useImageUrl(piece.image);
  if (images.length === 0) return null;
  return (
    <div className="mt-3 border-t border-sky/30 pt-2">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-semibold text-muted">
          {piece.image ? `The post uses image ${piece.image.number}` : "The post goes out without an image"}
        </span>
        {piece.image && (
          <div className="flex gap-1">
            <Button size="sm" variant="ghost" onClick={() => onEdit(piece.image!)}>
              <PenTool className="h-3.5 w-3.5" /> edit
            </Button>
            {currentUrl && (
              <a
                href={currentUrl}
                download={`${piece.channel}-image-${piece.image.number}.${piece.image.content_type === "image/jpeg" ? "jpg" : piece.image.content_type === "image/webp" ? "webp" : "png"}`}
                className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold hover:bg-grape/10"
              >
                <Download className="h-3.5 w-3.5" /> download
              </a>
            )}
            <Button size="sm" variant="ghost" disabled={remove.isPending} onClick={() => remove.mutate(undefined)}>
              <ImageOff className="h-3.5 w-3.5" /> no image
            </Button>
          </div>
        )}
      </div>
      <div className="mt-1.5 flex gap-2 overflow-x-auto pb-1">
        {images.map((image) => (
          <Thumb key={image.id} image={image} on={image.id === piece.image?.id} onClick={() => pick.mutate(image.id)} />
        ))}
      </div>
      <ErrorNote message={[pick, remove].find((m) => m.error)?.error ? errMsg([pick, remove].find((m) => m.error)!.error) : undefined} />
    </div>
  );
}

function Thumb({ image, on, onClick }: { image: PostImage; on: boolean; onClick: () => void }) {
  const url = useImageUrl(image);
  return (
    <button
      type="button"
      onClick={onClick}
      title={`Image ${image.number} (${image.kind})${on ? ", used by the post" : ""}`}
      className={`relative h-14 w-20 shrink-0 overflow-hidden rounded-lg border-2 ${on ? "border-fg" : "border-line opacity-80 hover:opacity-100"}`}
    >
      {url && <img src={url} alt={`Image ${image.number}`} className="h-full w-full object-cover" />}
      <span className="absolute bottom-0 left-0 rounded-tr bg-fg/80 px-1 text-[10px] font-semibold text-card">
        {image.number} · {image.kind}
      </span>
      {on && <Check className="absolute right-0.5 top-0.5 h-3.5 w-3.5 rounded-full bg-lime p-0.5 text-fg" />}
    </button>
  );
}

/** A box in the channel's own shape, so the image is judged as it will be cropped. */
function Frame({ channel, children }: { channel: PieceDetail["channel"]; children: React.ReactNode }) {
  const [w, h] = POST_SIZES[channel];
  return (
    // At most 360px tall, so a square Instagram image doesn't push the rest of the box off screen
    <div
      className="mx-auto flex w-full items-center justify-center overflow-hidden rounded-xl border-2 border-line bg-card"
      style={{ aspectRatio: `${w} / ${h}`, maxWidth: `${Math.round((360 * w) / h)}px` }}
    >
      {children}
    </div>
  );
}

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={on}
      className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${on ? "border-fg bg-fg text-card" : "border-line bg-card hover:border-fg"}`}
    >
      {children}
    </button>
  );
}

function UseButton({ saving, disabled, onClick, children }: { saving: boolean; disabled?: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <div className="flex justify-end">
      <Button size="sm" variant="ink" loading={saving} disabled={saving || disabled} onClick={onClick}>
        <Check className="h-3.5 w-3.5" /> {children}
      </Button>
    </div>
  );
}
