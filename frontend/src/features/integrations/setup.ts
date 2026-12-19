import type { IntegrationMode, IntegrationPlatform } from "./api";

/** One input in a network's setup form. */
export interface SetupField {
  label: string;
  placeholder: string;
  help?: string;
}

/** What a network's setup form asks for, and where to get it. Fields left out aren't shown. */
export interface Setup {
  intro: string;
  handle?: SetupField;
  endpoint?: SetupField;
  account?: SetupField;
  key?: SetupField;
  guide?: { label: string; url: string };
}

export const SETUP: Record<IntegrationPlatform, Setup> = {
  bluesky: {
    intro: "Posts for real, free. Use an app password, never your main password.",
    handle: { label: "Handle", placeholder: "yourbrand.bsky.social" },
    endpoint: {
      label: "Server (optional)",
      placeholder: "https://bsky.social",
      help: "Only if the account lives on its own server.",
    },
    key: {
      label: "App password",
      placeholder: "xxxx-xxxx-xxxx-xxxx",
      help: "Bluesky: Settings > Privacy and security > App passwords.",
    },
    guide: { label: "Make an app password", url: "https://bsky.app/settings/app-passwords" },
  },
  mastodon: {
    intro: "Posts for real, free, on any Mastodon server.",
    handle: { label: "Handle (shown on the card)", placeholder: "@yourbrand@mastodon.social" },
    endpoint: { label: "Server URL", placeholder: "https://mastodon.social" },
    key: {
      label: "Access token",
      placeholder: "Paste the token",
      help: "On your server: Preferences > Development > New application, with write:statuses and write:media.",
    },
  },
  linkedin: {
    intro: "Posts for real to a company page. Needs a LinkedIn developer app approved for the Community Management API.",
    handle: { label: "Page name (shown on the card)", placeholder: "Vibe Studio" },
    account: {
      label: "Organization id",
      placeholder: "12345678",
      help: "The number in your page's admin link: linkedin.com/company/12345678/admin.",
    },
    key: {
      label: "Access token",
      placeholder: "Paste the token",
      help: "Needs the w_organization_social permission, and you must be an admin of the page.",
    },
    guide: { label: "LinkedIn developer apps", url: "https://www.linkedin.com/developers/apps" },
  },
  facebook: {
    intro: "Posts for real to a Facebook Page through a Meta developer app.",
    handle: { label: "Page name (shown on the card)", placeholder: "Vibe Studio" },
    account: {
      label: "Page id",
      placeholder: "1234567890",
      help: "Your Page > About > Page transparency, or look it up in the Graph API Explorer.",
    },
    key: {
      label: "Page access token",
      placeholder: "Paste the token",
      help: "From the Graph API Explorer with pages_manage_posts. Use a Page token, not a user token.",
    },
    guide: { label: "Graph API Explorer", url: "https://developers.facebook.com/tools/explorer/" },
  },
  instagram: {
    intro:
      "Posts for real to an Instagram business or creator account. Every post needs an image, which Instagram downloads from this API, so PUBLIC_BASE_URL in backend/.env must be an address the internet reaches (for example an ngrok tunnel).",
    handle: { label: "Handle (shown on the card)", placeholder: "@yourbrand" },
    account: {
      label: "Instagram account id",
      placeholder: "17841400000000000",
      help: "In the Graph API Explorer: me/accounts?fields=instagram_business_account, or your id from Instagram login.",
    },
    key: {
      label: "Access token",
      placeholder: "Paste the token",
      help: "Needs instagram_content_publish. A Facebook Page token or an Instagram login token (starts with IG) both work.",
    },
    guide: { label: "Graph API Explorer", url: "https://developers.facebook.com/tools/explorer/" },
  },
  blog: {
    intro: "Simulator, or any app that accepts posts at a URL (a webhook).",
    handle: { label: "Blog name", placeholder: "blog.yourbrand.com" },
    endpoint: { label: "Webhook URL (optional)", placeholder: "Leave blank for the simulator" },
    key: { label: "API key (optional)", placeholder: "Sent as a Bearer token" },
  },
  instavibe: {
    intro: "Our Instagram-style test app. Posts go to its /api/posts address.",
    handle: { label: "Account handle", placeholder: "@alex.mercer" },
    endpoint: { label: "Instavibe app URL", placeholder: "http://localhost:3000" },
    key: { label: "API key", placeholder: "vibe-ig-dev-key" },
  },
};

export const MODE: Record<IntegrationMode, { label: string; cls: string; hint: string }> = {
  live: {
    label: "live",
    cls: "bg-lime-50 text-lime-800 border-lime",
    hint: "Posts go to the real network.",
  },
  app: {
    label: "app",
    cls: "bg-sky-50 text-sky-700 border-sky/40",
    hint: "Posts go to the app at the URL below.",
  },
  simulator: {
    label: "simulator",
    cls: "bg-haze text-muted border-line",
    hint: "Posts are recorded as published, not sent anywhere.",
  },
};
