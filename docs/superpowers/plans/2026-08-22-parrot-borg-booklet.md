# Parrot Borg Booklet Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce an eight-page native-A5 Parrot Borg PDF that Adobe Acrobat can impose as a booklet, with a Parrot-themed clickable links back cover.

**Architecture:** Add a booklet output mode to the existing PyMuPDF trifold converter while preserving its current Letter-panel behavior. Add a dedicated A5 rendering mode to the Parrot Borg links page, export that page with headless Chrome, then pass it into the converter as page 8. Use standard-library unit tests with synthetic PDFs for converter behavior and the existing Node tests for links-page markup.

**Tech Stack:** Python 3.10+, PyMuPDF, Python `unittest`, HTML/CSS, Node 22 test runner, headless Google Chrome

## Global Constraints

- The booklet must contain exactly eight sequential A5 pages, each 419.528 by 595.276 points.
- Preserve source panels as PDF content without rasterization.
- Reading order is cover, introduction, bestiary, locations 1 through 7, map, locations 8 through 14, character creation, links back cover.
- The final page must preserve six clickable external links and six scannable QR codes.
- Existing US Letter panel conversion behavior must remain unchanged.
- Do not create commits unless the user explicitly requests them.

---

### Task 1: Define native A5 booklet geometry and reading order with failing tests

**Files:**
- Create: `/Users/marvin/Workspace/trifold-to-letter-panels/tests/test_trifold_to_letter_panels.py`
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/trifold_to_letter_panels.py`

**Interfaces:**
- Produces: `A5: fitz.Rect`
- Produces: `PARROT_BOOKLET_ORDER: tuple[tuple[int, int], ...]`
- Produces: `booklet_dest(clip: fitz.Rect, page_rect: fitz.Rect = A5) -> fitz.Rect`

- [ ] **Step 1: Write tests for A5 geometry and panel order**

```python
import importlib.util
import unittest
from pathlib import Path

import fitz

MODULE_PATH = Path(__file__).parents[1] / "trifold_to_letter_panels.py"
SPEC = importlib.util.spec_from_file_location("converter", MODULE_PATH)
converter = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(converter)


class BookletGeometryTests(unittest.TestCase):
    def test_a5_matches_source_panel_size(self):
        self.assertAlmostEqual(converter.A5.width, 419.528, places=3)
        self.assertAlmostEqual(converter.A5.height, 595.276, places=3)

    def test_parrot_booklet_order_starts_with_cover_and_preserves_inside_panels(self):
        self.assertEqual(
            converter.PARROT_BOOKLET_ORDER,
            ((0, 2), (0, 1), (0, 0), (1, 0), (1, 1), (1, 2)),
        )

    def test_booklet_dest_centers_native_size_panel(self):
        clip = fitz.Rect(0, 0, converter.A5.width, converter.A5.height)
        destination = converter.booklet_dest(clip)
        self.assertAlmostEqual(destination.x0, 0, places=3)
        self.assertAlmostEqual(destination.y0, 0, places=3)
        self.assertAlmostEqual(destination.x1, converter.A5.width, places=3)
        self.assertAlmostEqual(destination.y1, converter.A5.height, places=3)

    def test_booklet_dest_rejects_oversized_panel(self):
        with self.assertRaisesRegex(ValueError, "does not fit"):
            converter.booklet_dest(
                fitz.Rect(0, 0, converter.A5.width + 1, converter.A5.height)
            )


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the focused test and verify the expected failure**

Run:

```bash
uv run --with pymupdf python -m unittest tests.test_trifold_to_letter_panels.BookletGeometryTests -v
```

Expected: errors naming missing `A5`, `PARROT_BOOKLET_ORDER`, or `booklet_dest`.

- [ ] **Step 3: Add the minimal geometry implementation**

Add near the existing constants:

```python
A5 = fitz.Rect(0, 0, 419.528, 595.276)
PARROT_BOOKLET_ORDER = ((0, 2), (0, 1), (0, 0), (1, 0), (1, 1), (1, 2))
```

Add beside `centered_dest`:

