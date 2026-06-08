import re
import fitz
from .themes import THEMES


def _brightness(r: float, g: float, b: float) -> float:
    """Perceived brightness using standard luminance formula. Input/output 0–1."""
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _callout_color(theme: dict) -> tuple:
    """A subtle dark surface for pale highlights and callout boxes."""
    br, bg, bb = theme["bg"]
    tr, tg, tb = theme["text"]
    return (
        (br * 0.82) + (tr * 0.18),
        (bg * 0.82) + (tg * 0.18),
        (bb * 0.82) + (tb * 0.18),
    )


def _map_color(r: float, g: float, b: float, theme: dict) -> tuple:
    """
    Map an original color to a dark-mode equivalent.
    - Near-white fills usually represent page backgrounds → theme background
    - Pale gray fills usually represent highlights/callouts → dark callout
    - Dark and mid-range colors usually represent text / line art → theme text
    - Saturated bright colors keep a little of their source character
    """
    lum = _brightness(r, g, b)
    known_colors = (theme["bg"], theme["text"], _callout_color(theme))
    for kr, kg, kb in known_colors:
        if max(abs(r - kr), abs(g - kg), abs(b - kb)) < 0.015:
            return (kr, kg, kb)

    if lum > 0.92:
        return theme["bg"]

    tr, tg, tb = theme["text"]
    if lum <= 0.65:
        return theme["text"]

    spread = max(r, g, b) - min(r, g, b)
    if spread < 0.08:
        return _callout_color(theme)

    # Preserve a hint of saturated bright colors while ensuring contrast.
    return (
        (r * 0.25) + (tr * 0.75),
        (g * 0.25) + (tg * 0.75),
        (b * 0.25) + (tb * 0.75),
    )


def _recolor_stream(content: str, theme: dict) -> str:
    """
    Parse a PDF content stream and replace color operators with dark-mode equivalents.
    Handles: rg/RG (RGB fill/stroke), g/G (gray fill/stroke), k/K (CMYK fill/stroke).
    Leaves image XObject invocations (Do) untouched.
    """

    # --- RGB fill: r g b rg ---
    def replace_rg(m):
        r, g, b = float(m.group(1)), float(m.group(2)), float(m.group(3))
        nr, ng, nb = _map_color(r, g, b, theme)
        return f"{nr:.4f} {ng:.4f} {nb:.4f} rg"

    # --- RGB stroke: r g b RG ---
    def replace_RG(m):
        r, g, b = float(m.group(1)), float(m.group(2)), float(m.group(3))
        nr, ng, nb = _map_color(r, g, b, theme)
        return f"{nr:.4f} {ng:.4f} {nb:.4f} RG"

    # --- Gray fill: g g_op ---
    def replace_g(m):
        gray = float(m.group(1))
        nr, ng, nb = _map_color(gray, gray, gray, theme)
        # Convert back to gray if still achromatic, else use RGB
        if abs(nr - ng) < 0.01 and abs(ng - nb) < 0.01:
            return f"{nr:.4f} g"
        return f"{nr:.4f} {ng:.4f} {nb:.4f} rg"

    # --- Gray stroke: g G_op ---
    def replace_G(m):
        gray = float(m.group(1))
        nr, ng, nb = _map_color(gray, gray, gray, theme)
        if abs(nr - ng) < 0.01 and abs(ng - nb) < 0.01:
            return f"{nr:.4f} G"
        return f"{nr:.4f} {ng:.4f} {nb:.4f} RG"

    # --- Generic RGB fill: r g b sc/scn ---
    def replace_sc(m):
        r, g, b = float(m.group(1)), float(m.group(2)), float(m.group(3))
        nr, ng, nb = _map_color(r, g, b, theme)
        return f"{nr:.4f} {ng:.4f} {nb:.4f} rg"

    # --- Generic RGB stroke: r g b SC/SCN ---
    def replace_SC(m):
        r, g, b = float(m.group(1)), float(m.group(2)), float(m.group(3))
        nr, ng, nb = _map_color(r, g, b, theme)
        return f"{nr:.4f} {ng:.4f} {nb:.4f} RG"

    # --- CMYK fill: c m y k k_op ---
    def replace_k(m):
        c, mg, y, k = float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4))
        # Convert CMYK to RGB
        r = (1 - c) * (1 - k)
        g = (1 - mg) * (1 - k)
        b = (1 - y) * (1 - k)
        nr, ng, nb = _map_color(r, g, b, theme)
        # Emit as RGB since we've remapped
        return f"{nr:.4f} {ng:.4f} {nb:.4f} rg"

    # --- CMYK stroke: c m y k K_op ---
    def replace_K(m):
        c, mg, y, k = float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4))
        r = (1 - c) * (1 - k)
        g = (1 - mg) * (1 - k)
        b = (1 - y) * (1 - k)
        nr, ng, nb = _map_color(r, g, b, theme)
        return f"{nr:.4f} {ng:.4f} {nb:.4f} RG"

    num = r"(-?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)"
    sp = r"\s+"

    content = re.sub(rf"{num}{sp}{num}{sp}{num}{sp}rg", replace_rg, content)
    content = re.sub(rf"{num}{sp}{num}{sp}{num}{sp}RG", replace_RG, content)
    content = re.sub(rf"{num}{sp}g(?=\s|$)", replace_g, content)
    content = re.sub(rf"{num}{sp}G(?=\s|$)", replace_G, content)
    content = re.sub(rf"{num}{sp}{num}{sp}{num}{sp}scn?(?=\s|$)", replace_sc, content)
    content = re.sub(rf"{num}{sp}{num}{sp}{num}{sp}SCN?(?=\s|$)", replace_SC, content)
    content = re.sub(rf"{num}{sp}{num}{sp}{num}{sp}{num}{sp}k(?=\s|$)", replace_k, content)
    content = re.sub(rf"{num}{sp}{num}{sp}{num}{sp}{num}{sp}K(?=\s|$)", replace_K, content)

    return content


