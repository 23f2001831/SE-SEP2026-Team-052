/** "@name" from an email. The API sends null when it doesn't know who wrote something (older rows). */
export const handle = (email?: string | null) => (email ? "@" + email.split("@")[0] : "someone");
