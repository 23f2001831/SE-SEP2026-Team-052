import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, FileText } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { campaignKey, getCampaign } from "../features/studio/api";
import { getReviewPost } from "../features/review/api";
import { PostView, postKey } from "../features/review/PostView";

/** A post's own page: opened from the review board, the queue or a notification. */
export function PostPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const post = useQuery({ queryKey: postKey(id), queryFn: () => getReviewPost(id) });
  const campaignId = post.data?.campaign_id;
  const campaign = useQuery({ queryKey: campaignKey(campaignId ?? ""), queryFn: () => getCampaign(campaignId!), enabled: !!campaignId });
  const c = campaign.data;

  return (
    <Layout>
      <button
        type="button"
        onClick={() => (window.history.length > 1 ? navigate(-1) : navigate("/review"))}
        className="mb-3 inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-fg"
      >
        <ArrowLeft className="h-3.5 w-3.5" /> back
      </button>
      <PageHeader eyebrow={c ? "Post" : undefined} title={post.data?.campaign_title ?? "Post"} icon={FileText}>
        {campaignId && (
          <Link to={`/campaigns/${campaignId}?post=${id}`} className="text-xs font-semibold text-muted hover:text-fg">
            open the campaign →
          </Link>
        )}
      </PageHeader>
      {/* One quiet line of context: what the campaign is for and what the Manager asked */}
      {c && (
        <p className="-mt-2 mb-5 max-w-3xl text-sm text-muted">
          {c.brief}
          {c.notes && <span className="text-grape-700 dark:text-grape-100"> · Manager: {c.notes}</span>}
        </p>
      )}
      <PostView postId={id} />
    </Layout>
  );
}
