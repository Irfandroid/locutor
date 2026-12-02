import * as fs from "node:fs";
import * as path from "node:path";

import {
  Transcript,
  fingerprint,
  isLocutor,
  isoDate,
  noteFileName,
  renderNote,
} from "./render";

export interface ImportSettings {
  exportsDir: string;
  noteFolder: string;
  filenamePattern: string;
  copyAudio: boolean;
  attachmentFolder: string;
}

export interface VaultWriter {
  exists(rel: string): boolean;
  ensureFolder(rel: string): Promise<void>;
  write(rel: string, content: string): Promise<void>;
  copyAudio(srcAbs: string, rel: string): Promise<void>;
}

export interface ImportResult {
  created: string[];
  skipped: string[];
  failed: { file: string; error: string }[];
  known: Record<string, string>;
}

function joinRel(...parts: string[]): string {
  return parts
    .map((part) => part.replace(/^\/+|\/+$/g, ""))
    .filter(Boolean)
    .join("/");
}

export async function importExports(
  settings: ImportSettings,
  vault: VaultWriter,
  known: Record<string, string>,
  force = false,
): Promise<ImportResult> {
  const result: ImportResult = {
    created: [],
    skipped: [],
    failed: [],
    known: { ...known },
  };

  if (!fs.existsSync(settings.exportsDir)) {
    throw new Error(`Folder export tidak ditemukan: ${settings.exportsDir}`);
  }

  const files = fs
    .readdirSync(settings.exportsDir)
    .filter((file) => file.toLowerCase().endsWith(".json"))
    .sort();

  for (const file of files) {
    const full = path.join(settings.exportsDir, file);
    let data: unknown;
    try {
      data = JSON.parse(fs.readFileSync(full, "utf8"));
    } catch (error) {
      result.failed.push({ file, error: String(error) });
      continue;
    }
    if (!isLocutor(data)) continue; // SRT/VTT JSON and other files are ignored

    const transcript = data as Transcript;
    const fp = fingerprint(transcript);
    if (!force && result.known[fp]) {
      result.skipped.push(file);
      continue;
    }

    try {
      const date = isoDate(transcript.created_at);
      const name = noteFileName(transcript, settings.filenamePattern, date);
      const rel = joinRel(settings.noteFolder, `${name}.md`);
      if (vault.exists(rel)) {
        // Never overwrite or duplicate an existing note, even with force.
        result.skipped.push(file);
        continue;
      }

      let audioEmbed: string | undefined;
      const audioPath = transcript.audio_path || transcript.file || "";
      if (settings.copyAudio && audioPath && fs.existsSync(audioPath)) {
        const audioRel = joinRel(settings.attachmentFolder, path.basename(audioPath));
        await vault.ensureFolder(settings.attachmentFolder);
        if (!vault.exists(audioRel)) {
          await vault.copyAudio(audioPath, audioRel);
        }
        audioEmbed = `![[${audioRel}]]`;
      }

      await vault.ensureFolder(settings.noteFolder);
      await vault.write(rel, renderNote(transcript, { audioEmbed }));
      result.known[fp] = rel;
      result.created.push(rel);
    } catch (error) {
      result.failed.push({ file, error: String(error) });
    }
  }

  return result;
}
