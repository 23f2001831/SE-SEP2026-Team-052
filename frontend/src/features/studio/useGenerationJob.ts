import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { errMsg, getJob, startGeneration, type Job } from "../../lib/api";

/** Runs generation as a background job and polls its per-channel progress. */
export function useGenerationJob(campaignId: string) {
  const qc = useQueryClient();
  const storeKey = `studio.job.${campaignId}`;
  const [jobId, setJobId] = useState<string | null>(() => {
    try {
      return sessionStorage.getItem(storeKey);
    } catch {
      return null;
    }
  });
  const [startError, setStartError] = useState("");

  const { data: job } = useQuery<Job>({
    queryKey: ["job", jobId],
    queryFn: () => getJob(jobId as string),
    enabled: !!jobId,
    retry: false,
    refetchInterval: (q) => (q.state.data && ["done", "failed"].includes(q.state.data.status) ? false : 1200),
    refetchIntervalInBackground: true,
  });

  const running = !!jobId && (!job || job.status === "queued" || job.status === "running");

  useEffect(() => {
    if (!job || running) return;
    qc.invalidateQueries({ queryKey: ["pieces", campaignId] });
    qc.invalidateQueries({ queryKey: ["messages", campaignId] });
    try {
      sessionStorage.removeItem(storeKey);
    } catch {
      /* ignore */
    }
  }, [job, running, qc, campaignId, storeKey]);

  async function start(channels?: string[]) {
    setStartError("");
    try {
      const j = await startGeneration(campaignId, channels);
      qc.setQueryData(["job", j.id], j);
      setJobId(j.id);
      try {
        sessionStorage.setItem(storeKey, j.id);
      } catch {
        /* ignore */
      }
    } catch (e) {
      setStartError(errMsg(e));
    }
  }

  return { job, running, start, error: startError || (job?.status === "failed" ? job.error || "Generation failed" : "") };
}
