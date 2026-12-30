# Using BONES.OTF

## Shortcodes and characters

A shortcode is the safe choice: `:left_femur:` stays readable without the font. A character is one private code point,
such as U+E00B. It takes less room, but means nothing without the font or a label.

Shortcodes are lower case with both colons. `:Femur:`, `: femur:` and `:femur` stay text.

## On a web page

Copy `dist/` next to your page and link `dist/bones.css`. Use the small drawing up to about 40 px, and the engraving
above that.

```html
<link rel="stylesheet" href="dist/bones.css">

<span class="bones-small" role="img" aria-label="Heart">:heart:</span>
<span class="bones-emoji" role="img" aria-label="Heart" style="font-size: 200px">&#xE012;</span>
```

The line fonts take the color of the text. The color font keeps its own dark ink, so put it on a light surface.

`dist/bones-regions.css` splits the large drawings by body region. It works with characters only: the letters of a
shortcode are in every file, so a shortcode cannot tell the browser which one to fetch.

```html
<link rel="stylesheet" href="dist/bones-regions.css">

<span class="bones-regions" role="img" aria-label="Femur">&#xE00B;</span>
<span class="bones-regions-line" role="img" aria-label="Femur">&#xE00B;</span>
```

## In a document

Install `BONES-Small.ttf` for text sizes, or `BONES.otf` for figures. Choose it for the words and type the shortcode.
Standard ligatures must be on; some word processors keep them off until you change the advanced font settings. If the
program does not support ligatures, paste the character from the catalog. The color font needs a program that draws
color fonts.

## In an application

An application can keep the ID, such as `anatomy:femur`, and ask the registry for the label, character or SVG when it
draws. This suits health records and teaching pages: a body map can mark `anatomy:left_radius`, show the small glyph in
a list, and use the SVG in a figure, all from one name. Copy the files into the application instead of linking to the
demo site, so that the page makes no outside request. The set is human anatomy, so a veterinary atlas should use it only
for a structure that has the same name, and say so. BONES knows nothing about a person: which bone is marked, and why,
stays in the application.

```js
import { get, resolveShortcode, toHTML } from "bones-otf";

get("anatomy:femur");                 // the whole record
resolveShortcode(":heart:").label;    // "Heart"
toHTML("Fracture of the :femur:.");   // labelled spans, everything else escaped
```

The same records are in `registry/bones.json` for any other language.

## SVG files

`glyphs/mono` is ink only, `glyphs/color` has the bone tint, `glyphs/small` is the bold drawing. The masters keep every
line of the engraving and can reach several hundred kilobytes. The site and its "Copy SVG" button use simplified copies.
