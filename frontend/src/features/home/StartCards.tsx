import { Link } from "react-router-dom";
import { ArrowRight, FilePlus2, FolderKanban, type LucideIcon } from "lucide-react";

/**
 * The two things most visits start with, as big targets at the top of home: brief a new campaign
 * (Managers only) or pick up an existing one. "Manage" jumps to the campaign list further down.
 */
export function StartCards({ canCreate, campaigns, drafts }: { canCreate: boolean; campaigns: number; drafts: number }) {
  return (
    <div className={`grid gap-4 ${canCreate ? "sm:grid-cols-2" : ""}`}>
      {canCreate && (
        <Card
          to="/campaigns/new"
          icon={FilePlus2}
          title="Create a campaign"
          text="Write the brief, pick the channels and assign a Creator. The AI drafts every post from it."
          tone="bg-lime text-ink"
        />
      )}
      <Card
        to="#campaigns"
        icon={FolderKanban}
        title={canCreate ? "Manage campaigns" : "Open your campaigns"}
        text={`${campaigns} campaign${campaigns === 1 ? "" : "s"}${drafts ? ` · ${drafts} draft${drafts === 1 ? "" : "s"} waiting to be sent for review` : ""}. Open one to edit posts, chat with the copilot and send for review.`}
        tone="bg-card"
      />
    </div>
  );
}

function Card({ to, icon: Icon, title, text, tone }: { to: string; icon: LucideIcon; title: string; text: string; tone: string }) {
  const body = (
    <>
      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border-2 border-fg bg-card text-fg">
        <Icon className="h-5 w-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-1.5 font-display text-lg font-bold">
          {title} <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" />
        </span>
        <span className="mt-0.5 block text-sm opacity-80">{text}</span>
      </span>
    </>
  );
  const cls = `group flex items-start gap-4 rounded-3xl border-2 border-fg p-5 shadow-pop-sm transition hover:-translate-y-0.5 hover:shadow-pop ${tone}`;
  // "#campaigns" scrolls on this page; anything else is a route.
  return to.startsWith("#") ? (
    <a href={to} className={cls}>
      {body}
    </a>
  ) : (
    <Link to={to} className={cls}>
      {body}
    </Link>
  );
}
