/**
 * Demo-mode API: answers the same /api/v1 routes as the stub backend, plus the
 * routes the M3–M5 backend will add (campaigns, generation, versions, comments,
 * notifications, platform console). Role rules match the report's permission
 * matrix, so switching roles shows what each role can and can't do.
 */
import {
  type AuditEntry,
  type BrandKit,
  type Campaign,
  type Channel,
  type DUser,
  type CalEvent,
  type KitFile,
  type Piece,
  type PieceStatus,
  campaignOf,
  current,
  db,
  iso,
  nextId,
  pieceTitle,
  userByEmail,
  userById,
} from "./db";
import { aiRounds, brandCheck, copilotReply, coreMessage, options, refine, type Refinement } from "./generate";
import type { IntegrationPlatform } from "../features/integrations/api";
import { demoPicture } from "./images";
import type { DemoImage } from "./db";

export class HttpError extends Error {
  constructor(public status: number, public detail: string) {
    super(detail);
  }
}

/** One page of a list; the adapter sends `next` as the X-Next-Cursor header, like the API. */
export class Paged {
  constructor(public items: unknown[], public next: string | null) {}
}

interface Ctx {
  user: DUser | null;
  params: Record<string, string>;
  query: Record<string, string>;
  body: any; // eslint-disable-line @typescript-eslint/no-explicit-any
}
type Handler = (ctx: Ctx) => unknown;
const routes: { method: string; re: RegExp; keys: string[]; handler: Handler }[] = [];

function route(method: string, path: string, handler: Handler) {
  const keys: string[] = [];
  const re = new RegExp(
    "^" + path.replace(/:(\w+)/g, (_, k) => (keys.push(k), "([^/]+)")) + "$"
  );
  routes.push({ method, re, keys, handler });
}

export function handle(method: string, path: string, query: Record<string, string>, body: unknown, token: string) {
  const uid = token.startsWith("demo:") ? token.slice(5) : "";
  const user = userById(uid) ?? null;
  publishDue();
  for (const r of routes) {
    if (r.method !== method) continue;
    const m = path.match(r.re);
    if (!m) continue;
    const params = Object.fromEntries(r.keys.map((k, i) => [k, decodeURIComponent(m[i + 1])]));
    return r.handler({ user, params, query, body: body ?? {} });
  }
  throw new HttpError(404, `No demo route for ${method} ${path}`);
}

/* ---------- guards ---------- */
function authed(ctx: Ctx): DUser {
  if (!ctx.user) throw new HttpError(401, "Not authenticated");
  if (ctx.user.status === "suspended") throw new HttpError(403, "This account is suspended");
  return ctx.user;
}
function member(ctx: Ctx): DUser {
  const u = authed(ctx);
  if (!u.workspace_id) throw new HttpError(403, "Only workspace members can access workspace content");
  return u;
}
function roles(ctx: Ctx, ...allowed: string[]): DUser {
  const u = member(ctx);
  if (!allowed.includes(u.role)) throw new HttpError(403, "Your role can't do this");
  return u;
}
/** ?limit= and ?before= like the API: with a limit, one page and the cursor for the next; without, everything. */
function paged(ctx: Ctx, rows: unknown[], defaultLimit: number | null) {
  const limit = ctx.query.limit ? Number(ctx.query.limit) : defaultLimit;
  if (limit === null) return rows;
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) throw new HttpError(422, "limit must be between 1 and 100");
  const from = ctx.query.before ? Number(ctx.query.before.replace(/^o/, "")) : 0;
  if (!Number.isInteger(from) || from < 0) throw new HttpError(422, "That page cursor isn't valid; load the list again from the start");
  return new Paged(rows.slice(from, from + limit), from + limit < rows.length ? `o${from + limit}` : null);
}
function platform(ctx: Ctx): DUser {
  const u = authed(ctx);
  if (!u.is_platform_admin) throw new HttpError(403, "Only the platform admin can see this");
  return u;
}
const ws = (u: DUser) => db.workspaces.find((w) => w.id === u.workspace_id)!;
const wsCampaigns = (u: DUser) => db.campaigns.filter((c) => c.workspace_id === u.workspace_id);
const wsPieces = (u: DUser) => {
  const ids = new Set(wsCampaigns(u).map((c) => c.id));
  return db.pieces.filter((p) => ids.has(p.campaign_id));
};
/* Who is on a campaign, like core/deps.py: its main and helping Creators, its main and helping Approvers, and
   every Manager. Everyone sees the list; only they open it (403 for anyone else). */
const NOT_ASSIGNED = "You aren't assigned to this campaign; ask a Manager to add you";
const creatorIds = (c: Campaign) => new Set([c.owner_id, ...c.helpers.filter((h) => h.role === "creator").map((h) => h.id)]);
const approverIds = (c: Campaign) => new Set([...(c.approver_id ? [c.approver_id] : []), ...c.helpers.filter((h) => h.role === "approver").map((h) => h.id)]);
const isAssigned = (u: DUser, c: Campaign) =>
  u.role === "manager" || (u.role === "creator" ? creatorIds(c) : approverIds(c)).has(u.id);
function findCampaign(u: DUser, id: string): Campaign {
  const c = db.campaigns.find((x) => x.id === id && x.workspace_id === u.workspace_id);
  if (!c) throw new HttpError(404, "Campaign not found");
  if (!isAssigned(u, c)) throw new HttpError(403, NOT_ASSIGNED);
  return c;
}
function findPiece(u: DUser, id: string): Piece {
  const p = wsPieces(u).find((x) => x.id === id);
  if (!p) throw new HttpError(404, "Post not found");
  if (!isAssigned(u, campaignOf(p))) throw new HttpError(403, NOT_ASSIGNED);
  return p;
}
const canEdit = (u: DUser, c: Campaign) => u.role === "manager" || (u.role === "creator" && creatorIds(c).has(u.id));
const EDITABLE: PieceStatus[] = ["draft", "changes_requested"]; // a dropped (rejected) post is final
function editable(u: DUser, p: Piece) {
  if (!canEdit(u, campaignOf(p))) throw new HttpError(403, "Only the campaign's creator or a Manager can edit this post");
  if (!EDITABLE.includes(p.status))
    throw new HttpError(409, `Posts that are ${p.status.replace("_", " ")} can't be edited; any change needs a new review`);
}
const author = (p: Piece) => p.versions[0].created_by;
const postName = (p: Piece) => `${p.channel[0].toUpperCase()}${p.channel.slice(1)} post in ${campaignOf(p).title}`;
const postLink = (p: Piece) => `/campaigns/${p.campaign_id}?post=${p.id}`;
const authorIds = (p: Piece) => [userByEmail(author(p))?.id].filter((x): x is string => !!x);
const inWorkspace = (wsId: string, role: string) => db.users.filter((x) => x.workspace_id === wsId && x.role === role && x.status === "active").map((x) => x.id);
/** Who reviews a campaign's posts: its active Approvers, or the Managers when it has none (like notify.reviewers). */
function reviewers(c: Campaign) {
  const mine = inWorkspace(c.workspace_id, "approver").filter((id) => approverIds(c).has(id));
  return mine.length ? mine : inWorkspace(c.workspace_id, "manager");
}
const kitOf = (c: Campaign) => db.brandKits.find((k) => k.id === c.brand_kit_id);

/* ---------- side effects ---------- */
function audit(u: DUser, verb: string, p: Piece | null, extra: Partial<AuditEntry> = {}) {
  const c = p ? campaignOf(p) : null;
  db.audit.unshift({
    id: nextId("a"),
    workspace_id: c?.workspace_id ?? u.workspace_id,
    actor: u.email,
    verb,
    target: p ? pieceTitle(p) : "",
    piece_id: p?.id ?? null,
    campaign_id: c?.id ?? null,
    channel: p?.channel ?? null,
    from_status: null,
    to_status: p?.status ?? null,
    version: p ? current(p).number : null,
    at: iso(Date.now()),
    ...extra,
  });
}
function notify(userIds: string[], text: string, link: string, skip?: string) {
  for (const id of new Set(userIds)) {
    if (id === skip) continue;
    db.notifications.unshift({ id: nextId("n"), user_id: id, text, link, read: false, at: iso(Date.now()) });
  }
}
/** A new version, like the API: only when the text really changed. Returns whether one was added. */
function addVersion(u: DUser, p: Piece, body: string, note: string) {
  if (body === current(p).body) return false;
  p.versions.push({ number: current(p).number + 1, body, note, created_by: u.email, created_at: iso(Date.now()) });
  return true;
}
/** The stand-in writer's next wording for a post, so each AI run reads differently, as a real model's would. */
const nextWording = (c: Campaign, p: Piece) => options(c, p.channel, kitOf(c), 1)[p.versions.length % 3];
// Version labels, as in generation.py
const AI_NOTE = "written by AI";
const rewrittenNote = (instruction: string) =>
  instruction ? `rewritten by AI: “${instruction.length > 50 ? instruction.slice(0, 49) + "…" : instruction}”` : AI_NOTE;
const wasRegenerated = (p: Piece) =>
  p.versions.filter((v) => v.note === AI_NOTE || v.note.startsWith("rewritten by AI")).length > 1 ||
  p.versions.some((v) => v.note.startsWith("regenerated"));
function useGeneration(u: DUser) {
  const w = ws(u);
  if (w.status === "suspended") throw new HttpError(403, "This workspace is suspended");
  if (w.generations_used >= w.generation_quota) throw new HttpError(429, "This workspace has used its monthly generation quota");
  w.generations_used += 1;
}

