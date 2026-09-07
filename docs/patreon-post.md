---
title: "Release: Trifold to Letter Panels"
date: "2026-07-30"
tier: "Public"
type: "announcement"
collection: "Product Catalog"
tags: "release, tools, pdf, free, printing"
status: "published"
url: "https://www.patreon.com/r2plays/posts/release-trifold-165272337"
---

**Trifold to Letter Panels** is free and public. No Patreon required.

Built for Limithron's [PARROT BORG](https://www.patreon.com/limithron/posts/parrot-borg-165117067) pamphlet: a trifold zine flat. Looks great as designed, but without a large-format printer you are a bit out of luck. Fit the whole sheet on US Letter and the type is too small to run at the table.

This script splits each face into the three panels and puts each panel on its own letter page at full size. Print the stack, clip or staple, done. Works on other trifold PDFs too.

## What it does

- Takes a multi-panel trifold PDF (default: 3 equal-width columns per page)
- Writes one US Letter page per panel, centered, no scaling
- Optional footer labels so you know which face and column you are looking at (`outside / left`, and so on)

## How to get it

Repo: https://github.com/FutureHax/trifold-to-letter-panels

Needs [uv](https://docs.astral.sh/uv/). Then:

```
uv run trifold_to_letter_panels.py your-trifold.pdf
```

Output is placed next to the input as `your-trifold - letter panels.pdf`. Pass `-o` for a custom path, `--no-labels` to drop the footers, or `-n` if your flat is not three panels wide.

MIT licensed.

---

Join the Discord: https://discord.gg/D5xF72Vvam