```python
def booklet_dest(clip: fitz.Rect, page_rect: fitz.Rect = A5) -> fitz.Rect:
    return centered_dest(clip, page_rect)
```

- [ ] **Step 4: Run the focused test and verify it passes**

Run:

```bash
uv run --with pymupdf python -m unittest tests.test_trifold_to_letter_panels.BookletGeometryTests -v
```

Expected: four tests pass.

---

### Task 2: Implement booklet conversion and preserve back-cover links

**Files:**
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/tests/test_trifold_to_letter_panels.py`
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/trifold_to_letter_panels.py`

**Interfaces:**
- Consumes: `PARROT_BOOKLET_ORDER`, `A5`, `panel_clip`, and `booklet_dest`
- Produces: `transform_rect(rect: fitz.Rect, source: fitz.Rect, destination: fitz.Rect) -> fitz.Rect`
- Produces: `add_external_links(source_page: fitz.Page, output_page: fitz.Page, source_rect: fitz.Rect, destination_rect: fitz.Rect) -> int`
- Produces: `convert_booklet(src_path: Path, links_path: Path, dst_path: Path) -> int`

- [ ] **Step 1: Add failing tests using synthetic source and links PDFs**

Add a test class that creates a two-page 3-panel flat with panel labels and a one-page links PDF:

```python
import tempfile


class BookletConversionTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.source = self.root / "source.pdf"
        self.links = self.root / "links.pdf"
        self.output = self.root / "booklet.pdf"

        source = fitz.open()
        for page_index in range(2):
            page = source.new_page(width=converter.A5.width * 3, height=converter.A5.height)
            for panel_index in range(3):
                page.insert_text(
                    fitz.Point(panel_index * converter.A5.width + 40, 80),
                    f"face-{page_index}-panel-{panel_index}",
                    fontsize=20,
                )
        source.save(self.source)
        source.close()

        links = fitz.open()
        page = links.new_page(width=converter.A5.width, height=converter.A5.height)
        page.insert_text(fitz.Point(40, 80), "links-back-cover", fontsize=20)
        page.insert_link(
            {
                "kind": fitz.LINK_URI,
                "from": fitz.Rect(40, 100, 200, 140),
                "uri": "https://futurehax.com",
            }
        )
        links.save(self.links)
        links.close()

    def tearDown(self):
        self.tempdir.cleanup()

    def test_convert_booklet_writes_expected_sequence_blank_and_links(self):
        count = converter.convert_booklet(self.source, self.links, self.output)
        self.assertEqual(count, 8)
        output = fitz.open(self.output)
        self.assertTrue(all(page.rect == converter.A5 for page in output))
        expected = [
            "face-0-panel-2",
            "face-0-panel-1",
            "face-0-panel-0",
            "face-1-panel-0",
            "face-1-panel-1",
            "face-1-panel-2",
        ]
        self.assertEqual([output[index].get_text().strip() for index in range(6)], expected)
        self.assertEqual(output[6].get_text().strip(), "")
        self.assertIn("links-back-cover", output[7].get_text())
        self.assertEqual([link["uri"] for link in output[7].get_links()], ["https://futurehax.com"])
        output.close()

    def test_convert_booklet_requires_two_source_pages(self):
        invalid = fitz.open()
        invalid.new_page(width=converter.A5.width * 3, height=converter.A5.height)
        invalid.save(self.source)
        invalid.close()
        with self.assertRaisesRegex(ValueError, "exactly two pages"):
            converter.convert_booklet(self.source, self.links, self.output)
```

- [ ] **Step 2: Run the conversion tests and verify they fail**

Run:

```bash
uv run --with pymupdf python -m unittest tests.test_trifold_to_letter_panels.BookletConversionTests -v
```

Expected: failure because `convert_booklet` does not exist.

- [ ] **Step 3: Implement rectangle mapping, link copying, and eight-page output**

Add:

