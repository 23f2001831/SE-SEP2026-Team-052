/**
 * In-browser demo data. One shared world for every page, shaped like the
 * class diagram: workspaces, users (with a workspace role), brand kits,
 * campaigns, content pieces with immutable versions, review comments,
 * decisions and an append-only audit log.
 *
 * Everything lives in memory and resets when the page reloads.
 */

export type Role = "creator" | "approver" | "manager" | "platform_admin";
export type Channel = "blog" | "linkedin" | "facebook" | "instagram" | "bluesky";
export type PieceStatus =
  | "draft"
  | "in_review"
  | "awaiting_signoff"
  | "changes_requested"
  | "rejected"
  | "approved"
  | "scheduled"
  | "published"
  | "failed";

export interface DUser {
  id: string;
  email: string;
  name: string;
  role: Role;
  workspace_id: string | null;
  is_platform_admin: boolean;
  is_active: boolean;
  status: "active" | "suspended";
  guide_seen_at?: string | null; // when they took or skipped the welcome guide; unset on a first sign-in
  created_at: string;
}
export interface Workspace {
  id: string;
  name: string;
  status: "active" | "suspended";
  plan: string;
  generation_quota: number;
  generations_used: number;
  created_at: string;
}
/** A brand kit's logo or font file, kept in memory as a blob. */
export interface KitFile {
  id: string;
  label: string; // a logo's label, or a font file's family name
  filename: string;
  blob: Blob;
  created_at: string;
}
export interface BrandKit {
  id: string;
  workspace_id: string;
  name: string;
  tone: string;
  hashtags: string[];
  banned_words: string[];
  palette: string[];
  cta_style: string;
  glossary: string[];
  fonts: { name: string; usage: string }[];
  logos: KitFile[];
  font_files: KitFile[];
  corrections: { id: string; text: string; created_by: string; created_at: string }[];
  updated_at: string;
}
export interface CoreMessage {
  headline: string;
  key_points: string[];
  audience: string;
  cta: string;
}
export type BriefField = "brief" | "objectives" | "audience" | "offer" | "cta";
export interface BriefSuggestion {
  field: BriefField;
  value: string;
}
export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  suggestions?: BriefSuggestion[]; // brief fields the copilot suggests filling, as the real API sends them
  at: string;
}
export interface Campaign {
  id: string;
  workspace_id: string;
  owner_id: string; // the main Creator
  approver_id: string | null; // the main Approver; none on older campaigns, whose posts go to the Managers
  helpers: { id: string; role: "creator" | "approver" }[]; // helping hands, added by a Manager
  brand_kit_id: string | null;
  logo_id?: string | null; // which of the kit's logos it uses
  title: string;
  brief: string;
  objectives: string;
  audience: string;
  offer?: string;
  cta: string;
  channels: Channel[];
  core_message: CoreMessage | null;
  chat: ChatMessage[];
  pinned: string[];
  notes?: string; // the Manager's notes for the Creator
  created_at: string;
}
export interface Version {
  number: number;
  body: string;
  note: string;
  created_by: string;
  created_at: string;
}
export interface Comment {
  id: string;
  version: number;
  author: string;
  body: string;
  suggestion?: string | null; // a suggested edit: the whole new text
  applied_in?: number | null; // the version that applied it
  at: string;
}
export interface Decision {
  action: "approve" | "request_changes" | "reject";
  from?: PieceStatus; // the status it was decided from, so a send-back at sign-off returns to the Manager
  status: "approved" | "awaiting_signoff" | "changes_requested" | "rejected";
  reason: string;
  by: string;
  at: string;
  version: number;
}
/** One demo run of the writer-critic loop (the shape GET /pieces/{id}/ai-steps returns). */
export interface DemoAiRun {
  run: number;
  feedback: string;
  rounds: {
    round: number;
    writer: { provider: string; model: string; text: string };
    critic: { provider: string; model: string; scores: Record<string, number> | null; score: number | null; passed: boolean; fix: string[]; flags: { kind: string; message: string }[]; notes: string };
  }[];
  kept_round: number | null;
  version: number | null;
  passed: boolean;
  stopped: "passed" | "max_rounds" | "offline" | "quota";
  created_at: string;
}
/** A post image, kept in memory as a blob (demo data isn't saved anywhere). */
export interface DemoImage {
  id: string;
  number: number;
  kind: "ai" | "gradient" | "template" | "edited";
  prompt: string;
  provider: string;
  model: string;
  spec: Record<string, unknown> | null;
  changes: string[]; // demo only: the changes asked for, which redraw the picture
  critique: Record<string, unknown> | null; // AI only: the scripted image critic's verdict and rounds
  blob: Blob;
  created_by: string | null;
  created_at: string;
}
export interface Piece {
  id: string;
  campaign_id: string;
  channel: Channel;
  status: PieceStatus;
  versions: Version[];
  comments: Comment[];
  history: Decision[];
  ai_runs?: DemoAiRun[]; // the writer-critic runs, newest first
  image_url?: string | null;
  publish_targets?: string[] | null;
  images?: DemoImage[]; // every image made for the post, oldest first
  current_image_id?: string | null; // the one the post goes out with
  submitted_at: string | null;
  scheduled_at: string | null;
  created_at: string;
}
export interface AuditEntry {
  id: string;
  workspace_id: string | null;
  actor: string;
  verb: string;
  target: string;
  piece_id: string | null;
  campaign_id: string | null;
  channel: string | null;
  from_status: string | null;
  to_status: string | null;
  version: number | null;
  at: string;
}
export interface Notification {
  id: string;
  user_id: string;
  text: string;
  link: string;
  read: boolean;
  at: string;
}
export interface CalEvent {
  id: string;
  workspace_id: string;
  date: string;
  title: string;
  kind: "holiday" | "festival" | "product_drop" | "internal";
}
export interface Invite {
  id: string;
  workspace_id: string;
  email: string;
  role: string;
  invited_by: string;
  status: string;
  token?: string;
  created_at: string;
}
export interface Social {
  id: string;
  handle: string;
  connected: boolean;
}
export interface WorkspaceSettings {
  name: string;
  approval_mode: "single" | "vote";
  region: string;
  plan: string;
}

