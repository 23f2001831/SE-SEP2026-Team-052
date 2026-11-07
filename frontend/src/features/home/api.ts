import { api } from "../../lib/api";

export interface WorkspaceInfo {
  id: string;
  name: string;
  plan: string;
  status: string;
  generation_quota: number;
  generations_used: number;
}
export const getWorkspace = async () => (await api.get<WorkspaceInfo>("/workspace")).data;