/* ---------- serializers ---------- */
export const userOut = (u: DUser) => ({
  id: u.id,
  email: u.email,
  name: u.name,
  role: u.role,
  workspace_id: u.workspace_id,
  workspace_name: db.workspaces.find((w) => w.id === u.workspace_id)?.name ?? null,
  is_platform_admin: u.is_platform_admin,
  is_active: u.status === "active",
  status: u.status,
  guide_seen: !!u.guide_seen_at,
  created_at: u.created_at,
});
const historyOut = (p: Piece) => p.history.map(({ action, status, reason, by, at, version }) => ({ action, status, reason, by, at, version }));
// The review rules, as in review.py: who can decide a post, and whether it waits on you.
const soleManager = (u: DUser) => u.role === "manager" && inWorkspace(u.workspace_id ?? "", "manager").join() === u.id;
const otherApprovers = (c: Campaign, u: DUser) => [...approverIds(c)].filter((id) => id !== u.id).length;
/** A team's only Manager may decide their own post once no one else can: after an Approver passed it, or with no other Approver. */
const ownPostAllowed = (p: Piece, u: DUser) => soleManager(u) && (p.status === "awaiting_signoff" || !otherApprovers(campaignOf(p), u));
const wrote = (p: Piece, u: DUser) => p.versions.some((v) => v.created_by.toLowerCase() === u.email.toLowerCase());
function mayDecide(p: Piece, u: DUser) {
  if (!["approver", "manager"].includes(u.role)) return false;
  if (p.status !== "in_review" && !(p.status === "awaiting_signoff" && u.role === "manager")) return false;
  return !wrote(p, u) || ownPostAllowed(p, u);
}
function onToDo(p: Piece, u: DUser) {
  if (u.role === "creator") return p.status === "changes_requested" && creatorIds(campaignOf(p)).has(u.id);
  if (!mayDecide(p, u)) return false;
  return u.role === "approver" || p.status === "awaiting_signoff" || !otherApprovers(campaignOf(p), u);
}
const pieceOut = (p: Piece, u?: DUser) => {
  const c = campaignOf(p);
  // The scorecard is the critic's verdict on the current version.
  const showOptions = !u || (canEdit(u, c) && EDITABLE.includes(p.status));
  const kept = p.ai_runs?.find((r) => r.version === current(p).number);
  return {
    id: p.id,
    campaign_id: p.campaign_id,
    campaign_title: c.title,
    channel: p.channel,
    status: p.status,
    author: author(p),
    body: current(p).body,
    current_version: current(p).number,
    versions: p.versions,
    comments: p.comments,
    history: historyOut(p),
    flags: brandCheck(current(p).body, p.channel, kitOf(c)),
    scorecard: kept?.rounds.find((r) => r.round === kept.kept_round)?.critic ?? null,
    image_url: p.image_url ?? null,
    publish_targets: p.publish_targets ?? null,
    image: imageOut(p, (p.images ?? []).find((i) => i.id === p.current_image_id)),
    images: showOptions ? (p.images ?? []).map((i) => imageOut(p, i)) : [],
    approvers: [...approverIds(c)].map((id) => db.users.find((x) => x.id === id)?.email).filter(Boolean).sort(),
    can_decide: u ? mayDecide(p, u) : false,
    to_do: u ? onToDo(p, u) : false,
    submitted_at: p.submitted_at ?? p.created_at,
    scheduled_at: p.scheduled_at,
    created_at: p.created_at,
  };
};
const imageOut = (p: Piece, i: DemoImage | undefined) =>
  i
    ? {
        id: i.id, number: i.number, kind: i.kind, prompt: i.prompt, provider: i.provider, model: i.model, spec: i.spec, critique: i.critique,
        content_type: i.blob.type, url: `/api/v1/pieces/${p.id}/images/${i.id}/file`, created_by: i.created_by, created_at: i.created_at,
      }
    : null;
const summaryOut = (p: Piece) => ({
  id: p.id,
  campaign_id: p.campaign_id,
  channel: p.channel,
  status: p.status,
  body_preview: pieceTitle(p),
  scheduled_at: p.scheduled_at,
  created_at: p.created_at,
});
const MOVABLE: PieceStatus[] = ["approved", "scheduled", "failed"];
const calendarOut = (u: DUser) => (p: Piece) => ({
  id: p.id,
  piece_id: p.id,
  campaign_id: p.campaign_id,
  channel: p.channel,
  status: p.status,
  title: pieceTitle(p),
  campaign_title: campaignOf(p).title,
  scheduled_at: p.scheduled_at,
  publish_targets: p.publish_targets ?? null,
  can_schedule: MOVABLE.includes(p.status) && u.role === "manager",
  assigned: isAssigned(u, campaignOf(p)),
});
/** The list's view of a campaign: who is on it, and whether you are. */
const summaryOfCampaign = (c: Campaign, u: DUser) => ({
  ...c,
  owner_email: userById(c.owner_id)?.email ?? "",
  approver_email: (c.approver_id && userById(c.approver_id)?.email) || "",
  helpers: c.helpers.map((h) => ({ id: h.id, email: userById(h.id)?.email ?? "", role: h.role })),
  assigned: isAssigned(u, c),
});
const campaignOut = (c: Campaign, u: DUser) => ({
  ...summaryOfCampaign(c, u),
  brand_kit: kitOf(c) ? kitRef(kitOf(c)!) : null,
  logo_id: c.logo_id ?? null,
  can_edit: canEdit(u, c),
  pieces: db.pieces.filter((p) => p.campaign_id === c.id).map((p) => pieceOut(p, u)),
});

/* ================= auth ================= */
// Like the API's /auth/google, but demo mode has no Google client: the button is hidden there anyway.
route("POST", "/auth/google", () => {
  throw new HttpError(401, "Google sign-in isn't set up in demo mode; pick a demo account below");
});
route("POST", "/auth/login", ({ body }) => {
  const u = userByEmail(String(body.email || ""));
  if (!u) throw new HttpError(401, "Demo mode: use one of the demo accounts below");
  if (u.status === "suspended") throw new HttpError(403, "This account is suspended");
  return { access_token: `demo:${u.id}`, refresh_token: `demo:${u.id}`, token_type: "bearer", user: userOut(u) };
});
route("POST", "/auth/register", ({ body }) => {
  const email = String(body.email || "").trim();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw new HttpError(422, "Enter a valid email");
  if (userByEmail(email)) throw new HttpError(409, "Email already registered");
  const w = { id: nextId("w"), name: `${email.split("@")[0]}'s workspace`, status: "active" as const, plan: "starter", generation_quota: 150, generations_used: 0, created_at: iso(Date.now()) };
  db.workspaces.push(w);
  const u: DUser = { id: nextId("u"), email, name: email.split("@")[0], role: "manager", workspace_id: w.id, is_platform_admin: false, is_active: true, status: "active", created_at: iso(Date.now()) };
  db.users.push(u);
  db.brandKits.push({ id: nextId("bk"), workspace_id: w.id, name: w.name, tone: "friendly and clear", hashtags: [], banned_words: [], palette: ["#16122B", "#C8F23A"], cta_style: "One clear imperative",
    glossary: [], fonts: [], logos: [], font_files: [], corrections: [], updated_at: iso(Date.now()) });
  return { access_token: `demo:${u.id}`, refresh_token: `demo:${u.id}`, token_type: "bearer", user: userOut(u) };
});
route("GET", "/auth/me", (ctx) => userOut(authed(ctx)));
// Taking or skipping the welcome guide; the first date stays, like POST /auth/me/guide-seen.
route("POST", "/auth/me/guide-seen", (ctx) => {
  const u = authed(ctx);
  u.guide_seen_at ??= iso(Date.now());
  return userOut(u);
});

