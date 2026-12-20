import { useState } from "react";
import { Compass, FlaskConical, Sparkles } from "lucide-react";
import { markGuideSeen } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";
import { roleLabel } from "../../lib/roles";
import { Dialog } from "../../components/ui/dialog";
import { Button } from "../../components/ui/button";
import { tourFor } from "./tours";
import { useGuide } from "./Tour";
import { enterPractice, type PracticeRole } from "../../demo/practice";

/** What each role does here, in one line, for the welcome card. */
const ROLE_LINE: Record<string, string> = {
  manager: "You brief campaigns, choose who drafts and reviews them, and give the final sign-off.",
  creator: "You turn campaign briefs into posts, with AI to draft the words and pictures.",
  approver: "You review posts before they go out: approve them, or send them back with a reason.",
};

/**
 * The welcome card on someone's first sign-in. Taking the tour or skipping it both count as having
 * seen it (remembered on the account, so a new laptop doesn't greet them again); the Guide page
 * replays the tour any time.
 */
export function Welcome() {
  const { user, refresh } = useAuth();
  const guide = useGuide();
  const [closing, setClosing] = useState(false);
  const show = !!user && user.guide_seen === false && !user.is_platform_admin && !guide.running && !closing;

  const finish = async (next: "tour" | "practice" | "skip") => {
    setClosing(true);
    if (next === "tour") guide.start();
    await markGuideSeen().catch(() => undefined); // if this fails, they're simply greeted again next time
    if (next === "practice") return enterPractice(user?.role as PracticeRole); // reloads into practice mode
    await refresh();
    setClosing(false);
  };

  return (
    <Dialog open={show} onClose={() => void finish("skip")} title="Welcome to Vibe Studio" icon={<Sparkles className="h-5 w-5" />}>
      <p className="text-sm">
        You're a <b>{roleLabel(user?.role)}</b> in <b>{user?.workspace_name || "your workspace"}</b>.
      </p>
      <p className="mt-1.5 text-sm text-muted">{ROLE_LINE[user?.role || ""] ?? ROLE_LINE.creator}</p>
      <div className="mt-4 rounded-2xl border-2 border-dashed border-line p-3 text-sm">
        <p className="flex items-center gap-2 font-semibold">
          <Compass className="h-4 w-4 text-grape" /> A quick tour, {tourFor(user?.role).length} short stops
        </p>
        <p className="mt-1 text-xs text-muted">
          We'll point at the things you'll use most. Nothing gets changed while you look around, and you can stop at any time.
        </p>
      </div>
      <div className="mt-5 flex flex-wrap justify-end gap-2">
        <Button variant="ghost" onClick={() => void finish("skip")}>
          skip for now
        </Button>
        <Button variant="outline" onClick={() => void finish("practice")}>
          <FlaskConical className="h-4 w-4" /> try practice mode
        </Button>
        <Button variant="lime" onClick={() => void finish("tour")}>
          <Compass className="h-4 w-4" /> take the tour
        </Button>
      </div>
      <p className="mt-3 text-right text-[11px] text-muted">
        Practice mode is a copy full of sample data, so you can try everything safely. Both are on the ? button at the top.
      </p>
    </Dialog>
  );
}