def _add_dark_background(page: fitz.Page, theme: dict) -> None:
    """
    Prepend a filled dark rectangle as an underlay to the page content.
    Writes combined bytes to the first existing content xref so the
    background draws before all original page content.
    """
    r, g, b = theme["bg"]
    rect = page.rect
    bg_bytes = (
        f"q "
        f"{r:.4f} {g:.4f} {b:.4f} rg "
        f"0 0 {rect.width:.2f} {rect.height:.2f} re f "
        f"Q\n"
    ).encode("latin-1")

    doc = page.parent
    xrefs = page.get_contents()

    if not xrefs:
        # Page has no content stream yet — create one
        new_xref = doc.get_new_xref()
        doc.update_object(new_xref, "<<>>")
        doc.update_stream(new_xref, bg_bytes)
        page.set_contents(new_xref)
        return

    # Merge all content streams into xrefs[0] with bg prepended
    combined = bg_bytes
    for xref in xrefs:
        combined += doc.xref_stream(xref)
    doc.update_stream(xrefs[0], combined)

    # If there were multiple xrefs, consolidate to just the first
    if len(xrefs) > 1:
        page.set_contents(xrefs[0])


def _is_image_only_page(page: fitz.Page) -> bool:
    """Returns True if page has no selectable text (likely a scanned/image page)."""
    return page.get_text("text").strip() == ""


def _recolor_xref_stream(doc: fitz.Document, xref: int, theme: dict, processed_xrefs: set[int]) -> None:
    if xref in processed_xrefs:
        return
    processed_xrefs.add(xref)

    try:
        raw = doc.xref_stream(xref)
    except Exception:
        return
    if not raw:
        return

    try:
        content = raw.decode("latin-1")
    except Exception:
        content = raw.decode("utf-8", errors="replace")

    recolored = _recolor_stream(content, theme)
    if recolored != content:
        doc.update_stream(xref, recolored.encode("latin-1", errors="replace"))


def _recolor_page_forms(page: fitz.Page, theme: dict, processed_xrefs: set[int]) -> None:
    doc = page.parent
    for item in page.get_xobjects():
        xref = item[0]
        try:
            obj = doc.xref_object(xref, compressed=False)
        except Exception:
            continue
        if "/Subtype /Form" not in obj:
            continue
        _recolor_xref_stream(doc, xref, theme, processed_xrefs)


def _process_page(page: fitz.Page, theme: dict, processed_xrefs: set[int]) -> None:
    """Apply dark mode to a single page, preserving text layer."""
    # Recolor the original streams before adding our own background. This keeps
    # the inserted dark page fill from being remapped as if it were document text.
    if not _is_image_only_page(page):
        doc = page.parent
        for xref in page.get_contents():
            _recolor_xref_stream(doc, xref, theme, processed_xrefs)
        _recolor_page_forms(page, theme, processed_xrefs)

    # Image-only pages skip recoloring; images render naturally above the fill.
    _add_dark_background(page, theme)


def convert_pdf(
    input_path: str,
    output_path: str,
    theme_key: str,
    progress_callback,
) -> None:
    """
    Main conversion entry point.
    progress_callback(current_page: int, total_pages: int) called after each page.
    Raises fitz.FileDataError or fitz.PasswordError on bad input.
    """
    theme = THEMES[theme_key]
    doc = fitz.open(input_path)

    if doc.needs_pass:
        doc.close()
        raise fitz.PasswordError("PDF is password-protected")

    total = len(doc)
    processed_xrefs: set[int] = set()

    for page_num in range(total):
        page = doc[page_num]
        _process_page(page, theme, processed_xrefs)
        progress_callback(page_num + 1, total)

    doc.save(output_path, garbage=4, deflate=True)
    doc.close()