/* ================= campaigns & studio ================= */
route("GET", "/campaigns", (ctx) => {
  const u = member(ctx);
  return wsCampaigns(u).map((c) => summaryOfCampaign(c, u));
});
route("GET", "/content", (ctx) => {
  const u = member(ctx);
  return wsPieces(u)
    .filter((p) => isAssigned(u, campaignOf(p)))
    .filter((p) => (!ctx.query.campaign_id || p.campaign_id === ctx.query.campaign_id) && (!ctx.query.status || p.status === ctx.query.status))
    .map(summaryOut);
});
/* ---------- brand kits (like api/v1/brand_kits.py) ---------- */
const fileOut = (f: KitFile) => ({ id: f.id, filename: f.filename, size_bytes: f.blob.size, created_at: f.created_at });
const kitOut = (k: BrandKit) => ({
  id: k.id, workspace_id: k.workspace_id, name: k.name, tone: k.tone, cta_style: k.cta_style, glossary: k.glossary,
  banned_words: k.banned_words, hashtags: k.hashtags, palette: k.palette, fonts: k.fonts, corrections: k.corrections,
  updated_at: k.updated_at,
  logos: k.logos.map((l) => ({ ...fileOut(l), label: l.label, content_type: l.blob.type })),
  font_files: k.font_files.map((f) => ({ ...fileOut(f), family: f.label, usage: "", content_type: f.blob.type })),
});
/** The kit as a campaign carries it (schemas/campaigns.BrandKitRef). */
/** The kit's heading and body fonts: the ones marked for that use, else the first and second named (as the API). */
function fontRoles(k: BrandKit) {
  const names = k.fonts.length ? k.fonts.map((f) => f.name) : k.font_files.map((f) => f.label);
  const heading = k.fonts.find((f) => f.usage === "headings")?.name || names[0] || "";
  const body = k.fonts.find((f) => f.usage === "body")?.name || names[1] || heading;
  return { heading_font: heading, body_font: body };
}
function kitRef(k: BrandKit) {
  return {
    id: k.id, name: k.name, tone: k.tone, cta_style: k.cta_style, hashtags: k.hashtags, banned_words: k.banned_words, palette: k.palette,
    ...fontRoles(k),
    fonts: [...new Set([...k.fonts.map((f) => f.name), ...k.font_files.map((f) => f.label)])],
    font_files: k.font_files.map((f) => ({ family: f.label, url: `/brand-kits/${k.id}/fonts/${f.id}` })),
    logos: k.logos.map((l) => ({ id: l.id, label: l.label })),
  };
}
function findKit(u: DUser, id: string): BrandKit {
  const k = db.brandKits.find((x) => x.id === id && x.workspace_id === u.workspace_id);
  if (!k) throw new HttpError(404, "Brand kit not found");
  return k;
}
function kitFields(k: BrandKit, b: Record<string, unknown>) {
  if (b.name !== undefined && !String(b.name).trim()) throw new HttpError(422, "name: can't be blank");
  const palette = b.palette as string[] | undefined;
  if (palette && (palette.length > 8 || palette.some((c) => !/^#[0-9A-Fa-f]{6}$/.test(c)))) throw new HttpError(422, "palette: up to 8 colours as #RRGGBB");
  const words = (v: unknown) => [...new Map((v as string[]).map((w) => [w.trim().toLowerCase(), w.trim()])).values()].filter(Boolean);
  if (b.name !== undefined) k.name = String(b.name).trim();
  for (const f of ["tone", "cta_style"] as const) if (b[f] !== undefined) k[f] = String(b[f]);
  for (const f of ["glossary", "banned_words"] as const) if (b[f] !== undefined) k[f] = words(b[f]);
  if (b.hashtags !== undefined) k.hashtags = words((b.hashtags as string[]).map((t) => "#" + t.trim().replace(/^#/, ""))).filter((t) => t.length > 1);
  if (palette) k.palette = palette;
  if (b.fonts !== undefined) k.fonts = b.fonts as BrandKit["fonts"];
  k.updated_at = new Date().toISOString();
}
/** A logo or font upload: the file from the form, checked like the API (type from its first bytes, 2 MB). */
async function kitUpload(ctx: Ctx, kinds: Record<string, string[]>, what: string) {
  const form = ctx.body as FormData;
  const file = form.get?.("file");
  if (!(file instanceof Blob)) throw new HttpError(422, "file: send a file");
  if (file.size > 2 * 1024 * 1024) throw new HttpError(413, `${what} can be at most 2048 KB`);
  const text = String.fromCharCode(...new Uint8Array(await file.slice(0, 1024).arrayBuffer())); // one character per byte
  const type = Object.entries(kinds).find(([, sigs]) => sigs.some((s) => (s === "<svg" ? text.toLowerCase().includes(s) : text.startsWith(s))))?.[0];
  if (!type) throw new HttpError(415, `Upload a ${Object.keys(kinds).map((k) => k.split("/")[1].replace("+xml", "").toUpperCase()).join(", ")} file`);
  return { form, blob: new Blob([file], { type }), name: file instanceof File ? file.name : "file" };
}
const LOGO_TYPES = { "image/png": ["\x89PNG"], "image/jpeg": ["\xff\xd8\xff"], "image/webp": ["RIFF"], "image/svg+xml": ["<svg"] };
const FONT_TYPES = { "font/ttf": ["\x00\x01\x00\x00", "true"], "font/otf": ["OTTO"], "font/woff": ["wOFF"], "font/woff2": ["wOF2"] };

route("GET", "/brand-kits", (ctx) => {
  const u = member(ctx);
  return db.brandKits.filter((k) => k.workspace_id === u.workspace_id).map(kitOut);
});
route("POST", "/brand-kits", (ctx) => {
  const u = roles(ctx, "manager");
  const k: BrandKit = {
    id: nextId("bk"), workspace_id: u.workspace_id!, name: "", tone: "", cta_style: "", glossary: [], banned_words: [], hashtags: [],
    palette: [], fonts: [], logos: [], font_files: [], corrections: [], updated_at: new Date().toISOString(),
  };
  if (!String(ctx.body.name ?? "").trim()) throw new HttpError(422, "name: can't be blank");
  kitFields(k, ctx.body);
  db.brandKits.push(k);
  audit(u, "created brand kit", null, { target: k.name });
  return kitOut(k);
});
route("GET", "/brand-kits/:id", (ctx) => kitOut(findKit(member(ctx), ctx.params.id)));
route("PATCH", "/brand-kits/:id", (ctx) => {
  const u = roles(ctx, "manager");
  const k = findKit(u, ctx.params.id);
  kitFields(k, ctx.body);
  audit(u, "updated brand kit", null, { target: k.name });
  return kitOut(k);
});
route("DELETE", "/brand-kits/:id", (ctx) => {
  const u = roles(ctx, "manager");
  const k = findKit(u, ctx.params.id);
  if (db.brandKits.filter((x) => x.workspace_id === u.workspace_id).length === 1) throw new HttpError(409, "A workspace needs at least one brand kit");
  db.brandKits = db.brandKits.filter((x) => x !== k);
  for (const c of db.campaigns) if (c.brand_kit_id === k.id) Object.assign(c, { brand_kit_id: null, logo_id: null });
  audit(u, "deleted brand kit", null, { target: k.name });
  return null;
});
route("POST", "/brand-kits/:id/logos", async (ctx) => {
  const u = roles(ctx, "manager");
  const k = findKit(u, ctx.params.id);
  if (k.logos.length >= 10) throw new HttpError(409, "A brand kit holds at most 10 logos; delete one first");
  const { form, blob, name } = await kitUpload(ctx, LOGO_TYPES, "Logos");
  const label = String(form.get("label") ?? "Primary").trim();
  if (!label) throw new HttpError(422, "Give the logo a label");
  const logo: KitFile = { id: nextId("lg"), label, filename: name, blob, created_at: new Date().toISOString() };
  k.logos.push(logo);
  audit(u, "uploaded logo", null, { target: `${k.name}: ${label}` });
  return kitOut(k).logos[k.logos.length - 1];
});
route("GET", "/brand-kits/:id/logos/:lid", (ctx) => {
  const l = findKit(member(ctx), ctx.params.id).logos.find((x) => x.id === ctx.params.lid);
  if (!l) throw new HttpError(404, "Logo not found");
  return l.blob;
});
route("DELETE", "/brand-kits/:id/logos/:lid", (ctx) => {
  const u = roles(ctx, "manager");
  const k = findKit(u, ctx.params.id);
  if (!k.logos.some((x) => x.id === ctx.params.lid)) throw new HttpError(404, "Logo not found");
  k.logos = k.logos.filter((x) => x.id !== ctx.params.lid);
  for (const c of db.campaigns) if (c.logo_id === ctx.params.lid) c.logo_id = null;
  return null;
});
route("POST", "/brand-kits/:id/fonts", async (ctx) => {
  const u = roles(ctx, "manager");
  const k = findKit(u, ctx.params.id);
  const family = String((ctx.body as FormData).get?.("family") ?? "").replace(/\s+/g, " ").trim();
  if (!family) throw new HttpError(422, "Give the font a name");
  if (k.font_files.length >= 6) throw new HttpError(409, "A brand kit holds at most 6 font files; delete one first");
  const { blob, name } = await kitUpload(ctx, FONT_TYPES, "Font files");
  k.font_files.push({ id: nextId("ff"), label: family, filename: name, blob, created_at: new Date().toISOString() });
  audit(u, "uploaded font", null, { target: `${k.name}: ${family}` });
  return kitOut(k).font_files[k.font_files.length - 1];
});
route("GET", "/brand-kits/:id/fonts/:fid", (ctx) => {
  const f = findKit(member(ctx), ctx.params.id).font_files.find((x) => x.id === ctx.params.fid);
  if (!f) throw new HttpError(404, "Font not found");
  return f.blob;
});
route("DELETE", "/brand-kits/:id/fonts/:fid", (ctx) => {
  const k = findKit(roles(ctx, "manager"), ctx.params.id);
  if (!k.font_files.some((x) => x.id === ctx.params.fid)) throw new HttpError(404, "Font not found");
  k.font_files = k.font_files.filter((x) => x.id !== ctx.params.fid);
  return null;
});
route("POST", "/brand-kits/:id/corrections", (ctx) => {
  const u = roles(ctx, "manager");
  const k = findKit(u, ctx.params.id);
  const text = String(ctx.body.text ?? "").replace(/\s+/g, " ").trim();
  if (text.length < 3) throw new HttpError(422, "text: at least 3 characters");
  if (k.corrections.some((c) => c.text.toLowerCase() === text.toLowerCase())) throw new HttpError(409, "That correction is already saved");
  k.corrections.push({ id: nextId("bc"), text, created_by: u.email, created_at: new Date().toISOString() });
  return kitOut(k);
});
route("DELETE", "/brand-kits/:id/corrections/:cid", (ctx) => {
  const k = findKit(roles(ctx, "manager"), ctx.params.id);
  if (!k.corrections.some((c) => c.id === ctx.params.cid)) throw new HttpError(404, "Correction not found");
  k.corrections = k.corrections.filter((c) => c.id !== ctx.params.cid);
  return kitOut(k);
});
/** A campaign is drafted by a Creator or Manager of the workspace (creator_id). */
function checkDrafter(u: DUser, id: string) {
  const d = userById(id);
  if (!d || d.workspace_id !== u.workspace_id || !["creator", "manager"].includes(d.role))
    throw new HttpError(422, "creator_id: pick a Creator or Manager in your workspace");
}
// Like the API: each channel with no post yet starts with a template draft from the brief (no AI call),
// credited to the campaign's Creator so a Manager can still review it.
function addTemplateDrafts(u: DUser, c: Campaign) {
  const by = userById(c.owner_id)?.email ?? u.email;
  for (const ch of c.channels) {
    if (db.pieces.some((p) => p.campaign_id === c.id && p.channel === ch && p.status !== "rejected")) continue;
    db.pieces.push({
      id: nextId("p"),
      campaign_id: c.id,
      channel: ch,
      status: "draft",
      versions: [{ number: 1, body: options(c, ch, kitOf(c), 0)[0], note: "template", created_by: by, created_at: iso(Date.now()) }],
      comments: [],
      history: [],
      submitted_at: null,
      scheduled_at: null,
      created_at: iso(Date.now()),
    });
  }
}
/** The main Approver: an Approver or Manager of the workspace (approver_id). */
function checkApprover(u: DUser, id: unknown) {
  const a = id ? userById(String(id)) : undefined;
  if (!a || a.workspace_id !== u.workspace_id || !["approver", "manager"].includes(a.role))
    throw new HttpError(422, "approver_id: pick an Approver or Manager in your workspace");
}
/** Replace the helping Creators or Approvers, after checking each holds that role here. */
function setHelpers(u: DUser, c: Campaign, role: "creator" | "approver", ids: unknown) {
  const wanted = [...new Set((ids as unknown[]).map(String))];
  if (wanted.some((id) => { const x = userById(id); return !x || x.workspace_id !== u.workspace_id || x.role !== role; }))
    throw new HttpError(422, `helper_${role}_ids: pick ${role === "creator" ? "Creators" : "Approvers"} in your workspace`);
  c.helpers = [...c.helpers.filter((h) => h.role !== role), ...wanted.map((id) => ({ id, role }))];
}
/** Tell everyone newly assigned: Creators that they work on it, Approvers that they review it. */
function tellAssigned(u: DUser, c: Campaign, before: [Set<string>, Set<string>] = [new Set(), new Set()]) {
  const link = `/campaigns/${c.id}`;
  notify([...creatorIds(c)].filter((id) => !before[0].has(id)), `${u.email} assigned you the campaign ${c.title}`, link, u.id);
  notify([...approverIds(c)].filter((id) => !before[1].has(id)), `${u.email} made you an Approver on the campaign ${c.title}`, link, u.id);
}
route("POST", "/campaigns", (ctx) => {
  const u = roles(ctx, "manager");
  const b = ctx.body;
  const ownerId = b.creator_id ? String(b.creator_id) : u.id;
  checkDrafter(u, ownerId);
  checkApprover(u, b.approver_id);
  const title = String(b.title || "").trim();
  const channels = (Array.isArray(b.channels) ? b.channels : []) as Channel[];
  if (title.length < 3) throw new HttpError(422, "Give the campaign a title (at least 3 characters)");
  if (!String(b.brief || "").trim()) throw new HttpError(422, "Describe the campaign in the brief");
  if (!channels.length) throw new HttpError(422, "Pick at least one channel");
  const c: Campaign = {
    id: nextId("c"),
    workspace_id: u.workspace_id!,
    owner_id: ownerId,
    approver_id: String(b.approver_id),
    helpers: [],
    brand_kit_id: b.brand_kit_id || null,
    title,
    brief: String(b.brief).trim(),
    objectives: String(b.objectives || "").trim(),
    audience: String(b.audience || "").trim(),
    offer: String(b.offer || "").trim(),
    cta: String(b.cta || "").trim(),
    channels,
    core_message: null,
    chat: [],
    pinned: [...new Set(((b.constraints ?? []) as string[]).map((x) => String(x).trim()).filter(Boolean))],
    notes: String(b.notes || "").trim(),
    created_at: iso(Date.now()),
  };
  db.campaigns.unshift(c);
  addTemplateDrafts(u, c);
  audit(u, "created campaign", null, { campaign_id: c.id, target: c.title });
  tellAssigned(u, c);
  return campaignOut(c, u);
});
route("GET", "/campaigns/:id", (ctx) => {
  const u = member(ctx);
  return campaignOut(findCampaign(u, ctx.params.id), u);
});
// Edit the brief: only the fields sent change, like the real PATCH /campaigns/{id}.
route("PATCH", "/campaigns/:id", (ctx) => {
  const u = member(ctx);
  const c = findCampaign(u, ctx.params.id);
  if (u.role !== "manager") throw new HttpError(403, "Only a Manager can edit the brief; ask them for the change");
  const b = ctx.body;
  if (b.title !== undefined && String(b.title).trim().length < 3) throw new HttpError(422, "Give the campaign a title of at least 3 characters");
  if (b.channels !== undefined && !b.channels.length) throw new HttpError(422, "Pick at least one channel");
  if (b.creator_id !== undefined) checkDrafter(u, String(b.creator_id));
  if (b.approver_id !== undefined) checkApprover(u, b.approver_id);
  const before: [Set<string>, Set<string>] = [creatorIds(c), approverIds(c)];
  for (const k of ["title", "brief", "objectives", "audience", "offer", "cta", "notes"] as const) {
    if (b[k] === undefined) continue;
    const value = String(b[k] ?? "").trim();
    if (value !== c[k]) c.core_message = null; // the brief changed, so the next generate writes a new core message
    c[k] = value;
  }
  if (b.logo_id !== undefined) {
    if (b.logo_id !== null && !kitOf(c)?.logos.some((l) => l.id === String(b.logo_id))) throw new HttpError(422, "logo_id: pick a logo from the campaign's brand kit");
    c.logo_id = b.logo_id === null ? null : String(b.logo_id);
  }
  if (b.channels !== undefined) {
    c.channels = b.channels as Channel[];
    addTemplateDrafts(u, c); // a channel just added gets its template draft
  }
  if (b.creator_id !== undefined) c.owner_id = String(b.creator_id);
  if (b.approver_id !== undefined) c.approver_id = String(b.approver_id);
  if (b.helper_creator_ids !== undefined) setHelpers(u, c, "creator", b.helper_creator_ids);
  if (b.helper_approver_ids !== undefined) setHelpers(u, c, "approver", b.helper_approver_ids);
  c.helpers = c.helpers.filter((h) => h.id !== c.owner_id && h.id !== c.approver_id); // the main two aren't helpers too
  tellAssigned(u, c, before);
  audit(u, "edited campaign", null, { campaign_id: c.id, target: c.title });
  return campaignOut(c, u);
});
// Delete, unless a post is already scheduled or published (409), like the real API.
route("DELETE", "/campaigns/:id", (ctx) => {
  const u = member(ctx);
  const c = findCampaign(u, ctx.params.id);
  if (u.role !== "manager") throw new HttpError(403, "Only a Manager can delete a campaign");
  const posts = db.pieces.filter((p) => p.campaign_id === c.id);
  if (posts.some((p) => p.status === "scheduled" || p.status === "published"))
    throw new HttpError(409, "This campaign has scheduled or published posts, so it can't be deleted");
  db.pieces = db.pieces.filter((p) => p.campaign_id !== c.id);
  db.campaigns = db.campaigns.filter((x) => x.id !== c.id);
  audit(u, "deleted campaign", null, { target: c.title });
  return null;
});
route("POST", "/campaigns/:id/generate", (ctx) => {
  const u = member(ctx);
  const c = findCampaign(u, ctx.params.id);
  if (!canEdit(u, c)) throw new HttpError(403, "Only the campaign's creator or a Manager can generate drafts");
  // Like the API: the core message once (until the brief changes), then one post per channel, one call each.
  if (!c.core_message) {
    useGeneration(u);
    c.core_message = coreMessage(c);
  }
  for (const ch of c.channels) {
    const existing = db.pieces.find((p) => p.campaign_id === c.id && p.channel === ch && EDITABLE.includes(p.status));
    if (existing) {
      useGeneration(u);
      addVersion(u, existing, nextWording(c, existing), AI_NOTE);
    } else if (!db.pieces.some((p) => p.campaign_id === c.id && p.channel === ch && p.status !== "rejected")) {
      // A new post for a new channel, or for one whose post was dropped: a template, then the AI's post.
      useGeneration(u);
      const p: Piece = {
        id: nextId("p"),
        campaign_id: c.id,
        channel: ch,
        status: "draft",
        versions: [
          { number: 1, body: options(c, ch, kitOf(c), 0)[2], note: "template", created_by: u.email, created_at: iso(Date.now()) },
          { number: 2, body: options(c, ch, kitOf(c), 1)[0], note: AI_NOTE, created_by: u.email, created_at: iso(Date.now()) },
        ],
        comments: [],
        history: [],
        submitted_at: null,
        scheduled_at: null,
        created_at: iso(Date.now()),
      };
      db.pieces.push(p);
      audit(u, "drafted", p, { to_status: "draft" });
    }
  }
  return campaignOut(c, u);
});
route("POST", "/campaigns/:id/chat", (ctx) => {
  const u = member(ctx);
  const c = findCampaign(u, ctx.params.id);
  const text = String(ctx.body.message || "").trim();
  if (!text) throw new HttpError(422, "Write a message");
  const reply = copilotReply(c, text); // worked out before the message is added, so it sees the last reply
  c.chat.push({ id: nextId("m"), role: "user", content: text, suggestions: [], at: iso(Date.now()) });
  c.chat.push({ id: nextId("m"), role: "assistant", ...reply, at: iso(Date.now()) });
  return campaignOut(c, u);
});
// Same paths as the real API: POST /pins adds a line, DELETE /pins/:position removes one.
route("POST", "/campaigns/:id/pins", (ctx) => {
  const u = member(ctx);
  const c = findCampaign(u, ctx.params.id);
  if (!canEdit(u, c)) throw new HttpError(403, "Only the campaign's creator or a Manager can change pinned context");
  const text = String(ctx.body.text || "").trim();
  if (text.length < 3) throw new HttpError(422, "A pinned fact needs at least 3 characters");
  if (c.pinned.includes(text)) throw new HttpError(409, "That fact is already pinned");
  c.pinned.push(text);
  c.core_message = null;
  return { pinned: c.pinned };
});
route("DELETE", "/campaigns/:id/pins/:position", (ctx) => {
  const u = member(ctx);
  const c = findCampaign(u, ctx.params.id);
  if (!canEdit(u, c)) throw new HttpError(403, "Only the campaign's creator or a Manager can change pinned context");
  const position = Number(ctx.params.position);
  if (!(position >= 0 && position < c.pinned.length)) throw new HttpError(404, "No pinned fact at that position");
  c.pinned.splice(position, 1);
  return { pinned: c.pinned };
});

route("POST", "/pieces/:id/edit", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  const body = String(ctx.body.body || "").trim();
  if (!body) throw new HttpError(422, "The post can't be empty");
  if (body === current(p).body) return pieceOut(p, u);
  addVersion(u, p, body, "edited");
  return pieceOut(p, u);
});
route("POST", "/pieces/:id/refine", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  useGeneration(u);
  const kind = ctx.body.kind as Refinement;
  addVersion(u, p, refine(current(p).body, kind), `refined: ${kind === "formal" ? "more formal" : kind === "stat" ? "added a stat" : kind}`);
  return pieceOut(p, u);
});
route("POST", "/pieces/:id/regenerate", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  useGeneration(u);
  const c = campaignOf(p);
  const feedback = String(ctx.body.feedback || "").trim();
  if (feedback && !c.pinned.includes(feedback)) c.pinned.push(feedback);
  addVersion(u, p, (feedback ? `${feedback.replace(/[.!]*$/, ".")}\n\n` : "") + nextWording(c, p), rewrittenNote(feedback));
  return pieceOut(p, u);
});
// Draft with AI: the writer-critic loop (like POST /pieces/{id}/ai-draft), scripted in demo mode.
route("POST", "/pieces/:id/ai-draft", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  const c = campaignOf(p);
  const feedback = String(ctx.body.feedback || "").trim();
  const number = (p.ai_runs?.[0]?.run ?? 0) + 1;
  const rounds = aiRounds(c, p.channel, kitOf(c), feedback, number);
  rounds.forEach((r) => {
    useGeneration(u); // the writer
    if (r.critic.scores) useGeneration(u); // the critic, only when the code checks passed (like the API)
  });
  const kept = rounds.find((r) => r.critic.passed) ?? rounds[rounds.length - 1];
  addVersion(u, p, kept.writer.text, rewrittenNote(feedback));
  const run = {
    run: number,
    feedback,
    rounds,
    kept_round: kept.round,
    version: current(p).number,
    passed: kept.critic.passed,
    stopped: kept.critic.passed ? ("passed" as const) : ("max_rounds" as const),
    created_at: iso(Date.now()),
  };
  p.ai_runs = [run, ...(p.ai_runs ?? [])];
  audit(u, "drafted with AI", p);
  return { post: pieceOut(p, u), run, notice: null };
});
route("GET", "/pieces/:id/ai-steps", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  if (!canEdit(u, campaignOf(p))) throw new HttpError(403, "Only the campaign's Creator or a Manager can see the AI drafting steps");
  return p.ai_runs ?? [];
});
/* ---------- post images (like app/api/v1/images.py) ---------- */
const IMAGE_SIZES: Record<Channel, [number, number]> = { linkedin: [1216, 640], facebook: [1216, 640], instagram: [1024, 1024], blog: [1344, 768], bluesky: [1344, 768] };
function addImage(u: DUser, p: Piece, fields: Omit<DemoImage, "id" | "number" | "created_by" | "created_at">) {
  const images = (p.images ??= []);
  if (images.length >= 30) throw new HttpError(409, "A post keeps at most 30 images; remove the post and start again");
  const image = { ...fields, id: nextId("img"), number: (images[images.length - 1]?.number ?? 0) + 1, created_by: u.email, created_at: iso(Date.now()) };
  images.push(image);
  p.current_image_id = image.id;
  return image;
}
const imageOf = (p: Piece, id: string) => {
  const image = (p.images ?? []).find((i) => i.id === id);
  if (!image) throw new HttpError(404, "That image isn't one of this post's images");
  return image;
};
// Demo mode has no image service: it draws a simple scene from the description instead, and says so.
// Suggest from post (like POST /pieces/{id}/images/ideas): three picture ideas from the brief, one generation.
route("POST", "/pieces/:id/images/ideas", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  const c = campaignOf(p);
  useGeneration(u);
  const who = (c.audience || "A happy customer").replace(/\.$/, "");
  const offer = (c.offer || c.title).replace(/\.$/, "").toLowerCase();
  return {
    ideas: [
      { angle: "people", description: `${who}, smiling and relaxed, enjoying ${offer}, on a bright city street, warm morning light, upbeat mood.` },
      { angle: "product", description: `The product up close on a wooden table by a window, soft natural light, calm and inviting.` },
      { angle: "idea", description: `A paper plane gliding over a sunny skyline, a simple symbol of something new arriving, light and hopeful.` },
    ],
    notice: null,
  };
});
route("POST", "/pieces/:id/images/ai", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  const c = campaignOf(p);
  const [w, h] = IMAGE_SIZES[p.channel];
  const change = String(ctx.body.change || "").trim();
  let prompt: string;
  let changes: string[] = [];
  if (ctx.body.change_of) {
    const base = imageOf(p, String(ctx.body.change_of));
    if (change.length < 3) throw new HttpError(422, "change: say what to change in the image");
    prompt = base.prompt;
    changes = [...base.changes, change];
  } else {
    const description = String(ctx.body.description || "").trim();
    if (description.length < 3) throw new HttpError(422, "description: say what the picture should show");
    prompt = `${description}. Drawn as ${ctx.body.style || "illustration"}.`;
  }
  // A scripted image critic, like the text one: the first drawing needs work, the redraw with its fix passes.
  const palette = kitOf(c)?.palette ?? [];
  const fix = ["Use more of the brand colours"];
  const scored = (brand: number, follows: number) => ({
    matches_post: 4, brand_colours: brand, no_text: 5, clean: 4, ...(change ? { follows_change: follows } : {}),
  });
  const total = (sc: Record<string, number>) => Math.round((Object.values(sc).reduce((a, b) => a + b, 0) / (5 * Object.keys(sc).length)) * 100);
  const first = scored(3, 3);
  const second = scored(5, 5);
  for (let i = 0; i < 4; i++) useGeneration(u); // two drawings, two checks
  const svg = demoPicture(prompt, [...changes, "redraw"], palette, w, h);
  const rounds = [
    { round: 1, maker: "demo", maker_model: "sample drawing", critic_model: "demo critic", scores: first, score: total(first), passed: false, fix },
    { round: 2, maker: "demo", maker_model: "sample drawing", critic_model: "demo critic", scores: second, score: total(second), passed: true, fix: [] },
  ];
  const image = addImage(u, p, {
    kind: "ai", prompt: `${changes.length ? `${prompt} Change: ${changes.join("; ")}.` : prompt} Fix: ${fix[0]}.`, provider: "demo",
    model: "sample drawing", spec: null, changes, blob: new Blob([svg], { type: "image/svg+xml" }),
    critique: {
      rounds, kept_round: 2, checked: true, critic_model: "demo critic", scores: second, score: total(second), passed: true, fix: [],
      notes: "", asked: prompt,
    },
  });
  audit(u, "made an AI image", p);
  const post = pieceOut(p, u);
  return { post, image: imageOut(p, image), notice: "Demo mode draws a sample picture; the real app asks an AI image service." };
});
route("POST", "/pieces/:id/images", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  const form = ctx.body as FormData;
  const kind = String(form.get?.("kind") ?? "");
  if (!["gradient", "template", "edited"].includes(kind)) throw new HttpError(422, "kind: give 'gradient', 'template' or 'edited'");
  const file = form.get("file");
  if (!(file instanceof Blob) || !/^image\/(png|jpeg|webp)$/.test(file.type)) throw new HttpError(415, "Send a PNG, JPEG or WebP image");
  if (file.size > 5 * 1024 * 1024) throw new HttpError(413, "Images can be at most 5 MB");
  let spec: Record<string, unknown>;
  try {
    spec = JSON.parse(String(form.get("spec") ?? "{}"));
  } catch {
    throw new HttpError(422, "spec: it isn't valid JSON");
  }
  addImage(u, p, { kind: kind as "gradient" | "template" | "edited", prompt: "", provider: "", model: "", spec, changes: [], blob: file, critique: null });
  audit(u, `added a ${kind} image`, p);
  return pieceOut(p, u);
});
route("POST", "/pieces/:id/images/:iid/use", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  p.current_image_id = imageOf(p, ctx.params.iid).id;
  return pieceOut(p, u);
});
route("DELETE", "/pieces/:id/images/current", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  p.current_image_id = null;
  return pieceOut(p, u);
});
route("GET", "/pieces/:id/images/:iid/file", (ctx) => {
  const u = member(ctx);
  return imageOf(findPiece(u, ctx.params.id), ctx.params.iid).blob;
});
route("POST", "/pieces/:id/submit", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  const last = p.history[p.history.length - 1];
  if (last && current(p).number <= last.version)
    throw new HttpError(409, "Make a change before sending it back for review");
  const from = p.status;
  // Back to whoever sent it back: from sign-off it returns straight to the Manager (like the API).
  const toManager = last?.action === "request_changes" && last.from === "awaiting_signoff";
  p.status = toManager ? "awaiting_signoff" : "in_review";
  p.submitted_at = iso(Date.now());
  audit(u, "sent for review", p, { from_status: from });
  const ws = campaignOf(p).workspace_id;
  if (toManager) notify(inWorkspace(ws, "manager"), `${u.email} revised the ${postName(p)} you sent back. It's ready for your sign-off`, `/review?post=${p.id}`, u.id);
  else notify(reviewers(campaignOf(p)), `${u.email} sent the ${postName(p)} for review`, `/review?post=${p.id}`, u.id);
  return pieceOut(p, u);
});

