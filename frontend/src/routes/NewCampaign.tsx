import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, FilePlus2 } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Textarea } from "../components/ui/textarea";
import { ErrorNote } from "../components/ui/error";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { CAN_CREATE } from "../lib/roles";
import { AssignFields } from "../features/studio/AssignFields";
import { CHANNELS, createCampaign, listBrandKits, type Channel } from "../features/studio/api";
import { toast } from "../components/Toaster";

export function NewCampaign() {
  const { user } = useAuth();
  const nav = useNavigate();
  const qc = useQueryClient();
  const kits = useQuery({ queryKey: ["brand-kits"], queryFn: listBrandKits });
  const [form, setForm] = useState({ title: "", brief: "", objectives: "", audience: "", offer: "", cta: "" });
  const [channels, setChannels] = useState<Channel[]>(["linkedin", "instagram"]);
  const [kit, setKit] = useState<string>("");
  const [creatorId, setCreatorId] = useState("");
  const [approverId, setApproverId] = useState("");
  const [notes, setNotes] = useState("");
  const [constraints, setConstraints] = useState("");
  const create = useMutation({
    mutationFn: () =>
      createCampaign({
        ...form,
        channels,
        brand_kit_id: kit || kits.data?.[0]?.id || null,
        creator_id: creatorId || null,
        approver_id: approverId,
        notes,
        // One constraint per line; blank lines are dropped.
        constraints: constraints.split("\n").map((l) => l.trim()).filter(Boolean),
      }),
    onSuccess: (c) => {
      qc.invalidateQueries({ queryKey: ["campaigns"] });
      toast("Campaign created");
      nav(`/campaigns/${c.id}`);
    },
  });
  if (user && !CAN_CREATE.includes(user.role)) return <Navigate to="/dashboard" replace />;

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [k]: e.target.value });
  const toggle = (ch: Channel) => setChannels((cs) => (cs.includes(ch) ? cs.filter((x) => x !== ch) : [...cs, ch]));

  return (
    <Layout>
      <PageHeader title="Brief a new campaign" icon={FilePlus2} />
      <form
        className="glass grid max-w-3xl gap-4 rounded-3xl p-6"
        onSubmit={(e) => {
          e.preventDefault();
          create.mutate();
        }}
      >
        <label className="grid gap-1.5">
          <span className="eyebrow">Title</span>
          <Input required minLength={3} value={form.title} onChange={set("title")} placeholder="Spring launch" />
        </label>
        <label className="grid gap-1.5">
          <span className="eyebrow">Brief</span>
          <Textarea required rows={4} value={form.brief} onChange={set("brief")} placeholder="What are we announcing, and what should people take away?" />
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="grid gap-1.5">
            <span className="eyebrow">Objective</span>
            <Input value={form.objectives} onChange={set("objectives")} placeholder="Drive pre-orders" />
          </label>
          <label className="grid gap-1.5">
            <span className="eyebrow">Audience</span>
            <Input value={form.audience} onChange={set("audience")} placeholder="Busy commuters" />
          </label>
          <label className="grid gap-1.5">
            <span className="eyebrow">Offer</span>
            <Input value={form.offer} onChange={set("offer")} placeholder="Free shipping this week" />
          </label>
          <label className="grid gap-1.5">
            <span className="eyebrow">Call to action</span>
            <Input value={form.cta} onChange={set("cta")} placeholder="Pre-order today" />
          </label>
          <label className="grid gap-1.5">
            <span className="eyebrow">Brand kit</span>
            <select className="field" value={kit} onChange={(e) => setKit(e.target.value)}>
              {kits.data?.map((k) => (
                <option key={k.id} value={k.id}>
                  {k.name} · {k.tone}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label className="grid gap-1.5">
          <span className="eyebrow">Constraints every draft must keep (one per line)</span>
          <Textarea rows={2} value={constraints} onChange={(e) => setConstraints(e.target.value)} placeholder={"Mention free returns\nNo delivery dates"} />
        </label>
        <AssignFields
          creatorId={creatorId}
          approverId={approverId}
          notes={notes}
          onCreator={setCreatorId}
          onApprover={setApproverId}
          onNotes={setNotes}
        />
        <fieldset>
          <legend className="eyebrow mb-1.5">Channels</legend>
          <div className="flex flex-wrap gap-2">
            {CHANNELS.map((ch) => {
              const on = channels.includes(ch);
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
        <ErrorNote message={create.error ? errMsg(create.error) : undefined} />
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={() => nav("/dashboard")}>
            cancel
          </Button>
          <Button type="submit" loading={create.isPending} disabled={!channels.length || !approverId}>
            create campaign
          </Button>
        </div>
      </form>
    </Layout>
  );
}
