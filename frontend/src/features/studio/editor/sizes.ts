import type { Channel } from "../api";

/**
 * The image sizes the editor makes, per network. Each is the size the network recommends uploading (it shrinks
 * anything bigger), so the image stays sharp without being a heavy file. The first one is the default.
 */
export interface Ratio {
  id: string; // shown and saved, e.g. "4:5"
  label: string;
  w: number;
  h: number;
  note: string; // why you'd pick it
}

export const RATIOS: Record<Channel, Ratio[]> = {
  instagram: [
    { id: "1:1", label: "Square", w: 1080, h: 1080, note: "The classic feed post; the profile grid shows it whole" },
    { id: "4:5", label: "Portrait", w: 1080, h: 1350, note: "The tallest Instagram allows: takes the most room in the feed" },
    { id: "1.91:1", label: "Landscape", w: 1080, h: 566, note: "The widest Instagram allows; small on phones" },
  ],
  linkedin: [
    { id: "1.91:1", label: "Landscape", w: 1200, h: 627, note: "LinkedIn's standard image, also the link-share card" },
    { id: "1:1", label: "Square", w: 1200, h: 1200, note: "Twice the height on phones, so it stands out more" },
    { id: "4:5", label: "Portrait", w: 1080, h: 1350, note: "The tallest LinkedIn shows without cropping" },
  ],
  facebook: [
    { id: "1.91:1", label: "Landscape", w: 1200, h: 630, note: "Facebook's standard image, also the link-share card" },
    { id: "1:1", label: "Square", w: 1080, h: 1080, note: "Fills the width on phones" },
    { id: "4:5", label: "Portrait", w: 1080, h: 1350, note: "The tallest Facebook shows in the feed" },
  ],
  blog: [
    { id: "16:9", label: "Header", w: 1600, h: 900, note: "The blog's header image" },
    { id: "1.91:1", label: "Share card", w: 1200, h: 630, note: "What LinkedIn and Facebook show when the post is shared" },
  ],
  bluesky: [
    { id: "16:9", label: "Landscape", w: 1200, h: 675, note: "Bluesky shows a wide image whole in the feed" },
    { id: "1:1", label: "Square", w: 1080, h: 1080, note: "Takes more room on phones" },
    { id: "4:5", label: "Portrait", w: 1080, h: 1350, note: "The tallest that shows without much cropping" },
  ],
};

/** The widest and the tallest shape (width ÷ height) each feed shows; anything beyond is cropped to it. */
const FEED_LIMITS: Record<Channel, [number, number]> = {
  instagram: [0.8, 1.91],
  linkedin: [0.8, 1.91],
  facebook: [0.8, 1.91],
  blog: [16 / 9, 16 / 9], // the blog page always shows its header at 16:9
  bluesky: [0.75, 2],
};

/** The shape a feed shows an image of this size in: its own, kept between the network's limits. */
export function feedRatio(channel: Channel, width: number, height: number): number {
  const [tallest, widest] = FEED_LIMITS[channel];
  return Math.min(widest, Math.max(tallest, width / height));
}

/** The ratio that fits an image best (used when an image is opened in the editor). */
export function closestRatio(channel: Channel, width: number, height: number): Ratio {
  const shape = width / height;
  return RATIOS[channel].reduce((best, r) => (Math.abs(r.w / r.h - shape) < Math.abs(best.w / best.h - shape) ? r : best));
}
