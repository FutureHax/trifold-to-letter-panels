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
```

By default, output is written next to the input as:

`<stem> - letter panels.pdf`

### Options

| Flag | Meaning |
|------|---------|
| `-o`, `--output` | Output PDF path |
| `-n`, `--panels` | Equal-width vertical panels per source page (default: `3`) |
| `--no-labels` | Omit footer labels (`outside / left · panel 1`, etc.) |

## How it works

1. Opens each page of the source PDF.
2. Splits the page into N equal-width vertical panels.
3. Places each panel centered on an 8.5×11" page at **100% scale**.
4. Fails if a panel is larger than letter (no silent downscaling).

Footer labels mark source face (`outside` / `inside` / `pageN`) and column (`left` / `center` / `right`).

## License

MIT
