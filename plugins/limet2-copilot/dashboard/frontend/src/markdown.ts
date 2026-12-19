export type Inline =
  | { kind: "text" | "code"; text: string }
  | { kind: "strong" | "em"; text: string; inline: Inline[] }
  | { kind: "link"; text: string; href: string };

export type Block =
  | { kind: "heading"; level: number; inline: Inline[] }
  | { kind: "paragraph"; inline: Inline[] }
  | { kind: "code"; text: string }
  | { kind: "list"; ordered: boolean; items: Inline[][]; depth: number[] }
  | { kind: "quote"; inline: Inline[] }
  | { kind: "table"; header: Inline[][]; rows: Inline[][][] }
  | { kind: "rule" };

/** Only web links and in-page anchors are allowed; everything else (javascript:, data:) stays plain text. */
export function safeHref(href: string): string | null {
  const value = href.trim();
  return /^(https?:\/\/|#|\.{0,2}\/)/i.test(value) ? value : null;
}

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  const pattern = /`([^`]+)`|\*\*(.+?)\*\*(?!\*)|\*([^*\s][^*]*)\*|\[([^\]]+)\]\(([^)\s]+)\)|(https?:\/\/[^\s<>)\]]+)/g;
  let last = 0;
  for (let m = pattern.exec(text); m; m = pattern.exec(text)) {
    if (m.index > last) out.push({ kind: "text", text: text.slice(last, m.index) });
    if (m[1] !== undefined) out.push({ kind: "code", text: m[1] });
    else if (m[2] !== undefined) out.push({ kind: "strong", text: m[2], inline: parseInline(m[2]) });
    else if (m[3] !== undefined) out.push({ kind: "em", text: m[3], inline: parseInline(m[3]) });
    else if (m[6] !== undefined) out.push({ kind: "link", text: m[6], href: m[6] });
    else {
      const href = safeHref(m[5]);
      out.push(href ? { kind: "link", text: m[4], href } : { kind: "text", text: m[0] });
    }
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ kind: "text", text: text.slice(last) });
  return out;
}

const cells = (line: string) => line.trim().replace(/^\||\|$/g, "").split("|").map((c) => parseInline(c.trim()));

const LIST_ITEM = /^(\s*)(?:([-*+])|(\d+)[.)])\s+(.*)$/;

const checkbox = (text: string) => text.replace(/^\[( |x|X)\]\s+/, (_, c: string) => (c === " " ? "☐ " : "☑ "));

export function parseMarkdown(source: string): Block[] {
  const lines = source.replace(/\r\n?/g, "\n").replace(/<!--[\s\S]*?-->/g, "").split("\n");
  const blocks: Block[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (line.trim() === "") { i++; continue; }
    if (line.trimStart().startsWith("```")) {
      const body: string[] = [];
      for (i++; i < lines.length && !lines[i].trimStart().startsWith("```"); i++) body.push(lines[i]);
      i++;
      blocks.push({ kind: "code", text: body.join("\n") });
      continue;
    }
    const heading = /^(#{1,6})\s+(.*?)(?:\s+#+)?$/.exec(line);
    if (heading) { blocks.push({ kind: "heading", level: heading[1].length, inline: parseInline(heading[2]) }); i++; continue; }
    if (/^(-{3,}|\*{3,})\s*$/.test(line)) { blocks.push({ kind: "rule" }); i++; continue; }
    if (line.includes("|") && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1] ?? "")) {
      const header = cells(line);
      const rows: Inline[][][] = [];
      for (i += 2; i < lines.length && lines[i].includes("|") && lines[i].trim() !== ""; i++) rows.push(cells(lines[i]));
      blocks.push({ kind: "table", header, rows });
      continue;
    }
    if (/^\s*\|.*\|\s*$/.test(line)) {
      const rows: Inline[][][] = [];
      for (; i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i]); i++) if (!/^\s*\|?[\s:|-]+\|?\s*$/.test(lines[i]) || !lines[i].includes("-")) rows.push(cells(lines[i]));
      blocks.push({ kind: "table", header: [], rows });
      continue;
    }
    const item = LIST_ITEM.exec(line);
    if (item) {
      const ordered = item[3] !== undefined;
      const items: Inline[][] = [];
      const depth: number[] = [];
      const indents: number[] = [];
      const texts: string[] = [];
      for (; i < lines.length; i++) {
        const m = LIST_ITEM.exec(lines[i]);
        if (m) {
          const indent = m[1].replace(/\t/g, "    ").length;
          if (indents.length > 0 && (m[3] !== undefined) !== ordered && indent <= indents[0]) break;
          while (indents.length > 0 && indent < indents[indents.length - 1]) indents.pop();
          if (indents.length === 0 || indent > indents[indents.length - 1]) indents.push(indent);
          depth.push(indents.length - 1);
          texts.push(m[4]);
        } else if (/^\s+\S/.test(lines[i]) && texts.length > 0 && !lines[i].trimStart().startsWith("```")) {
          texts[texts.length - 1] += ` ${lines[i].trim()}`;
        } else break;
      }
      for (const t of texts) items.push(parseInline(checkbox(t)));
      blocks.push({ kind: "list", ordered, items, depth });
      continue;
    }
    if (line.startsWith(">")) {
      const body: string[] = [];
      for (; i < lines.length && lines[i].startsWith(">"); i++) body.push(lines[i].replace(/^>\s?/, ""));
      blocks.push({ kind: "quote", inline: parseInline(body.join(" ")) });
      continue;
    }
    const body: string[] = [];
    for (; i < lines.length && lines[i].trim() !== "" && !/^(#{1,6}\s|\s*```|>|\s*(?:[-*+]|\d+[.)])\s)/.test(lines[i]); i++) body.push(lines[i].trim());
    if (body.length === 0) { body.push(line); i++; }
    blocks.push({ kind: "paragraph", inline: parseInline(body.join(" ")) });
  }
  return blocks;
}
