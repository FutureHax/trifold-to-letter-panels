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
from urllib.parse import urlparse, urlunparse

import fitz

LETTER = fitz.paper_rect("letter")
_A5_NOMINAL = (419.528, 595.276)


def _native_a5_rect() -> fitz.Rect:
    doc = fitz.open()
    page = doc.new_page(width=_A5_NOMINAL[0], height=_A5_NOMINAL[1])
    rect = page.rect
    doc.close()
    return rect


A5 = _native_a5_rect()
PARROT_BOOKLET_ORDER = ((0, 2), (0, 1), (0, 0), (1, 0), (1, 1), (1, 2))
PARROT_BOOKLET_LINK_COUNT = 6
_A5_PAGE_SIZE_TOLERANCE = 1.0
DEFAULT_PANELS = 3
_FIT_EPSILON = 1e-6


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


def booklet_dest(clip: fitz.Rect, page_rect: fitz.Rect = A5) -> fitz.Rect:
    w, h = clip.width, clip.height
    if w > page_rect.width + _FIT_EPSILON or h > page_rect.height + _FIT_EPSILON:
        raise ValueError(
            f"Panel {w:.1f}x{h:.1f} pts does not fit on "
            f"{page_rect.width:.1f}x{page_rect.height:.1f} A5 page without scaling."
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


def default_booklet_output_path(src: Path) -> Path:
    return src.with_name(f"{src.stem} - booklet.pdf")


def transform_rect(rect: fitz.Rect, source: fitz.Rect, destination: fitz.Rect) -> fitz.Rect:
    scale = min(destination.width / source.width, destination.height / source.height)
    drawn_width = source.width * scale
    drawn_height = source.height * scale
    offset_x = destination.x0 + (destination.width - drawn_width) / 2
    offset_y = destination.y0 + (destination.height - drawn_height) / 2
    return fitz.Rect(
        offset_x + (rect.x0 - source.x0) * scale,
        offset_y + (rect.y0 - source.y0) * scale,
        offset_x + (rect.x1 - source.x0) * scale,
        offset_y + (rect.y1 - source.y0) * scale,
    )


def canonicalize_external_uri(uri: str) -> str:
    parsed = urlparse(uri)
    if not parsed.netloc:
        return uri
    if parsed.path == "/" and not parsed.query and not parsed.fragment:
        return urlunparse(parsed._replace(path=""))
    return uri


def validate_a5_page_size(page: fitz.Rect | fitz.Page, *, label: str) -> None:
    rect = page.rect if isinstance(page, fitz.Page) else page
    expected_w, expected_h = A5.width, A5.height
    if (
        abs(rect.width - expected_w) <= _A5_PAGE_SIZE_TOLERANCE
        and abs(rect.height - expected_h) <= _A5_PAGE_SIZE_TOLERANCE
    ):
        return
    raise ValueError(
        f"{label} must be A5 ({expected_w:.1f}x{expected_h:.1f} pt, within "
        f"{_A5_PAGE_SIZE_TOLERANCE:.1f} pt); got {rect.width:.1f}x{rect.height:.1f} pt."
    )


def add_external_links(
    source_page: fitz.Page,
    output_page: fitz.Page,
    source_rect: fitz.Rect,
    destination_rect: fitz.Rect,
) -> int:
    count = 0
    for link in source_page.get_links():
        uri = link.get("uri")
        if link.get("kind") != fitz.LINK_URI or not uri:
            continue
        output_page.insert_link(
            {
                "kind": fitz.LINK_URI,
                "from": transform_rect(link["from"], source_rect, destination_rect),
                "uri": canonicalize_external_uri(uri),
            }
        )
        count += 1
    return count


def convert_booklet(
    src_path: Path,
    links_path: Path,
    dst_path: Path,
    inside_back_path: Path | None = None,
) -> int:
    src = fitz.open(src_path)
    links = fitz.open(links_path)
    inside_back = fitz.open(inside_back_path) if inside_back_path is not None else None
    out = fitz.open()
    try:
        if src.page_count != 2:
            raise ValueError("Booklet source must contain exactly two pages.")
        if links.page_count != 1:
            raise ValueError("Links PDF must contain exactly one page.")
        if inside_back is not None and inside_back.page_count != 1:
            raise ValueError("Inside-back PDF must contain exactly one page.")

        for page_index, panel_index in PARROT_BOOKLET_ORDER:
            source_page = src[page_index]
            clip = panel_clip(source_page, panel_index, 3)
            destination = booklet_dest(clip)
            output_page = out.new_page(width=A5.width, height=A5.height)
            output_page.show_pdf_page(destination, src, page_index, clip=clip)

        if inside_back is not None:
            validate_a5_page_size(inside_back[0], label="Inside-back PDF page")
            output_inside_back = out.new_page(width=A5.width, height=A5.height)
            destination = fitz.Rect(A5)
            output_inside_back.show_pdf_page(destination, inside_back, 0, keep_proportion=True)
        else:
            out.new_page(width=A5.width, height=A5.height)

        source_links_page = links[0]
        validate_a5_page_size(source_links_page, label="Links PDF page")
        output_links_page = out.new_page(width=A5.width, height=A5.height)
        destination = fitz.Rect(A5)
        output_links_page.show_pdf_page(destination, links, 0, keep_proportion=True)
        link_count = add_external_links(
            source_links_page, output_links_page, source_links_page.rect, destination
        )
        if link_count != PARROT_BOOKLET_LINK_COUNT:
            raise ValueError(
                "Parrot Borg booklet links back cover must have exactly six "
                f"clickable external links; got {link_count}."
            )

        dst_path.parent.mkdir(parents=True, exist_ok=True)
        out.save(dst_path, garbage=4, deflate=True)
        return out.page_count
    finally:
        out.close()
        if inside_back is not None:
            inside_back.close()
        links.close()
        src.close()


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
    p.add_argument(
        "--booklet",
        action="store_true",
        help="Create an 8-page A5 Parrot Borg booklet in reading order",
    )
    p.add_argument(
        "--links-page",
        type=Path,
        default=None,
        help="Single-page PDF used as the booklet back cover",
    )
    p.add_argument(
        "--inside-back-page",
        type=Path,
        default=None,
        help="Optional single-page PDF placed on booklet page 7",
    )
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
    if args.booklet and args.links_page is None:
        print("error: --booklet requires --links-page", file=sys.stderr)
        return 1

    if args.booklet:
        dst = (
            args.output if args.output is not None else default_booklet_output_path(src)
        ).expanduser().resolve()
        links = args.links_page.expanduser().resolve()
        if not links.is_file():
            print(f"error: links page not found: {links}", file=sys.stderr)
            return 1
        inside_back = None
        if args.inside_back_page is not None:
            inside_back = args.inside_back_page.expanduser().resolve()
            if not inside_back.is_file():
                print(f"error: inside-back page not found: {inside_back}", file=sys.stderr)
                return 1
        if dst == src or dst == links or (inside_back is not None and dst == inside_back):
            print(
                "error: output path must differ from input, links, and inside-back paths",
                file=sys.stderr,
            )
            return 1
        try:
            n = convert_booklet(src, links, dst, inside_back_path=inside_back)
        except Exception as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        print(f"Wrote {n} booklet pages → {dst}")
        return 0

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
