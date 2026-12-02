import { describe, expect, it } from "vitest";

import {
  clock,
  fingerprint,
  formatDuration,
  isLocutor,
  isoDate,
  noteFileName,
  renderNote,
  type Transcript,
} from "../src/render";

const transcript: Transcript = {
  app: "locutor",
  schema: "locutor.transcript.v1",
  file: "C:\\audio\\Rapat Q4.m4a",
  audio_path: "C:\\audio\\Rapat Q4.m4a",
  file_hash: "abc123",
  created_at: 1796088000,
  model: "medium",
  duration_ms: 3_730_000,
  rtf: 1.5,
  segments: [
    { start_ms: 3_120, end_ms: 7_480, text: "Oke kita mulai.", lang: "id" },
    { start_ms: 3_725_000, end_ms: 3_730_000, text: "Selesai.", lang: "en" },
  ],
};

describe("clock", () => {
  it("formats hours, minutes, seconds", () => {
    expect(clock(0)).toBe("00:00:00");
    expect(clock(3_725_000)).toBe("01:02:05");
  });
});

describe("duration", () => {
  it("formats human durations", () => {
    expect(formatDuration(28_000)).toBe("28s");
    expect(formatDuration(65_000)).toBe("1m 05s");
    expect(formatDuration(3_730_000)).toBe("1h 02m");
  });
});

describe("detection", () => {
  it("accepts locutor schema and rejects others", () => {
    expect(isLocutor(transcript)).toBe(true);
    expect(isLocutor({ segments: [] })).toBe(false);
    expect(isLocutor({ schema: "other", segments: [] })).toBe(false);
  });
});

describe("naming", () => {
  it("uses basename and pattern", () => {
    expect(noteFileName(transcript, "{name} (transkrip {date})", "2026-12-02")).toBe(
      "Rapat Q4 (transkrip 2026-12-02)",
    );
  });

  it("strips path-illegal characters", () => {
    expect(noteFileName(transcript, "{name}: rapat/baru", "2026-12-02")).toBe(
      "Rapat Q4- rapat-baru",
    );
  });

  it("derives a stable fingerprint", () => {
    expect(fingerprint(transcript)).toBe(fingerprint({ ...transcript }));
  });

  it("formats epoch seconds as local date", () => {
    expect(isoDate(1796088000)).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(isoDate("2026-12-02T10:00:00Z")).toBe("2026-12-02");
  });
});

describe("renderNote", () => {
  it("writes frontmatter, bilingual labels and timestamped segments", () => {
    const note = renderNote(transcript);
    expect(note).toContain('title: "Rapat Q4 — transkrip"');
    expect(note).toContain("  - locutor");
    expect(note).toContain("locutor_id:");
    expect(note).toContain("**Durasi / Duration:** 1h 02m");
    expect(note).toContain("**Bahasa / Language:** id");
    expect(note).toContain("## Segmen / Segments");
    expect(note).toContain("- **[00:00:03]** Oke kita mulai.");
    expect(note).toContain("- **[01:02:05]** Selesai.");
  });

  it("embeds audio when provided", () => {
    const note = renderNote(transcript, { audioEmbed: "![[attachments/locutor/Rapat Q4.m4a]]" });
    expect(note).toContain("![[attachments/locutor/Rapat Q4.m4a]]");
  });
});
