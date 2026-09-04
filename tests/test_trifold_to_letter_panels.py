import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

import fitz

MODULE_PATH = Path(__file__).parents[1] / "trifold_to_letter_panels.py"
SPEC = importlib.util.spec_from_file_location("converter", MODULE_PATH)
converter = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(converter)

LINK_URIS = (
    "https://futurehax.com",
    "https://example.com/one",
    "https://example.com/two",
    "https://example.com/three",
    "https://example.com/four",
    "https://example.com/five",
)

CHROME_ROOT_LINK_URIS = (
    "https://futurehax.com/",
    "https://info.r2plays.games/",
    "https://jolly-rogenerator.app/",
    "https://jolly-rogenerator.app/characters/create?mode=random&auto=1",
    "https://www.patreon.com/c/r2plays",
    "https://discord.gg/RY28F2g4wR",
)

CANONICAL_PARROT_LINK_URIS = (
    "https://futurehax.com",
    "https://info.r2plays.games",
    "https://jolly-rogenerator.app",
    "https://jolly-rogenerator.app/characters/create?mode=random&auto=1",
    "https://www.patreon.com/c/r2plays",
    "https://discord.gg/RY28F2g4wR",
)


class ExternalUriCanonicalizationTests(unittest.TestCase):
    def test_strips_trailing_slash_for_root_path_only(self):
        self.assertEqual(
            converter.canonicalize_external_uri("https://futurehax.com/"),
            "https://futurehax.com",
        )
        self.assertEqual(
            converter.canonicalize_external_uri("https://info.r2plays.games/"),
            "https://info.r2plays.games",
        )
        self.assertEqual(
            converter.canonicalize_external_uri("https://jolly-rogenerator.app/"),
            "https://jolly-rogenerator.app",
        )

    def test_preserves_non_root_paths_queries_and_fragments(self):
        unchanged = (
            "https://example.com/one/",
            "https://example.com/?q=1",
            "https://example.com/#section",
            "https://jolly-rogenerator.app/characters/create?mode=random&auto=1",
            "https://www.patreon.com/c/r2plays",
            "https://discord.gg/RY28F2g4wR",
        )
        for uri in unchanged:
            with self.subTest(uri=uri):
                self.assertEqual(converter.canonicalize_external_uri(uri), uri)

    def test_leaves_netloc_less_values_unchanged(self):
        unchanged = (
            "/relative/path",
            "relative/path",
            "mailto:test@example.com",
            "#section",
            "file:///tmp/example.pdf",
        )
        for uri in unchanged:
            with self.subTest(uri=uri):
                self.assertEqual(converter.canonicalize_external_uri(uri), uri)

    def test_add_external_links_canonicalizes_root_urls_before_insert(self):
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            source_path = root / "source.pdf"
            output_path = root / "output.pdf"

            source = fitz.open()
            page = source.new_page(width=converter.A5.width, height=converter.A5.height)
            for index, uri in enumerate(CHROME_ROOT_LINK_URIS):
                page.insert_link(
                    {
                        "kind": fitz.LINK_URI,
                        "from": fitz.Rect(40, 100 + index * 50, 200, 130 + index * 50),
                        "uri": uri,
                    }
                )
            source.save(source_path)
            source.close()

            output = fitz.open()
            output_page = output.new_page(width=converter.A5.width, height=converter.A5.height)
            converter.add_external_links(
                fitz.open(source_path)[0],
                output_page,
                fitz.Rect(converter.A5),
                fitz.Rect(converter.A5),
            )
            output.save(output_path)
            output.close()

            result = fitz.open(output_path)
            self.assertEqual(
                [link["uri"] for link in result[0].get_links()],
                list(CANONICAL_PARROT_LINK_URIS),
            )
            result.close()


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
        with self.assertRaisesRegex(ValueError, r"A5 page"):
            converter.booklet_dest(
                fitz.Rect(0, 0, converter.A5.width + 1, converter.A5.height)
            )

    def test_centered_dest_uses_exact_fit_without_epsilon(self):
        letter = converter.LETTER
        with self.assertRaisesRegex(ValueError, "does not fit"):
            converter.centered_dest(
                fitz.Rect(0, 0, letter.width, letter.height + 1e-7),
                letter,
            )

    def test_booklet_dest_tolerates_sub_point_panel_height_drift(self):
        clip = fitz.Rect(0, 0, converter.A5.width, converter.A5.height + 1e-7)
        destination = converter.booklet_dest(clip)
        self.assertAlmostEqual(destination.x0, 0, places=3)
        self.assertAlmostEqual(destination.y0, 0, places=3)


class BookletConversionTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.source = self.root / "source.pdf"
        self.links = self.root / "links.pdf"
        self.character_page = self.root / "character.pdf"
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
        for index, uri in enumerate(LINK_URIS):
            page.insert_link(
                {
                    "kind": fitz.LINK_URI,
                    "from": fitz.Rect(40, 100 + index * 50, 200, 130 + index * 50),
                    "uri": uri,
                }
            )
        links.save(self.links)
        links.close()

        character = fitz.open()
        page = character.new_page(width=converter.A5.width, height=converter.A5.height)
        page.insert_text(fitz.Point(40, 80), "character-creation-reference", fontsize=20)
        character.save(self.character_page)
        character.close()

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
        self.assertEqual([link["uri"] for link in output[7].get_links()], list(LINK_URIS))
        output.close()

    def test_convert_booklet_canonicalizes_chrome_root_link_uris(self):
        chrome_links = self.root / "chrome-links.pdf"
        links = fitz.open()
        page = links.new_page(width=converter.A5.width, height=converter.A5.height)
        page.insert_text(fitz.Point(40, 80), "links-back-cover", fontsize=20)
        for index, uri in enumerate(CHROME_ROOT_LINK_URIS):
            page.insert_link(
                {
                    "kind": fitz.LINK_URI,
                    "from": fitz.Rect(40, 100 + index * 50, 200, 130 + index * 50),
                    "uri": uri,
                }
            )
        links.save(chrome_links)
        links.close()

        converter.convert_booklet(self.source, chrome_links, self.output)
        output = fitz.open(self.output)
        self.assertEqual(
            [link["uri"] for link in output[7].get_links()],
            list(CANONICAL_PARROT_LINK_URIS),
        )
        output.close()

    def test_convert_booklet_requires_two_source_pages(self):
        invalid = fitz.open()
        invalid.new_page(width=converter.A5.width * 3, height=converter.A5.height)
        invalid.save(self.source)
        invalid.close()
        with self.assertRaisesRegex(ValueError, "exactly two pages"):
            converter.convert_booklet(self.source, self.links, self.output)

    def test_convert_booklet_requires_one_links_page(self):
        invalid = fitz.open()
        invalid.new_page(width=converter.A5.width, height=converter.A5.height)
        invalid.new_page(width=converter.A5.width, height=converter.A5.height)
        invalid.save(self.links)
        invalid.close()
        with self.assertRaisesRegex(ValueError, "exactly one page"):
            converter.convert_booklet(self.source, self.links, self.output)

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

    def test_convert_booklet_fills_page_seven_with_inside_back_content(self):
        converter.convert_booklet(
            self.source,
            self.links,
            self.output,
            inside_back_path=self.character_page,
        )
        output = fitz.open(self.output)
        placements = [fitz.Rect(xobject[3]) for xobject in output[6].get_xobjects()]
        self.assertTrue(placements)
        for placement in placements:
            self.assertAlmostEqual(placement.width, converter.A5.width, places=1)
            self.assertAlmostEqual(placement.height, converter.A5.height, places=1)
        output.close()

    def test_convert_booklet_rejects_inside_back_page_that_is_not_a5(self):
        letter = fitz.open()
        letter.new_page(width=612, height=792)
        letter.save(self.character_page)
        letter.close()
        with self.assertRaisesRegex(ValueError, "Inside-back PDF page must be A5"):
            converter.convert_booklet(
                self.source,
                self.links,
                self.output,
                inside_back_path=self.character_page,
            )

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

    def test_convert_booklet_rejects_links_page_with_zero_external_links(self):
        no_links = self.root / "no-links.pdf"
        links = fitz.open()
        page = links.new_page(width=converter.A5.width, height=converter.A5.height)
        page.insert_text(fitz.Point(40, 80), "links-back-cover", fontsize=20)
        links.save(no_links)
        links.close()

        with self.assertRaisesRegex(ValueError, "exactly six clickable external links"):
            converter.convert_booklet(self.source, no_links, self.output)

    def test_convert_booklet_rejects_links_page_with_wrong_external_link_count(self):
        three_links = self.root / "three-links.pdf"
        links = fitz.open()
        page = links.new_page(width=converter.A5.width, height=converter.A5.height)
        for index, uri in enumerate(LINK_URIS[:3]):
            page.insert_link(
                {
                    "kind": fitz.LINK_URI,
                    "from": fitz.Rect(40, 100 + index * 50, 200, 130 + index * 50),
                    "uri": uri,
                }
            )
        links.save(three_links)
        links.close()

        with self.assertRaisesRegex(ValueError, "exactly six clickable external links"):
            converter.convert_booklet(self.source, three_links, self.output)

    def test_convert_booklet_accepts_chrome_a5_links_page_dimensions(self):
        chrome_links = self.root / "chrome-dim-links.pdf"
        links = fitz.open()
        page = links.new_page(width=420.0, height=594.96)
        page.insert_text(fitz.Point(40, 80), "links-back-cover", fontsize=20)
        for index, uri in enumerate(LINK_URIS):
            page.insert_link(
                {
                    "kind": fitz.LINK_URI,
                    "from": fitz.Rect(40, 100 + index * 50, 200, 130 + index * 50),
                    "uri": uri,
                }
            )
        links.save(chrome_links)
        links.close()

        count = converter.convert_booklet(self.source, chrome_links, self.output)
        self.assertEqual(count, 8)

    def test_convert_booklet_rejects_letter_sized_links_page(self):
        letter_links = self.root / "letter-links.pdf"
        links = fitz.open()
        page = links.new_page(width=612, height=792)
        for index, uri in enumerate(LINK_URIS):
            page.insert_link(
                {
                    "kind": fitz.LINK_URI,
                    "from": fitz.Rect(40, 100 + index * 50, 200, 130 + index * 50),
                    "uri": uri,
                }
            )
        links.save(letter_links)
        links.close()

        with self.assertRaisesRegex(
            ValueError,
            r"419\.5.*595\.3.*612\.0.*792\.0",
        ):
            converter.convert_booklet(self.source, letter_links, self.output)


class LetterConversionTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.source = self.root / "source.pdf"
        self.output = self.root / "letter-panels.pdf"
        letter = converter.LETTER

        source = fitz.open()
        for page_index in range(2):
            page = source.new_page(width=letter.width * 3, height=letter.height)
            for panel_index in range(3):
                page.insert_text(
                    fitz.Point(panel_index * letter.width + 40, 80),
                    f"face-{page_index}-panel-{panel_index}",
                    fontsize=20,
                )
        source.save(self.source)
        source.close()

    def tearDown(self):
        self.tempdir.cleanup()

    def test_convert_writes_six_letter_pages_with_footer_labels(self):
        count = converter.convert(self.source, self.output)
        self.assertEqual(count, 6)
        output = fitz.open(self.output)
        self.assertEqual(len(output), 6)
        self.assertTrue(all(page.rect.width == 612 and page.rect.height == 792 for page in output))
        expected_labels = [
            ("outside", "left", 1),
            ("outside", "center", 2),
            ("outside", "right", 3),
            ("inside", "left", 4),
            ("inside", "center", 5),
            ("inside", "right", 6),
        ]
        for index, page in enumerate(output):
            side, col, panel_num = expected_labels[index]
            text = page.get_text()
            self.assertIn(f"{side} / {col}", text)
            self.assertIn(f"panel {panel_num}", text)
        output.close()


class BookletCliTests(unittest.TestCase):
    def test_parse_args_accepts_booklet_and_links_page(self):
        args = converter.parse_args(["input.pdf", "--booklet", "--links-page", "links.pdf"])
        self.assertTrue(args.booklet)
        self.assertEqual(args.links_page, Path("links.pdf"))

    def test_default_booklet_output_path(self):
        src = Path("/tmp/my-trifold.pdf")
        self.assertEqual(
            converter.default_booklet_output_path(src),
            Path("/tmp/my-trifold - booklet.pdf"),
        )

    def test_main_booklet_requires_links_page(self):
        with tempfile.TemporaryDirectory() as tempdir:
            src = Path(tempdir) / "input.pdf"
            doc = fitz.open()
            doc.new_page()
            doc.save(src)
            doc.close()
            result = converter.main([str(src), "--booklet"])
            self.assertEqual(result, 1)

    def test_main_booklet_rejects_output_path_colliding_with_input_or_links(self):
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            src = root / "input.pdf"
            links = root / "links.pdf"
            inside_back = root / "inside.pdf"

            for path in (src, links, inside_back):
                doc = fitz.open()
                doc.new_page()
                doc.save(path)
                doc.close()

            cases = (
                ([str(src), "--booklet", "--links-page", str(links), "-o", str(src)], src),
                ([str(src), "--booklet", "--links-page", str(links), "-o", str(links)], links),
                (
                    [
                        str(src),
                        "--booklet",
                        "--links-page",
                        str(links),
                        "--inside-back-page",
                        str(inside_back),
                        "-o",
                        str(inside_back),
                    ],
                    inside_back,
                ),
            )
            for argv, collision in cases:
                with self.subTest(collision=collision.name):
                    stderr = io.StringIO()
                    with redirect_stderr(stderr):
                        result = converter.main(argv)
                    self.assertEqual(result, 1)
                    self.assertIn(
                        "output path must differ from input, links, and inside-back paths",
                        stderr.getvalue(),
                    )


if __name__ == "__main__":
    unittest.main()
