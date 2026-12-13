/**
 * Bold for social posts. LinkedIn, Instagram and Facebook don't render Markdown, so bold is made of
 * Unicode's bold letters (𝗙𝗮𝘀𝘁), the same as the API's app/services/formatting.py.
 */
const UPPER = 0x1d5d4;
const LOWER = 0x1d5ee;
const DIGIT = 0x1d7ec;

/** Letters and digits in bold; anything else stays as it is. */
export function bold(text: string): string {
  return [...text]
    .map((ch) => {
      if (ch >= "A" && ch <= "Z") return String.fromCodePoint(UPPER + ch.charCodeAt(0) - 65);
      if (ch >= "a" && ch <= "z") return String.fromCodePoint(LOWER + ch.charCodeAt(0) - 97);
      if (ch >= "0" && ch <= "9") return String.fromCodePoint(DIGIT + ch.charCodeAt(0) - 48);
      return ch;
    })
    .join("");
}

/** Bold letters back to plain ones (NFKC maps them to A-Z, a-z, 0-9). */
export const unbold = (text: string) => text.normalize("NFKC");

/** True when the text has bold letters in it. */
export const isBold = (text: string) => /[\u{1D5D4}-\u{1D5FF}\u{1D600}-\u{1D607}\u{1D7EC}-\u{1D7F5}]/u.test(text);

/** Markdown as a social post shows it: bold letters, • bullets, no stray asterisks (like the API's social_text). */
export function socialText(text: string): string {
  return text
    .replace(/^[ \t]*#{1,6}[ \t]+(.+)$/gm, (_, h: string) => bold(h.trim().replace(/^\*+|\*+$/g, "")))
    .replace(/^[ \t]*[*\-+][ \t]+/gm, "• ")
    .replace(/\*\*(.+?)\*\*|__(.+?)__/g, (_, a?: string, b?: string) => bold(a ?? b ?? ""))
    .replace(/(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])/g, "$1")
    .replace(/\*\*/g, "");
}

/** Does the text still carry Markdown a social network would show as symbols? */
export const hasMarkdown = (text: string) => /\*\*.+?\*\*|^[ \t]*[*\-+][ \t]+|^[ \t]*#{1,6}[ \t]+/m.test(text);
