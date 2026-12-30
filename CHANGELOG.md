# Changelog

## Unreleased

Not a release yet. Every ID, character and shortcode that the public site has served is unchanged.

### New

- **BONES Small**, a third font for 14 to 40 px: bold outlines with solid shadows, derived from the same tracings
  (`glyphs/small/`). The engraving turns to grey noise at text size.
- **Web fonts by body region** (`dist/bones-regions.css`): a page fetches only the regions it shows.
- **A new catalog page**: search, filter by region, open an object, and copy it as shortcode, character, HTML or SVG.
  It works by keyboard, on a phone and in the dark, and loads no pictures until an object is opened.
- `registry/bones.json`, a versioned registry in one file, and `toHTML()` in the JavaScript package.
- `ROADMAP.md`, and a list of the drawings that need an expert.

### Changed

- **The web fonts are far smaller.** `BONES.woff2` went from 4,121 KB to 595 KB and `BONES-Color.woff2` from 8,546 KB
  to 623 KB. Mirrored and repeated bones share one outline, curves are refitted, and the files are really compressed.
  The installed fonts keep every line of the engraving.
- **The color font uses COLR version 0.** It only ever had flat fills, and more programs draw version 0.
- **Symbols are centred on the line of text**, and no longer rise above it.
- The JavaScript package works with both `import` and `require`, and says what it contains.
- The site uses simplified SVGs. The demo page no longer repeats the registry.
- PNG export is now `make png`. Nothing in the build used the pictures.

### Fixed

- **Color layers were drawn out of place.** Every symbol had a left bearing of 0 instead of its real edge, so many
  programs pushed the drawing, and each color layer by its own amount, to the left.
- **`BONES.woff2` and `BONES-Color.woff2` were uncompressed TrueType files** with the wrong name.
- **Tracings that showed more or less than their bone**: all 56 finger and toe bones, T1, T9 to T12, the coccyx, scapula,
  humerus, radius, ulna, hyoid and sternum, and some metacarpals and metatarsals. They had neighbours, leader lines or
  missing edges.
- Bone tint that had spilled into a corner of the skull, lumbar vertebrae, sacrum and metatarsals.
- The PostScript name of the color font contained a space, and the fonts had no unique ID, licence text or address.
- The `.otf` letters all had the width of a full symbol.
- The heart is U+E012; the guide said U+E010. The catalog's link to the demo led to a missing page.
- The ribs on the demo skeleton curved away from the spine and stood apart from it, and the bones did not meet. Every
  bone is now placed by the bounds of its ink, so the 24 ribs join the spine and the arms and legs join at the joints.
  The separate mandible, sacrum and coccyx are gone from the picture: the skull and pelvis drawings already hold them.
- Arm and leg bones on the demo skeleton were far too short. The heads of the femur and humerus pointed outwards, the fibula was on the inner side of
  the tibia, and the shortcode sample was not shaped.
- `font/OFL.txt` was a summary. It is now the licence.

### Earlier in this version

- **Every bone is now its own Gray's Anatomy figure.** 186 bone glyphs are traced from the figure Gray drew of
  that bone (sources/gray-plates/figures.yaml): each cranial and facial bone, atlas, axis, C7, T1 and T9-T12, the
  typical vertebrae, sacrum, coccyx, the first, central and 10th-12th ribs, each carpal, metacarpal, tarsal and
  metatarsal, and each phalanx cut from the hand and foot plates. The 0.1 traces shared one crop between many
  objects (every phalanx was the same hand plate). Left/right pairs use the side Gray drew and mirror the other.
- New tracer (scripts/trace_gray_figures.py): Gray's red attachment lines removed, label letters removed
  (Tesseract word boxes; only ink wholly inside a word goes), leader lines dropped by the bone mask, the engraving
  kept line for line as potrace Bezier outlines. Mono glyphs are Gray's ink alone; color glyphs add a paper
  silhouette under it. The font is a vector source for graphics pipelines, so glyphs carry hundreds to thousands
  of contours (dense plates are held under TrueType's point limit by a per-figure budget).
- Fonts: the .otf keeps Gray's cubic curves (CFF); the .ttf and web fonts are quadratic TrueType. Every font file
  now passes the browser sanitizer (OTS) - cubic glyf outlines had been rejected by browsers.
- Demo: the x-ray skeleton glows Gray's ink (mono glyphs), each rib in its own slot, hands and feet as whole
  traced plates (Figs. 220 and 268).
- Organs keep their 0.1 traces for now.

- Added public-repository release plumbing: reproducible CI, GitHub Pages
  deployment, a trimmed deployable site artifact, README badges, issue templates,
  security policy, citation metadata, and emoji-forward usage documentation.
- Made the Makefile use the checked-in virtualenv when present and fall back to
  `python3` on clean CI runners.
- Made PNG export select `rsvg-convert`, ImageMagick `magick`, or `convert` with
  a clear dependency error; CI installs the SVG rasterizers explicitly.
- Updated the demo skeleton assembly without changing its x-ray frame or splayed layout:
  added the 24-rib cage, individually placed C1–L5 vertebral levels, mandible,
  sacrum/coccyx, hand anchors, and foot anchors, with an expanded object index.
- Expanded the skeletal ontology from 17 to 186 bone objects: named cranial and
  facial bones, C1–C7, T1–T12, L1–L5, sacrum, coccyx, numbered ribs, carpals,
  metacarpals, hand phalanges, tarsals, metatarsals, and foot phalanges.
- Added 15 Gray-derived trace families for the new small-bone and vertebral
  masters, with append-only PUA assignments through U+E0CB and explicit shared
  glyph-base declarations for repeated structures.
- Replaced the initial symbolic bone silhouettes with deterministic, source-derived
  Gray's Anatomy plate trace masters for the representative bone set, including
  separate radius/ulna and tibia/fibula crops, preserved engraved detail, and
  restrained red plate accents in color output.
- Extended the same source-derived vector treatment to the representative organ
  and tissue set: brain, heart, lungs, liver, gallbladder, pancreas, spleen,
  stomach, intestines, kidneys, bladder, thyroid, esophagus, trachea, and skin.
- Added public-domain plate provenance, raw source scans, crop manifest, and the
  optional OpenCV trace step under `sources/gray-plates/`.
- Added explicit anatomy grouping nodes and review flags to the canonical ontology.
- Hardened append-only PUA validation against moved or deleted released objects.
- Preserved mono glyph detail with body/detail roles and knockout contours.
- Added UBERON-aware search, compact reproducible webfonts, real CFF `.otf` output,
  GitHub Pages-local assets, and parallel PNG export.

## 0.1.0 - 2026-09-29

- Initial vertical slice: 35 canonical human anatomy objects across bones and organs.
- Stable PUA registry, colon-delimited ligatures, monochrome and COLRv1 color fonts.
- Deterministic SVG, PNG, font, WOFF2, metadata package, and specimen-site build.
- Ontology provenance, accessibility guidance, shaping tests, and validation scripts.
