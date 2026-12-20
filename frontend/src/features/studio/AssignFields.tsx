import { useQuery } from "@tanstack/react-query";
import { Check, UserPlus } from "lucide-react";
import { Textarea } from "../../components/ui/textarea";
import { listMembers, type Member } from "../team/api";

export type HelperIds = { creators: string[]; approvers: string[] };

/**
 * The Manager's part of a brief: the main Creator and the main Approver, picked from the team, and notes for the
 * Creator. On the edit page (`helpers` given) the Manager can also add helping Creators and Approvers.
 */
export function AssignFields({ creatorId, approverId, notes, helpers, onCreator, onApprover, onNotes, onHelpers }: {
  creatorId: string;
  approverId: string;
  notes: string;
  helpers?: HelperIds;
  onCreator: (id: string) => void;
  onApprover: (id: string) => void;
  onNotes: (notes: string) => void;
  onHelpers?: (h: HelperIds) => void;
}) {
  const members = useQuery({ queryKey: ["team", "members"], queryFn: listMembers });
  const active = (members.data ?? []).filter((m) => m.is_active !== false);
  const withRole = (role: string) => active.filter((m) => m.role === role);
  const creators = withRole("creator");
  const approvers = withRole("approver");
  const managers = withRole("manager");

  return (
    <div className="grid gap-4 rounded-2xl border-2 border-dashed border-grape/40 p-4 sm:grid-cols-2">
      <label className="grid gap-1.5">
        <span className="eyebrow">Creator assigned</span>
        <select className="field" value={creatorId} onChange={(e) => onCreator(e.target.value)}>
          <option value="">Me (I'll draft it)</option>
          <People label="Creators" people={creators} />
          <People label="Managers" people={managers} />
        </select>
      </label>
      <label className="grid gap-1.5">
        <span className="eyebrow">Approver assigned</span>
        <select className="field" value={approverId} onChange={(e) => onApprover(e.target.value)} required>
          <option value="" disabled>
            Pick who reviews it
          </option>
          <People label="Approvers" people={approvers} />
          <People label="Managers" people={managers} />
        </select>
        {members.data && !approvers.length && <span className="text-[11px] text-muted">No Approvers on the team yet, so pick a Manager.</span>}
      </label>

      {helpers && onHelpers && (
        <>
          <HelperPicker
            label="Helping creators"
            hint="They can also work on the posts."
            people={creators.filter((m) => String(m.id) !== creatorId)}
            chosen={helpers.creators}
            onChange={(creators) => onHelpers({ ...helpers, creators })}
          />
          <HelperPicker
            label="Helping approvers"
            hint="They can also review the posts."
            people={approvers.filter((m) => String(m.id) !== approverId)}
            chosen={helpers.approvers}
            onChange={(approvers) => onHelpers({ ...helpers, approvers })}
          />
        </>
      )}

      <label className="grid gap-1.5 sm:col-span-2">
        <span className="eyebrow">Notes for the Creator</span>
        <Textarea rows={2} value={notes} onChange={(e) => onNotes(e.target.value)} placeholder="Anything they should know before drafting" />
      </label>
    </div>
  );
}

function People({ label, people }: { label: string; people: Member[] }) {
  if (!people.length) return null;
  return (
    <optgroup label={label}>
      {people.map((m) => (
        <option key={m.id} value={String(m.id)}>
          {m.email}
        </option>
      ))}
    </optgroup>
  );
}

/** Toggle teammates on or off as helping hands. */
function HelperPicker({ label, hint, people, chosen, onChange }: {
  label: string;
  hint: string;
  people: Member[];
  chosen: string[];
  onChange: (ids: string[]) => void;
}) {
  const toggle = (id: string) => onChange(chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id]);
  return (
    <fieldset className="grid content-start gap-1.5">
      <legend className="eyebrow mb-1.5 flex items-center gap-1.5">
        <UserPlus className="h-3.5 w-3.5" /> {label}
      </legend>
      <p className="-mt-1 text-[11px] text-muted">{hint}</p>
      {people.length ? (
        <div className="flex flex-wrap gap-1.5">
          {people.map((m) => {
            const on = chosen.includes(String(m.id));
            return (
              <button
                key={m.id}
                type="button"
                aria-pressed={on}
                onClick={() => toggle(String(m.id))}
                className={`flex items-center gap-1 rounded-full border-2 px-2.5 py-1 text-xs font-semibold transition ${on ? "border-fg bg-fg text-card" : "border-line hover:border-fg"}`}
              >
                {on && <Check className="h-3 w-3" />}
                {m.email}
              </button>
            );
          })}
        </div>
      ) : (
        <p className="text-xs text-muted">No one else on the team to add.</p>
      )}
    </fieldset>
  );
}
