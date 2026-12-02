export const SCHEMA = "locutor.transcript.v1";

export interface Segment {
  start_ms: number;
  end_ms: number;
  text: string;
  lang?: string | null;
  edited?: number;
  flagged?: number;
}

export interface Transcript {
  app?: string;
  schema?: string;
  file?: string;
  audio_path?: string;
  file_hash?: string;
  created_at?: number | string | null;
  model?: string;
  device?: string;
  compute_type?: string;
  duration_ms?: number;
  rtf?: number | null;
  segments: Segment[];
}

export interface RenderOptions {
  audioEmbed?: string;
}

export function isLocutor(data: unknown): data is Transcript {
  if (!data || typeof data !== "object") return false;
  const t = data as Partial<Transcript>;
  return (t.schema === SCHEMA || t.app === "locutor") && Array.isArray(t.segments);
}

export function clock(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  return [h, m, s].map((v) => String(v).padStart(2, "0")).join(":");
}

export function formatDuration(ms: number): string {
  const total = Math.max(0, Math.round(ms / 1000));
  if (total >= 3600) {
    return `${Math.floor(total / 3600)}h ${String(Math.floor((total % 3600) / 60)).padStart(2, "0")}m`;
  }
  if (total >= 60) {
    return `${Math.floor(total / 60)}m ${String(total % 60).padStart(2, "0")}s`;
  }
  return `${total}s`;
}

export function isoDate(created: Transcript["created_at"]): string {
  let date: Date;
  if (typeof created === "number" && created > 0) {
    date = new Date(created < 1e12 ? created * 1000 : created);
  } else if (typeof created === "string" && /^\d{4}-\d{2}-\d{2}/.test(created)) {
    return created.slice(0, 10);
  } else if (typeof created === "string" && !Number.isNaN(Date.parse(created))) {
    date = new Date(created);
  } else {
    date = new Date();
  }
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function baseName(file: string | undefined): string {
  if (!file) return "transkrip";
  const normalized = file.replace(/\\/g, "/");
  const last = normalized.split("/").filter(Boolean).pop() ?? "transkrip";
  const dot = last.lastIndexOf(".");
  return dot > 0 ? last.slice(0, dot) : last;
}

export function fingerprint(t: Transcript): string {
  const hash = t.file_hash && t.file_hash.length > 0 ? t.file_hash : "nohash";
  const file = t.file || t.audio_path || "";
  return `${hash}|${file}|${t.duration_ms ?? 0}|${t.segments.length}`;
}

export function noteFileName(t: Transcript, pattern: string, date: string): string {
  let name = pattern
    .replace(/\{name\}/g, baseName(t.file || t.audio_path))
    .replace(/\{date\}/g, date);
  name = name.replace(/[\\/:*?"<>|]/g, "-").replace(/\s+/g, " ").trim();
  if (!name) name = `transkrip ${date}`;
  return name.slice(0, 120);
}

function firstLang(t: Transcript): string | null {
  for (const segment of t.segments) {
    if (segment.lang) return segment.lang;
  }
  return null;
}

export function renderNote(t: Transcript, options: RenderOptions = {}): string {
  const sourcePath = t.file || t.audio_path || "";
  const name = baseName(sourcePath);
  const date = isoDate(t.created_at);
  const title = `${name} — transkrip`;
  const duration = formatDuration(t.duration_ms ?? 0);
  const rtf = typeof t.rtf === "number" ? t.rtf.toFixed(2) : "-";
  const lang = firstLang(t);

  const frontmatter = [
    "---",
    `title: ${JSON.stringify(title)}`,
    "tags:",
    "  - locutor",
    "  - transcript",
    `date: ${date}`,
    `source: ${JSON.stringify(sourcePath)}`,
    `duration: ${duration}`,
    `model: ${t.model ?? "-"}`,
    `rtf: ${rtf}`,
    `lang: ${lang ?? "-"}`,
    `locutor_id: ${JSON.stringify(fingerprint(t))}`,
    "---",
  ].join("\n");

  const summary = [
    `**Sumber / Source:** \`${sourcePath || "-"}\``,
    `**Durasi / Duration:** ${duration}`,
    `**Model:** ${t.model ?? "-"}`,
    `**RTF:** ${rtf}`,
    lang ? `**Bahasa / Language:** ${lang}` : null,
  ].filter(Boolean).join(" · ");

  const body = t.segments.length
    ? t.segments.map((s) => `- **[${clock(s.start_ms)}]** ${s.text.trim()}`).join("\n")
    : "_Tidak ada segmen. / No segments._";

  const audio = options.audioEmbed ? `\n\n${options.audioEmbed}` : "";

  return `${frontmatter}

# ${title}

${summary}${audio}

## Segmen / Segments

${body}
`;
}
