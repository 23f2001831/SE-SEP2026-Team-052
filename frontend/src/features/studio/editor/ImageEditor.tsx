import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { motion } from "motion/react";
import {
  AlignCenter, AlignLeft, AlignRight, ArrowDown, ArrowUp, Bold, Check, Circle, Copy, Crop, Download, Droplet, FlipHorizontal,
  ImagePlus, Italic, Layers, Redo2, RotateCcw, Shapes, SlidersHorizontal, Square, Trash2, Type, Undo2, Upload, X,
} from "lucide-react";
import { Button } from "../../../components/ui/button";
import { ErrorNote } from "../../../components/ui/error";
import { errMsg } from "../../../lib/api";
import { imageBlob, uploadImage, type PieceDetail, type PostImage } from "../api";
import type { ImageLook } from "../ImageBox";
import { loadImage } from "../imageArt";
import { usePieceAction } from "../usePieceAction";
import { useImageUrl, useLogoUrl } from "../useImageUrl";
import {
  LOOKS, NO_ADJUST, addFontFile, draw, loadFont, loadFontFile, mainColours, pictureBox,
  type Adjust, type Assets, type Box, type EditorDoc, type Layer, type MaskMode, type PictureLayer, type ShapeLayer, type TextLayer,
} from "./draw";
import { FontMenu } from "./FontMenu";
import { ColourPicker } from "../../../components/ColourPicker";
import { RATIOS, closestRatio, type Ratio } from "./sizes";

/** What the editor opens on: one of the post's images, a file from the computer, or a blank brand-colour canvas. */
export type EditorStart = { image: PostImage } | { file: File } | { blank: true };

type Tool = "picture" | "adjust" | "colour" | "text" | "elements";
const TOOLS: { tool: Tool; label: string; icon: typeof Crop }[] = [
  { tool: "picture", label: "Crop", icon: Crop },
  { tool: "adjust", label: "Adjust", icon: SlidersHorizontal },
  { tool: "colour", label: "Colour", icon: Droplet },
  { tool: "text", label: "Text", icon: Type },
  { tool: "elements", label: "Elements", icon: Shapes },
];
const PICTURE_TYPES = "image/png,image/jpeg,image/webp";
const MAX_FILE = 20 * 1024 * 1024; // bigger photos are slow to work with in a browser
const MAX_SAVE = 4.5 * 1024 * 1024; // under the API's 5 MB, with room to spare

/**
 * The image editor: a full-window workspace over the studio. Crop to the network's sizes, adjust the colours,
 * lay a brand colour over the photo, add words in any font, logos, pictures and shapes, then download the
 * result or use it as the post's image. It all happens in the browser; only the finished image is sent.
 */
