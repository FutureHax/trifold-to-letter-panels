#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pymupdf>=1.24",
# ]
# ///
"""Slice a trifold (multi-panel) PDF into letter pages: one panel per page, no scaling.

Usage:
  ./trifold_to_letter_panels.py input.pdf
  ./trifold_to_letter_panels.py input.pdf -o out.pdf
  uv run trifold_to_letter_panels.py input.pdf --no-labels
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import fitz

LETTER = fitz.paper_rect("letter")
DEFAULT_PANELS = 3


def panel_clip(page: fitz.Page, index: int, panels: int) -> fitz.Rect:
    rect = page.rect
    panel_w = rect.width / panels
    x0 = rect.x0 + index * panel_w
    x1 = rect.x0 + (index + 1) * panel_w if index < panels - 1 else rect.x1
    return fitz.Rect(x0, rect.y0, x1, rect.y1)


def centered_dest(clip: fitz.Rect, page_rect: fitz.Rect = LETTER) -> fitz.Rect:
    """Place clip at 100% scale, centered on the output page."""
    w, h = clip.width, clip.height
    if w > page_rect.width or h > page_rect.height:
        raise ValueError(
            f"Panel {w:.1f}x{h:.1f} pts does not fit on "
            f"{page_rect.width:.1f}x{page_rect.height:.1f} letter page without scaling."
        )
    x0 = page_rect.x0 + (page_rect.width - w) / 2
    y0 = page_rect.y0 + (page_rect.height - h) / 2
    return fitz.Rect(x0, y0, x0 + w, y0 + h)


def add_label(page: fitz.Page, text: str) -> None:
    margin = 18
    page.insert_text(
        fitz.Point(margin, page.rect.height - margin),
        text,
        fontsize=8,
        fontname="helv",
        color=(0.35, 0.35, 0.35),
    )


def default_output_path(src: Path) -> Path:
    return src.with_name(f"{src.stem} - letter panels.pdf")


def convert(
    src_path: Path,
    dst_path: Path,
    *,
    panels: int = DEFAULT_PANELS,
    labels: bool = True,
) -> int:
    src = fitz.open(src_path)
    out = fitz.open()
    try:
        if src.page_count < 1:
            raise ValueError("Source PDF has no pages.")

        page_count = 0
        for page_index in range(src.page_count):
            page = src[page_index]
            for panel_index in range(panels):
                clip = panel_clip(page, panel_index, panels)
                dest = centered_dest(clip)
                new_page = out.new_page(width=LETTER.width, height=LETTER.height)
                new_page.show_pdf_page(dest, src, page_index, clip=clip)
                page_count += 1
                if labels:
                    side = (
                        "outside"
                        if page_index == 0
                        else ("inside" if page_index == 1 else f"page{page_index + 1}")
                    )
                    col = (
                        ("left", "center", "right")[panel_index]
                        if panels == 3
                        else f"col{panel_index + 1}"
                    )
                    add_label(new_page, f"{side} / {col}  ·  panel {page_count}")

        dst_path.parent.mkdir(parents=True, exist_ok=True)
        out.save(dst_path, garbage=4, deflate=True)
        return page_count
    finally:
        out.close()
        src.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=(
            "Convert a trifold (multi-panel landscape) PDF into US Letter pages, "
            "one vertical panel per page, at full panel size (no scaling)."
        )
    )
    p.add_argument("input", type=Path, help="Source trifold PDF")
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help='Output PDF (default: "<input stem> - letter panels.pdf" beside the input)',
    )
    p.add_argument(
        "-n",
        "--panels",
        type=int,
        default=DEFAULT_PANELS,
        help="Equal-width vertical panels per source page (default: 3)",
    )
    p.add_argument("--no-labels", action="store_true", help="Omit footer panel labels")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    src = args.input.expanduser().resolve()

    if not src.is_file():
        print(f"error: input not found: {src}", file=sys.stderr)
        return 1
    if src.suffix.lower() != ".pdf":
        print(f"error: input must be a .pdf file: {src}", file=sys.stderr)
        return 1
    if args.panels < 1:
        print("error: --panels must be >= 1", file=sys.stderr)
        return 1

    dst = (args.output if args.output is not None else default_output_path(src)).expanduser().resolve()
    if dst == src:
        print("error: output path must differ from input path", file=sys.stderr)
        return 1

    try:
        n = convert(src, dst, panels=args.panels, labels=not args.no_labels)
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print(f"Wrote {n} letter pages → {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
