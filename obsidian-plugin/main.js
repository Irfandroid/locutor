"use strict";
var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));
var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

// src/main.ts
var main_exports = {};
__export(main_exports, {
  default: () => LocutorNotesPlugin
});
module.exports = __toCommonJS(main_exports);
var fs2 = __toESM(require("node:fs"));
var os = __toESM(require("node:os"));
var path2 = __toESM(require("node:path"));
var import_obsidian = require("obsidian");

// src/importer.ts
var fs = __toESM(require("node:fs"));
var path = __toESM(require("node:path"));

// src/render.ts
var SCHEMA = "locutor.transcript.v1";
function isLocutor(data) {
  if (!data || typeof data !== "object") return false;
  const t = data;
  return (t.schema === SCHEMA || t.app === "locutor") && Array.isArray(t.segments);
}
function clock(ms) {
  const total = Math.max(0, Math.floor(ms / 1e3));
  const h = Math.floor(total / 3600);
  const m = Math.floor(total % 3600 / 60);
  const s = total % 60;
  return [h, m, s].map((v) => String(v).padStart(2, "0")).join(":");
}
function formatDuration(ms) {
  const total = Math.max(0, Math.round(ms / 1e3));
  if (total >= 3600) {
    return `${Math.floor(total / 3600)}h ${String(Math.floor(total % 3600 / 60)).padStart(2, "0")}m`;
  }
  if (total >= 60) {
    return `${Math.floor(total / 60)}m ${String(total % 60).padStart(2, "0")}s`;
  }
  return `${total}s`;
}
function isoDate(created) {
  let date;
  if (typeof created === "number" && created > 0) {
    date = new Date(created < 1e12 ? created * 1e3 : created);
  } else if (typeof created === "string" && /^\d{4}-\d{2}-\d{2}/.test(created)) {
    return created.slice(0, 10);
  } else if (typeof created === "string" && !Number.isNaN(Date.parse(created))) {
    date = new Date(created);
  } else {
    date = /* @__PURE__ */ new Date();
  }
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}
function baseName(file) {
  var _a2;
  if (!file) return "transkrip";
  const normalized = file.replace(/\\/g, "/");
  const last = (_a2 = normalized.split("/").filter(Boolean).pop()) != null ? _a2 : "transkrip";
  const dot = last.lastIndexOf(".");
  return dot > 0 ? last.slice(0, dot) : last;
}
function fingerprint(t) {
  var _a2;
  const hash = t.file_hash && t.file_hash.length > 0 ? t.file_hash : "nohash";
  const file = t.file || t.audio_path || "";
  return `${hash}|${file}|${(_a2 = t.duration_ms) != null ? _a2 : 0}|${t.segments.length}`;
}
function noteFileName(t, pattern, date) {
  let name = pattern.replace(/\{name\}/g, baseName(t.file || t.audio_path)).replace(/\{date\}/g, date);
  name = name.replace(/[\\/:*?"<>|]/g, "-").replace(/\s+/g, " ").trim();
  if (!name) name = `transkrip ${date}`;
  return name.slice(0, 120);
}
function firstLang(t) {
  for (const segment of t.segments) {
    if (segment.lang) return segment.lang;
  }
  return null;
}
function renderNote(t, options = {}) {
  var _a2, _b, _c;
  const sourcePath = t.file || t.audio_path || "";
  const name = baseName(sourcePath);
  const date = isoDate(t.created_at);
  const title = `${name} \u2014 transkrip`;
  const duration = formatDuration((_a2 = t.duration_ms) != null ? _a2 : 0);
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
    `model: ${(_b = t.model) != null ? _b : "-"}`,
    `rtf: ${rtf}`,
    `lang: ${lang != null ? lang : "-"}`,
    `locutor_id: ${JSON.stringify(fingerprint(t))}`,
    "---"
  ].join("\n");
  const summary = [
    `**Sumber / Source:** \`${sourcePath || "-"}\``,
    `**Durasi / Duration:** ${duration}`,
    `**Model:** ${(_c = t.model) != null ? _c : "-"}`,
    `**RTF:** ${rtf}`,
    lang ? `**Bahasa / Language:** ${lang}` : null
  ].filter(Boolean).join(" \xB7 ");
  const body = t.segments.length ? t.segments.map((s) => `- **[${clock(s.start_ms)}]** ${s.text.trim()}`).join("\n") : "_Tidak ada segmen. / No segments._";
  const audio = options.audioEmbed ? `

${options.audioEmbed}` : "";
  return `${frontmatter}

# ${title}

${summary}${audio}

## Segmen / Segments

${body}
`;
}

// src/importer.ts
function joinRel(...parts) {
  return parts.map((part) => part.replace(/^\/+|\/+$/g, "")).filter(Boolean).join("/");
}
async function importExports(settings, vault, known, force = false) {
  const result = {
    created: [],
    skipped: [],
    failed: [],
    known: { ...known }
  };
  if (!fs.existsSync(settings.exportsDir)) {
    throw new Error(`Folder export tidak ditemukan: ${settings.exportsDir}`);
  }
  const files = fs.readdirSync(settings.exportsDir).filter((file) => file.toLowerCase().endsWith(".json")).sort();
  for (const file of files) {
    const full = path.join(settings.exportsDir, file);
    let data;
    try {
      data = JSON.parse(fs.readFileSync(full, "utf8"));
    } catch (error) {
      result.failed.push({ file, error: String(error) });
      continue;
    }
    if (!isLocutor(data)) continue;
    const transcript = data;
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
        result.skipped.push(file);
        continue;
      }
      let audioEmbed;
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

// src/main.ts
var _a;
var DEFAULT_SETTINGS = {
  exportsDir: path2.join(
    (_a = process.env.LOCALAPPDATA) != null ? _a : os.homedir(),
    "locutor",
    "exports"
  ),
  noteFolder: "inbox",
  filenamePattern: "{name} (transkrip {date})",
  copyAudio: false,
  attachmentFolder: "attachments/locutor"
};
var LocutorNotesPlugin = class extends import_obsidian.Plugin {
  constructor() {
    super(...arguments);
    this.settings = { ...DEFAULT_SETTINGS };
    this.imported = {};
  }
  async onload() {
    await this.loadPluginData();
    this.addCommand({
      id: "import-new",
      name: "Import transkrip baru",
      callback: () => void this.runImport(false)
    });
    this.addCommand({
      id: "import-all",
      name: "Import semua (paksa)",
      callback: () => void this.runImport(true)
    });
    this.addSettingTab(new LocutorSettingTab(this));
  }
  async loadPluginData() {
    var _a2, _b;
    const data = await this.loadData();
    this.settings = { ...DEFAULT_SETTINGS, ...(_a2 = data == null ? void 0 : data.settings) != null ? _a2 : {} };
    this.imported = { ...(_b = data == null ? void 0 : data.imported) != null ? _b : {} };
  }
  async savePluginData() {
    await this.saveData({ settings: this.settings, imported: this.imported });
  }
  vaultWriter(root) {
    const vault = this.app.vault;
    return {
      exists: (rel) => Boolean(vault.getAbstractFileByPath((0, import_obsidian.normalizePath)(rel))),
      ensureFolder: async (rel) => {
        const target = (0, import_obsidian.normalizePath)(rel);
        if (!vault.getAbstractFileByPath(target)) {
          try {
            await vault.createFolder(target);
          } catch (error) {
            if (!vault.getAbstractFileByPath(target)) throw error;
          }
        }
      },
      write: async (rel, content) => {
        await vault.create((0, import_obsidian.normalizePath)(rel), content);
      },
      copyAudio: async (src, rel) => {
        const abs = path2.join(root, ...rel.split("/"));
        fs2.mkdirSync(path2.dirname(abs), { recursive: true });
        fs2.copyFileSync(src, abs);
      }
    };
  }
  async runImport(force) {
    const adapter = this.app.vault.adapter;
    if (!(adapter instanceof import_obsidian.FileSystemAdapter)) {
      new import_obsidian.Notice("locutor: import hanya tersedia di desktop.");
      return;
    }
    try {
      const result = await importExports(
        this.settings,
        this.vaultWriter(adapter.getBasePath()),
        this.imported,
        force
      );
      this.imported = result.known;
      await this.savePluginData();
      const failed = result.failed.length ? `, ${result.failed.length} gagal` : "";
      new import_obsidian.Notice(
        `locutor: ${result.created.length} note dibuat, ${result.skipped.length} dilewati${failed}`,
        8e3
      );
    } catch (error) {
      new import_obsidian.Notice(`locutor: ${String(error)}`, 1e4);
    }
  }
};
var LocutorSettingTab = class extends import_obsidian.PluginSettingTab {
  constructor(plugin) {
    super(plugin.app, plugin);
    this.plugin = plugin;
  }
  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl("h2", { text: "locutor notes" });
    new import_obsidian.Setting(containerEl).setName("Folder export locutor").setDesc("Folder tempat app locutor menulis .json transcript.").addText(
      (text) => text.setPlaceholder(DEFAULT_SETTINGS.exportsDir).setValue(this.plugin.settings.exportsDir).onChange(async (value) => {
        this.plugin.settings.exportsDir = value.trim() || DEFAULT_SETTINGS.exportsDir;
        await this.plugin.savePluginData();
      })
    );
    new import_obsidian.Setting(containerEl).setName("Folder note").setDesc("Folder vault tujuan, relatif terhadap root vault. Default: inbox").addText(
      (text) => text.setPlaceholder("inbox").setValue(this.plugin.settings.noteFolder).onChange(async (value) => {
        this.plugin.settings.noteFolder = value.trim() || "inbox";
        await this.plugin.savePluginData();
      })
    );
    new import_obsidian.Setting(containerEl).setName("Pola nama file").setDesc("Placeholder: {name} dan {date}. Contoh: {name} (transkrip {date})").addText(
      (text) => text.setPlaceholder(DEFAULT_SETTINGS.filenamePattern).setValue(this.plugin.settings.filenamePattern).onChange(async (value) => {
        this.plugin.settings.filenamePattern = value.trim() || DEFAULT_SETTINGS.filenamePattern;
        await this.plugin.savePluginData();
      })
    );
    new import_obsidian.Setting(containerEl).setName("Salin audio ke vault").setDesc("Menyalin file audio ke folder attachment agar bisa diputar dari note.").addToggle(
      (toggle) => toggle.setValue(this.plugin.settings.copyAudio).onChange(async (value) => {
        this.plugin.settings.copyAudio = value;
        await this.plugin.savePluginData();
      })
    );
    new import_obsidian.Setting(containerEl).setName("Folder attachment").setDesc("Dipakai hanya saat salin audio aktif.").addText(
      (text) => text.setPlaceholder(DEFAULT_SETTINGS.attachmentFolder).setValue(this.plugin.settings.attachmentFolder).onChange(async (value) => {
        this.plugin.settings.attachmentFolder = value.trim() || DEFAULT_SETTINGS.attachmentFolder;
        await this.plugin.savePluginData();
      })
    );
  }
};