// Apply a reviewer's suggested edit: a new version, once (like POST /pieces/{id}/suggestions/{cid}/apply).
route("POST", "/pieces/:id/suggestions/:cid/apply", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  editable(u, p);
  const cm = p.comments.find((x) => x.id === ctx.params.cid && x.suggestion);
  if (!cm) throw new HttpError(404, "This post has no suggested edit with that id");
  if (cm.applied_in != null) throw new HttpError(409, `That suggestion is already applied, in v${cm.applied_in}`);
  addVersion(u, p, cm.suggestion!, `applied ${cm.author}'s suggestion`);
  cm.applied_in = current(p).number;
  audit(u, "applied a suggestion to", p);
  const by = userByEmail(cm.author);
  if (by) notify([by.id], `${u.email} applied your suggested edit to the ${postName(p)}`, postLink(p), u.id);
  return pieceOut(p, u);
});

/* ================= review ================= */
// Like the API: a dropped post (rejected) is on a Manager's board only.
const REVIEWABLE = ["in_review", "awaiting_signoff", "changes_requested", "approved", "rejected"];
const boardFor = (role: string) => (role === "approver" ? REVIEWABLE.filter((s) => s !== "rejected") : REVIEWABLE);
const SUGGESTABLE: PieceStatus[] = ["draft", "in_review", "awaiting_signoff", "changes_requested"];
function checkSuggestion(p: Piece, suggestion: string) {
  if (!SUGGESTABLE.includes(p.status)) throw new HttpError(409, `This post is ${p.status.replace("_", " ")}, so edits can't be suggested`);
  if (suggestion === current(p).body.trim()) throw new HttpError(422, "suggestion: it's the same as the current text; change something first");
}
route("GET", "/review/posts", (ctx) => {
  const u = member(ctx);
  return wsPieces(u)
    .filter((p) => isAssigned(u, campaignOf(p)))
    .filter((p) => boardFor(u.role).includes(p.status) && (!ctx.query.status || p.status === ctx.query.status))
    .sort((a, b) => (b.submitted_at ?? "").localeCompare(a.submitted_at ?? ""))
    .map((p) => pieceOut(p, u));
});
route("GET", "/review/posts/:id", (ctx) => {
  const u = member(ctx);
  return pieceOut(findPiece(u, ctx.params.id), u);
});
const VERDICT = { approve: "approved", request_changes: "changes_requested", reject: "rejected" } as const;
route("POST", "/review/posts/:id/decision", (ctx) => {
  const u = member(ctx);
  const action = ctx.body.action as keyof typeof VERDICT;
  const reason = String(ctx.body.reason || "").trim();
  const suggestion = String(ctx.body.suggestion || "").trim();
  if (!VERDICT[action]) throw new HttpError(422, "Unknown action");
  if (reason.length < 3) throw new HttpError(422, "A reason is required (at least 3 characters)");
  if (!["approver", "manager"].includes(u.role)) throw new HttpError(403, "Only an Approver or Manager can review posts");
  if (action === "reject" && u.role !== "manager") throw new HttpError(403, "Only a Manager can drop a post; send it back with a note instead");
  const p = findPiece(u, ctx.params.id);
  if (p.status === "awaiting_signoff" && u.role !== "manager") throw new HttpError(403, "This post is approved and waiting for a Manager's sign-off");
  if (p.status !== "in_review" && p.status !== "awaiting_signoff")
    throw new HttpError(409, `Only posts in review or awaiting sign-off can be decided (status=${p.status})`);
  if (wrote(p, u) && !ownPostAllowed(p, u)) throw new HttpError(403, "You cannot review a post you wrote");
  const signsOff = action === "approve" && u.role === "manager";
  const status = action === "approve" ? (signsOff ? "approved" : "awaiting_signoff") : VERDICT[action];
  const verb = action === "approve" ? (signsOff ? "signed off" : "approved") : action === "reject" ? "rejected" : "requested changes on";
  if (suggestion) {
    checkSuggestion(p, suggestion);
    p.comments.push({ id: nextId("cm"), version: current(p).number, author: u.email, body: reason, suggestion, applied_in: null, at: iso(Date.now()) });
  }
  const from = p.status;
  p.history.push({ action, status, reason, by: u.email, at: iso(Date.now()), version: current(p).number, from });
  p.status = status;
  audit(u, verb, p, { from_status: from, to_status: status });
  const name = postName(p);
  let text: string;
  if (status === "awaiting_signoff") {
    text = `${u.email} approved your ${name}; it's waiting for a Manager's sign-off`;
    notify(inWorkspace(campaignOf(p).workspace_id, "manager"), `${u.email} approved the ${name}. It's ready for your sign-off`, `/review?post=${p.id}`, u.id);
  } else if (signsOff) {
    text = `${u.email} signed off your ${name}. It's ready to schedule`;
  } else if (action === "reject") {
    text = `${u.email} dropped your ${name}: “${reason}”`;
  } else {
    text = `${u.email} sent back your ${name}${suggestion ? " with a suggested edit" : ""}: “${reason}”`;
  }
  notify(authorIds(p), text, postLink(p));
  return pieceOut(p, u);
});
route("POST", "/review/posts/:id/comments", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  const body = String(ctx.body.body || "").trim();
  const suggestion = String(ctx.body.suggestion || "").trim();
  if (body.length < 2) throw new HttpError(422, "Write a comment");
  if (suggestion) checkSuggestion(p, suggestion);
  p.comments.push({ id: nextId("cm"), version: current(p).number, author: u.email, body, suggestion: suggestion || null, applied_in: null, at: iso(Date.now()) });
  notify(authorIds(p), `${u.email} ${suggestion ? "suggested an edit to" : "commented on"} your ${postName(p)}`, postLink(p), u.id);
  return pieceOut(p, u);
});

