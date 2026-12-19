/**
 * The guided tours, one per role. Each stop opens a page and lights up one thing on it, found by its
 * data-tour marker (e.g. <button data-tour="new-campaign">). A stop whose thing isn't on screen (a
 * Creator with no campaign yet, say) is skipped, so a tour never points at nothing.
 */

/** Where a stop happens: a page, or ":campaign" for the first campaign you're on. */
export type TourPath = string;

export interface TourStop {
  path: TourPath;
  target: string; // the data-tour marker to light up
  title: string;
  body: string;
}

const NAV: TourStop = {
  path: "/dashboard",
  target: "nav",
  title: "Your pages",
  body: "Everything lives in this bar: Home, Review, Calendar, Insights, Brand, Team, Integrations and Settings.",
};

const BELL: TourStop = {
  path: "/dashboard",
  target: "bell",
  title: "Notifications",
  body: "A red dot here means something needs you: a post sent back, a new assignment or a comment.",
};

const GUIDE: TourStop = {
  path: "/dashboard",
  target: "guide",
  title: "Come back any time",
  body: "This button opens the Guide, where you can replay this tour whenever you like.",
};

const MANAGER: TourStop[] = [
  NAV,
  {
    path: "/dashboard",
    target: "new-campaign",
    title: "Start a campaign",
    body: "Write the brief, pick the channels, then choose a Creator to draft it and an Approver to review it.",
  },
  {
    path: "/dashboard",
    target: "campaigns",
    title: "Every campaign",
    body: "Each card shows the posts' progress and who's on it. Open one to read the brief or add helping hands with edit brief.",
  },
  {
    path: "/review",
    target: "page",
    title: "Sign off on posts",
    body: "Posts an Approver has passed wait here for your final yes before they can be scheduled.",
  },
  {
    path: "/calendar",
    target: "page",
    title: "Plan the month",
    body: "Approved posts land on the calendar. Pick a day to see what goes out and when.",
  },
  {
    path: "/brand",
    target: "page",
    title: "Brand kits",
    body: "Colours, fonts, logos and tone of voice. The AI writes in this voice and the image editor uses these fonts.",
  },
  {
    path: "/team",
    target: "team-invite",
    title: "Bring in your team",
    body: "Invite people by email and choose whether they create, approve or manage.",
  },
  {
    path: "/integrations",
    target: "page",
    title: "Connect your channels",
    body: "Link your social accounts here so approved posts publish on time.",
  },
  {
    path: "/insights",
    target: "page",
    title: "See what works",
    body: "How many posts went out, how fast they were approved and which channels are busiest.",
  },
  BELL,
  GUIDE,
];

const CREATOR: TourStop[] = [
  NAV,
  {
    path: "/dashboard",
    target: "campaigns",
    title: "Your campaigns",
    body: "Campaigns you're on come first. The greyed-out ones belong to teammates; a Manager can add you to one.",
  },
  {
    path: ":campaign",
    target: "brief",
    title: "Read the brief",
    body: "The Manager's brief: who it's for, the offer, the call to action and the brand kit to follow.",
  },
  {
    path: ":campaign",
    target: "ai-write",
    title: "Draft with AI",
    body: "One click writes a draft for every channel from the brief. You can edit every word afterwards.",
  },
  {
    path: ":campaign",
    target: "channels",
    title: "One post per channel",
    body: "Switch between the campaign's posts here. Each shows its status, like Draft or In Review.",
  },
  {
    path: ":campaign",
    target: "work-on",
    title: "Words and picture",
    body: "Flip between the post's text and its image. In Image you can generate a picture and open the editor.",
  },
  {
    path: ":campaign",
    target: "send-review",
    title: "Send for review",
    body: "When the post is ready, send it to the campaign's Approver. If they send it back, you'll see why.",
  },
  BELL,
  GUIDE,
];

const APPROVER: TourStop[] = [
  NAV,
  {
    path: "/review",
    target: "review-filters",
    title: "Your review queue",
    body: "Posts from the campaigns you review, sorted by status. In Review means it's waiting for you.",
  },
  {
    path: "/review",
    target: "review-first",
    title: "Open a post",
    body: "Approve it, send it back with a reason, suggest an edit or leave a comment for the Creator.",
  },
  {
    path: "/calendar",
    target: "page",
    title: "What goes out when",
    body: "Approved posts on the calendar, so you can see the month at a glance.",
  },
  BELL,
  GUIDE,
];

export function tourFor(role: string | undefined): TourStop[] {
  if (role === "manager") return MANAGER;
  if (role === "approver") return APPROVER;
  return CREATOR;
}