export function ImageEditor({ piece, campaignId, look, start, onClose }: {
  piece: PieceDetail;
  campaignId: string;
  look: ImageLook;
  start: EditorStart;
  onClose: () => void;
}) {
  const ratios = RATIOS[piece.channel];
  const [ratio, setRatio] = useState<Ratio>(ratios[0]);
  const W = ratio.w;
  const H = ratio.h;
  const brand = look.palette.length ? look.palette : ["#6D4AFF"];
  const history = useHistory<EditorDoc>({
    background: "blank" in start ? brand[0] : "#FFFFFF",
    picture: "blank" in start ? null : "main",
    zoom: 1,
    panX: 0,
    panY: 0,
    flip: false,
    adjust: NO_ADJUST,
    mask: { mode: "none", color: brand[0], strength: 45 },
    layers: "blank" in start ? [newText(look.headline || look.brand || "Your headline", "headline", look, 1080)] : [],
  });
  const doc = history.now;
  const set = history.set;
  const [assets, setAssets] = useState<Assets>({});
  const [tool, setTool] = useState<Tool>("blank" in start ? "text" : "picture");
  const [selected, setSelected] = useState<string | null>(null);
  const [fontsReady, setFontsReady] = useState(0); // bumps when a font arrives, so the words are drawn again
  const [myFonts, setMyFonts] = useState<string[]>([]);
  const [problem, setProblem] = useState<string | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const boxes = useRef(new Map<string, Box>());
  const layer = doc.layers.find((l) => l.id === selected) ?? null;

  // The picture it opened on: the post's image, or the file picked.
  const startUrl = useImageUrl("image" in start ? start.image : null);
  const fileUrl = useMemo(() => ("file" in start ? URL.createObjectURL(start.file) : null), [start]);
  useEffect(() => {
    const url = startUrl ?? fileUrl;
    if (!url) return;
    loadImage(url)
      .then((img) => {
        setAssets((a) => ({ ...a, main: img }));
        setRatio(closestRatio(piece.channel, img.naturalWidth, img.naturalHeight)); // keep its shape if it fits one
      })
      .catch(() => setProblem("That file couldn't be opened. Use a PNG, JPEG or WebP image."));
  }, [startUrl, fileUrl, piece.channel]);

  // The brand's logo, and the colours it's made of (offered in every colour picker).
  const logoUrl = useLogoUrl(look.logoUrl);
  useEffect(() => {
    if (logoUrl) loadImage(logoUrl).then((img) => setAssets((a) => ({ ...a, logo: img })), () => undefined);
  }, [logoUrl]);
  const logoColours = useMemo(() => (assets.logo ? mainColours(assets.logo) : []), [assets.logo]);
  const photoColours = useMemo(() => (doc.picture && assets[doc.picture] ? mainColours(assets[doc.picture]) : []), [doc.picture, assets]);
  const colours: ColourGroup[] = [
    { name: "Brand", colours: brand },
    { name: "From the logo", colours: logoColours },
    { name: "From the photo", colours: photoColours },
    { name: "Basics", colours: ["#FFFFFF", "#000000"] },
  ].filter((g) => g.colours.length);

  // Fonts: the brand's first, loaded up front; any other the moment it's picked.
  const fontNames = useMemo(() => {
    const textFonts = doc.layers.flatMap((l) => (l.type === "text" ? [l.font] : []));
    return [...new Set([...(look.fonts ?? []), ...textFonts])];
  }, [look.fonts, doc.layers]);
  useEffect(() => {
    look.fontFiles?.forEach((f) => loadFontFile(f.family, f.url)); // the brand's own files, before Google is asked
    fontNames.forEach((f) => loadFont(f).then(() => setFontsReady((n) => n + 1)));
  }, [fontNames, look.fontFiles]);

  // Draw on every change.
  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    if (ctx) boxes.current = draw(ctx, doc, W, H, assets, selected);
  }, [doc, assets, W, H, selected, fontsReady]);

  // Keyboard: undo and redo, delete the selected layer, arrows nudge it.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const typing = (e.target as HTMLElement)?.closest("input, textarea, select");
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        if (typing) return;
        e.preventDefault();
        if (e.shiftKey) history.redo();
        else history.undo();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y" && !typing) {
        e.preventDefault();
        history.redo();
      } else if (!typing && selected && (e.key === "Delete" || e.key === "Backspace")) {
        removeLayer(selected);
      } else if (!typing && selected && e.key.startsWith("Arrow")) {
        e.preventDefault();
        const step = e.shiftKey ? 0.02 : 0.004;
        const [dx, dy] = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key] ?? [0, 0];
        updateLayer(selected, (l) => ({ ...l, x: clamp(l.x + dx), y: clamp(l.y + dy) }), `nudge-${selected}`);
      } else if (e.key === "Escape" && !typing) close();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  /* ---------- changing the document ---------- */

  function updateLayer(id: string, change: (l: Layer) => Layer, key = "") {
    set((d) => ({ ...d, layers: d.layers.map((l) => (l.id === id ? change(l) : l)) }), key);
  }
  function addLayer(l: Layer) {
    set((d) => ({ ...d, layers: [...d.layers, l] }));
    setSelected(l.id);
  }
  function removeLayer(id: string) {
    set((d) => ({ ...d, layers: d.layers.filter((l) => l.id !== id) }));
    setSelected(null);
  }
  function moveLayer(id: string, by: number) {
    set((d) => {
      const i = d.layers.findIndex((l) => l.id === id);
      const j = i + by;
      if (i < 0 || j < 0 || j >= d.layers.length) return d;
      const layers = [...d.layers];
      [layers[i], layers[j]] = [layers[j], layers[i]];
      return { ...d, layers };
    });
  }
  function duplicate(l: Layer) {
    addLayer({ ...l, id: newId(), x: clamp(l.x + 0.03), y: clamp(l.y + 0.03) });
  }

  /** Opens a picture from the computer as the main picture or as a layer. */
  async function openFile(file: File, as: "main" | "layer") {
    setProblem(null);
    if (file.size > MAX_FILE) return setProblem("That file is over 20 MB; pick a smaller one.");
    try {
      const img = await loadImage(URL.createObjectURL(file));
      if (!img.naturalWidth) throw new Error("no size");
      if (as === "main") {
        setAssets((a) => ({ ...a, main: img }));
        set((d) => ({ ...d, picture: "main", zoom: 1, panX: 0, panY: 0 }));
      } else {
        const key = `pic-${newId()}`;
        setAssets((a) => ({ ...a, [key]: img }));
        addLayer({ id: newId(), type: "picture", asset: key, x: 0.5, y: 0.5, scale: 0.4, color: null, opacity: 100 });
      }
    } catch {
      setProblem("That file couldn't be opened. Use a PNG, JPEG or WebP image (or an SVG for a logo).");
    }
  }

  /** Makes one of the post's earlier images the main picture. */
  async function startFrom(image: PostImage) {
    const img = await loadImage(URL.createObjectURL(await imageBlob(image.url)));
    setAssets((a) => ({ ...a, main: img }));
    set((d) => ({ ...d, picture: "main", zoom: 1, panX: 0, panY: 0 }));
  }

  function pickFont(name: string, layerId: string) {
    updateLayer(layerId, (l) => ({ ...l, font: name }));
  }
  async function uploadFont(file: File, layerId: string | null) {
    try {
      const name = await addFontFile(file);
      setMyFonts((f) => [...new Set([...f, name])]);
      if (layerId) updateLayer(layerId, (l) => ({ ...l, font: name }));
      setFontsReady((n) => n + 1);
    } catch {
      setProblem("That font file couldn't be read. Use a TTF, OTF or WOFF file.");
    }
  }

  /* ---------- dragging on the canvas ---------- */

  const gesture = useRef<{ id: string | null; x: number; y: number; from: { a: number; b: number }; key: string } | null>(null);
  const gestures = useRef(0);
  function point(e: React.PointerEvent) {
    const r = canvas.current!.getBoundingClientRect();
    return { x: ((e.clientX - r.left) * W) / r.width, y: ((e.clientY - r.top) * H) / r.height };
  }
  function onDown(e: React.PointerEvent) {
    const p = point(e);
    const pad = Math.max(W, H) * 0.01;
    const hit = [...doc.layers].reverse().find((l) => {
      const b = boxes.current.get(l.id);
      return b && p.x >= b.x - pad && p.x <= b.x + b.w + pad && p.y >= b.y - pad && p.y <= b.y + b.h + pad;
    });
    const key = `drag-${++gestures.current}`;
    if (hit) {
      setSelected(hit.id);
      gesture.current = { id: hit.id, x: p.x, y: p.y, from: { a: hit.x, b: hit.y }, key };
    } else {
      setSelected(null);
      gesture.current = doc.picture ? { id: null, x: p.x, y: p.y, from: { a: doc.panX, b: doc.panY }, key } : null;
    }
    canvas.current!.setPointerCapture(e.pointerId);
  }
  function onMove(e: React.PointerEvent) {
    const g = gesture.current;
    if (!g) return;
    const p = point(e);
    const dx = p.x - g.x;
    const dy = p.y - g.y;
    if (g.id) {
      // Moving a layer; it snaps to the middle so centring is easy.
      const snap = (v: number) => (Math.abs(v - 0.5) < 0.015 ? 0.5 : clamp(v));
      updateLayer(g.id, (l) => ({ ...l, x: snap(g.from.a + dx / W), y: snap(g.from.b + dy / H) }), g.key);
    } else {
      // Moving the picture inside the frame: only as far as it reaches past the edges.
      const img = doc.picture ? assets[doc.picture] : undefined;
      if (!img) return;
      const b = pictureBox({ ...doc, panX: 0, panY: 0 }, img, W, H);
      const spareX = (b.w - W) / 2;
      const spareY = (b.h - H) / 2;
      set((d) => ({
        ...d,
        panX: spareX > 0 ? Math.max(-1, Math.min(1, g.from.a + (d.flip ? -dx : dx) / spareX)) : 0,
        panY: spareY > 0 ? Math.max(-1, Math.min(1, g.from.b + dy / spareY)) : 0,
      }), g.key);
    }
  }
  function onUp() {
    gesture.current = null;
  }

  /* ---------- the finished image ---------- */

  async function finished(): Promise<Blob> {
    const out = document.createElement("canvas");
    out.width = W;
    out.height = H;
    draw(out.getContext("2d")!, doc, W, H, assets, null);
    // A photo saves smaller as JPEG; flat colours and words stay crisp as PNG.
    let blob = await toBlob(out, doc.picture ? "image/jpeg" : "image/png", 0.92);
    if (blob.size > MAX_SAVE) blob = await toBlob(out, "image/jpeg", 0.85);
    return blob;
  }
  const save = usePieceAction(campaignId, async () => {
    const source = "image" in start ? `image ${start.image.number}` : "file" in start ? "upload" : "blank";
    let spec: object = { source, ratio: ratio.id, size: [W, H], adjust: doc.adjust, mask: doc.mask, layers: doc.layers };
    if (JSON.stringify(spec).length > 3800) spec = { source, ratio: ratio.id, size: [W, H], layers: doc.layers.length };
    return uploadImage(piece.id, "edited", await finished(), spec);
  }, "Image saved to the post");
  async function download() {
    const blob = await finished();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${(look.brand || "vibe").toLowerCase().replace(/[^a-z0-9]+/g, "-")}-${piece.channel}-${ratio.id.replace(":", "x")}.${blob.type === "image/png" ? "png" : "jpg"}`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  function close() {
    if (history.canUndo && !save.isSuccess && !window.confirm("Close the editor? Your changes haven't been saved.")) return;
    onClose();
  }

  /* ---------- the window ---------- */

  const panelTitle = layer ? { text: "Text", picture: "Picture", shape: "Shape" }[layer.type] : TOOLS.find((t) => t.tool === tool)!.label;
  return createPortal(
    <div className="fixed inset-0 z-50 px-4 py-4" role="dialog" aria-modal="true" aria-label="Image editor">
      {/* The page dims behind the editor; clicking it closes the editor (asking first if there are unsaved changes) */}
      <motion.div className="absolute inset-0 bg-ink/40 backdrop-blur-sm" onClick={close} initial={{ opacity: 0 }} animate={{ opacity: 1 }} />
      {/* The editor window, as wide as the site's pages */}
      <motion.div
        className="relative mx-auto flex h-full max-w-6xl flex-col overflow-hidden rounded-[28px] border-2 border-fg bg-haze shadow-pop"
        initial={{ opacity: 0, y: 24, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ type: "spring", stiffness: 420, damping: 32 }}
      >
      {/* Top bar: the size, undo and redo, and what to do with the result */}
      <header className="flex flex-wrap items-center gap-3 border-b-2 border-fg bg-card px-4 py-2.5">
        <button type="button" onClick={close} aria-label="Close the editor" className="rounded-full p-1.5 text-muted hover:bg-haze hover:text-fg">
          <X className="h-5 w-5" />
        </button>
        <p className="font-display text-lg font-bold">Image editor</p>
        <div role="radiogroup" aria-label="Size" className="flex flex-wrap gap-1">
          {ratios.map((r) => (
            <button
              key={r.id}
              type="button"
              role="radio"
              aria-checked={ratio.id === r.id}
              title={r.note}
              onClick={() => setRatio(r)}
              className={`rounded-full border px-3 py-1 text-xs font-semibold ${ratio.id === r.id ? "border-fg bg-fg text-card" : "border-line bg-card hover:border-fg"}`}
            >
              {r.label} {r.id}
            </button>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-1.5">
          <IconButton label="Undo (Ctrl+Z)" onClick={history.undo} disabled={!history.canUndo}><Undo2 className="h-4 w-4" /></IconButton>
          <IconButton label="Redo (Ctrl+Shift+Z)" onClick={history.redo} disabled={!history.canRedo}><Redo2 className="h-4 w-4" /></IconButton>
          <Button size="sm" variant="outline" onClick={download}>
            <Download className="h-3.5 w-3.5" /> download
          </Button>
          <Button size="sm" variant="lime" loading={save.isPending} onClick={() => save.mutate(undefined, { onSuccess: onClose })}>
            <Check className="h-3.5 w-3.5" /> use for the post
          </Button>
        </div>
      </header>

      <div className="grid min-h-0 flex-1 grid-cols-[72px_minmax(0,1fr)_280px]">
        {/* Tools */}
        <nav aria-label="Tools" className="flex flex-col gap-1 border-r border-line bg-card p-2">
          {TOOLS.map(({ tool: t, label, icon: Icon }) => (
            <button
              key={t}
              type="button"
              aria-pressed={tool === t && !layer}
              onClick={() => {
                setTool(t);
                setSelected(null);
              }}
              className={`flex flex-col items-center gap-1 rounded-xl px-1 py-2 text-[10px] font-semibold ${tool === t && !layer ? "bg-fg text-card" : "text-muted hover:bg-haze hover:text-fg"}`}
            >
              <Icon className="h-5 w-5" /> {label}
            </button>
          ))}
        </nav>

        {/* The canvas, as big as the window allows */}
        <div className="flex min-h-0 min-w-0 flex-col items-center justify-center gap-2 p-5">
          <canvas
            ref={canvas}
            width={W}
            height={H}
            onPointerDown={onDown}
            onPointerMove={onMove}
            onPointerUp={onUp}
            className="max-h-[calc(100dvh-11.5rem)] max-w-full touch-none rounded-lg shadow-pop"
            style={{ cursor: doc.picture || doc.layers.length ? "move" : "default", background: "repeating-conic-gradient(#e5e5e5 0 25%, #fff 0 50%) 0 0 / 20px 20px" }}
            aria-label={`The image, ${W} by ${H} pixels`}
          />
          <p className="text-center text-[11px] text-muted">
            <b className="text-fg">{W} × {H} px</b> · {ratio.id} {ratio.label.toLowerCase()} · {ratio.note}. Drag the picture to
            reposition it; drag a layer to move it.
          </p>
          <ErrorNote message={problem ?? (save.error ? errMsg(save.error) : undefined)} />
        </div>

        {/* The settings for the tool or the selected layer */}
        <aside className="no-scrollbar min-h-0 space-y-4 overflow-y-auto border-l border-line bg-card p-4" aria-label={panelTitle}>
          <div className="flex items-center justify-between">
            <p className="eyebrow">{panelTitle}</p>
            {layer && (
              <div className="flex gap-0.5">
                <IconButton label="Bring forward" onClick={() => moveLayer(layer.id, 1)}><ArrowUp className="h-4 w-4" /></IconButton>
                <IconButton label="Send backward" onClick={() => moveLayer(layer.id, -1)}><ArrowDown className="h-4 w-4" /></IconButton>
                <IconButton label="Duplicate" onClick={() => duplicate(layer)}><Copy className="h-4 w-4" /></IconButton>
                <IconButton label="Delete (Del)" onClick={() => removeLayer(layer.id)}><Trash2 className="h-4 w-4" /></IconButton>
              </div>
            )}
          </div>

          {layer?.type === "text" && (
            <TextPanel
              t={layer}
              colours={colours}
              brandFonts={look.fonts ?? []}
              headingFont={look.headingFont}
              bodyFont={look.bodyFont}
              myFonts={myFonts}
              onChange={(change, key) => updateLayer(layer.id, (l) => ({ ...l, ...change }) as Layer, key)}
              onFont={(name) => pickFont(name, layer.id)}
              onFontFile={(file) => uploadFont(file, layer.id)}
            />
          )}
          {layer?.type === "picture" && (
            <PicturePanel p={layer} colours={colours} onChange={(change, key) => updateLayer(layer.id, (l) => ({ ...l, ...change }) as Layer, key)} />
          )}
          {layer?.type === "shape" && (
            <ShapePanel s={layer} colours={colours} onChange={(change, key) => updateLayer(layer.id, (l) => ({ ...l, ...change }) as Layer, key)} />
          )}

          {!layer && tool === "picture" && (
            <div className="space-y-4">
              <Slider label="Zoom" value={doc.zoom} min={1} max={4} step={0.01} shown={`${Math.round(doc.zoom * 100)}%`}
                      onChange={(zoom) => set((d) => ({ ...d, zoom }), "zoom")} disabled={!doc.picture} />
              <div className="flex flex-wrap gap-1.5">
                <Button size="sm" variant="outline" disabled={!doc.picture} onClick={() => set((d) => ({ ...d, flip: !d.flip }))}>
                  <FlipHorizontal className="h-3.5 w-3.5" /> flip
                </Button>
                <Button size="sm" variant="outline" disabled={!doc.picture} onClick={() => set((d) => ({ ...d, zoom: 1, panX: 0, panY: 0 }))}>
                  <RotateCcw className="h-3.5 w-3.5" /> fit again
                </Button>
              </div>
              <FilePick label="replace the picture" accept={PICTURE_TYPES} onFile={(f) => openFile(f, "main")} icon={<Upload className="h-3.5 w-3.5" />} />
              {(piece.images ?? []).length > 0 && (
                <div>
                  <p className="mb-1.5 text-xs font-semibold text-muted">Or start from one of the post's images</p>
                  <div className="grid grid-cols-3 gap-1.5">
                    {[...(piece.images ?? [])].reverse().map((image) => (
                      <EarlierImage key={image.id} image={image} onPick={() => startFrom(image)} />
                    ))}
                  </div>
                </div>
              )}
              <div>
                <p className="mb-1.5 text-xs font-semibold text-muted">Background colour {doc.picture && "(shows where the picture doesn't reach)"}</p>
                <Swatches groups={colours} value={doc.background} onPick={(c) => c && set((d) => ({ ...d, background: c }), "background")} />
                {doc.picture && (
                  <button type="button" className="mt-2 text-xs font-semibold text-muted underline hover:text-fg" onClick={() => set((d) => ({ ...d, picture: null }))}>
                    take the picture out, keep just the colour
                  </button>
                )}
              </div>
            </div>
          )}

          {!layer && tool === "adjust" && (
            <AdjustPanel adjust={doc.adjust} disabled={!doc.picture} onChange={(adjust, key) => set((d) => ({ ...d, adjust }), key)} />
          )}

          {!layer && tool === "colour" && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-1.5">
                {([
                  ["none", "None"],
                  ["tint", "Tint"],
                  ["overlay", "Overlay"],
                  ["fade", "Fade"],
                ] as [MaskMode, string][]).map(([mode, label]) => (
                  <Chip key={mode} on={doc.mask.mode === mode} onClick={() => set((d) => ({ ...d, mask: { ...d.mask, mode } }))}>
                    {label}
                  </Chip>
                ))}
              </div>
              <p className="text-[11px] leading-snug text-muted">
                <b>Tint</b> recolours the photo in one colour, keeping its light and shade. <b>Overlay</b> lays the colour over it.
                <b> Fade</b> darkens the bottom so words on it stay readable.
              </p>
              <Swatches groups={colours} value={doc.mask.color} onPick={(c) => c && set((d) => ({ ...d, mask: { ...d.mask, color: c } }), "mask-colour")} />
              <Slider label="Strength" value={doc.mask.strength} min={0} max={100} shown={`${doc.mask.strength}%`}
                      disabled={doc.mask.mode === "none"} onChange={(strength) => set((d) => ({ ...d, mask: { ...d.mask, strength } }), "mask-strength")} />
            </div>
          )}

          {!layer && tool === "text" && (
            <div className="space-y-2">
              <AddButton onClick={() => addLayer(newText(look.headline || "Your headline", "headline", look, W))}>
                <span className="font-display text-base font-bold">Add a headline</span>
              </AddButton>
              <AddButton onClick={() => addLayer(newText(look.sub || "A line under it", "line", look, W))}>Add a line of text</AddButton>
              <AddButton onClick={() => addLayer(newText(look.cta || "Shop now", "button", look, W))}>
                <span className="rounded-full bg-lime px-2 py-0.5 text-xs font-bold text-ink">Add button text</span>
              </AddButton>
              <p className="text-[11px] text-muted">Click words on the image to change them.</p>
            </div>
          )}

          {!layer && tool === "elements" && (
            <div className="space-y-4">
              <div className="space-y-2">
                {assets.logo && (
                  <AddButton onClick={() => addLayer({ id: newId(), type: "picture", asset: "logo", x: 0.85, y: 0.88, scale: 0.16, color: null, opacity: 100 })}>
                    <img src={assets.logo.src} alt="" className="h-6 w-auto" /> Add the brand logo
                  </AddButton>
                )}
                <FilePick label="add a picture or logo from your computer" accept={`${PICTURE_TYPES},image/svg+xml`} onFile={(f) => openFile(f, "layer")} icon={<ImagePlus className="h-3.5 w-3.5" />} />
              </div>
              <div>
                <p className="mb-1.5 text-xs font-semibold text-muted">Shapes</p>
                <div className="grid grid-cols-3 gap-1.5">
                  <AddButton onClick={() => addLayer(newShape("rect", brand[0], { w: 0.4, h: 0.25, round: 0.15 }))}>
                    <Square className="h-5 w-5" />
                  </AddButton>
                  <AddButton onClick={() => addLayer(newShape("circle", brand[1] ?? brand[0], { w: 0.25, h: (0.25 * W) / H }))}>
                    <Circle className="h-5 w-5" />
                  </AddButton>
                  <AddButton onClick={() => addLayer(newShape("rect", brand[0], { w: 1, h: 0.16, y: 0.92, round: 0 }))}>
                    <span className="h-2 w-8 rounded-sm bg-fg" aria-label="A band across" />
                  </AddButton>
                </div>
                <p className="mt-1.5 text-[11px] text-muted">A box, a circle, or a band across the bottom for words or the logo.</p>
              </div>
            </div>
          )}

          {/* Every layer, top first: pick one, or see what's there */}
          {doc.layers.length > 0 && (
            <div className="border-t border-line pt-3">
              <p className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-muted">
                <Layers className="h-3.5 w-3.5" /> Layers
              </p>
              <ul className="space-y-1">
                {[...doc.layers].reverse().map((l) => (
                  <li key={l.id}>
                    <button
                      type="button"
                      onClick={() => setSelected(l.id)}
                      className={`flex w-full items-center gap-2 truncate rounded-lg px-2 py-1 text-left text-xs ${selected === l.id ? "bg-fg text-card" : "hover:bg-haze"}`}
                    >
                      {l.type === "text" ? <Type className="h-3.5 w-3.5 shrink-0" /> : l.type === "picture" ? <ImagePlus className="h-3.5 w-3.5 shrink-0" /> : <Shapes className="h-3.5 w-3.5 shrink-0" />}
                      <span className="truncate">{l.type === "text" ? l.text || "(empty)" : l.type === "picture" ? (l.asset === "logo" ? "Logo" : "Picture") : l.shape === "circle" ? "Circle" : "Box"}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </aside>
      </div>
      </motion.div>
    </div>,
    document.body
  );
}

/* ---------- panels ---------- */

function AdjustPanel({ adjust, disabled, onChange }: { adjust: Adjust; disabled: boolean; onChange: (a: Adjust, key?: string) => void }) {
  const sliders: { key: keyof Adjust; label: string; min: number; max: number; unit: string }[] = [
    { key: "brightness", label: "Brightness", min: 50, max: 150, unit: "%" },
    { key: "contrast", label: "Contrast", min: 50, max: 150, unit: "%" },
    { key: "saturation", label: "Saturation", min: 0, max: 200, unit: "%" },
    { key: "warmth", label: "Warmth", min: -50, max: 50, unit: "" },
    { key: "blur", label: "Blur", min: 0, max: 12, unit: "px" },
  ];
  if (disabled) return <p className="text-xs text-muted">Add a picture first (Crop → replace the picture); these change its colours.</p>;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-1.5">
        {LOOKS.map((l) => (
          <Chip key={l.name} on={JSON.stringify(l.adjust) === JSON.stringify(adjust)} onClick={() => onChange(l.adjust)}>
            {l.name}
          </Chip>
        ))}
      </div>
      {sliders.map((s) => (
        <Slider key={s.key} label={s.label} value={adjust[s.key]} min={s.min} max={s.max} shown={`${adjust[s.key]}${s.unit}`}
                onChange={(v) => onChange({ ...adjust, [s.key]: v }, `adjust-${s.key}`)} />
      ))}
      <Button size="sm" variant="ghost" onClick={() => onChange(NO_ADJUST)}>
        <RotateCcw className="h-3.5 w-3.5" /> back to the original
      </Button>
    </div>
  );
}

function TextPanel({ t, colours, brandFonts, headingFont, bodyFont, myFonts, onChange, onFont, onFontFile }: {
  t: TextLayer;
  colours: ColourGroup[];
  brandFonts: string[];
  headingFont?: string;
  bodyFont?: string;
  myFonts: string[];
  onChange: (change: Partial<TextLayer>, key?: string) => void;
  onFont: (name: string) => void;
  onFontFile: (file: File) => void;
}) {
  const fontFile = useRef<HTMLInputElement>(null);
  return (
    <div className="space-y-4">
      <textarea
        value={t.text}
        onChange={(e) => onChange({ text: e.target.value }, `text-${t.id}`)}
        rows={3}
        maxLength={200}
        aria-label="The words"
        className="field w-full resize-y rounded-xl border-2 border-line bg-card px-3 py-2 text-sm outline-none focus:border-fg"
      />
      <div>
        <p className="mb-1 text-xs font-semibold text-muted">Font</p>
        <FontMenu
          value={t.font}
          brandFonts={brandFonts}
          headingFont={headingFont}
          bodyFont={bodyFont}
          myFonts={myFonts}
          onPick={onFont}
          onUpload={() => fontFile.current?.click()}
        />
        <input ref={fontFile} type="file" accept=".ttf,.otf,.woff,.woff2" hidden onChange={(e) => e.target.files?.[0] && onFontFile(e.target.files[0])} />
      </div>
      <Slider label="Size" value={t.size} min={12} max={260} shown={`${t.size}px`} onChange={(size) => onChange({ size }, `size-${t.id}`)} />
      <div className="flex flex-wrap gap-1">
        <IconToggle label="Bold" on={t.bold} onClick={() => onChange({ bold: !t.bold })}><Bold className="h-4 w-4" /></IconToggle>
        <IconToggle label="Italic" on={t.italic} onClick={() => onChange({ italic: !t.italic })}><Italic className="h-4 w-4" /></IconToggle>
        <IconToggle label="Capitals" on={t.upper} onClick={() => onChange({ upper: !t.upper })}><span className="text-xs font-bold">AA</span></IconToggle>
        <span className="mx-1 w-px bg-line" />
        <IconToggle label="Align left" on={t.align === "left"} onClick={() => onChange({ align: "left" })}><AlignLeft className="h-4 w-4" /></IconToggle>
        <IconToggle label="Centre" on={t.align === "center"} onClick={() => onChange({ align: "center" })}><AlignCenter className="h-4 w-4" /></IconToggle>
        <IconToggle label="Align right" on={t.align === "right"} onClick={() => onChange({ align: "right" })}><AlignRight className="h-4 w-4" /></IconToggle>
        <IconToggle label="Shadow" on={t.shadow} onClick={() => onChange({ shadow: !t.shadow })}><span className="text-xs font-bold [text-shadow:1px_1px_2px_rgba(0,0,0,.5)]">S</span></IconToggle>
      </div>
      <div>
        <p className="mb-1 text-xs font-semibold text-muted">Colour</p>
        <Swatches groups={colours} value={t.color} onPick={(c) => c && onChange({ color: c }, `colour-${t.id}`)} />
      </div>
      <div>
        <p className="mb-1 text-xs font-semibold text-muted">Block behind the words</p>
        <Swatches groups={colours} value={t.box} onPick={(box) => onChange({ box }, `box-${t.id}`)} none />
      </div>
    </div>
  );
}

function PicturePanel({ p, colours, onChange }: { p: PictureLayer; colours: ColourGroup[]; onChange: (change: Partial<PictureLayer>, key?: string) => void }) {
  return (
    <div className="space-y-4">
      <Slider label="Size" value={p.scale} min={0.03} max={1} step={0.01} shown={`${Math.round(p.scale * 100)}%`} onChange={(scale) => onChange({ scale }, `scale-${p.id}`)} />
      <Slider label="Opacity" value={p.opacity} min={5} max={100} shown={`${p.opacity}%`} onChange={(opacity) => onChange({ opacity }, `opacity-${p.id}`)} />
      <div>
        <p className="mb-1 text-xs font-semibold text-muted">Colour</p>
        <p className="mb-1.5 text-[11px] text-muted">Paint it in one colour (a white logo on a photo, say), or keep its own colours.</p>
        <Swatches groups={colours} value={p.color} onPick={(color) => onChange({ color }, `colour-${p.id}`)} none="own colours" />
      </div>
    </div>
  );
}

function ShapePanel({ s, colours, onChange }: { s: ShapeLayer; colours: ColourGroup[]; onChange: (change: Partial<ShapeLayer>, key?: string) => void }) {
  return (
    <div className="space-y-4">
      <Slider label="Width" value={s.w} min={0.02} max={1} step={0.01} shown={`${Math.round(s.w * 100)}%`} onChange={(w) => onChange({ w }, `w-${s.id}`)} />
      <Slider label="Height" value={s.h} min={0.02} max={1} step={0.01} shown={`${Math.round(s.h * 100)}%`} onChange={(h) => onChange({ h }, `h-${s.id}`)} />
      {s.shape === "rect" && (
        <Slider label="Rounded corners" value={s.round} min={0} max={0.5} step={0.01} shown={`${Math.round(s.round * 200)}%`} onChange={(round) => onChange({ round }, `round-${s.id}`)} />
      )}
      <Slider label="Opacity" value={s.opacity} min={5} max={100} shown={`${s.opacity}%`} onChange={(opacity) => onChange({ opacity }, `opacity-${s.id}`)} />
      <Swatches groups={colours} value={s.color} onPick={(c) => c && onChange({ color: c }, `colour-${s.id}`)} />
    </div>
  );
}

/* ---------- small parts ---------- */

interface ColourGroup {
  name: string;
  colours: string[];
}

/** Colour dots in groups (brand, from the logo, from the photo), plus a picker for any other colour. */
function Swatches({ groups, value, onPick, none }: {
  groups: ColourGroup[];
  value: string | null;
  onPick: (colour: string | null) => void; // null only when `none` is offered
  none?: boolean | string; // offer "no colour", with this label
}) {
  const pick = onPick;
  return (
    <div className="space-y-1.5">
      {none && (
        <button type="button" onClick={() => pick(null)} className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${value === null ? "border-fg bg-fg text-card" : "border-line hover:border-fg"}`}>
          {typeof none === "string" ? none : "none"}
        </button>
      )}
      {groups.map((g) => (
        <div key={g.name} className="flex items-center gap-2">
          <span className="w-20 shrink-0 text-[10px] text-muted">{g.name}</span>
          <div className="flex flex-wrap gap-1">
            {g.colours.map((c) => (
              <button
                key={c}
                type="button"
                title={c}
                aria-label={`${g.name} colour ${c}`}
                onClick={() => pick(c)}
                className={`h-6 w-6 rounded-full border-2 ${value?.toLowerCase() === c.toLowerCase() ? "border-fg ring-2 ring-grape/40" : "border-line"}`}
                style={{ background: c }}
              />
            ))}
          </div>
        </div>
      ))}
      <div className="flex items-center gap-2 text-[10px] text-muted">
        <span className="w-20">Any colour</span>
        <ColourPicker value={value ?? "#000000"} onChange={pick} label="any colour" className="h-6 w-10 cursor-pointer rounded border-2 border-line" />
      </div>
    </div>
  );
}

