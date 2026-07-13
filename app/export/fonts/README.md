# Arabic font required for PDF export

`reportlab` (the PDF library used by `pdf_builder.py`) ships with **no
Arabic-capable font**. Without a real Arabic TTF file here, any Arabic
text in the generated PDF will render as empty boxes/missing glyphs -
not just "look wrong", but literally unreadable.

## What to do

Download a free, open-license Arabic font and place it here as:

```
app/export/fonts/NotoNaskhArabic-Regular.ttf
```

Recommended (both are free/open-license, designed for body text, and
commonly used for exactly this purpose):
- **Noto Naskh Arabic** — https://fonts.google.com/noto/specimen/Noto+Naskh+Arabic
- **Amiri** — https://github.com/alif-type/amiri/releases

If you use a different filename or font, update `ARABIC_FONT_PATH` /
`ARABIC_FONT_NAME` at the top of `app/export/pdf_builder.py` to match.

## Why this couldn't be done automatically

The sandbox this project was built in has no internet access, so no
font file could be downloaded and bundled here. The reshaping/bidi
*code* (`app/export/pdf_builder.py::_shape_arabic`) is already written
and correct - it just needs a real font file to actually draw the
(correctly shaped and ordered) Arabic glyphs. Until this file exists,
`pdf_builder.py` falls back to a Latin-only font for Arabic PDFs and
prints a warning - it does not silently produce a broken file without
telling you.
