# Accessibility

A screen reader cannot know what a private character means. Always give a symbol a label.

```html
<span class="bones-small" role="img" aria-label="Femur">:femur:</span>
<span class="bones-emoji" role="img" aria-label="Left kidney">&#xE01C;</span>
```

If the word is already beside the symbol, hide the symbol instead, so that it is not read twice:

```html
<span class="bones-small" aria-hidden="true">:femur:</span> Femur
```

- Prefer shortcodes. They stay readable when the font does not load.
- Do not use color alone to tell structures apart. The line fonts and the label must carry the meaning.
- Use `bones-small` below 40 px. The engraving is not legible there.
- Left and right bones are mirror images, or the same drawing. Say the side in the label.
