# Parrot Borg Booklet PDF Design

## Goal

Convert the original Parrot Borg trifold into a sequential A5 PDF that Adobe Acrobat can print as a booklet while preserving each panel at its native size.

## Output

Create an eight-page PDF using native A5 portrait pages:

1. Parrot Borg cover artwork
2. Introduction, running the adventure, and parrot creation
3. Cast, bestiary, and random encounters
4. Locations 1 through 7
5. Island map
6. Locations 8 through 14
7. Parrot Borg character-creation reference page
8. Parrot Borg FutureHax links page as the outside back cover

The output remains in normal reading order. Adobe Acrobat performs booklet imposition at print time.

## Content handling

- Reuse the six source panels as PDF content, not raster images.
- Place each A5 panel at 100 percent scale on an A5 page.
- Remove the diagnostic footer labels from the booklet output.
- Use the Parrot Borg-themed links design with the same six destinations as the Pirate Borg player-guide insert.
- Preserve six clickable PDF link annotations.
- Keep QR symbols sharp enough to scan from both the PDF and a printed booklet.

## Implementation

Extend the existing PyMuPDF converter with a booklet mode that:

1. Clips the six panels from the original two-page trifold.
2. Reorders them from source-flat order into reading order.
3. Writes the six A5 adventure pages.
4. Imports the Parrot Borg character-creation reference, exported at A5, as page 7.
5. Imports or renders the links page at A5 size.
6. Recreates the six external link annotations on the final page.

The existing US Letter panel conversion remains unchanged.

## Validation

- Automated tests cover panel geometry, reading order, page dimensions, character-page placement and A5 sizing, and invalid inputs.
- The generated PDF has exactly eight pages, each 419.528 by 595.276 points.
- Page 8 has six external links with the expected URLs.
- Rendered thumbnails confirm the cover, content sequence, character page, and back cover.
- QR detection confirms all six codes decode.
- Acrobat print settings are documented as Booklet, Both sides, and Left binding. A4 paper preserves 100 percent size; US Letter uses Acrobat's fit setting at approximately 94 percent.

## Files

- Source trifold: `/Users/marvin/Workspace/pborg-pdfs/PARROT BORG.pdf` (1st Printing)
- Existing panel output: `/Users/marvin/Workspace/pborg-pdfs/PARROT BORG - letter panels.pdf`
- Converter project: `/Users/marvin/Workspace/trifold-to-letter-panels`
- Links source: `/System/Volumes/Data/mount/Public/ttrpg/Pirate Borg/FutureHax Pirate Links Insert.pdf`
- Generated booklet: `/Users/marvin/Workspace/pborg-pdfs/PARROT BORG - booklet.pdf`

## Source edition updates

The 1st Printing release keeps the same two-page flat geometry (1258.58 by 595.276 points) and the same
panel arrangement, so `PARROT_BOOKLET_ORDER` and the A5 clip geometry need no changes. Rebuilding the
booklet against a new edition is a re-run of the export and convert commands, not a code change.

The 1st Printing revised adventure copy throughout, replaced the `Patreon Alpha` printing line with
`1st Printing, Formax Printing Solutions`, changed the product code to `LMTHRN042`, and added an ISBN
and barcode to the cover. The `Making a Parrot` tables were unchanged, so the character-creation
insert needed no content edits.
