/**
 * Takes the screenshots for the picture guides (Guide page → Picture guides).
 *
 * It opens the demo version in a hidden Chrome or Edge window at 1280×800, signs in as the right demo
 * account for each screen, sets the screen up (fills a form, opens a dialog), and saves:
 *   - public/guide/<name>.webp                  the screenshot
 *   - src/features/guide/shots.json             where each highlighted thing sits, in % of the picture
 * so the guides' arrows follow the screens when they change. Re-run it after a big layout change.
 *
 * Run it (no packages needed, Node 22+):
 *   1. npm run dev:demo -- --port 5181        (the demo version, in one terminal)
 *   2. npm run guide:shots                    (in another; GUIDE_BASE=http://localhost:5181 by default)
 */
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const BASE = process.env.GUIDE_BASE || "http://localhost:5181";
const PORT = 9333;
const WIDTH = 1280;
const HEIGHT = 800;
const USERS = { creator: "demo:u_1", approver: "demo:u_2", manager: "demo:u_3" };

/* Helpers the set-up and mark expressions below can use inside the page. */
const HELPERS = `
  window.$q = (sel) => [...document.querySelectorAll(sel)].find((e) => e.getBoundingClientRect().width > 0) || null;
  window.$t = (sel, text) => [...document.querySelectorAll(sel)].find((e) =>
    e.getBoundingClientRect().width > 0 && e.textContent.trim().toLowerCase().includes(text)) || null;
  window.$fill = (el, value) => {
    const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement : el instanceof HTMLSelectElement ? HTMLSelectElement : HTMLInputElement;
    Object.getOwnPropertyDescriptor(proto.prototype, "value").set.call(el, value);
    el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
  };
  window.$top = (el) => scrollTo(0, el.getBoundingClientRect().top + scrollY - 100); // just under the sticky header
  window.$pick = (el) => { const o = [...el.options].find((o) => o.value && !o.disabled); if (o) $fill(el, o.value); };
`;

const FILL_BRIEF = `
  $fill($q('input[placeholder="Spring launch"]'), "Summer drop");
  $fill($q('textarea[placeholder^="What are we"]'), "Our linen summer range lands on Friday. Light, breathable, made to last.");
  $fill($q('input[placeholder="Drive pre-orders"]'), "Pre-orders in the first week");
  $fill($q('input[placeholder="Busy commuters"]'), "City shoppers, 20 to 35");
`;

/** Each screen: who's signed in, which page, what to do first (one string per step), and what to measure. */
const SHOTS = [
  { name: "brief-home", as: "manager", path: "/dashboard", marks: { new: `$q('[data-tour=new-campaign]')` } },
  {
    name: "brief-form", as: "manager", path: "/campaigns/new", steps: [FILL_BRIEF],
    marks: {
      title: `$q('input[placeholder="Spring launch"]')?.closest('label')`,
      brief: `$q('textarea[placeholder^="What are we"]')?.closest('label')`,
      details: `$q('input[placeholder="Drive pre-orders"]')?.closest('label')?.parentElement`,
    },
  },
  {
    name: "brief-assign", as: "manager", path: "/campaigns/new",
    steps: [FILL_BRIEF + `$pick($t('label', 'approver assigned').querySelector('select')); scrollTo(0, document.body.scrollHeight);`],
    marks: {
      channels: `$t('fieldset legend', 'channels')?.parentElement`,
      creator: `$t('label', 'creator assigned')`,
      approver: `$t('label', 'approver assigned')`,
      create: `$t('button', 'create campaign')`,
    },
  },
  {
    name: "draft-studio", as: "creator", path: "/campaigns/c_1",
    marks: {
      ai: `$q('[data-tour=ai-write]')`,
      channels: `$q('[data-tour=channels]')`,
      ask: `$q('[aria-label="What the AI should change"]')?.closest('form')?.parentElement`,
      send: `$q('[data-tour=send-review]')`,
    },
  },
  {
    name: "draft-send", as: "creator", path: "/campaigns/c_1", steps: [`$q('[data-tour=send-review]').click()`],
    marks: { confirm: `$t('[role=dialog] button', 'send for review')` },
  },
  {
    name: "image-tab", as: "creator", path: "/campaigns/c_1", steps: [`$t('[data-tour=work-on] button', 'image').click()`],
    marks: {
      how: `$q('[aria-label="How to make the image"]')`,
      editor: `$t('button', 'open the editor') || $t('button', 'edit image')`,
    },
  },
  {
    name: "image-editor", as: "creator", path: "/campaigns/c_1",
    steps: [`$t('[data-tour=work-on] button', 'image').click()`, `($t('button', 'open the editor') || $t('button', 'edit image')).click()`],
    marks: {
      sizes: `$q('[aria-label=Size]')`,
      tools: `$q('nav[aria-label=Tools]')`,
      words: `$t('button', 'add a headline')?.parentElement`,
      save: `$t('button', 'use for the post')`,
    },
  },
  {
    name: "review-board", as: "approver", path: "/review",
    marks: { filters: `$q('[data-tour=review-filters]')`, first: `$q('[data-tour=review-first]')` },
  },
  {
    name: "review-post", as: "approver", path: "/review", steps: [`$q('[data-tour=review-first] a').click()`],
    marks: {
      // the post preview card: from the "followers" line, up to the first box at least 300px wide and 200px tall
      post: `(() => { let e = [...document.querySelectorAll('section[aria-label$=" post"] *')].findLast((x) => x.textContent.includes('followers'));
        while (e && (e.getBoundingClientRect().width < 300 || e.getBoundingClientRect().height < 200)) e = e.parentElement; return e; })()`,
      decide: `$q('[role=group][aria-label^="Decide"]')?.parentElement`,
    },
  },
  { name: "calendar-month", as: "manager", path: "/calendar", marks: { grid: `$q('[aria-label=Legend]')?.parentElement` } },
  {
    name: "calendar-day", as: "manager", path: "/calendar",
    steps: [`[...document.querySelectorAll('[aria-label=Legend]')][0].parentElement.querySelectorAll('button[aria-label]')[24].click()`],
    marks: {
      time: `$q('[role=dialog] input[type=time]')`,
      schedule: `$t('[role=dialog] button', 'schedule')`,
    },
  },
  {
    name: "brand-kit", as: "manager", path: "/brand",
    marks: {
      kits: `$q('section[aria-label=Logos]')?.closest('main')?.querySelector('aside, nav, ul')`,
      logos: `$q('section[aria-label=Logos]')`,
      colours: `$q('section[aria-label=Colours]')`,
      preview: `$t('p, h2, span', 'how a post looks')?.closest('section, div.glass, aside')`,
    },
  },
  {
    name: "brand-fonts", as: "manager", path: "/brand", steps: [`$top($q('section[aria-label=Fonts]'))`],
    marks: { fonts: `$q('section[aria-label=Fonts]')`, voice: `$q('section[aria-label=Voice]')` },
  },
  { name: "team-page", as: "manager", path: "/team", marks: { invite: `$q('[data-tour=team-invite]')`, member: `$t('h2', 'members')?.nextElementSibling?.firstElementChild` } },
  {
    name: "team-invite", as: "manager", path: "/team",
    steps: [`$q('[data-tour=team-invite]').click()`, `$fill($q('input[placeholder="name@company.com"]'), "sam@yourcompany.com")`],
    marks: {
      email: `$q('input[placeholder="name@company.com"]')?.closest('label')`,
      role: `$q('[role=dialog] fieldset')`,
      create: `$t('button', 'create invite link')`,
    },
  },
];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function findBrowser() {
  const paths = [
    process.env.GUIDE_BROWSER,
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
  ];
  const found = paths.find((p) => p && existsSync(p));
  if (!found) throw new Error("No Chrome or Edge found; set GUIDE_BROWSER to its path.");
  return found;
}

