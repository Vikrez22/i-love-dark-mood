# i ❤️ dark mood

Convert PDFs to dark mode — without destroying the text layer.

Most dark mode PDF tools work by rasterizing each page into an image, inverting the colors, and stitching it back into a PDF. This means your text becomes unselectable, unsearchable, and the file size explodes 5–20×.

i ❤️ dark mood works at the **PDF content stream level** using PyMuPDF. It rewrites color operators directly in the page's instruction stream — so text stays as real text, images stay untouched, and the output file is comparable in size to the input.

---

## Features

- ✦ Text stays **selectable and searchable** in the output PDF
- ✦ Images and photos render **naturally** — not color-inverted
- ✦ **5 themes** — Midnight, Warm Dark, Sepia, Terminal, Slate
- ✦ Runs **100% locally** — your files never leave your machine
- ✦ Works even if you switch tabs mid-conversion (server-side processing)
- ✦ Clean drag-and-drop web interface

---

## Requirements

- Python 3.10 or higher

---

## Install

```bash
git clone https://github.com/yourusername/i-love-dark-mood.git
cd i-love-dark-mood
pip install -r requirements.txt
```

---

## Run

```bash
python main.py
```

A browser window opens automatically at `http://127.0.0.1:7412`.

To use a different port:

```bash
python main.py --port 8080
```

---

## How It Works

Standard dark-mode PDF tools:
1. Render each page as a raster image
2. Invert pixel colors
3. Embed the images into a new PDF → **text layer gone, file size explodes**

i ❤️ dark mood:
1. Opens the PDF with PyMuPDF
2. For each page, **prepends a dark background rectangle** to the content stream
3. **Walks the content stream tokens** and replaces color operators (`rg`, `RG`, `g`, `G`, `k`, `K`) — mapping light colors to the theme's text color
4. Image XObjects (`Do` operators) are **left completely untouched**
5. Saves with `garbage=4, deflate=True` for efficient output

The text layer is never touched — only its color instructions are rewritten.

---

## Limitations

- **Scanned / image-only PDFs**: Pages with no selectable text (fully scanned documents) get a dark background added, but the image content is not recolored — it renders as-is on the dark background. This is a known v1 limitation.
- **Password-protected PDFs**: Not supported. Remove the password first using your PDF reader.
- **Complex color spaces**: Some PDFs using ICC color profiles or special spot colors may not be fully recolored. Standard RGB/CMYK/grayscale are fully handled.

---

## License

MIT
# i-love-dark-mood