```python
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
                "uri": uri,
            }
        )
        count += 1
    return count


def convert_booklet(src_path: Path, links_path: Path, dst_path: Path) -> int:
    src = fitz.open(src_path)
    links = fitz.open(links_path)
    out = fitz.open()
    try:
        if src.page_count != 2:
            raise ValueError("Booklet source must contain exactly two pages.")
        if links.page_count != 1:
            raise ValueError("Links PDF must contain exactly one page.")

        for page_index, panel_index in PARROT_BOOKLET_ORDER:
            source_page = src[page_index]
            clip = panel_clip(source_page, panel_index, 3)
            destination = booklet_dest(clip)
            output_page = out.new_page(width=A5.width, height=A5.height)
            output_page.show_pdf_page(destination, src, page_index, clip=clip)

        out.new_page(width=A5.width, height=A5.height)

        source_links_page = links[0]
        output_links_page = out.new_page(width=A5.width, height=A5.height)
        destination = fitz.Rect(A5)
        output_links_page.show_pdf_page(destination, links, 0, keep_proportion=True)
        add_external_links(source_links_page, output_links_page, source_links_page.rect, destination)

        dst_path.parent.mkdir(parents=True, exist_ok=True)
        out.save(dst_path, garbage=4, deflate=True)
        return out.page_count
    finally:
        out.close()
        links.close()
        src.close()
```

- [ ] **Step 4: Run all Python tests**

Run:

```bash
uv run --with pymupdf python -m unittest discover -s tests -v
```

Expected: all tests pass.

- [ ] **Step 5: Add CLI arguments without changing the default path**

Add parser arguments:

```python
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
```

In `main`, require `--links-page` when `--booklet` is set, call `convert_booklet`, and use `<input stem> - booklet.pdf` as the default booklet output. Keep the existing `convert` call for all non-booklet invocations.

- [ ] **Step 6: Add CLI tests and run the suite**

Test `parse_args`, missing `--links-page`, and default output naming. Run:

```bash
uv run --with pymupdf python -m unittest discover -s tests -v
```

Expected: all tests pass.

---

### Task 3: Add a native A5 Parrot-themed links export

**Files:**
- Modify: `/Users/marvin/Workspace/parrot-borg-creation-sheet/print/parrot-creation-sheet.html`
- Modify: `/Users/marvin/Workspace/parrot-borg-creation-sheet/tests/parrot-creation-sheet.test.mjs`
- Modify: `/Users/marvin/Workspace/parrot-borg-creation-sheet/README.md`

**Interfaces:**
- Produces: `?booklet-links=1`, which shows only the links page at A5 size
- Produces: a headless-Chrome PDF with one 419.528 by 595.276 point page and six clickable links

- [ ] **Step 1: Add a failing markup test for booklet-links mode**

Add:

```javascript
it("supports an A5 links-only booklet export", () => {
  assert.match(html, /booklet-links/);
  assert.match(html, /body\.booklet-links \.page-front/);
  assert.match(html, /size:\s*A5 portrait/);
  assert.match(html, /body\.booklet-links \.page-back/);
});
```

- [ ] **Step 2: Run the Node test and verify failure**

Run:

```bash
npm test
```

Expected: the new booklet-links test fails because the mode is absent.

- [ ] **Step 3: Add links-only A5 print CSS and query handling**

Add CSS that:

```css
body.booklet-links .page-front {
  display: none;
}

body.booklet-links .page-back {
  width: 148mm;
  height: 210mm;
  padding: 0.22in;
  margin: 0;
}

body.booklet-links .page-back .content {
  gap: 0.08in;
}

body.booklet-links .link-grid {
  gap: 0.08in;
}

body.booklet-links .link-card {
  grid-template-columns: 0.72in 1fr;
  gap: 0.07in;
  padding: 0.07in;
}

body.booklet-links .link-card img {
  width: 0.72in;
  height: 0.72in;
}

@media print {
  body.booklet-links .page-back {
    page-break-after: auto;
  }
}
```

Update the existing script:

```javascript
const params = new URLSearchParams(location.search);
if (params.get("art") === "logo") {
  document.body.classList.remove("mast-parrot");
}
if (params.get("booklet-links") === "1") {
  document.body.classList.add("booklet-links");
  const bookletPageStyle = document.createElement("style");
  bookletPageStyle.textContent = "@page { size: A5 portrait; margin: 0; }";
  document.head.append(bookletPageStyle);
}
```