/** A tiny Chrome DevTools Protocol client: send a command, wait for its answer. */
async function connect() {
  for (let i = 0; i < 50; i++) {
    try {
      const pages = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
      const page = pages.find((p) => p.type === "page");
      if (page) {
        const ws = new WebSocket(page.webSocketDebuggerUrl);
        await new Promise((ok, fail) => ((ws.onopen = ok), (ws.onerror = fail)));
        let id = 0;
        const waiting = new Map();
        ws.onmessage = (e) => {
          const msg = JSON.parse(e.data);
          if (msg.id && waiting.has(msg.id)) {
            const { ok, fail } = waiting.get(msg.id);
            waiting.delete(msg.id);
            msg.error ? fail(new Error(msg.error.message)) : ok(msg.result);
          }
        };
        const send = (method, params = {}) =>
          new Promise((ok, fail) => {
            waiting.set(++id, { ok, fail });
            ws.send(JSON.stringify({ id, method, params }));
          });
        return { send, close: () => ws.close() };
      }
    } catch {
      /* the browser is still starting */
    }
    await sleep(200);
  }
  throw new Error("Couldn't reach the browser.");
}

async function main() {
  const profile = mkdtempSync(join(tmpdir(), "guide-shots-"));
  const browser = spawn(findBrowser(), [
    "--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
    `--window-size=${WIDTH},${HEIGHT}`, "--hide-scrollbars", "--no-first-run", "about:blank",
  ]);
  const cdp = await connect();
  const run = async (expression) => (await cdp.send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;
  const go = async (url) => {
    await cdp.send("Page.navigate", { url });
    for (let i = 0; i < 50 && (await run("document.readyState")) !== "complete"; i++) await sleep(100);
  };

  await cdp.send("Page.enable");
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: WIDTH, height: HEIGHT, deviceScaleFactor: 1, mobile: false });
  await go(BASE);
  await run(`localStorage.setItem("studio.theme", "light")`);

  mkdirSync(join(ROOT, "public/guide"), { recursive: true });
  const positions = {};
  for (const shot of SHOTS) {
    await run(`localStorage.setItem("studio.access", "${USERS[shot.as]}"); localStorage.setItem("studio.refresh", "${USERS[shot.as]}")`);
    await go(BASE + shot.path); // a fresh page load also resets the demo data, so every screen starts the same
    await sleep(1500); // the page's own entrance animation
    await run(HELPERS);
    for (const step of shot.steps ?? []) {
      await run(`(() => { ${step} })()`);
      await sleep(900);
    }
    await sleep(600);
    positions[shot.name] = {};
    for (const [key, expr] of Object.entries(shot.marks)) {
      const box = await run(`(() => { const e = ${expr}; if (!e) return null; const r = e.getBoundingClientRect();
        return [r.left / innerWidth, r.top / innerHeight, r.width / innerWidth, r.height / innerHeight].map((v) => +(v * 100).toFixed(1)); })()`);
      if (!box) console.warn(`  ! ${shot.name}: couldn't find "${key}"`);
      else positions[shot.name][key] = box;
    }
    const { data } = await cdp.send("Page.captureScreenshot", { format: "webp", quality: 82 });
    writeFileSync(join(ROOT, "public/guide", `${shot.name}.webp`), Buffer.from(data, "base64"));
    console.log(`  ✓ ${shot.name}`);
  }
  writeFileSync(join(ROOT, "src/features/guide/shots.json"), JSON.stringify(positions, null, 2) + "\n");

  cdp.close();
  browser.kill();
  await sleep(500);
  rmSync(profile, { recursive: true, force: true });
  console.log("Saved public/guide/*.webp and src/features/guide/shots.json");
}

main().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
