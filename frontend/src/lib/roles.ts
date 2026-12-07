/** Internal role keys stay stable; the UI shows business titles. */
export const ROLE_LABEL: Record<string, string> = {
  manager: "Manager",
  approver: "Approver",
  creator: "Creator",
  platform_admin: "Platform Admin",
};

export function roleLabel(role?: string | null): string {
  return (role && ROLE_LABEL[role]) || role || "";
}

/** Which roles each role may invite (mirrors backend MANAGEABLE). Only Managers manage members. */
export const MANAGEABLE: Record<string, string[]> = {
  manager: ["creator", "approver", "manager"],
  approver: [],
  creator: [],
};

/** Roles that can approve, reject or request changes (never on their own posts). */
export const REVIEWER_ROLES = ["approver", "manager"];

/** Only a Manager briefs a campaign and assigns it to a Creator. */
export const CAN_CREATE = ["manager"];
