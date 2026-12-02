# locutor-notes (Obsidian plugin)

Imports locutor transcript JSON into timestamped Markdown notes.

User docs: [../docs/OBSIDIAN.md](../docs/OBSIDIAN.md)

## Dev

```powershell
npm install
npm test        # vitest: renderer + importer (temp dirs)
npm run build   # tsc --noEmit + esbuild -> main.js
npm run dev     # esbuild watch
```

`main.js` is committed so the plugin can be installed without a toolchain.
Desktop-only: reads the exports folder with Node `fs`.