function Slider({ label, value, min, max, step = 1, shown, onChange, disabled }: {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  shown: string;
  onChange: (v: number) => void;
  disabled?: boolean;
}) {
  return (
    <label className={`block text-xs ${disabled ? "opacity-50" : ""}`}>
      <span className="flex justify-between font-semibold text-muted">
        {label} <span className="text-fg">{shown}</span>
      </span>
      <input type="range" min={min} max={max} step={step} value={value} disabled={disabled}
             onChange={(e) => onChange(Number(e.target.value))} className="mt-1 w-full accent-grape" />
    </label>
  );
}

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" aria-pressed={on} onClick={onClick}
            className={`rounded-xl border-2 px-2 py-1.5 text-xs font-semibold ${on ? "border-fg bg-fg text-card" : "border-line hover:border-fg"}`}>
      {children}
    </button>
  );
}

function IconButton({ label, onClick, disabled, children }: { label: string; onClick: () => void; disabled?: boolean; children: React.ReactNode }) {
  return (
    <button type="button" aria-label={label} title={label} onClick={onClick} disabled={disabled}
            className="rounded-lg p-1.5 text-muted hover:bg-haze hover:text-fg disabled:opacity-30">
      {children}
    </button>
  );
}

function IconToggle({ label, on, onClick, children }: { label: string; on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" aria-label={label} title={label} aria-pressed={on} onClick={onClick}
            className={`flex h-8 w-8 items-center justify-center rounded-lg border ${on ? "border-fg bg-fg text-card" : "border-line hover:border-fg"}`}>
      {children}
    </button>
  );
}

