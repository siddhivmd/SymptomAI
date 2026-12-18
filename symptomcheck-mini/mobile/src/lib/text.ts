// Helpers for showing assistant replies: same rules as the web frontend (web/app.js).

// The arm prompts make the model repeat this in every reply; the app already shows it once.
const VERBATIM_DISCLAIMER =
  "This is an educational demo, not a medical device. It does not provide medical advice. Consult a licensed clinician for any health concern.";

const escapeRegExp = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

const DISCLAIMER_RE = new RegExp(
  `(\\*\\*|__|\\*|_)?\\s*(disclaimer:?\\s*(\\*\\*|__|\\*|_)?\\s*)?["“]?${escapeRegExp(VERBATIM_DISCLAIMER)}["”]?\\s*(\\*\\*|__|\\*|_)?`,
  "gi",
);

export function stripDisclaimer(text: string): string {
  return text.replace(DISCLAIMER_RE, "").replace(/\n{3,}/g, "\n\n").trim();
}

export type InlineSpan = { text: string; bold?: boolean; italic?: boolean; code?: boolean };
export type MdBlock =
  | { kind: "paragraph"; lines: InlineSpan[][] }
  | { kind: "heading"; spans: InlineSpan[] }
  | { kind: "list"; ordered: boolean; items: InlineSpan[][] };

export function parseInline(text: string): InlineSpan[] {
  const spans: InlineSpan[] = [];
  const re = /(\*\*[^*]+\*\*|__[^_]+__|\*[^*\s][^*]*\*|`[^`]+`)/g;
  let last = 0;
  for (const m of text.matchAll(re)) {
    const index = m.index ?? 0;
    if (index > last) spans.push({ text: text.slice(last, index) });
    const tok = m[0];
    if (tok.startsWith("**") || tok.startsWith("__")) spans.push({ text: tok.slice(2, -2), bold: true });
    else if (tok.startsWith("`")) spans.push({ text: tok.slice(1, -1), code: true });
    else spans.push({ text: tok.slice(1, -1), italic: true });
    last = index + tok.length;
  }
  if (last < text.length) spans.push({ text: text.slice(last) });
  return spans;
}

/** Minimal markdown: paragraphs, bullet/numbered lists, headings, **bold**, *italic*, `code`. */
export function parseMarkdown(text: string): MdBlock[] {
  const blocks: MdBlock[] = [];
  let current: MdBlock | null = null;
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) {
      current = null;
      continue;
    }
    const bullet = line.match(/^[-*•]\s+(.*)$/);
    const numbered = line.match(/^\d+[.)]\s+(.*)$/);
    const heading = line.match(/^#{1,6}\s+(.*)$/);
    if (bullet || numbered) {
      const ordered = !bullet;
      if (!current || current.kind !== "list" || current.ordered !== ordered) {
        current = { kind: "list", ordered, items: [] };
        blocks.push(current);
      }
      current.items.push(parseInline((bullet ?? numbered)![1]));
    } else if (heading) {
      blocks.push({ kind: "heading", spans: parseInline(heading[1].replace(/^\*\*|\*\*$/g, "")) });
      current = null;
    } else {
      if (!current || current.kind !== "paragraph") {
        current = { kind: "paragraph", lines: [] };
        blocks.push(current);
      }
      current.lines.push(parseInline(line));
    }
  }
  return blocks;
}
