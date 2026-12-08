import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Megaphone, Sparkles, Trash2 } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Button } from "../components/ui/button";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { Skeleton } from "../components/ui/skeleton";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { campaignKey, generate, getCampaign } from "../features/studio/api";
import { PieceEditor } from "../features/studio/PieceEditor";
import { CopilotPanel } from "../features/studio/CopilotPanel";
import { CampaignRail } from "../features/studio/CampaignRail";
import { DeleteCampaignDialog } from "../features/studio/DeleteCampaignDialog";
import { EditBriefDialog } from "../features/studio/EditBriefDialog";

/**
 * The campaign studio, in three columns: the campaign (its posts, what's coming up, the brief) on the left,
 * the post being worked on in the middle (edit, visual, send for review, reviewer comments), and the copilot
 * on the right. On a narrow screen they stack in that order.
 */
export function Studio() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const { user } = useAuth();
  const qc = useQueryClient();
  const campaign = useQuery({ queryKey: campaignKey(id), queryFn: () => getCampaign(id) });
  const gen = useMutation({
    mutationFn: () => generate(id),
    onSuccess: (c) => {
      qc.setQueryData(campaignKey(id), c);
      qc.invalidateQueries({ queryKey: ["content"] });
    },
  });
  // A notification can open the studio on one post (?post=<id>).
  const [tab, setTab] = useState<string | null>(params.get("post"));
  const [dialog, setDialog] = useState<"edit" | "delete" | null>(null);
  const c = campaign.data;
  const active = c?.pieces.find((p) => String(p.id) === String(tab)) ?? c?.pieces[0];
  const isManager = user?.role === "manager";
  const briefMissing = c?.can_edit && c.brief_check && !c.brief_check.ready
    ? c.brief_check.messages.filter((m) => m.startsWith("Add ")).join(" ")
    : "";

  return (
    <Layout wide>
      <Link to="/dashboard" className="mb-3 inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-fg">
        <ArrowLeft className="h-3.5 w-3.5" /> all campaigns
      </Link>
      {campaign.isLoading && <Skeleton className="h-40 w-full" />}
      {campaign.error && <ErrorNote message={errMsg(campaign.error)} />}
      {c && (
        <>
          <PageHeader eyebrow="Campaign studio" title={c.title} icon={Sparkles}>
            {c.can_edit && (
              <div className="flex items-center gap-2">
                {isManager && (
                  <Button variant="outline" aria-label="Delete campaign" title="Delete campaign" onClick={() => setDialog("delete")}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                )}
                <Button variant="lime" loading={gen.isPending} disabled={!!briefMissing} title={briefMissing || undefined} onClick={() => gen.mutate()}>
                  <Sparkles className="h-4 w-4" /> {c.core_message ? "regenerate drafts" : "generate drafts"}
                </Button>
              </div>
            )}
          </PageHeader>
          <ErrorNote message={gen.error ? errMsg(gen.error) : undefined} />
          {briefMissing && (
            <p className="mb-4 rounded-2xl bg-tang-50 px-3 py-2 text-xs font-medium text-tang">
              Before generating: {briefMissing} Edit the brief, or tell the copilot.
            </p>
          )}
          {/* Mounted only while open, so the form starts from the campaign's latest values each time. */}
          {dialog === "edit" && <EditBriefDialog campaign={c} open onClose={() => setDialog(null)} />}
          {dialog === "delete" && <DeleteCampaignDialog campaign={c} open onClose={() => setDialog(null)} />}

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-[15rem_minmax(0,1fr)_20rem] xl:grid-cols-[17rem_minmax(0,1fr)_22rem]">
            <CampaignRail campaign={c} active={active} onPick={setTab} onEditBrief={() => setDialog("edit")} />
            <div className="min-w-0">
              {active ? (
                <PieceEditor key={active.id} piece={active} campaign={c} />
              ) : (
                <Empty icon={Megaphone} title="No posts yet">
                  {c.can_edit
                    ? "Press “generate drafts” for three options per channel, or ask the copilot, e.g. “write a LinkedIn post”."
                    : "The campaign's creator hasn't drafted any posts yet."}
                </Empty>
              )}
            </div>
            <CopilotPanel campaign={c} />
          </div>
        </>
      )}
    </Layout>
  );
}