- [ ] **Step 4: Run the Node tests**

Run:

```bash
npm test
```

Expected: all tests pass.

- [ ] **Step 5: Document the links-only export**

Add this command to the README:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new \
  --disable-gpu \
  --no-pdf-header-footer \
  --print-to-pdf="/tmp/parrot-borg-booklet-links.pdf" \
  "file:///Users/marvin/Workspace/parrot-borg-creation-sheet/print/parrot-creation-sheet.html?booklet-links=1"
```

---

### Task 4: Build and verify the final Parrot Borg booklet

**Files:**
- Create generated artifact: `/Users/marvin/Workspace/pborg-pdfs/PARROT BORG Patreon Alpha - booklet.pdf`
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/README.md`

**Interfaces:**
- Consumes: `?booklet-links=1` HTML export and `convert_booklet`
- Produces: the final eight-page booklet PDF

- [ ] **Step 1: Export the one-page Parrot links PDF**

Run:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new \
  --disable-gpu \
  --no-pdf-header-footer \
  --print-to-pdf="/tmp/parrot-borg-booklet-links.pdf" \
  "file:///Users/marvin/Workspace/parrot-borg-creation-sheet/print/parrot-creation-sheet.html?booklet-links=1"
```

Expected: Chrome writes one A5 page.

- [ ] **Step 2: Generate the booklet from the original two-page trifold**

Run:

```bash
uv run trifold_to_letter_panels.py \
  "/Users/marvin/Workspace/pborg-pdfs/PARROT BORG Patreon Alpha.pdf" \
  --booklet \
  --links-page "/tmp/parrot-borg-booklet-links.pdf" \
  -o "/Users/marvin/Workspace/pborg-pdfs/PARROT BORG Patreon Alpha - booklet.pdf"
```

Expected: `Wrote 8 booklet pages`.

- [ ] **Step 3: Validate structure, order, links, and QR payloads**

Run a PyMuPDF verification script that asserts:

```python
from pathlib import Path
import fitz

path = Path("/Users/marvin/Workspace/pborg-pdfs/PARROT BORG Patreon Alpha - booklet.pdf")
doc = fitz.open(path)
assert doc.page_count == 8
assert all(
    round(page.rect.width, 3) == 419.528
    and round(page.rect.height, 3) == 595.276
    for page in doc
)
assert doc[6].get_text().strip() == ""
expected_urls = {
    "https://futurehax.com",
    "https://info.r2plays.games",
    "https://jolly-rogenerator.app",
    "https://jolly-rogenerator.app/characters/create?mode=random&auto=1",
    "https://www.patreon.com/c/r2plays",
    "https://discord.gg/RY28F2g4wR",
}
assert {link["uri"] for link in doc[7].get_links()} == expected_urls
```

Render pages 1 through 8 and visually confirm the approved sequence. Use macOS Vision QR detection on the page 8 render and require all six expected payloads.

- [ ] **Step 4: Run all regression checks**

Run:

```bash
cd /Users/marvin/Workspace/trifold-to-letter-panels
uv run --with pymupdf python -m unittest discover -s tests -v
uv run trifold_to_letter_panels.py \
  "/Users/marvin/Workspace/pborg-pdfs/PARROT BORG Patreon Alpha.pdf" \
  -o "/tmp/parrot-letter-regression.pdf"

cd /Users/marvin/Workspace/parrot-borg-creation-sheet
npm test
```

Expected: Python and Node tests pass, and the default converter still writes six 612 by 792 point Letter pages.

- [ ] **Step 5: Document booklet usage**

Update `trifold-to-letter-panels/README.md` with:

```bash
uv run trifold_to_letter_panels.py input.pdf \
  --booklet \
  --links-page links.pdf \
  -o booklet.pdf
