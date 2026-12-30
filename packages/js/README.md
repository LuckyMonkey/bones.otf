# bones-otf

Names, shortcodes, characters and drawings of [BONES.OTF](https://github.com/LuckyMonkey/bones.otf), as data and a few small functions. No dependencies. The fonts and SVG files are not in this package.

```js
import { get, search, resolveShortcode, toHTML } from "bones-otf";      // or require("bones-otf")

get("anatomy:femur").shortcode;          // ":femur:"
resolveShortcode(":femur:").codepoint;
toHTML("Text with a :femur:.");   // labelled spans for the font, everything else escaped
```

The code is MIT. The fonts are OFL-1.1.
