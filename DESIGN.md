# DESIGN — locutor 1.0

## World

Late-90s shareware utility on cream paper: hard 2 px ink borders, offset bevels, zero
radius, dark table headers, warm paper panels. Retro as texture, not as costume: no
CRT scanlines, no green phosphor, no fake window chrome.

## Mode

Operate. Scanability and long-form reading outrank expression.

## Tokens

| Token | Value | Use |
|---|---|---|
| paper | `#F4EBDD` | window ground |
| panel | `#FFF9EE` | inputs, tables |
| ink | `#241F1C` | text, borders |
| ink-soft | `#4A3F36` | secondary text |
| teal | `#1F6F6B` | selection, checked controls |
| rust | `#A63D2A` | focus, timecodes, errors |
| mustard | `#C98A1B` | tooltip border, accents only |
| line | `#C9BBA6` | dotted grid, dividers |
| cream | `#FFF6E4` | text on ink |

Contrast: ink/paper ≈ 13:1; cream/ink ≈ 13:1; teal/cream ≈ 4.9:1; rust/panel ≈ 5.2:1.

## Type

Tahoma 9 pt (bundled with Windows, 90s temperament, no download). Timecodes and
counters in Consolas 9 pt. No bundled fonts.

## Components

- Buttons: paper fill, 2 px ink border, darker bottom/right edge, pressed inverts.
- Tables: dark ink header with cream text, dotted grid, alternating paper rows.
- Inputs: sunken 2 px border, rust focus ring.
- Status bar: panel with 2 px top border, version label on the right.
- Empty state: dashed paper panel with a short instruction.
- Progress: text only ("3/12 · ~18m"); no animated spinners.

## Motion

None. No animation on hover, focus, or progress. Native redraw only.

## Accessibility

- Focus always visible (rust border), keyboard order follows layout.
- Status never color-only; every state has a text label.
- Minimum body size 9 pt at 100% DPI; layout verified at 150%.
- Tooltips repeat critical error text; never the only place an error lives.

## Bans

Gradients, drop shadows with blur, rounded corners, icon fonts, emoji in UI,
dark mode (deferred), custom title bar.
