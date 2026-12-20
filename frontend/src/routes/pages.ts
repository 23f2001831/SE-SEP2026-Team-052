import { lazy, type ComponentType } from "react";

/**
 * Signed-in pages are split out of the main bundle and load on first visit. Once a signed-in page has
 * shown, the rest load in the background (preloadPages), so moving between pages never waits on a download.
 */
const loaders = {
  Dashboard: () => import("./Dashboard"),
  NewCampaign: () => import("./NewCampaign"),
  Studio: () => import("./Studio"),
  Review: () => import("./Review"),
  PostPage: () => import("./PostPage"),
  Calendar: () => import("./Calendar"),
  Insights: () => import("./Insights"),
  Brand: () => import("./Brand"),
  Team: () => import("./Team"),
  Integrations: () => import("./Integrations"),
  Admin: () => import("./Admin"),
  Guide: () => import("./Guide"),
  PlatformConsole: () => import("../features/platform/Console"),
};

type Name = keyof typeof loaders;

function page<N extends Name>(name: N) {
  return lazy(async () => ({ default: ((await loaders[name]()) as unknown as Record<N, ComponentType>)[name] }));
}

export const Dashboard = page("Dashboard");
export const NewCampaign = page("NewCampaign");
export const Studio = page("Studio");
export const Brand = page("Brand");
export const Review = page("Review");
export const PostPage = page("PostPage");
export const Calendar = page("Calendar");
export const Insights = page("Insights");
export const Team = page("Team");
export const Integrations = page("Integrations");
export const Admin = page("Admin");
export const Guide = page("Guide");
export const PlatformConsole = page("PlatformConsole");

let preloaded = false;

export function preloadPages() {
  if (preloaded) return;
  preloaded = true;
  const load = () => Object.values(loaders).forEach((l) => l().catch(() => undefined));
  if ("requestIdleCallback" in window) window.requestIdleCallback(load, { timeout: 3000 });
  else setTimeout(load, 1200);
}