```

Document Acrobat printing as: Print, Booklet, Both sides, Left binding. A4 preserves native size; US Letter uses Fit.

---

### Task 5: Replace the blank page with the character-creation reference

**Files:**
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/trifold_to_letter_panels.py`
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/tests/test_trifold_to_letter_panels.py`
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/README.md`
- Modify: `/Users/marvin/Workspace/parrot-borg-creation-sheet/print/parrot-creation-sheet.html`
- Modify: `/Users/marvin/Workspace/parrot-borg-creation-sheet/tests/parrot-creation-sheet.test.mjs`
- Modify: `/Users/marvin/Workspace/parrot-borg-creation-sheet/README.md`
- Replace generated artifact: `/Users/marvin/Workspace/pborg-pdfs/PARROT BORG Patreon Alpha - booklet.pdf`

**Interfaces:**
- Produces: `?booklet-creation=1`, which exports only the US Letter character-creation page
- Extends: `convert_booklet(src_path: Path, links_path: Path, dst_path: Path, inside_back_path: Path | None = None) -> int`
- Adds CLI: `--inside-back-page PATH`
- Preserves the existing blank page 7 when `--inside-back-page` is omitted

- [ ] **Step 1: Add failing converter tests for an optional page 7**

Create a one-page synthetic character PDF with `character-creation-reference` text. Add tests that:

```python
def test_convert_booklet_places_optional_inside_back_page_on_page_seven(self):
    count = converter.convert_booklet(
        self.source,
        self.links,
        self.output,
        inside_back_path=self.character_page,
    )
    self.assertEqual(count, 8)
    output = fitz.open(self.output)
    self.assertIn("character-creation-reference", output[6].get_text())
    self.assertIn("links-back-cover", output[7].get_text())
    output.close()


def test_convert_booklet_requires_one_inside_back_page(self):
    invalid = fitz.open()
    invalid.new_page()
    invalid.new_page()
    invalid.save(self.character_page)
    invalid.close()
    with self.assertRaisesRegex(ValueError, "Inside-back PDF must contain exactly one page"):
        converter.convert_booklet(
            self.source,
            self.links,
            self.output,
            inside_back_path=self.character_page,
        )
```

Keep the existing test proving page 7 remains blank when no inside-back PDF is provided.

- [ ] **Step 2: Run the focused tests and verify failure**

Run:

```bash
uv run --with pymupdf python -m unittest tests.test_trifold_to_letter_panels.BookletConversionTests -v
```

Expected: failure because `convert_booklet` does not accept `inside_back_path`.

- [ ] **Step 3: Implement optional page 7 import**

Open the optional PDF only when provided. Require exactly one page. Create page 7 at native A5 size, fit the source page proportionally inside A5, and use `show_pdf_page` so text and vectors remain PDF content. Keep the current blank-page behavior when no path is provided. Close the optional document in `finally`.

Extend the CLI:

```python
p.add_argument(
    "--inside-back-page",
    type=Path,
    default=None,
    help="Optional single-page PDF placed on booklet page 7",
)
```

Resolve and validate the path in `main`, then pass it to `convert_booklet`.

- [ ] **Step 4: Run all converter tests**

Run:

```bash
uv run --with pymupdf python -m unittest discover -s tests -v
```

Expected: all converter tests pass, including blank-page backward compatibility and Letter regression tests.

- [ ] **Step 5: Add a failing HTML test for creation-only export**

Add:

```javascript
it("supports a creation-only booklet insert export", () => {
  assert.match(html, /booklet-creation/);
  assert.match(html, /body\.booklet-creation \.page-back/);
  assert.match(html, /params\.get\("booklet-creation"\) === "1"/);
});
```

Run `npm test` and verify the new test fails because the mode is absent.

- [ ] **Step 6: Implement creation-only query mode**

Add:

```css
body.booklet-creation .page-back {
  display: none;
}
```

Update the existing query script:

```javascript
if (params.get("booklet-creation") === "1") {
  document.body.classList.add("booklet-creation");
}
```

Do not apply A5 page CSS in this mode. Export the existing Letter creation sheet as one page and let the converter fit it proportionally onto A5 page 7.

- [ ] **Step 7: Run all links-project tests**

Run:

```bash
npm test
```

Expected: all tests pass.

- [ ] **Step 8: Export page 7 and rebuild directly**