/* ---------- time helpers ---------- */
const HOUR = 3_600_000;
const DAY = 24 * HOUR;
export const iso = (ms: number) => new Date(ms).toISOString();
const ago = (hours: number) => iso(Date.now() - hours * HOUR);
/** A day offset from today at a local wall-clock time, so the calendar lines up. */
function onDay(days: number, hour: number, minute = 0) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  d.setHours(hour, minute, 0, 0);
  return d.toISOString();
}
function dayIso(days: number) {
  const d = new Date(Date.now() + days * DAY);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

let seq = 1000;
/** The demo brand's logo: a lime "v" on grape, with the name beside it. */
const VIBE_LOGO = `<svg xmlns="http://www.w3.org/2000/svg" width="360" height="96" viewBox="0 0 360 96">
<rect x="4" y="4" width="88" height="88" rx="24" fill="#6D4AFF"/>
<path d="M28 30 L48 70 L68 30" fill="none" stroke="#C6FF3D" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>
<text x="110" y="64" font-family="Arial, sans-serif" font-size="40" font-weight="700" fill="#FF4FA3">vibe.studio</text>
</svg>`;

export const nextId = (prefix: string) => `${prefix}_${++seq}`;

/* ---------- seed ---------- */
function build() {
  const users: DUser[] = [
    ["u_1", "creator@demo.dev", "Creator", "creator"],
    ["u_2", "approver@demo.dev", "Approver", "approver"],
    ["u_3", "manager@demo.dev", "Manager", "manager"],
    ["u_4", "platform@demo.dev", "Platform Admin", "platform_admin"],
    ["u_5", "maya@demo.dev", "Maya", "creator"],
    ["u_6", "dev@demo.dev", "Dev", "approver"],
    ["u_7", "lena@harbor.dev", "Lena", "manager"],
    ["u_8", "omar@harbor.dev", "Omar", "creator"],
  ].map(([id, email, name, role], i) => ({
    id,
    email,
    name,
    role: role as Role,
    workspace_id: role === "platform_admin" ? null : id === "u_7" || id === "u_8" ? "w_2" : "w_1",
    is_platform_admin: role === "platform_admin",
    is_active: true,
    status: "active" as const,
    // The demo accounts have seen the guide, so reloading demo mode doesn't greet you every time; a new sign-up
    // or invited teammate hasn't, and gets the welcome card. The Guide page replays it any time.
    guide_seen_at: ago(24 * (40 - i * 3)),
    created_at: ago(24 * (40 - i * 3)),
  }));

  const workspaces: Workspace[] = [
    { id: "w_1", name: "Vibe Studio", status: "active", plan: "pro", generation_quota: 500, generations_used: 184, created_at: ago(24 * 40) },
    { id: "w_2", name: "Harbor Coffee", status: "active", plan: "starter", generation_quota: 150, generations_used: 61, created_at: ago(24 * 21) },
    { id: "w_3", name: "Northwind Outdoors", status: "suspended", plan: "starter", generation_quota: 150, generations_used: 150, created_at: ago(24 * 33) },
  ];

  const brandKits: BrandKit[] = [
    {
      id: "bk_1",
      workspace_id: "w_1",
      name: "Vibe Studio",
      tone: "playful, confident, no corporate speak",
      hashtags: ["#vibestudio", "#shipit", "#genz"],
      banned_words: ["synergy", "leverage"],
      palette: ["#6D4AFF", "#C6FF3D", "#FF4FA3", "#4FC3FF", "#FF8A3D"],
      cta_style: "One punchy imperative",
      glossary: ["drop: a product release, never a sale"],
      fonts: [{ name: "Space Grotesk", usage: "headings" }, { name: "Inter", usage: "body" }],
      logos: [{ id: "lg_1", label: "Primary", filename: "vibe-studio.svg", blob: new Blob([VIBE_LOGO], { type: "image/svg+xml" }), created_at: ago(24 * 40) }],
      font_files: [],
      corrections: [{ id: "bc_1", text: "Say 'drop', never 'sale'.", created_by: "manager@demo.dev", created_at: ago(24 * 9) }],
      updated_at: ago(24 * 9),
    },
    {
      id: "bk_2",
      workspace_id: "w_1",
      name: "Partner co-marketing",
      tone: "warm, credible, lightly technical",
      hashtags: ["#customerstories", "#builtwithvibe"],
      banned_words: ["disrupt", "game-changer"],
      palette: ["#16122B", "#3EC5FF", "#F6F4FF"],
      cta_style: "Soft invitation",
      glossary: [],
      fonts: [],
      logos: [],
      font_files: [],
      corrections: [],
      updated_at: ago(24 * 30),
    },
  ];

  const campaigns: Campaign[] = [
    {
      id: "c_1",
      workspace_id: "w_1",
      owner_id: "u_1",
      approver_id: "u_2",
      helpers: [],
      brand_kit_id: "bk_1",
      title: "Spring launch",
      brief: "Announce the new spring collection across every channel.",
      objectives: "Drive pre-orders in launch week and grow the newsletter list.",
      audience: "Existing customers and 20–30 year-old first-time buyers",
      cta: "Pre-order the spring drop",
      channels: ["blog", "linkedin", "instagram", "facebook", "bluesky"],
      core_message: {
        headline: "The spring collection is here",
        key_points: ["Lighter fabrics, bolder colours", "Made in small batches", "Pre-orders ship first"],
        audience: "Existing customers and first-time buyers",
        cta: "Pre-order the spring drop",
      },
      chat: [
        { id: "m_1", role: "user", content: "Keep it fun but mention the small-batch angle.", at: ago(30) },
        { id: "m_2", role: "assistant", content: "Got it. I'll lead with the colours and close every variant on small batches. Pinned it so later drafts keep it.", at: ago(30) },
      ],
      pinned: ["Every piece mentions small-batch production"],
      created_at: ago(72),
    },
    {
      id: "c_2",
      workspace_id: "w_1",
      owner_id: "u_1",
      approver_id: "u_2",
      helpers: [],
      brand_kit_id: "bk_2",
      title: "Customer stories",
      brief: "Monthly spotlight on how teams use the studio.",
      objectives: "Show real outcomes from customers to build trust with prospects.",
      audience: "Marketing leads at small and mid-size teams",
      cta: "Read the full story",
      channels: ["linkedin", "blog", "bluesky"],
      core_message: {
        headline: "How Acme ships content 3x faster",
        key_points: ["One brief, every channel", "Reviews in hours, not days", "Brand rules checked automatically"],
        audience: "Marketing leads",
        cta: "Read the full story",
      },
      chat: [],
      pinned: [],
      created_at: ago(240),
    },
    {
      id: "c_3",
      workspace_id: "w_1",
      owner_id: "u_5",
      approver_id: "u_2",
      helpers: [{ id: "u_6", role: "approver" }],
      brand_kit_id: "bk_1",
      title: "Back-to-campus",
      brief: "Student discount week with a creator collab.",
      objectives: "Sign up 500 students for the discount.",
      audience: "University students",
      cta: "Grab your student code",
      channels: ["instagram", "facebook", "bluesky"],
      core_message: null,
      chat: [],
      pinned: [],
      created_at: ago(20),
    },
    {
      id: "c_4",
      workspace_id: "w_2",
      owner_id: "u_8",
      approver_id: null,
      helpers: [],
      brand_kit_id: null,
      title: "Winter blend",
      brief: "Seasonal coffee blend launch.",
      objectives: "Sell out the first roast.",
      audience: "Regulars",
      cta: "Order a bag",
      channels: ["instagram"],
      core_message: null,
      chat: [],
      pinned: [],
      created_at: ago(50),
    },
  ];

  const v = (number: number, body: string, note: string, by: string, hoursAgo: number): Version => ({
    number,
    body,
    note,
    created_by: by,
    created_at: ago(hoursAgo),
  });
  const piece = (p: Partial<Piece> & Pick<Piece, "id" | "campaign_id" | "channel" | "status" | "versions">): Piece => ({
    comments: [],
    history: [],
    submitted_at: null,
    scheduled_at: null,
    created_at: p.versions[0]?.created_at ?? ago(48),
    ...p,
  });

  const C = "creator@demo.dev";
  const pieces: Piece[] = [
    piece({
      id: "p_1",
      campaign_id: "c_1",
      channel: "blog",
      status: "draft",
      versions: [
        v(1, "# The spring collection is here\n\nLighter fabrics, bolder colours, and every piece made in small batches. Here's what's new and why pre-orders ship first.", "written by AI", C, 26),
      ],
    }),
    piece({
      id: "p_2",
      campaign_id: "c_1",
      channel: "linkedin",
      status: "in_review",
      versions: [
        v(1, "We're thrilled to unveil our spring line. Lighter fabrics, bolder colours, small batches. #vibestudio #shipit", "written by AI", C, 28),
        v(2, "Our spring line is live. Lighter fabrics, bolder colours, and every piece made in small batches so nothing goes to waste.\n\nPre-order the spring drop: link in comments. #vibestudio #shipit", "edited", C, 6),
      ],
      submitted_at: ago(5),
      comments: [{ id: "cm_1", version: 2, author: "approver@demo.dev", body: "Love the waste angle. Can we name one fabric?", at: ago(3) }],
    }),
    piece({
      id: "p_3",
      campaign_id: "c_1",
      channel: "instagram",
      status: "changes_requested",
      versions: [
        v(1, "Spring drop incoming 🌸 Lighter fits, louder colours. Small batches only, so don't sleep on it. Link in bio. #vibestudio #genz #shipit #spring #fashion #newdrop", "written by AI", C, 40),
      ],
      submitted_at: ago(36),
      history: [{ action: "request_changes", status: "changes_requested", reason: "Too many hashtags for our brand rules; keep it to three.", by: "approver@demo.dev", at: ago(30), version: 1 }],
      comments: [
        {
          id: "cm_2",
          version: 1,
          author: "approver@demo.dev",
          body: "Too many hashtags for our brand rules; keep it to three.",
          suggestion: "Spring drop incoming 🌸 Lighter fits, louder colours. Small batches only, so don't sleep on it. Link in bio. #vibestudio #spring #newdrop",
          applied_in: null,
          at: ago(30),
        },
      ],
    }),
    piece({
      id: "p_4",
      campaign_id: "c_1",
      channel: "facebook",
      status: "scheduled",
      versions: [v(1, "Our spring collection drops this week. Lighter fabrics, bolder colours, made in small batches. Pre-order the spring drop today.", "written by AI", C, 60)],
      submitted_at: ago(55),
      history: [{ action: "approve", status: "approved", reason: "Clear and on-brand.", by: "manager@demo.dev", at: ago(50), version: 1 }],
      scheduled_at: onDay(3, 17),
    }),
    piece({
      id: "p_5",
      campaign_id: "c_2",
      channel: "linkedin",
      status: "approved",
      versions: [v(1, "How Acme ships content 3x faster: one brief, every channel, reviews in hours instead of days. Read the full story.", "written by AI", C, 90)],
      submitted_at: ago(80),
      history: [
        { action: "approve", status: "awaiting_signoff", reason: "Strong proof point, ship it.", by: "approver@demo.dev", at: ago(72), version: 1 },
        { action: "approve", status: "approved", reason: "Signed off.", by: "manager@demo.dev", at: ago(70), version: 1 },
      ],
    }),
    piece({
      id: "p_6",
      campaign_id: "c_2",
      channel: "blog",
      status: "published",
      versions: [v(1, "# How Acme ships content 3x faster\n\nAcme's four-person team used to spend a week per campaign. Here's how they cut that to two days.", "written by AI", C, 200)],
      submitted_at: ago(190),
      history: [{ action: "approve", status: "approved", reason: "Great story.", by: "approver@demo.dev", at: ago(180), version: 1 }],
      scheduled_at: onDay(-4, 9),
    }),
    piece({
      id: "p_7",
      campaign_id: "c_2",
      channel: "linkedin",
      status: "published",
      versions: [v(1, "Spotlight: how Nimbus plans a quarter of content in one afternoon.", "written by AI", C, 150)],
      submitted_at: ago(140),
      history: [{ action: "approve", status: "approved", reason: "On brand.", by: "manager@demo.dev", at: ago(130), version: 1 }],
      scheduled_at: onDay(-2, 11),
    }),
    piece({
      id: "p_8",
      campaign_id: "c_3",
      channel: "instagram",
      status: "in_review",
      versions: [v(1, "Students, this one's for you: 20% off all week with your student code. Collab drop with @campusclub. #vibestudio #shipit", "written by AI", "maya@demo.dev", 9)],
      submitted_at: ago(8),
    }),
    piece({
      id: "p_9",
      campaign_id: "c_3",
      channel: "facebook",
      status: "rejected",
      versions: [v(1, "Leverage our synergy with campus clubs for maximum student engagement.", "written by AI", "maya@demo.dev", 30)],
      submitted_at: ago(29),
      history: [{ action: "reject", status: "rejected", reason: "Uses two banned words and reads like a press release.", by: "manager@demo.dev", at: ago(26), version: 1 }],
    }),
    piece({
      id: "p_10",
      campaign_id: "c_1",
      channel: "linkedin",
      status: "scheduled",
      versions: [v(1, "Launch day is close. Here's a first look at the spring palette.", "written by AI", C, 80)],
      submitted_at: ago(75),
      history: [{ action: "approve", status: "approved", reason: "Nice teaser.", by: "approver@demo.dev", at: ago(70), version: 1 }],
      scheduled_at: onDay(6, 10, 30),
    }),
    piece({
      id: "p_11",
      campaign_id: "c_3",
      channel: "linkedin",
      status: "awaiting_signoff",
      versions: [v(1, "Back to campus with Vibe Studio: 20% off for students all week, plus a collab drop with campus clubs. Show your student code at checkout.", "written by AI", "maya@demo.dev", 14)],
      submitted_at: ago(12),
      history: [{ action: "approve", status: "awaiting_signoff", reason: "Clear offer and on-brand. Over to a Manager.", by: "approver@demo.dev", at: ago(4), version: 1 }],
    }),
    // Bluesky: short like a post on X (300 characters, at most 2 hashtags), as in backend/app/seed.py
    piece({
      id: "p_12",
      campaign_id: "c_1",
      channel: "bluesky",
      status: "in_review",
      versions: [
        v(1, "Spring is here. Lighter fabrics, bolder colours, all made in small batches. Pre-order now and yours ships first. #vibestudio #spring #newdrop #fashion", "written by AI", C, 20),
        v(2, "Spring is here 🌸 Lighter fabrics, bolder colours, every piece made in small batches. Pre-orders ship first. #vibestudio #spring", "edited", C, 7),
      ],
      submitted_at: ago(6),
    }),
    piece({
      id: "p_13",
      campaign_id: "c_2",
      channel: "bluesky",
      status: "published",
      versions: [v(1, "Acme's four-person team cut a week of campaign work to two days: one brief, every channel, reviews in hours. Read the full story. #vibestudio", "written by AI", C, 120)],
      submitted_at: ago(110),
      history: [
        { action: "approve", status: "awaiting_signoff", reason: "Short and clear.", by: "approver@demo.dev", at: ago(100), version: 1 },
        { action: "approve", status: "approved", reason: "Good to go.", by: "manager@demo.dev", at: ago(98), version: 1 },
      ],
      scheduled_at: onDay(-1, 12),
    }),
    piece({
      id: "p_14",
      campaign_id: "c_3",
      channel: "bluesky",
      status: "draft",
      versions: [v(1, "Students: 20% off all week with your student code, plus a collab drop with @campusclub. Bring your student ID. #vibestudio", "written by AI", "maya@demo.dev", 10)],
    }),
  ];

  const events: CalEvent[] = [
    { id: "ev_1", workspace_id: "w_1", date: dayIso(1), title: "Spring drop teaser", kind: "product_drop" },
    { id: "ev_2", workspace_id: "w_1", date: dayIso(5), title: "Community meetup", kind: "festival" },
    { id: "ev_3", workspace_id: "w_1", date: dayIso(9), title: "Spring collection launch", kind: "product_drop" },
    { id: "ev_4", workspace_id: "w_1", date: dayIso(-6), title: "Team offsite", kind: "internal" },
    { id: "ev_5", workspace_id: "w_1", date: dayIso(16), title: "Founders' day", kind: "holiday" },
  ];

  const audit: AuditEntry[] = [];
  const log = (e: Omit<AuditEntry, "id">) => audit.push({ id: nextId("a"), ...e });
  for (const p of pieces) {
    const camp = campaigns.find((c) => c.id === p.campaign_id)!;
    const title = shorten(p.versions[0].body, 60);
    const author = p.versions[0].created_by;
    log({ workspace_id: camp.workspace_id, actor: author, verb: "drafted", target: title, piece_id: p.id, campaign_id: camp.id, channel: p.channel, from_status: null, to_status: "draft", version: 1, at: p.versions[0].created_at });
    if (p.submitted_at)
      log({ workspace_id: camp.workspace_id, actor: author, verb: "sent for review", target: title, piece_id: p.id, campaign_id: camp.id, channel: p.channel, from_status: "draft", to_status: "in_review", version: p.versions.length, at: p.submitted_at });
    for (const h of p.history)
      log({ workspace_id: camp.workspace_id, actor: h.by, verb: h.action === "approve" ? (h.status === "approved" && h.by === "manager@demo.dev" ? "signed off" : "approved") : h.action === "reject" ? "rejected" : "requested changes on", target: title, piece_id: p.id, campaign_id: camp.id, channel: p.channel, from_status: h.status === "approved" && h.by === "manager@demo.dev" && p.history.length > 1 ? "awaiting_signoff" : "in_review", to_status: h.status, version: h.version, at: h.at });
  }
  log({ workspace_id: null, actor: "platform@demo.dev", verb: "suspended workspace", target: "Northwind Outdoors", piece_id: null, campaign_id: null, channel: null, from_status: "active", to_status: "suspended", version: null, at: ago(100) });
  audit.sort((a, b) => b.at.localeCompare(a.at));

  const notifications: Notification[] = [
    { id: "n_1", user_id: "u_1", text: "approver@demo.dev requested changes on your Instagram post in Spring launch with a suggested edit", link: "/campaigns/c_1?post=p_3", read: false, at: ago(30) },
    { id: "n_2", user_id: "u_1", text: "approver@demo.dev commented on your Linkedin post in Spring launch", link: "/campaigns/c_1?post=p_2", read: false, at: ago(3) },
    { id: "n_3", user_id: "u_2", text: "creator@demo.dev sent the Linkedin post in Spring launch for review", link: "/review?post=p_2", read: false, at: ago(5) },
    { id: "n_4", user_id: "u_3", text: "approver@demo.dev approved the Linkedin post in Back-to-campus. It's ready for your sign-off", link: "/review?post=p_11", read: false, at: ago(4) },
    { id: "n_5", user_id: "u_3", text: "maya@demo.dev started the Back-to-campus campaign", link: "/campaigns/c_3", read: true, at: ago(20) },
    { id: "n_6", user_id: "u_4", text: "Northwind Outdoors reached its generation quota", link: "/dashboard", read: false, at: ago(100) },
  ];

  const invites: Invite[] = [
    { id: "i_1", workspace_id: "w_1", email: "sam@demo.dev", role: "creator", invited_by: "manager@demo.dev", status: "pending", created_at: ago(12) },
  ];

  const settings: Record<string, { workspace: WorkspaceSettings; socials: Social[] }> = {
    w_1: {
      workspace: { name: "Vibe Studio", approval_mode: "single", region: "eu-west", plan: "pro" },
      socials: [
        { id: "linkedin", handle: "@vibestudio", connected: true },
        { id: "instagram", handle: "@vibe.studio", connected: true },
        { id: "facebook", handle: "Vibe Studio", connected: false },
        { id: "bluesky", handle: "", connected: false },
      ],
    },
  };

  return { users, workspaces, brandKits, campaigns, pieces, events, audit, notifications, invites, settings };
}

export type DemoDb = ReturnType<typeof build>;
export const db: DemoDb = build();

/* ---------- small shared helpers ---------- */
export const current = (p: Piece) => p.versions[p.versions.length - 1];
/** First line of a post, cut at a word boundary. */
export function shorten(text: string, max = 70) {
  const line = text.replace(/^#\s*/, "").split("\n")[0].trim();
  if (line.length <= max) return line;
  return line.slice(0, line.lastIndexOf(" ", max) > 30 ? line.lastIndexOf(" ", max) : max).replace(/[,.;:!?\s]+$/, "") + "…";
}
export const pieceTitle = (p: Piece) => shorten(current(p).body);
export const campaignOf = (p: Piece) => db.campaigns.find((c) => c.id === p.campaign_id)!;
export const userByEmail = (email: string) => db.users.find((u) => u.email.toLowerCase() === email.toLowerCase());
export const userById = (id: string) => db.users.find((u) => u.id === id);
