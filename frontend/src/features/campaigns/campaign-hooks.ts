import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createCampaign, deleteCampaign, listCampaigns } from "../../lib/api";

export function useCampaigns() {
  return useQuery({ queryKey: ["campaigns"], queryFn: listCampaigns });
}

export function useCreateCampaign() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: createCampaign,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }),
  });
}

export function useDeleteCampaign() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: deleteCampaign,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }),
  });
}
