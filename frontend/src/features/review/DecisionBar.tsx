import { CheckCircle2, PenLine, RotateCcw, Stamp, XCircle, type LucideIcon } from "lucide-react";
import { Button } from "../../components/ui/button";
import { REVIEWER_ROLES } from "../../lib/roles";

/** What a reviewer can do with a post. "suggest" is a request for changes that carries new text. */
export type DecisionKind = "approve" | "request_changes" | "suggest" | "reject";

interface Decidable {
  status: string;
  can_decide?: boolean;
  author: string | null;
  versions?: { created_by: string | null }[];
}
interface Viewer {
  email: string;
  role: string;
}

/**
 * Who may decide: an Approver or Manager who wrote no version of the post, while it is in review.
 * A post awaiting sign-off is decided by a Manager only (the same rules as the API).
 */
export function canDecide(post: Decidable, user: Viewer | null | undefined): boolean {
  if (!user || !REVIEWER_ROLES.includes(user.role)) return false;
  if (typeof post.can_decide === "boolean") return post.can_decide; // the API's answer, when it sends one
  const wrote = post.author === user.email || (post.versions ?? []).some((v) => v.created_by === user.email);
  if (wrote) return false;
  return post.status === "in_review" || (post.status === "awaiting_signoff" && user.role === "manager");
}

/** A Manager's approval is the final sign-off; an Approver's waits for one. */
export function decisionMeta(kind: DecisionKind, role: string): { label: string; icon: LucideIcon; variant: "lime" | "outline" | "danger" } {
  switch (kind) {
    case "approve":
      return role === "manager" ? { label: "sign off", icon: Stamp, variant: "lime" } : { label: "approve", icon: CheckCircle2, variant: "lime" };
    case "request_changes":
      return { label: "send back", icon: RotateCcw, variant: "outline" };
    case "suggest":
      return { label: "suggest an edit", icon: PenLine, variant: "outline" };
    case "reject":
      return { label: "drop post", icon: XCircle, variant: "danger" };
  }
}

/** Approve, send back (with or without new text), and, for a Manager only, drop the post for good. */
const kindsFor = (role: string): DecisionKind[] =>
  role === "manager" ? ["approve", "request_changes", "suggest", "reject"] : ["approve", "request_changes", "suggest"];

/** The decision buttons, shown wherever a post appears: the review board and the campaign studio. */
export function DecisionBar({ role, onDecide, label }: { role: string; onDecide: (kind: DecisionKind) => void; label: string }) {
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label={`Decide: ${label}`}>
      {kindsFor(role).map((k) => {
        const m = decisionMeta(k, role);
        const Icon = m.icon;
        return (
          <Button key={k} size="sm" variant={m.variant} onClick={() => onDecide(k)}>
            <Icon className="h-3.5 w-3.5" /> {m.label}
          </Button>
        );
      })}
    </div>
  );
}
