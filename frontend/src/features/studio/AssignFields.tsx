import { useQuery } from "@tanstack/react-query";
import { Textarea } from "../../components/ui/textarea";
import { roleLabel } from "../../lib/roles";
import { listMembers } from "../team/api";

/** The Manager's part of a brief: which Creator drafts the campaign, and notes for them. */
export function AssignFields({
  creatorId,
  notes,
  onCreator,
  onNotes,
}: {
  creatorId: string;
  notes: string;
  onCreator: (id: string) => void;
  onNotes: (notes: string) => void;
}) {
  const members = useQuery({ queryKey: ["team", "members"], queryFn: listMembers });
  const drafters = (members.data ?? []).filter((m) => m.role === "creator" || m.role === "manager");
  return (
    <div className="grid gap-4 rounded-2xl border-2 border-dashed border-grape/40 p-4 sm:grid-cols-2">
      <label className="grid gap-1.5">
        <span className="eyebrow">Drafted by</span>
        <select className="field" value={creatorId} onChange={(e) => onCreator(e.target.value)}>
          <option value="">Me</option>
          {drafters.map((m) => (
            <option key={m.id} value={String(m.id)}>
              {m.email} · {roleLabel(m.role)}
            </option>
          ))}
        </select>
      </label>
      <label className="grid gap-1.5 sm:col-span-2">
        <span className="eyebrow">Notes for the Creator</span>
        <Textarea rows={2} value={notes} onChange={(e) => onNotes(e.target.value)} placeholder="Anything they should know before drafting" />
      </label>
    </div>
  );
}