/* ================= calendar ================= */
const localMonth = (s: string) => {
  const d = new Date(s);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
};
route("GET", "/calendar", (ctx) => {
  const u = member(ctx);
  const now = new Date();
  const key = ctx.query.month || `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(key)) throw new HttpError(422, "month must be YYYY-MM");
  return {
    month: key,
    posts: wsPieces(u).filter((p) => p.scheduled_at && localMonth(p.scheduled_at) === key).map(calendarOut(u)),
    events: db.events.filter((e) => e.workspace_id === u.workspace_id && e.date.startsWith(key)).sort((a, b) => a.date.localeCompare(b.date)),
  };
});
route("GET", "/calendar/upcoming", (ctx) => {
  const u = member(ctx);
  const now = iso(Date.now());
  const limit = Math.min(50, Math.max(1, Number(ctx.query.limit) || 6));
  return wsPieces(u)
    .filter((p) => p.scheduled_at && p.scheduled_at >= now)
    .sort((a, b) => a.scheduled_at!.localeCompare(b.scheduled_at!))
    .slice(0, limit)
    .map(calendarOut(u));
});
route("GET", "/calendar/unscheduled", (ctx) => {
  const u = member(ctx);
  return wsPieces(u).filter((p) => p.status === "approved" && !p.scheduled_at).map(calendarOut(u));
});
function schedulable(u: DUser, id: string, action: string) {
  const p = findPiece(u, id);
  if (u.role === "creator" && campaignOf(p).owner_id !== u.id) throw new HttpError(403, `Creators can only ${action} posts from their own campaigns`);
  if (!MOVABLE.includes(p.status)) throw new HttpError(409, `Only approved, scheduled or failed posts can be scheduled; this one is ${p.status.replace("_", " ")}`);
  return p;
}
route("POST", "/calendar/schedule", (ctx) => {
  const u = roles(ctx, "manager");
  const p = schedulable(u, String(ctx.body.post_id), "schedule");
  const delay = Number(ctx.body.delay_minutes);
  const when = Number.isFinite(delay) && delay >= 1 ? new Date(Date.now() + delay * 60_000) : new Date(String(ctx.body.scheduled_at || ""));
  if (Number.isNaN(when.getTime())) throw new HttpError(422, "Invalid date");
  if (when.getTime() <= Date.now()) throw new HttpError(422, "Pick a time in the future");
  const was = p.status;
  p.scheduled_at = when.toISOString();
  p.status = "scheduled";
  const connected = Object.values(demoIntegrations).filter((i) => i.connected).map((i) => i.platform);
  p.publish_targets = Array.isArray(ctx.body.platforms) && ctx.body.platforms.length
    ? ctx.body.platforms.map(String)
    : ctx.body.all_socials
    ? connected
    : [p.channel];
  audit(u, was === "approved" ? "scheduled" : "rescheduled", p, { from_status: was });
  return calendarOut(u)(p);
});
route("DELETE", "/calendar/schedule/:id", (ctx) => {
  const u = roles(ctx, "manager");
  const p = schedulable(u, ctx.params.id, "unschedule");
  if (p.status !== "scheduled") throw new HttpError(409, "Only a scheduled post can be taken off the calendar");
  p.scheduled_at = null;
  p.publish_targets = null;
  p.status = "approved";
  audit(u, "unscheduled", p, { from_status: "scheduled", to_status: "approved" });
  return calendarOut(u)(p);
});
const KINDS = ["holiday", "festival", "product_drop", "internal"];
function eventBody(body: Record<string, unknown>, partial: boolean) {
  const out: Partial<CalEvent> = {};
  if (body.title !== undefined || !partial) {
    const title = String(body.title ?? "").trim();
    if (!title || title.length > 120) throw new HttpError(422, "Give the date a name of up to 120 characters");
    out.title = title;
  }
  if (body.date !== undefined || !partial) {
    const date = String(body.date ?? "");
    const [y, m, d] = date.split("-").map(Number);
    const real = new Date(Date.UTC(y, m - 1, d));
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || real.getUTCMonth() !== m - 1 || real.getUTCDate() !== d) throw new HttpError(422, "date must be a real day, YYYY-MM-DD");
    out.date = date;
  }
  if (body.kind !== undefined || !partial) {
    const kind = String(body.kind ?? "internal");
    if (!KINDS.includes(kind)) throw new HttpError(422, "kind must be holiday, festival, product_drop or internal");
    out.kind = kind as CalEvent["kind"];
  }
  return out;
}
function findEvent(u: DUser, id: string) {
  const e = db.events.find((x) => x.id === id && x.workspace_id === u.workspace_id);
  if (!e) throw new HttpError(404, "Date not found");
  return e;
}
const eventOut = ({ id, date, title, kind }: CalEvent) => ({ id, date, title, kind });
route("POST", "/calendar/events", (ctx) => {
  const u = roles(ctx, "manager");
  const e = { id: nextId("ev"), workspace_id: u.workspace_id!, ...(eventBody(ctx.body, false) as Omit<CalEvent, "id" | "workspace_id">) };
  db.events.push(e);
  audit(u, "added date", null, { target: `${e.title} (${e.date})`, to_status: null });
  return eventOut(e);
});
route("PATCH", "/calendar/events/:id", (ctx) => {
  const u = roles(ctx, "manager");
  const e = findEvent(u, ctx.params.id);
  Object.assign(e, eventBody(ctx.body, true));
  audit(u, "changed date", null, { target: `${e.title} (${e.date})`, to_status: null });
  return eventOut(e);
});
route("DELETE", "/calendar/events/:id", (ctx) => {
  const u = roles(ctx, "manager");
  const e = findEvent(u, ctx.params.id);
  db.events.splice(db.events.indexOf(e), 1);
  audit(u, "removed date", null, { target: `${e.title} (${e.date})`, to_status: null });
  return null;
});
route("POST", "/calendar/publish-now", (ctx) => {
  const u = roles(ctx, "manager");
  const p = findPiece(u, String(ctx.body.post_id));
  if (!["approved", "scheduled", "failed"].includes(p.status)) {
    throw new HttpError(409, "Only approved, scheduled, or failed posts can be published");
  }
  const connected = Object.values(demoIntegrations).filter((i) => i.connected).map((i) => i.platform);
  const targets: string[] = Array.isArray(ctx.body.platforms) && ctx.body.platforms.length
    ? ctx.body.platforms.map(String)
    : ctx.body.all_socials
    ? connected
    : [p.channel];
  p.status = "published";
  p.scheduled_at = p.scheduled_at || iso(Date.now());
  p.publish_targets = targets;
  audit(u, "published", p, { from_status: "approved", to_status: "published" });
  return {
    post: calendarOut(u)(p),
    success: true,
    message: `Published in demo mode to ${targets.join(", ")}`,
    published_urls: [],
    attempts: targets.map((t, idx) => ({
      id: idx + 1,
      platform: t,
      publisher: `${t}:demo`,
      success: true,
      response: "Published in demo mode",
      attempted_at: iso(Date.now()),
    })),
  };
});
route("GET", "/calendar/posts/:id/attempts", (ctx) => {
  const p = findPiece(member(ctx), ctx.params.id);
  if (p.status !== "published" && p.status !== "failed") return [];
  return [
    {
      id: 1,
      platform: p.channel,
      publisher: `${p.channel}:demo`,
      success: p.status === "published",
      response: p.status === "published" ? "Published in demo mode" : "Failed in demo mode",
      attempted_at: p.scheduled_at || iso(Date.now()),
    },
  ];
});

/* ================= images & integrations (demo) ================= */
function demoSvgDataUrl(title: string) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#6D4AFF"/><stop offset="100%" stop-color="#FF4FA3"/></linearGradient></defs><rect width="1080" height="1080" fill="url(#g)"/><text x="80" y="540" font-family="system-ui,sans-serif" font-size="64" font-weight="800" fill="#fff">${title.slice(0, 26)}</text></svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}
route("POST", "/pieces/:id/image", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  p.image_url = demoSvgDataUrl(campaignOf(p).title);
  return pieceOut(p, u);
});
route("PUT", "/pieces/:id/image", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  p.image_url = demoSvgDataUrl(campaignOf(p).title);
  return pieceOut(p, u);
});
route("DELETE", "/pieces/:id/image", (ctx) => {
  const u = member(ctx);
  const p = findPiece(u, ctx.params.id);
  p.image_url = null;
  return pieceOut(p, u);
});
route("POST", "/pieces/:id/image/background", () => {
  throw new HttpError(503, "AI backgrounds require the live API with Cloudflare Workers AI.");
});

// Like the API (app.services.social): these five post for real once their login is saved. Demo mode never
// calls a network, so it only checks that the login is complete.
const LIVE_NETWORKS: Record<string, { name: string; needs: [keyof DemoIntegration, string][] }> = {
  bluesky: { name: "Bluesky", needs: [["handle", "the account handle"], ["api_key", "an app password"]] },
  mastodon: { name: "Mastodon", needs: [["endpoint_url", "the server URL"], ["api_key", "an access token"]] },
  linkedin: { name: "LinkedIn", needs: [["account_id", "the organization id"], ["api_key", "an access token"]] },
  facebook: { name: "Facebook", needs: [["account_id", "the Page id"], ["api_key", "a Page access token"]] },
  instagram: { name: "Instagram", needs: [["account_id", "the Instagram account id"], ["api_key", "an access token"]] },
};
interface DemoIntegration {
  id: number; platform: IntegrationPlatform; name: string; handle: string; endpoint_url: string; account_id: string;
  api_key: string; connected: boolean; last_tested_at: string | null; last_error: string;
}
const demoIntegrations: Record<string, DemoIntegration> = {
  instavibe: { id: 1, platform: "instavibe", name: "Instavibe", handle: "@alex.mercer", endpoint_url: "http://localhost:3000", account_id: "", api_key: "vibe-ig-dev-key", connected: true, last_tested_at: null, last_error: "" },
  instagram: { id: 2, platform: "instagram", name: "Instagram", handle: "@vibe.studio", endpoint_url: "", account_id: "", api_key: "", connected: true, last_tested_at: null, last_error: "" },
  linkedin: { id: 3, platform: "linkedin", name: "LinkedIn Page", handle: "@vibestudio", endpoint_url: "", account_id: "", api_key: "", connected: true, last_tested_at: null, last_error: "" },
  facebook: { id: 4, platform: "facebook", name: "Facebook Page", handle: "Vibe Studio", endpoint_url: "", account_id: "", api_key: "", connected: false, last_tested_at: null, last_error: "" },
  blog: { id: 5, platform: "blog", name: "Company Blog", handle: "blog.vibestudio", endpoint_url: "", account_id: "", api_key: "", connected: false, last_tested_at: null, last_error: "" },
  bluesky: { id: 6, platform: "bluesky", name: "Bluesky", handle: "", endpoint_url: "", account_id: "", api_key: "", connected: false, last_tested_at: null, last_error: "" },
  mastodon: { id: 7, platform: "mastodon", name: "Mastodon", handle: "", endpoint_url: "", account_id: "", api_key: "", connected: false, last_tested_at: null, last_error: "" },
};
const setupNeeded = (i: DemoIntegration) => {
  const gaps = (LIVE_NETWORKS[i.platform]?.needs ?? []).filter(([field]) => !String(i[field]).trim()).map(([, label]) => label);
  return gaps.length ? `Add ${gaps.join(" and ")}` : "";
};
const integrationOut = (i: DemoIntegration) => {
  const { api_key, ...rest } = i;
  const live = Boolean(LIVE_NETWORKS[i.platform]) && Boolean(api_key);
  return {
    ...rest,
    has_api_key: Boolean(api_key),
    api_key_hint: api_key ? `••••${api_key.slice(-4)}` : "",
    mode: live ? "live" : i.endpoint_url && !LIVE_NETWORKS[i.platform] ? "app" : "simulator",
    setup_needed: setupNeeded(i),
  };
};
const integrationFor = (platform: string) => {
  const item = demoIntegrations[platform];
  if (!item) throw new HttpError(404, "Integration not found");
  return item;
};
route("GET", "/integrations", (ctx) => {
  member(ctx);
  return Object.values(demoIntegrations).map(integrationOut);
});
route("PUT", "/integrations/:platform", (ctx) => {
  roles(ctx, "manager");
  const item = integrationFor(ctx.params.platform);
  for (const field of ["name", "handle", "endpoint_url", "account_id"] as const)
    if (ctx.body[field] !== undefined) item[field] = String(ctx.body[field]).trim();
  if (ctx.body.clear_api_key) item.api_key = "";
  else if (String(ctx.body.api_key ?? "").trim()) item.api_key = String(ctx.body.api_key).trim();
  if (ctx.body.connected !== undefined) item.connected = Boolean(ctx.body.connected);
  item.last_error = "";
  return integrationOut(item);
});
route("POST", "/integrations/:platform/test", (ctx) => {
  roles(ctx, "manager");
  const item = integrationFor(ctx.params.platform);
  item.last_tested_at = iso(Date.now());
  const network = LIVE_NETWORKS[item.platform];
  if (network) {
    const gap = setupNeeded(item);
    if (gap) {
      item.last_error = `${gap}; until then ${network.name} posts go to the simulator.`;
      return { ok: false, platform: item.platform, status_code: null, message: item.last_error, integration: integrationOut(item) };
    }
    item.connected = true;
    const message = `Demo mode doesn't call ${network.name}; with the real API this signs in to check the login.`;
    return { ok: true, platform: item.platform, status_code: null, message, integration: integrationOut(item) };
  }
  return { ok: true, platform: item.platform, status_code: 200, message: "Demo integration connection OK", integration: integrationOut(item) };
});
route("POST", "/integrations/:platform/test-post", (ctx) => {
  roles(ctx, "manager");
  const item = integrationFor(ctx.params.platform);
  if (!item.connected) throw new HttpError(409, `Connect ${item.platform} before sending a test post`);
  return { ok: true, platform: item.platform, message: `Demo test post recorded for ${item.handle || item.name} (nothing is sent in demo mode)`, url: null, post_id: "demo-1" };
});

