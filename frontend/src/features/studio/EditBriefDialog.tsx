import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, PencilLine } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { Dialog } from "../../components/ui/dialog";
import { ErrorNote } from "../../components/ui/error";
import { Input } from "../../components/ui/input";
import { Textarea } from "../../components/ui/textarea";
import { errMsg } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";
import { AssignFields, type HelperIds } from "./AssignFields";
import { CHANNELS, campaignKey, updateCampaign, type BriefFields, type CampaignDetail, type Channel, type ManagerFields } from "./api";
import { toast } from "../../components/Toaster";

const TEXT_FIELDS = ["title", "brief", "objectives", "audience", "offer", "cta"] as const;

/** The brief as the form starts: the campaign's current values. */
const fromCampaign = (c: CampaignDetail): BriefFields => ({
  title: c.title,
  brief: c.brief,
  objectives: c.objectives ?? "",
  audience: c.audience ?? "",
  offer: c.offer ?? "",
  cta: c.cta ?? "",
  channels: c.channels,
});

/** Only the fields that differ from the campaign, so the API changes (and logs) just those. */
function changesFrom(c: CampaignDetail, form: BriefFields): Partial<BriefFields> {
  const before = fromCampaign(c);
  const changes: Partial<BriefFields> = {};
  for (const k of TEXT_FIELDS) if (form[k].trim() !== before[k]) changes[k] = form[k].trim();
  if ([...form.channels].sort().join() !== [...before.channels].sort().join()) changes.channels = form.channels;
  return changes;
}

const helperIdsOf = (c: CampaignDetail): HelperIds => ({
  creators: (c.helpers ?? []).filter((h) => h.role === "creator").map((h) => String(h.id)),
  approvers: (c.helpers ?? []).filter((h) => h.role === "approver").map((h) => String(h.id)),
});
const sameIds = (a: string[], b: string[]) => [...a].sort().join() === [...b].sort().join();

/**
 * Edit a campaign's brief: title, goal, audience, offer, call to action and channels.
 * A Manager also sees who is assigned (main Creator and Approver, and helping hands) and the notes for the
 * Creator; only they can change those.
 */
export function EditBriefDialog({ campaign, open, onClose }: { campaign: CampaignDetail; open: boolean; onClose: () => void }) {
  const qc = useQueryClient();
  const { user } = useAuth();
  const isManager = user?.role === "manager";
  const [form, setForm] = useState<BriefFields>(() => fromCampaign(campaign));
  const [creatorId, setCreatorId] = useState(String(campaign.owner_id ?? ""));
  const [approverId, setApproverId] = useState(String(campaign.approver_id ?? ""));
  const [helpers, setHelpers] = useState<HelperIds>(() => helperIdsOf(campaign));
  const [notes, setNotes] = useState(campaign.notes ?? "");
  const managerChanges: ManagerFields = {};
  if (isManager && creatorId && creatorId !== String(campaign.owner_id ?? "")) managerChanges.creator_id = creatorId;
  if (isManager && approverId && approverId !== String(campaign.approver_id ?? "")) managerChanges.approver_id = approverId;
  // The main Creator or Approver can't also be a helper, so they're left out of what's sent.
  const helperCreators = helpers.creators.filter((id) => id !== creatorId);
  const helperApprovers = helpers.approvers.filter((id) => id !== approverId);
  if (isManager && !sameIds(helperCreators, helperIdsOf(campaign).creators)) managerChanges.helper_creator_ids = helperCreators;
  if (isManager && !sameIds(helperApprovers, helperIdsOf(campaign).approvers)) managerChanges.helper_approver_ids = helperApprovers;
  if (isManager && notes.trim() !== (campaign.notes ?? "")) managerChanges.notes = notes.trim();
  const changes = { ...changesFrom(campaign, form), ...managerChanges };
  const nothingChanged = Object.keys(changes).length === 0;

  const save = useMutation({
    mutationFn: () => updateCampaign(campaign.id, changes),
    onSuccess: (updated) => {
      qc.setQueryData(campaignKey(campaign.id), updated);
      qc.invalidateQueries({ queryKey: ["campaigns"] }); // the home page's list shows the title and who's on it
      toast("Brief saved");
      onClose();
    },
  });

  const set = (k: (typeof TEXT_FIELDS)[number]) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm({ ...form, [k]: e.target.value });
  const toggle = (ch: Channel) =>
    setForm({ ...form, channels: form.channels.includes(ch) ? form.channels.filter((x) => x !== ch) : [...form.channels, ch] });

  return (
    <Dialog open={open} onClose={onClose} title={isManager ? "Edit campaign" : "Edit brief"} icon={<PencilLine className="h-5 w-5" />}>
      <form
        className="grid max-h-[75vh] gap-3 overflow-y-auto pr-1"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <label className="grid gap-1.5">
          <span className="eyebrow">Title</span>
          <Input value={form.title} onChange={set("title")} required minLength={3} />
        </label>
        <label className="grid gap-1.5">
          <span className="eyebrow">Brief</span>
          <Textarea value={form.brief} onChange={set("brief")} rows={3} required />
        </label>
        <label className="grid gap-1.5">
          <span className="eyebrow">Goal</span>
          <Input value={form.objectives} onChange={set("objectives")} />
        </label>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="grid gap-1.5">
            <span className="eyebrow">Audience</span>
            <Input value={form.audience} onChange={set("audience")} />
          </label>
          <label className="grid gap-1.5">
            <span className="eyebrow">Offer</span>
            <Input value={form.offer} onChange={set("offer")} />
          </label>
        </div>
        <label className="grid gap-1.5">
          <span className="eyebrow">Call to action</span>
          <Input value={form.cta} onChange={set("cta")} />
        </label>
        <fieldset className="grid gap-1.5">
          <legend className="eyebrow mb-1.5">Channels</legend>
          <div className="flex flex-wrap gap-2">
            {CHANNELS.map((ch) => {
              const on = form.channels.includes(ch);
              return (
                <button
                  key={ch}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggle(ch)}
                  className={`flex items-center gap-1.5 rounded-full border-2 px-2 py-1 transition ${on ? "border-fg bg-card shadow-pop-sm" : "border-dashed border-line bg-card/50 grayscale hover:grayscale-0"}`}
                >
                  <Badge tone={ch} />
                  {on && <Check className="h-3.5 w-3.5" />}
                </button>
              );
            })}
          </div>
        </fieldset>
        {isManager && (
          <AssignFields
            creatorId={creatorId}
            approverId={approverId}
            notes={notes}
            helpers={helpers}
            onCreator={setCreatorId}
            onApprover={setApproverId}
            onNotes={setNotes}
            onHelpers={setHelpers}
          />
        )}
        <p className="text-xs text-muted">Changing the brief doesn't rewrite drafts you already have. Regenerate to use it.</p>
        <ErrorNote message={save.error ? errMsg(save.error) : undefined} />
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            cancel
          </Button>
          <Button type="submit" loading={save.isPending} disabled={nothingChanged || !form.channels.length}>
            save changes
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
