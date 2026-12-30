# BONES.OTF

[![Validate BONES](https://github.com/LuckyMonkey/bones.otf/actions/workflows/ci.yml/badge.svg)](https://github.com/LuckyMonkey/bones.otf/actions/workflows/ci.yml)
[![Deploy demo](https://github.com/LuckyMonkey/bones.otf/actions/workflows/pages.yml/badge.svg)](https://github.com/LuckyMonkey/bones.otf/actions/workflows/pages.yml)
[![License: MIT](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)
[![Font: OFL](https://img.shields.io/badge/font-OFL--1.1-gold.svg)](font/OFL.txt)

BONES.OTF is an open anatomical symbol system: 204 bones and organs, each with a stable name, a character, an SVG
drawing traced from the 1918 *Gray's Anatomy*, and a place in a font.

Write `:femur:` or `:left_kidney:`. With BONES selected the font draws it. Without BONES the text still says what
you meant. Ordinary letters are never changed. It is not Wingdings.

- **[Demo](https://luckymonkey.github.io/bones.otf/)**: a skeleton assembled from the objects.
- **[Catalog](https://luckymonkey.github.io/bones.otf/docs/)**: search all of them and copy one as a shortcode, a
  character, HTML or SVG.

## Use it on a page

Copy `dist/` next to your page.

```html
<link rel="stylesheet" href="dist/bones.css">

<p>Fracture of the <span class="bones-small" role="img" aria-label="Left femur">:left_femur:</span>.</p>
```

| Class | Drawing | File | Size |
| --- | --- | --- | --- |
| `bones-small` | bold outline, for 14 to 40 px | `BONES-Small.woff2` | 76 KB |
| `bones` | the engraving, in the color of the text | `BONES.woff2` | 595 KB |
| `bones-emoji` | the engraving over a bone tint | `BONES-Color.woff2` | 623 KB |

For large drawings add `dist/bones-regions.css` and write characters. The browser then fetches only the body regions
on the page (skull, spine, thorax, upper limb, lower limb, organs; 34 to 180 KB each):

```html
<span class="bones-regions" role="img" aria-label="Femur">&#xE00B;</span>
```

The fonts to install are `BONES.otf` or `BONES.ttf`, `BONES-Color` and `BONES-Small.ttf`. More in
[docs/using.md](docs/using.md) and [docs/accessibility.md](docs/accessibility.md).

## Use the data

`registry/bones.json` lists every object with its ID, label, aliases, region, character, shortcode, SVG paths and
UBERON number. Its `schema_version` stays 1 while fields are only added. `packages/js` holds the same data as a
JavaScript module with TypeScript types. It is not on npm yet.

```js
import { get, search, toHTML } from "bones-otf";

get("anatomy:femur").codepoint;      // "U+E00B"
toHTML("Fracture of the :femur:.");  // labelled spans, everything else escaped
```

## Identity

The object is canonical. Its ID, character and shortcode never change once published, and a test compares every build
with the published list. The characters are U+E000 to U+E0CB in the Private Use Area. They are assignments of this
project, not standard Unicode, so give them a label.

## Is it right?

The bones are tracings of public-domain plates, not redrawn. Where Gray drew one typical bone for a series (C3 to C6, T2 to T8,
L1 to L4, ribs 2 to 9) the objects share that drawing. No anatomist has reviewed the set, every object still carries
`review_required`, and several drawings are weak. They are listed in
[docs/anatomical-review.md](docs/anatomical-review.md). Do not use BONES for diagnosis.

## Build

```sh
make install   # once: a virtual environment with the pinned packages
make test      # build everything, then run the tests
make site      # only the site, in _site/
make png       # optional PNG exports, needs rsvg-convert or ImageMagick
```

Everything in `dist/`, `registry/` and `packages/js/` is generated and byte-for-byte reproducible.

- `ontology/`: the objects and their sources. Start here to add or correct one.
- `glyphs/`: SVG masters. `gray-trace/` is the traced source, `small/` the drawings for small sizes.
- `sources/`: the plate scans, their origin and the crop of every object.
- `registry/`, `dist/`, `packages/js/`: the generated tables, fonts and module.
- `docs/`: the catalog page and the guides.

What comes next is in [ROADMAP.md](ROADMAP.md).

## Licences

Code, metadata and documentation are MIT. Fonts are OFL-1.1 and contain DejaVu Sans letters under their own licence.
See [docs/licensing.md](docs/licensing.md).