/** The scheduler: like the API's, it publishes each post whose time has come and tells its Creator. */
function publishDue() {
  const now = iso(Date.now());
  for (const p of db.pieces) {
    if (p.status !== "scheduled" || !p.scheduled_at || p.scheduled_at > now) continue;
    p.status = "published";
    const c = campaignOf(p);
    db.audit.unshift({
      id: nextId("a"), workspace_id: c.workspace_id, actor: "scheduler", verb: "published", target: pieceTitle(p), piece_id: p.id,
      campaign_id: c.id, channel: p.channel, from_status: "scheduled", to_status: "published", version: current(p).number, at: now,
    });
    notify([c.owner_id], `Your ${postName(p)} was published`, postLink(p));
  }
  lastRun = now;
}
let lastRun: string | null = null;

/* ================= insights ================= */
route("GET", "/insights/overview", (ctx) => {
  const u = member(ctx);
  const range = ctx.query.range === "30d" ? "30d" : ctx.query.range === "7d" || !ctx.query.range ? "7d" : null;
  if (!range) throw new HttpError(422, "range must be 7d or 30d");
  const own = u.role === "creator";
  const scope = wsPieces(u).filter((p) => !own || campaignOf(p).owner_id === u.id);
  const count = (key: (p: Piece) => string) => {
    const m = new Map<string, number>();
    for (const p of scope) m.set(key(p), (m.get(key(p)) ?? 0) + 1);
    return [...m].map(([k, n]) => ({ key: k, count: n }));
  };
  const decisions = scope.flatMap((p) => p.history.map((h) => ({ h, p })));
  const approvals = decisions.filter(({ h }) => h.action === "approve");
  const signOffs = decisions.filter(({ h }) => h.status === "approved");
  const firstPass = scope.filter((p) => p.history[0]?.action === "approve").length;
  const decided = scope.filter((p) => p.history.length > 0).length;
  const hours = signOffs.map(({ h, p }) => Math.max(0.5, (Date.parse(h.at) - Date.parse(p.submitted_at ?? p.created_at)) / 3_600_000));
  // Published posts and when: the time they were scheduled for, which is when the scheduler published them.
  const published = scope.filter((p) => p.status === "published" && p.scheduled_at).sort((a, b) => b.scheduled_at!.localeCompare(a.scheduled_at!));
  const days = range === "30d" ? 30 : 7;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const daily = Array<number>(days).fill(0);
  for (const p of published) {
    const d = new Date(p.scheduled_at!);
    d.setHours(0, 0, 0, 0);
    const age = Math.round((today.getTime() - d.getTime()) / 86_400_000);
    if (age >= 0 && age < days) daily[days - 1 - age] += 1;
  }
  return {
    range,
    scope: own ? "own" : "workspace",
    kpis: {
      posts: scope.length,
      approval_rate: decisions.length ? approvals.length / decisions.length : 0,
      first_pass_rate: decided ? firstPass / decided : 0,
      avg_hours_to_approval: hours.length ? Math.round((hours.reduce((a, b) => a + b, 0) / hours.length) * 10) / 10 : 0,
      regeneration_rate: scope.length ? scope.filter((p) => wasRegenerated(p)).length / scope.length : 0,
      published: daily.reduce((a, b) => a + b, 0),
    },
    by_status: count((p) => p.status),
    by_channel: count((p) => p.channel),
    published_daily: daily,
    recently_published: published.slice(0, 5).map((p) => ({ piece_id: p.id, campaign_id: p.campaign_id, channel: p.channel, title: pieceTitle(p), published_at: p.scheduled_at })),
  };
});

