import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";

import { beforeEach, describe, expect, it } from "vitest";

import { importExports, type VaultWriter } from "../src/importer";

function tempDir(prefix: string): string {
  return fs.mkdtempSync(path.join(os.tmpdir(), prefix));
}

function makeWriter(root: string): VaultWriter {
  const abs = (rel: string) => path.join(root, ...rel.split("/"));
  return {
    exists: (rel) => fs.existsSync(abs(rel)),
    ensureFolder: async (rel) => {
      fs.mkdirSync(abs(rel), { recursive: true });
    },
    write: async (rel, content) => {
      fs.mkdirSync(path.dirname(abs(rel)), { recursive: true });
      fs.writeFileSync(abs(rel), content, "utf8");
    },
    copyAudio: async (src, rel) => {
      fs.mkdirSync(path.dirname(abs(rel)), { recursive: true });
      fs.copyFileSync(src, abs(rel));
    },
  };
}

function writeTranscript(dir: string, name = "rapat.json", overrides = {}) {
  const payload = {
    app: "locutor",
    schema: "locutor.transcript.v1",
    file: "C:\\audio\\rapat.m4a",
    audio_path: "C:\\audio\\rapat.m4a",
    file_hash: "hash1",
    created_at: "2026-12-02T08:00:00Z",
    model: "small",
    duration_ms: 28_420,
    rtf: 0.5,
    segments: [
      { start_ms: 0, end_ms: 900, text: "Halo semua", lang: "id" },
      { start_ms: 900, end_ms: 2000, text: "Deploy hari ini", lang: "id" },
    ],
    ...overrides,
  };
  fs.writeFileSync(path.join(dir, name), JSON.stringify(payload), "utf8");
}

const baseSettings = (exportsDir: string) => ({
  exportsDir,
  noteFolder: "inbox",
  filenamePattern: "{name} (transkrip {date})",
  copyAudio: false,
  attachmentFolder: "attachments/locutor",
});

describe("importExports", () => {
  let exportsDir: string;
  let vaultRoot: string;

  beforeEach(() => {
    exportsDir = tempDir("locutor-exports-");
    vaultRoot = tempDir("locutor-vault-");
  });

  it("creates a note once and skips the second run", async () => {
    writeTranscript(exportsDir);
    const writer = makeWriter(vaultRoot);

    const first = await importExports(baseSettings(exportsDir), writer, {});
    expect(first.created).toEqual(["inbox/rapat (transkrip 2026-12-02).md"]);
    expect(first.skipped).toEqual([]);

    const note = fs.readFileSync(
      path.join(vaultRoot, "inbox", "rapat (transkrip 2026-12-02).md"),
      "utf8",
    );
    expect(note).toContain("Deploy hari ini");
    expect(note).toContain("**Sumber / Source:**");

    const second = await importExports(baseSettings(exportsDir), writer, first.known);
    expect(second.created).toEqual([]);
    expect(second.skipped).toEqual(["rapat.json"]);
  });

  it("ignores json that is not a locutor transcript", async () => {
    writeTranscript(exportsDir, "other.json", { schema: "other", app: "x" });
    const result = await importExports(baseSettings(exportsDir), makeWriter(vaultRoot), {});
    expect(result.created).toEqual([]);
    expect(result.failed).toEqual([]);
  });

  it("never overwrites an existing note", async () => {
    writeTranscript(exportsDir);
    const writer = makeWriter(vaultRoot);
    fs.mkdirSync(path.join(vaultRoot, "inbox"), { recursive: true });
    const existing = path.join(vaultRoot, "inbox", "rapat (transkrip 2026-12-02).md");
    fs.writeFileSync(existing, "note lama", "utf8");

    const result = await importExports(baseSettings(exportsDir), writer, {}, true);
    expect(result.created).toEqual([]);
    expect(fs.readFileSync(existing, "utf8")).toBe("note lama");
  });

  it("copies audio and embeds it when enabled", async () => {
    const audio = path.join(exportsDir, "rapat.m4a");
    fs.writeFileSync(audio, "fake audio");
    writeTranscript(exportsDir, "rapat.json", { audio_path: audio });
    const settings = { ...baseSettings(exportsDir), copyAudio: true };

    const result = await importExports(settings, makeWriter(vaultRoot), {});
    expect(result.created).toHaveLength(1);
    expect(fs.existsSync(path.join(vaultRoot, "attachments", "locutor", "rapat.m4a"))).toBe(true);
    const note = fs.readFileSync(
      path.join(vaultRoot, "inbox", "rapat (transkrip 2026-12-02).md"),
      "utf8",
    );
    expect(note).toContain("![[attachments/locutor/rapat.m4a]]");
  });

  it("reports a missing export folder", async () => {
    await expect(
      importExports(baseSettings(path.join(vaultRoot, "nope")), makeWriter(vaultRoot), {}),
    ).rejects.toThrow(/Folder export/);
  });
});