function AddButton({ onClick, children }: { onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" onClick={onClick}
            className="flex w-full items-center justify-center gap-2 rounded-xl border-2 border-line bg-card px-3 py-2.5 text-sm hover:border-fg">
      {children}
    </button>
  );
}

function FilePick({ label, accept, onFile, icon }: { label: string; accept: string; onFile: (f: File) => void; icon: React.ReactNode }) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <Button size="sm" variant="outline" className="w-full" onClick={() => input.current?.click()}>
        {icon} {label}
      </Button>
      <input ref={input} type="file" accept={accept} hidden onChange={(e) => {
        const file = e.target.files?.[0];
        e.target.value = ""; // so the same file can be picked again
        if (file) onFile(file);
      }} />
    </>
  );
}

function EarlierImage({ image, onPick }: { image: PostImage; onPick: () => void }) {
  const url = useImageUrl(image);
  return (
    <button type="button" onClick={onPick} title={`Image ${image.number} (${image.kind})`} className="aspect-square overflow-hidden rounded-lg border-2 border-line hover:border-fg">
      {url && <img src={url} alt={`Image ${image.number}`} className="h-full w-full object-cover" />}
    </button>
  );
}

/* ---------- helpers ---------- */

/** Undo and redo by keeping old copies of the document. Changes with the same key (one drag, one slider) are one step. */
function useHistory<T>(initial: T) {
  const [h, setH] = useState({ past: [] as T[], now: initial, future: [] as T[], key: "" });
  return {
    now: h.now,
    canUndo: h.past.length > 0,
    canRedo: h.future.length > 0,
    set: (next: T | ((now: T) => T), key = "") =>
      setH((s) => {
        const value = typeof next === "function" ? (next as (now: T) => T)(s.now) : next;
        if (value === s.now) return s;
        if (key && key === s.key) return { ...s, now: value };
        return { past: [...s.past.slice(-60), s.now], now: value, future: [], key };
      }),
    undo: () => setH((s) => (s.past.length ? { past: s.past.slice(0, -1), now: s.past[s.past.length - 1], future: [s.now, ...s.future], key: "" } : s)),
    redo: () => setH((s) => (s.future.length ? { past: [...s.past, s.now], now: s.future[0], future: s.future.slice(1), key: "" } : s)),
  };
}