Run:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --headless=new \
  --disable-gpu \
  --no-pdf-header-footer \
  --print-to-pdf="/tmp/parrot-borg-character-creation.pdf" \
  "file:///Users/marvin/Workspace/parrot-borg-creation-sheet/print/parrot-creation-sheet.html?booklet-creation=1"

uv run trifold_to_letter_panels.py \
  "/Users/marvin/Workspace/pborg-pdfs/PARROT BORG Patreon Alpha.pdf" \
  --booklet \
  --inside-back-page "/tmp/parrot-borg-character-creation.pdf" \
  --links-page "/tmp/parrot-borg-booklet-links.pdf" \
  -o "/Users/marvin/Workspace/pborg-pdfs/PARROT BORG Patreon Alpha - booklet.pdf"
```

- [ ] **Step 9: Verify the revised final artifact**

Assert:

- Exactly eight 419.528 by 595.276 point pages
- Page 7 contains `Making a Parrot` and is not blank
- Page 8 still contains the six canonical clickable URLs
- All six page 8 QR payloads decode
- Pages 1 through 6 retain the approved reading order and vector content
- The character page remains legible in a rendered contact sheet
- Python tests, Node tests, and default Letter regression all pass

Save the revised contact sheet at `/tmp/parrot-borg-booklet-contact-sheet.png`.

- [ ] **Step 10: Document the optional insert**

Update both READMEs with the creation-only Chrome export command and `--inside-back-page` usage. Document that omitting the option keeps page 7 blank.

### Task 6: Make page 7 fill the A5 trim

Fitting the Letter creation sheet proportionally into A5 left about 26 points of empty band above and below the sheet, so page 7 read as undersized next to the six full-bleed adventure panels.

**Files:**
- Modify: `/Users/marvin/Workspace/parrot-borg-creation-sheet/print/parrot-creation-sheet.html`
- Modify: `/Users/marvin/Workspace/parrot-borg-creation-sheet/tests/parrot-creation-sheet.test.mjs`
- Modify: `/Users/marvin/Workspace/parrot-borg-creation-sheet/README.md`
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/trifold_to_letter_panels.py`
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/tests/test_trifold_to_letter_panels.py`
- Modify: `/Users/marvin/Workspace/trifold-to-letter-panels/README.md`
- Replace generated artifact: `/Users/marvin/Workspace/pborg-pdfs/PARROT BORG Patreon Alpha - booklet.pdf`

**Interfaces:**
- Changes: `?booklet-creation=1` now exports one native A5 page instead of one Letter page
- Changes: `--inside-back-page` requires an A5 page, validated by `validate_a5_page_size`

- [ ] **Step 1: Add failing tests for a full-bleed A5 insert**

In the Node suite, assert that `body.booklet-creation .page-front` is 148mm by 210mm with zero padding, that its content block is scaled from a wider virtual box, and that A5 `@page` CSS is injected for this mode. In the converter suite, switch the synthetic inside-back fixture to A5, assert the placed page 7 content measures A5, and assert a Letter inside-back PDF is rejected with `Inside-back PDF page must be A5`.

- [ ] **Step 2: Scale the Letter layout into an A5 sheet**

Give `body.booklet-creation` a `--booklet-content-width` of `7in` and a `--booklet-scale` of `148mm / 7in`. Size `.page-front` to A5 with no padding, then size its `.content` child to the virtual width by `calc(210mm / var(--booklet-scale))`, move the sheet padding onto it, and apply `transform: scale(var(--booklet-scale))` with `transform-origin: top left`. The narrower virtual box buys larger type than a straight 8.5in reduction, and the taller virtual height lets `align-content: space-between` push the layout to the trimmed edges.

- [ ] **Step 3: Validate the insert size in the converter**

Call `validate_a5_page_size(inside_back[0], label="Inside-back PDF page")` before placing page 7 so a Letter export fails loudly instead of silently letterboxing.

- [ ] **Step 4: Re-export, rebuild, and verify**

Re-export both Chrome PDFs, rebuild the booklet, then confirm eight A5 pages, page 7 content covering the full trim with no clipping, and page 8 retaining the six canonical links.
