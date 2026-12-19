import shots from "./shots.json";

/**
 * The picture guides: short walkthroughs made of real screenshots, each step lighting up one thing
 * with an arrow and a line of instructions.
 *
 * Screenshots live in public/guide/<shot>.webp and where each thing sits in shots.json; both come
 * from `npm run guide:shots` (frontend/scripts/guide-shots.mjs), so re-run that after a big layout change.
 */

export interface GuideStep {
  shot: string; // the screenshot's name
  mark?: string; // the thing to light up on it (a key in shots.json); none shows the screen as it is
  label: string; // the few words beside the arrow
  text: string; // the instruction under the picture
}

export interface PictureGuide {
  id: string;
  title: string;
  role: "creator" | "approver" | "manager";
  summary: string;
  steps: GuideStep[];
}

/** Where a mark sits, as [left, top, width, height] in % of the picture. */
export type Box = [number, number, number, number];

export function boxOf(step: GuideStep): Box | null {
  const marks = (shots as Record<string, Record<string, number[]>>)[step.shot];
  const box = step.mark ? marks?.[step.mark] : undefined;
  return box ? (box as Box) : null;
}

export const shotUrl = (shot: string) => `/guide/${shot}.webp`;

export const PICTURE_GUIDES: PictureGuide[] = [
  {
    id: "brief",
    title: "Brief a campaign",
    role: "manager",
    summary: "Write the brief, pick the channels and choose who drafts and reviews it.",
    steps: [
      { shot: "brief-home", mark: "new", label: "Start here", text: "On Home, press new campaign." },
      { shot: "brief-form", mark: "title", label: "Name it", text: "Give the campaign a short name people will recognise." },
      { shot: "brief-form", mark: "brief", label: "Say what it's about", text: "Write the brief: what you're announcing and what people should take away. The AI drafts every post from this." },
      { shot: "brief-form", mark: "details", label: "Add the details", text: "Objective, audience, offer, call to action and brand kit. The more you fill in, the sharper the drafts." },
      { shot: "brief-assign", mark: "channels", label: "Pick channels", text: "Tick each network you want a post for. Every channel gets its own post." },
      { shot: "brief-assign", mark: "creator", label: "Who drafts it", text: "Choose the Creator who writes the posts, or keep it yourself." },
      { shot: "brief-assign", mark: "approver", label: "Who reviews it", text: "Choose the Approver who checks the posts. Every campaign needs one." },
      { shot: "brief-assign", mark: "create", label: "Create", text: "Press create campaign. The Creator and Approver are told, and template drafts are ready to edit." },
    ],
  },
  {
    id: "draft",
    title: "Draft with AI and send for review",
    role: "creator",
    summary: "Turn the brief into posts, polish them, then hand them to your Approver.",
    steps: [
      { shot: "draft-studio", mark: "channels", label: "Pick a post", text: "Open a campaign you're on. Each channel's post is listed here with its status." },
      { shot: "draft-studio", mark: "ai", label: "Write with AI", text: "Press write drafts with AI to draft every post from the brief (it says regenerate once drafts exist)." },
      { shot: "draft-studio", mark: "ask", label: "Ask for changes", text: "Tell the AI what to change, or tap shorter, punchier or more formal. You can also edit the words yourself." },
      { shot: "draft-studio", mark: "send", label: "Send for review", text: "Happy with it? Press send for review." },
      { shot: "draft-send", mark: "confirm", label: "Check and send", text: "Check the final look, then send it. Your Approver is told straight away." },
    ],
  },
  {
    id: "image",
    title: "Make and edit an image",
    role: "creator",
    summary: "Make a picture for a post and finish it in the editor at the right size.",
    steps: [
      { shot: "image-tab", mark: "how", label: "Choose how", text: "In the post, switch to Image. Generate a picture with AI, or start from a gradient or a template." },
      { shot: "image-tab", mark: "editor", label: "Open the editor", text: "Press open the editor (or edit image) to finish it by hand." },
      { shot: "image-editor", mark: "sizes", label: "Pick a size", text: "Choose the size the network needs. The picture is cropped to fit." },
      { shot: "image-editor", mark: "tools", label: "Tools", text: "Crop, adjust the light, lay a brand colour over it, add words, logos and shapes." },
      { shot: "image-editor", mark: "words", label: "Add words", text: "Add a headline, a line of text or button text. They start in the brand kit's fonts." },
      { shot: "image-editor", mark: "save", label: "Use it", text: "Press use for the post to attach it, or download a copy." },
    ],
  },
  {
    id: "review",
    title: "Review and approve",
    role: "approver",
    summary: "Check a post as it will look, then approve it or send it back.",
    steps: [
      { shot: "review-board", mark: "filters", label: "Your queue", text: "Open Review. In Review shows the posts waiting for you." },
      { shot: "review-board", mark: "first", label: "Open a post", text: "Open a post to look at it properly." },
      { shot: "review-post", mark: "post", label: "See it as it'll look", text: "The post is shown the way the network will show it." },
      { shot: "review-post", mark: "decide", label: "Decide", text: "Approve it, send it back with a reason, or suggest an edit. The Creator sees what you said." },
    ],
  },
  {
    id: "schedule",
    title: "Schedule a post",
    role: "manager",
    summary: "Put approved posts on the calendar at the right time.",
    steps: [
      { shot: "calendar-month", mark: "grid", label: "Pick a day", text: "Open Calendar and click the day you want the post to go out." },
      { shot: "calendar-day", mark: "time", label: "Set the time", text: "Choose the time. Tick all socials to post on every connected network." },
      { shot: "calendar-day", mark: "schedule", label: "Schedule", text: "Approved posts waiting for a slot are listed. Press schedule and it's on the calendar." },
    ],
  },
  {
    id: "brand",
    title: "Set up a brand kit",
    role: "manager",
    summary: "Logos, colours, fonts and voice that the AI and the image editor follow.",
    steps: [
      { shot: "brand-kit", mark: "kits", label: "Pick a kit", text: "Open Brand. Pick a kit, or press new kit for another brand." },
      { shot: "brand-kit", mark: "logos", label: "Logos", text: "Upload logos. They're used exactly as uploaded, never redrawn by AI." },
      { shot: "brand-kit", mark: "colours", label: "Colours", text: "Click a colour to change it. The first is the main one." },
      { shot: "brand-kit", mark: "preview", label: "Preview", text: "See how a post looks with these colours and fonts as you change them." },
      { shot: "brand-fonts", mark: "fonts", label: "Fonts", text: "Pick fonts from the library or upload your own, and mark which is for headlines and which for text." },
      { shot: "brand-fonts", mark: "voice", label: "Voice", text: "Describe the tone and list words to avoid. Every AI draft follows this." },
    ],
  },
  {
    id: "team",
    title: "Invite your team",
    role: "manager",
    summary: "Bring people in and choose what each of them can do.",
    steps: [
      { shot: "team-page", mark: "invite", label: "Invite", text: "Open Team and press invite." },
      { shot: "team-invite", mark: "email", label: "Their email", text: "Type the email address of the person you're inviting." },
      { shot: "team-invite", mark: "role", label: "Their role", text: "Creators draft posts, Approvers review them, Managers run campaigns." },
      { shot: "team-invite", mark: "create", label: "Get the link", text: "Press create invite link and send it to them. They join with that link." },
      { shot: "team-page", mark: "member", label: "Your team", text: "Everyone appears here with how many campaigns, posts and reviews they have." },
    ],
  },
];
