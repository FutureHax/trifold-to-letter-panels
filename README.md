# trifold-to-letter-panels

Turn a multi-panel trifold PDF into US Letter pages: **one panel per page**, at full panel size (no shrink-to-fit).

Useful when a zine or brochure flat is too wide for letter paper and scaling the whole sheet makes the type unreadable. Built for Limithron's [PARROT BORG](https://www.patreon.com/limithron/posts/parrot-borg-165117067) pamphlet (unofficial; not affiliated with Limithron LLC).

Announced on [FutureHax Patreon](https://www.patreon.com/r2plays/posts/release-trifold-165272337).

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs Python deps automatically from the script metadata)

## Usage

```bash
./trifold_to_letter_panels.py input.pdf
```

Or:

```bash
uv run trifold_to_letter_panels.py input.pdf
uv run trifold_to_letter_panels.py input.pdf -o out.pdf
uv run trifold_to_letter_panels.py input.pdf --no-labels
uv run trifold_to_letter_panels.py input.pdf -n 3
uv run trifold_to_letter_panels.py input.pdf \
  --booklet \
  --links-page links.pdf \
  -o booklet.pdf
```

By default, output is written next to the input as:

`<stem> - letter panels.pdf`

Booklet mode writes `<stem> - booklet.pdf` when `-o` is omitted.

### Parrot Borg booklet workflow

Build the eight-page native-A5 booklet from the original two-page trifold plus the Parrot links back cover.

**1. Export the A5 links page** from the private `parrot-borg-creation-sheet` HTML (page 8 only):

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new \
  --disable-gpu \
  --no-pdf-header-footer \
  --print-to-pdf="/tmp/parrot-borg-booklet-links.pdf" \
  "file:///path/to/parrot-borg-creation-sheet/print/parrot-creation-sheet.html?booklet-links=1"
```

**2. Export the A5 character-creation page** (page 7 insert; optional):

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new \
  --disable-gpu \
  --no-pdf-header-footer \
  --print-to-pdf="/tmp/parrot-borg-character-creation.pdf" \
  "file:///path/to/parrot-borg-creation-sheet/print/parrot-creation-sheet.html?booklet-creation=1"
```

**3. Assemble the booklet** from the source trifold and the raw Chrome PDFs:

```bash
uv run trifold_to_letter_panels.py \
  "/path/to/PARROT BORG.pdf" \
  --booklet \
  --inside-back-page "/tmp/parrot-borg-character-creation.pdf" \
  --links-page "/tmp/parrot-borg-booklet-links.pdf" \
  -o "/path/to/PARROT BORG - booklet.pdf"
```

Omit `--inside-back-page` to keep page 7 blank (backward compatible).

The converter canonicalizes Chrome's trailing-slash root link annotations automatically when copying page 8 links.

### Options

| Flag | Meaning |
|------|---------|
| `-o`, `--output` | Output PDF path |
| `-n`, `--panels` | Equal-width vertical panels per source page (default: `3`) |
| `--no-labels` | Omit footer labels (`outside / left · panel 1`, etc.) |
| `--booklet` | Create an 8-page A5 Parrot Borg booklet in reading order |
| `--links-page` | Single-page PDF used as the booklet back cover (required with `--booklet`) |
| `--inside-back-page` | Optional single-page A5 PDF placed on booklet page 7 (omit for blank page) |

### Booklet printing (Adobe Acrobat)

Print the booklet PDF with **Print → Booklet → Both sides → Left binding**.

- **A4 paper:** preserves native A5 size (100%).
- **US Letter:** use Acrobat's **Fit** setting (about 94%).

## How it works

1. Opens each page of the source PDF.
2. Splits the page into N equal-width vertical panels.
3. Places each panel centered on an 8.5×11" page at **100% scale**.
4. Fails if a panel is larger than letter (no silent downscaling).

Footer labels mark source face (`outside` / `inside` / `pageN`) and column (`left` / `center` / `right`).

## License

MIT
