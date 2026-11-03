/** Internal role keys stay stable; the UI shows business titles. */
export const ROLE_LABEL: Record<string, string> = {
  admin: "Admin",
  reviewer: "Managing Director",
  creator: "Creator",
};

export function roleLabel(role?: string | null): string {
  return (role && ROLE_LABEL[role]) || role || "";
}

/** Which roles each role may invite / manage (mirrors backend MANAGEABLE). */
export const MANAGEABLE: Record<string, string[]> = {
  admin: ["creator", "reviewer", "admin"],
  reviewer: ["creator"],
  creator: [],
};