/* ================= team ================= */
const workspaceUsers = (u: DUser) => db.users.filter((x) => x.workspace_id === u.workspace_id);
route("GET", "/team/members", (ctx) => {
  const u = member(ctx);
  const pieces = wsPieces(u);
  return workspaceUsers(u).map((m) => ({
    ...userOut(m),
    campaigns: wsCampaigns(u).filter((c) => c.owner_id === m.id).length,
    pieces: pieces.filter((p) => author(p) === m.email).length,
    reviews: pieces.reduce((n, p) => n + p.history.filter((h) => h.by === m.email).length, 0),
  }));
});
route("GET", "/team/overview", (ctx) => {
  const u = member(ctx);
  const team = workspaceUsers(u);
  const pieces = wsPieces(u);
  const roleCounts: Record<string, number> = {};
  for (const m of team) roleCounts[m.role] = (roleCounts[m.role] ?? 0) + 1;
  const n = (s: string) => pieces.filter((p) => p.status === s).length;
  return {
    members: team.length,
    roles: roleCounts,
    pending_invites: db.invites.filter((i) => i.workspace_id === u.workspace_id && i.status === "pending").length,
    posts: { in_review: n("in_review"), awaiting_signoff: n("awaiting_signoff"), approved: n("approved"), scheduled: n("scheduled") },
  };
});
route("GET", "/team/activity", (ctx) => {
  const u = member(ctx);
  const rows = db.audit
    .filter((a) => a.workspace_id === u.workspace_id)
    .map(({ id, actor, verb, target, piece_id, campaign_id, channel, at }) => ({ id, actor, verb, target, piece_id, campaign_id, channel, at }));
  return paged(ctx, rows, 12);
});
route("GET", "/team/invites", (ctx) => {
  const u = member(ctx);
  return db.invites.filter((i) => i.workspace_id === u.workspace_id && i.status === "pending").map(({ token: _token, ...i }) => i); // eslint-disable-line @typescript-eslint/no-unused-vars
});
route("POST", "/team/invites", (ctx) => {
  const u = member(ctx);
  const email = String(ctx.body.email || "").trim().toLowerCase();
  const role = String(ctx.body.role || "");
  if (!["manager", "approver", "creator"].includes(role)) throw new HttpError(422, "Unknown role");
  if (u.role !== "manager") throw new HttpError(403, "Only a Manager can invite people");
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw new HttpError(422, "Enter a valid email");
  if (userByEmail(email) || db.invites.some((i) => i.email === email)) throw new HttpError(409, "That person is already a member or invited");
  const token = `demo-invite-${Math.random().toString(36).slice(2, 12)}`;
  const inv = { id: nextId("i"), workspace_id: u.workspace_id!, email, role, invited_by: u.email, status: "pending", token, created_at: iso(Date.now()) };
  db.invites.push(inv);
  audit(u, `invited ${role}`, null, { target: email });
  return inv;
});
// Accept an invite with its token: the new member is signed in (like POST /team/invites/accept).
route("POST", "/team/invites/accept", ({ body }) => {
  const inv = db.invites.find((i) => i.token && i.token === String(body.token || "").trim());
  if (!inv) throw new HttpError(404, "Invite not found");
  if (inv.status !== "pending") throw new HttpError(409, `This invite was already ${inv.status}`);
  if (userByEmail(inv.email)) throw new HttpError(409, "You're already in this workspace");
  if (String(body.password || "").length < 8) throw new HttpError(422, "Choose a password of at least 8 characters");
  const u: DUser = { id: nextId("u"), email: inv.email, name: String(body.name || "").trim() || inv.email.split("@")[0], role: inv.role as DUser["role"], workspace_id: inv.workspace_id, is_platform_admin: false, is_active: true, status: "active", created_at: iso(Date.now()) };
  db.users.push(u);
  inv.status = "accepted";
  db.audit.unshift({ id: nextId("a"), workspace_id: inv.workspace_id, actor: u.email, verb: `joined as ${inv.role}`, target: u.email, piece_id: null, campaign_id: null, channel: null, from_status: null, to_status: null, version: null, at: iso(Date.now()) });
  return { access_token: `demo:${u.id}`, refresh_token: `demo:${u.id}`, token_type: "bearer", user: userOut(u) };
});

