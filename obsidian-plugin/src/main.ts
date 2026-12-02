import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";

import {
  FileSystemAdapter,
  Notice,
  Plugin,
  PluginSettingTab,
  Setting,
  normalizePath,
} from "obsidian";

import { ImportSettings, VaultWriter, importExports } from "./importer";

interface LocutorSettings extends ImportSettings {}

interface PluginData {
  settings: LocutorSettings;
  imported: Record<string, string>;
}

const DEFAULT_SETTINGS: LocutorSettings = {
  exportsDir: path.join(
    process.env.LOCALAPPDATA ?? os.homedir(),
    "locutor",
    "exports",
  ),
  noteFolder: "inbox",
  filenamePattern: "{name} (transkrip {date})",
  copyAudio: false,
  attachmentFolder: "attachments/locutor",
};

export default class LocutorNotesPlugin extends Plugin {
  settings: LocutorSettings = { ...DEFAULT_SETTINGS };
  imported: Record<string, string> = {};

  async onload(): Promise<void> {
    await this.loadPluginData();

    this.addCommand({
      id: "import-new",
      name: "Import transkrip baru",
      callback: () => void this.runImport(false),
    });
    this.addCommand({
      id: "import-all",
      name: "Import semua (paksa)",
      callback: () => void this.runImport(true),
    });
    this.addSettingTab(new LocutorSettingTab(this));
  }

  async loadPluginData(): Promise<void> {
    const data = (await this.loadData()) as Partial<PluginData> | null;
    this.settings = { ...DEFAULT_SETTINGS, ...(data?.settings ?? {}) };
    this.imported = { ...(data?.imported ?? {}) };
  }

  async savePluginData(): Promise<void> {
    await this.saveData({ settings: this.settings, imported: this.imported });
  }

  private vaultWriter(root: string): VaultWriter {
    const vault = this.app.vault;
    return {
      exists: (rel) => Boolean(vault.getAbstractFileByPath(normalizePath(rel))),
      ensureFolder: async (rel) => {
        const target = normalizePath(rel);
        if (!vault.getAbstractFileByPath(target)) {
          try {
            await vault.createFolder(target);
          } catch (error) {
            if (!vault.getAbstractFileByPath(target)) throw error;
          }
        }
      },
      write: async (rel, content) => {
        await vault.create(normalizePath(rel), content);
      },
      copyAudio: async (src, rel) => {
        const abs = path.join(root, ...rel.split("/"));
        fs.mkdirSync(path.dirname(abs), { recursive: true });
        fs.copyFileSync(src, abs);
      },
    };
  }

  async runImport(force: boolean): Promise<void> {
    const adapter = this.app.vault.adapter;
    if (!(adapter instanceof FileSystemAdapter)) {
      new Notice("locutor: import hanya tersedia di desktop.");
      return;
    }
    try {
      const result = await importExports(
        this.settings,
        this.vaultWriter(adapter.getBasePath()),
        this.imported,
        force,
      );
      this.imported = result.known;
      await this.savePluginData();
      const failed = result.failed.length ? `, ${result.failed.length} gagal` : "";
      new Notice(
        `locutor: ${result.created.length} note dibuat, ${result.skipped.length} dilewati${failed}`,
        8000,
      );
    } catch (error) {
      new Notice(`locutor: ${String(error)}`, 10000);
    }
  }
}

class LocutorSettingTab extends PluginSettingTab {
  plugin: LocutorNotesPlugin;

  constructor(plugin: LocutorNotesPlugin) {
    super(plugin.app, plugin);
    this.plugin = plugin;
  }

  display(): void {
    const { containerEl } = this;
    containerEl.empty();

    containerEl.createEl("h2", { text: "locutor notes" });

    new Setting(containerEl)
      .setName("Folder export locutor")
      .setDesc("Folder tempat app locutor menulis .json transcript.")
      .addText((text) =>
        text
          .setPlaceholder(DEFAULT_SETTINGS.exportsDir)
          .setValue(this.plugin.settings.exportsDir)
          .onChange(async (value) => {
            this.plugin.settings.exportsDir = value.trim() || DEFAULT_SETTINGS.exportsDir;
            await this.plugin.savePluginData();
          }),
      );

    new Setting(containerEl)
      .setName("Folder note")
      .setDesc("Folder vault tujuan, relatif terhadap root vault. Default: inbox")
      .addText((text) =>
        text
          .setPlaceholder("inbox")
          .setValue(this.plugin.settings.noteFolder)
          .onChange(async (value) => {
            this.plugin.settings.noteFolder = value.trim() || "inbox";
            await this.plugin.savePluginData();
          }),
      );

    new Setting(containerEl)
      .setName("Pola nama file")
      .setDesc("Placeholder: {name} dan {date}. Contoh: {name} (transkrip {date})")
      .addText((text) =>
        text
          .setPlaceholder(DEFAULT_SETTINGS.filenamePattern)
          .setValue(this.plugin.settings.filenamePattern)
          .onChange(async (value) => {
            this.plugin.settings.filenamePattern =
              value.trim() || DEFAULT_SETTINGS.filenamePattern;
            await this.plugin.savePluginData();
          }),
      );

    new Setting(containerEl)
      .setName("Salin audio ke vault")
      .setDesc("Menyalin file audio ke folder attachment agar bisa diputar dari note.")
      .addToggle((toggle) =>
        toggle.setValue(this.plugin.settings.copyAudio).onChange(async (value) => {
          this.plugin.settings.copyAudio = value;
          await this.plugin.savePluginData();
        }),
      );

    new Setting(containerEl)
      .setName("Folder attachment")
      .setDesc("Dipakai hanya saat salin audio aktif.")
      .addText((text) =>
        text
          .setPlaceholder(DEFAULT_SETTINGS.attachmentFolder)
          .setValue(this.plugin.settings.attachmentFolder)
          .onChange(async (value) => {
            this.plugin.settings.attachmentFolder =
              value.trim() || DEFAULT_SETTINGS.attachmentFolder;
            await this.plugin.savePluginData();
          }),
      );
  }
}