let counter = 0;
const newId = () => `l${Date.now().toString(36)}${(counter++).toString(36)}`;
const clamp = (v: number) => Math.max(0, Math.min(1, v));

/** A new text layer in one of three starting styles, sized for the image's width. */
function newText(text: string, kind: "headline" | "line" | "button", look: ImageLook, W: number): TextLayer {
  // The kit's heading font for headlines and its body font for the rest, so new words start on-brand.
  const heading = look.headingFont || look.fonts?.[0] || "Plus Jakarta Sans";
  const font = kind === "headline" ? heading : look.bodyFont || heading;
  const base = { id: newId(), type: "text" as const, text, font, italic: false, upper: false, align: "center" as const, x: 0.5 };
  if (kind === "headline") return { ...base, y: 0.42, size: Math.round(W * 0.075), bold: true, color: "#FFFFFF", box: null, shadow: true };
  if (kind === "line") return { ...base, y: 0.56, size: Math.round(W * 0.038), bold: false, color: "#FFFFFF", box: null, shadow: true };
  return { ...base, y: 0.72, size: Math.round(W * 0.034), bold: true, color: "#111111", box: look.palette[1] ?? "#C8F23A", shadow: false };
}

function newShape(shape: "rect" | "circle", color: string, size: { w: number; h: number; y?: number; round?: number }): ShapeLayer {
  return { id: newId(), type: "shape", shape, x: 0.5, y: size.y ?? 0.5, w: size.w, h: size.h, color, opacity: 90, round: size.round ?? 0 };
}

function toBlob(canvas: HTMLCanvasElement, type: string, quality: number): Promise<Blob> {
  return new Promise((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("The image couldn't be made"))), type, quality));
}