/* ================= workspace settings (brand kit) ================= */
function settingsOut(u: DUser) {
  const w = ws(u);
  const s = (db.settings[w.id] ??= {
    workspace: { name: w.name, approval_mode: "single", region: "eu-west", plan: w.plan },
    socials: [
      { id: "linkedin", handle: "", connected: false },
      { id: "instagram", handle: "", connected: false },
      { id: "facebook", handle: "", connected: false },
    ],
  });
  const kit = db.brandKits.find((k) => k.workspace_id === w.id)!;
  return { workspace: s.workspace, brand: { name: kit.name, tone: kit.tone, hashtags: kit.hashtags, banned_words: kit.banned_words, palette: kit.palette }, socials: s.socials };
}
route("GET", "/admin/settings", (ctx) => settingsOut(member(ctx)));
route("PATCH", "/admin/settings", (ctx) => {
  const u = roles(ctx, "manager");
  const s = settingsOut(u);
  const b = ctx.body;
  for (const x of b.socials ?? []) if (!s.socials.some((y) => y.id === x.id)) throw new HttpError(404, `Unknown social: ${x.id}`);
  if (b.brand?.palette?.some((c: string) => !/^#[0-9A-Fa-f]{6}$/.test(c))) throw new HttpError(422, "Palette colours must be #RRGGBB");
  const w = ws(u);
  if (b.workspace) Object.assign(db.settings[w.id].workspace, b.workspace);
  if (b.workspace?.name) w.name = b.workspace.name;
  const kit = db.brandKits.find((k) => k.workspace_id === w.id)!;
  if (b.brand) {
    const tags = b.brand.hashtags?.map((t: string) => "#" + t.trim().replace(/^#/, "")).filter((t: string) => t.length > 1);
    Object.assign(kit, b.brand, tags ? { hashtags: [...new Set(tags)] } : {});
  }
  for (const x of b.socials ?? []) db.settings[w.id].socials.find((y) => y.id === x.id)!.connected = x.connected;
  audit(u, "updated workspace settings", null, { target: w.name });
  return settingsOut(u);
});

route("GET", "/workspace", (ctx) => {
  const w = ws(member(ctx));
  return { id: w.id, name: w.name, plan: w.plan, status: w.status, generation_quota: w.generation_quota, generations_used: w.generations_used };
});

/* ================= notifications ================= */
route("GET", "/notifications", (ctx) => {
  const u = authed(ctx);
  return paged(ctx, db.notifications.filter((n) => n.user_id === u.id), 20);
});
route("POST", "/notifications/read", (ctx) => {
  const u = authed(ctx);
  for (const n of db.notifications) if (n.user_id === u.id) n.read = true;
  return { ok: true };
});

/* ================= platform console ================= */
route("GET", "/platform/overview", (ctx) => {
  platform(ctx);
  const all = db.pieces;
  const decided = all.filter((p) => p.history.length);
  const byChannel: Record<string, number> = {};
  for (const p of all) byChannel[p.channel] = (byChannel[p.channel] ?? 0) + 1;
  const kits = (p: Piece) => db.brandKits.find((k) => k.id === campaignOf(p).brand_kit_id);
  const published = all.filter((p) => p.status === "published" || p.status === "failed");
  return {
    workspaces: { active: db.workspaces.filter((w) => w.status === "active").length, suspended: db.workspaces.filter((w) => w.status === "suspended").length },
    users: { total: db.users.length, suspended: db.users.filter((u) => u.status === "suspended").length },
    content_by_channel: Object.entries(byChannel).map(([key, count]) => ({ key, count })),
    first_pass_approval_rate: decided.length ? decided.filter((p) => p.history[0].status === "approved").length / decided.length : 0,
    regeneration_rate: all.filter((p) => wasRegenerated(p)).length / Math.max(1, all.length),
    brand_flag_rate: all.filter((p) => brandCheck(current(p).body, p.channel, kits(p)).length > 0).length / Math.max(1, all.length),
    llm: { calls_30d: db.workspaces.reduce((n, w) => n + w.generations_used, 0), tokens_30d: 412_880, avg_latency_ms: 1840, fallback_rate: 0.07 },
    publish_success_rate: published.length ? published.filter((p) => p.status === "published").length / published.length : 1,
    sample: true,
  };
});
route("GET", "/platform/users", (ctx) => {
  platform(ctx);
  return paged(ctx, db.users.map((u) => ({ ...userOut(u), workspace_name: db.workspaces.find((w) => w.id === u.workspace_id)?.name ?? "—" })), null);
});
route("POST", "/platform/users/:id/status", (ctx) => {
  const me = platform(ctx);
  const u = userById(ctx.params.id);
  if (!u) throw new HttpError(404, "User not found");
  if (u.id === me.id) throw new HttpError(409, "You can't suspend yourself");
  const status = ctx.body.status === "suspended" ? "suspended" : "active";
  const from = u.status;
  u.status = status;
  audit(me, status === "suspended" ? "suspended user" : "reactivated user", null, { workspace_id: null, target: u.email, from_status: from, to_status: status });
  return userOut(u);
});
route("GET", "/platform/workspaces", (ctx) => {
  platform(ctx);
  const rows = db.workspaces.map((w) => ({
    ...w,
    members: db.users.filter((u) => u.workspace_id === w.id).length,
    campaigns: db.campaigns.filter((c) => c.workspace_id === w.id).length,
  }));
  return paged(ctx, rows, null);
});
route("PATCH", "/platform/workspaces/:id", (ctx) => {
  const me = platform(ctx);
  const w = db.workspaces.find((x) => x.id === ctx.params.id);
  if (!w) throw new HttpError(404, "Workspace not found");
  if (ctx.body.status) {
    const from = w.status;
    w.status = ctx.body.status === "suspended" ? "suspended" : "active";
    audit(me, w.status === "suspended" ? "suspended workspace" : "reactivated workspace", null, { workspace_id: null, target: w.name, from_status: from, to_status: w.status });
  }
  if (ctx.body.generation_quota !== undefined) {
    const q = Number(ctx.body.generation_quota);
    if (!(q >= 0 && q <= 100_000)) throw new HttpError(422, "Quota must be between 0 and 100000");
    w.generation_quota = q;
    audit(me, "set generation quota", null, { workspace_id: null, target: `${w.name}: ${q}` });
  }
  return { ...w, members: db.users.filter((u) => u.workspace_id === w.id).length, campaigns: db.campaigns.filter((c) => c.workspace_id === w.id).length };
});
route("GET", "/platform/audit", (ctx) => {
  platform(ctx);
  // Metadata only: platform admins never see campaign content.
  const rows = db.audit.map((a) => ({
    id: a.id,
    at: a.at,
    actor: a.actor,
    verb: a.verb,
    workspace: db.workspaces.find((w) => w.id === a.workspace_id)?.name ?? "platform",
    subject: a.piece_id ? `${a.channel} post ${a.piece_id}` : a.workspace_id ? "workspace" : a.target,
    from_status: a.from_status,
    to_status: a.to_status,
  }));
  return paged(ctx, rows, 40);
});
route("GET", "/platform/health", (ctx) => {
  platform(ctx);
  const t = iso(Date.now() - 45_000);
  return {
    providers: [
      { name: "openrouter", model: "primary chat model", status: "healthy", latency_ms: 1620, calls_24h: 214, failures_24h: 3 },
      { name: "gemini", model: "fallback model", status: "healthy", latency_ms: 2110, calls_24h: 19, failures_24h: 0 },
      { name: "groq", model: "fast fallback", status: "cooling down", latency_ms: 0, calls_24h: 6, failures_24h: 6 },
    ],
    scheduler: { status: "running", last_run: lastRun ?? t, due_now: 0, next_post: db.pieces.filter((p) => p.status === "scheduled" && p.scheduled_at).map((p) => p.scheduled_at!).sort()[0] ?? null },
    publisher: { name: "Vibe Studio (no social account connected)", status: "healthy", attempts_30d: 42, success_rate: 0.976 },
    sample: true,
  };
});
