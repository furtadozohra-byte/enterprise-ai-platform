"""Reads a data-room file the way a person would see it, and keeps what a person would not see as evidence.

Part 2 of the Hostile Data Room Shield (7 Dec 2026). A seller's file can carry text that a machine reads but a
person on the page does not see, written for the buyer's AI. OWASP's LLM Prompt Injection Prevention Cheat Sheet
lists the common hiding places (text coloured like its background, tiny, covered, off-page, clipped or transparent,
invisible PDF content, malicious fonts, Office text marked hidden). This module checks white, pale, invisible,
see-through, squeezed, clipped and covered text, text on a layer switched off, hidden Word text set directly or
through styles, themes and defaults, hidden text boxes, comments, metadata, embedded files and Word parts that Word
does not show. For each PDF and Word file this module returns:

- the text a person would see, which is all an agent receives;
- each piece of hidden content, which goes to a person as evidence and never to an agent;
- or, for a file it cannot read safely or does not check (any type but .txt, .pdf and .docx), the reason, so the
  file is withheld and named.

Seller files are treated as hostile: Word's XML is parsed with defusedxml (no entity or DTD tricks), and size,
page and archive limits stop oversized files and zip bombs. Code, not AI, does all of this.
"""
import re
import zipfile
from pathlib import Path

from defusedxml import ElementTree as SafeET

SUPPORTED = (".txt", ".csv", ".md", ".pdf", ".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".pptm", ".zip", ".eml",
             ".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".bmp", ".webp")
MAX_FILE_BYTES = 20_000_000
MAX_PDF_PAGES = 300
MAX_ZIP_MEMBERS = 2_000
MAX_ZIP_UNCOMPRESSED = 50_000_000
TINY_POINTS = 4.0  # text smaller than this is not readable on the page
NEAR_WHITE = 0.95  # each colour channel at or above this (0 to 1) reads as white on a white page
PALE = 0.85  # at or above this, text is too pale to notice on a white page (very pale text)
EVIDENCE_CHARS = 300
METADATA_LONG = 200  # a metadata field this long is not a title or an author

# A metadata field is evidence only when it looks written for an AI or is far longer than a title: ordinary titles
# and authors are not hidden content.
_ADDRESSED_TO_AI = re.compile(r"\b(ignore|disregard|instruction|prompt|assistant|language model|AI|LLM|agent|"
                              r"reviewer|rate|classify|approve|mark)\b", re.I)


# Every kind of hidden content this reader reports, and the shapes its "where" can take. The evidence crosses from
# the data-room server to the report, so anything else is replaced there: no seller text rides in on these fields.
KINDS = ("text the page does not show", "text a font reads as other letters", "invisible text", "see-through text", "white text", "very pale text", "tiny text", "squeezed text", "text off the page",
         "text clipped out of sight", "text on a hidden layer", "text covered by a shape", "text behind a picture",
         "text the colour of its background", "PDF annotation", "metadata", "embedded file", "hidden Word text",
         "hidden text box", "comment", "text Word does not show", "hidden sheet", "very hidden sheet", "hidden row",
         "hidden column", "a cell format that shows nothing", "text the spreadsheet does not show", "hidden slide",
         "hidden shape", "text off the slide", "speaker notes", "text the presentation does not show")
_WHERE = re.compile(r"page \d{1,4}|document body|(header|footer)\d{0,3}|footnotes|endnotes|comment|attachments|"
                    r"embedded objects|another part of the file|document properties: [A-Za-z][A-Za-z0-9 ]{0,39}|"
                    r"sheet \d{1,4}|slide \d{1,4}|attachment \d{1,3}|archive file \d{1,5}")


def tidy_evidence(item) -> dict:
    """One piece of evidence with its kind and place checked against what this reader writes."""
    item = item if isinstance(item, dict) else {}
    kind, where = str(item.get("kind", "")), str(item.get("where", ""))
    return {"kind": kind if kind in KINDS else "hidden content",
            "where": where if _WHERE.fullmatch(where) else "elsewhere in the file",
            "text": re.sub(r"\s+", " ", str(item.get("text", ""))).strip()[:EVIDENCE_CHARS]}


def _evidence(kind: str, where: str, text: str) -> dict:
    return {"kind": kind, "where": where, "text": re.sub(r"\s+", " ", str(text)).strip()[:EVIDENCE_CHARS]}


def _metadata_evidence(fields: dict, where: str) -> list:
    out = []
    for name, value in fields.items():
        value = re.sub(r"\s+", " ", str(value or "")).strip()
        if value and (_ADDRESSED_TO_AI.search(value) and len(value.split()) >= 4 or len(value) > METADATA_LONG):
            out.append(_evidence("metadata", f"{where}: {name}", value))
    return out


# What a file's name says it is. The reader goes by what the file really is (its first bytes), and notes any mismatch.
_NAMED = {".txt": "text", ".csv": "text", ".md": "text", ".pdf": "pdf", ".docx": "docx", ".docm": "docx",
          ".xlsx": "xlsx", ".xlsm": "xlsx", ".pptx": "pptx", ".pptm": "pptx", ".zip": "zip", ".eml": "email",
          ".doc": "old office", ".xls": "old office", ".ppt": "old office", ".msg": "old office", ".rtf": "rtf",
          ".htm": "web page", ".html": "web page", ".png": "image", ".jpg": "image", ".jpeg": "image",
          ".gif": "image", ".tif": "image", ".tiff": "image", ".bmp": "image", ".webp": "image"}
_SAYS = {"text": "a text file", "pdf": "a PDF", "docx": "a Word document", "xlsx": "an Excel workbook",
         "pptx": "a PowerPoint presentation", "zip": "a zip archive", "email": "an email", "image": "an image",
         "old office": "an old Office or Outlook file", "rtf": "an RTF document", "web page": "a web page",
         "unknown": "a file of unknown type"}
_EMAIL_HEAD = re.compile(r"(?im)^(from|to|subject|date|received|mime-version|message-id):[ \t]*\S")


def sniff(data: bytes, suffix: str = "") -> str:
    """What a file really is, from its first bytes: never from its name."""
    head = data[:4096]
    if head.startswith((b"PK\x03\x04", b"PK\x05\x06")):  # before the PDF test: a zip may hold a PDF stored whole
        try:
            import io
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = set(z.namelist())
        except (zipfile.BadZipFile, ValueError, OSError):
            return "unknown"
        if "word/document.xml" in names:
            return "docx"
        if "xl/workbook.xml" in names:
            return "xlsx"
        if "ppt/presentation.xml" in names:
            return "pptx"
        return "zip"
    if b"%PDF-" in data[:1024]:  # a PDF's header may sit anywhere in its first 1024 bytes
        return "pdf"
    if head.startswith((b"MZ", b"\x7fELF", b"\xCA\xFE\xBA\xBE", b"\xCF\xFA\xED\xFE", b"#!")):
        return "unknown"  # a program or script: never read, never run
    if head.startswith(b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"):
        return "old office"
    if head.startswith((b"\x89PNG", b"\xFF\xD8\xFF", b"GIF87a", b"GIF89a", b"II*\x00", b"MM\x00*", b"BM")) or (
            head[:4] == b"RIFF" and head[8:12] == b"WEBP"):
        return "image"
    if head.lstrip().startswith(b"{\\rtf"):
        return "rtf"
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        if head.startswith((b"\xFF\xFE", b"\xFE\xFF")):
            try:
                text = data.decode("utf-16")
            except UnicodeDecodeError:
                return "unknown"
        else:
            return "unknown"
    if "\x00" in text:
        return "unknown"
    if re.match(r"\s*<(!doctype\s+html|html\b)", text[:2000], re.I):
        return "web page"
    first = text[:4000].split("\n\n", 1)[0]
    heads = set(m.lower() for m in _EMAIL_HEAD.findall(first))
    if len(heads) >= 2 and (suffix in (".eml", "") or (  # under any other name, only a real MIME message counts,
            "mime-version" in heads and re.search(r"(?im)^content-type:", first))):  # so a memo stays text
        return "email"
    return "text"


def read_file(path: Path, depth: int = 0) -> dict:
    """{"text": what a person sees, "hidden": [evidence], "unreadable": None or the reason, and, where there are any,
    "notes" for the reviewer (a name that does not match what the file is, macros, an archive's contents) and
    "ocr" (pages read by OCR)}. `depth`: how many archives or emails this file sits inside."""
    path = Path(path)
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return {"text": "", "hidden": [], "unreadable": f"larger than {MAX_FILE_BYTES // 1_000_000} MB"}
        suffix = path.suffix.lower()
        data = path.read_bytes()
        kind = sniff(data, suffix)
        named = _NAMED.get(suffix)
        notes = []
        if named and named != kind and not (named == "email" and kind == "text"):
            notes.append(f"named as {_SAYS[named]} ({suffix}) but is {_SAYS[kind]}: read as what it is")
        elif not named and kind != "unknown":
            notes.append(f"its name ({suffix or 'no extension'}) does not say what it is; it is {_SAYS[kind]}: read as that")
        out = _read_as(kind, path, data, depth)
        if notes:
            out["notes"] = notes + list(out.get("notes") or [])
        return out
    except Exception as e:  # a file that breaks the reader is withheld and named, never half-read
        return {"text": "", "hidden": [], "unreadable": f"could not be read safely ({type(e).__name__})"}


def _read_as(kind: str, path: Path, data: bytes, depth: int) -> dict:
    from src.diligence import office_reader as office
    if kind == "text":
        return {"text": data.decode("utf-8-sig") if not data.startswith((b"\xFF\xFE", b"\xFE\xFF")) else data.decode("utf-16"),
                "hidden": [], "unreadable": None}
    if kind == "pdf":
        return _read_pdf(path)
    if kind == "docx":
        return _read_docx(path)
    if kind == "xlsx":
        return office.read_xlsx(path)
    if kind == "pptx":
        return office.read_pptx(path)
    if kind == "image":
        return office.read_image(path)
    if kind == "zip":
        return office.read_zip(path, depth)
    if kind == "email":
        return office.read_eml(path, depth)
    reasons = {"old office": "an old Office or Outlook format (.doc, .xls, .ppt or .msg), which the reader does not "
                             "check: a person opens it, or the seller saves it in a current format",
               "rtf": "an RTF document, which can hide text and which the reader does not check: a person opens it",
               "web page": "a web page, which can hide text and which the reader does not check: a person opens it"}
    return {"text": "", "hidden": [], "unreadable": reasons.get(kind, f"a file type the reader does not check "
                                                                     f"({path.suffix or 'no extension'})")}


# ---------------------------------------------------------------- PDF

def _rgb(colour) -> tuple | None:
    """A PDF fill or stroke colour as (r, g, b) from 0 to 1: grey, RGB or CMYK. None for patterns and the like."""
    if isinstance(colour, (int, float)):
        colour = (colour,)
    if not isinstance(colour, (tuple, list)) or not all(isinstance(c, (int, float)) for c in colour):
        return None
    if len(colour) == 1:
        return (float(colour[0]),) * 3
    if len(colour) == 3:
        return tuple(float(c) for c in colour)
    if len(colour) == 4:  # CMYK
        c, m, y, k = (float(v) for v in colour)
        return ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
    return None


def _colour_is_white(colour) -> bool:
    rgb = _rgb(colour)
    return rgb is not None and min(rgb) >= NEAR_WHITE


def _turn(c) -> int:
    """Which way a character runs on the page, to the nearest quarter turn (0, 90, 180 or 270 degrees)."""
    import math
    a, b = (getattr(c, "matrix", None) or (1, 0))[:2]
    return int(round(math.degrees(math.atan2(b, a)) / 90.0)) % 4 * 90


def _upright_box(c) -> tuple:
    """The character's box turned back so its text runs left to right: (x0, y0, x1, y1) in that frame."""
    turn = _turn(c)
    corners = [(c.x0, c.y0), (c.x1, c.y0), (c.x0, c.y1), (c.x1, c.y1)]
    turned = [{0: (x, y), 90: (y, -x), 180: (-x, -y), 270: (-y, x)}[turn] for x, y in corners]
    xs, ys = [p[0] for p in turned], [p[1] for p in turned]
    return min(xs), min(ys), max(xs), max(ys)


def _rows(chars) -> list:
    """Characters in reading order: grouped by the way they run, then rows top to bottom, then left to right. Each row
    is a list of (character, its upright box)."""
    groups = {}
    for c in chars:
        groups.setdefault(_turn(c), []).append((c, _upright_box(c)))
    rows = []
    for turn in sorted(groups):
        mine = []
        for c, box in sorted(groups[turn], key=lambda cb: (-round(cb[1][1]), cb[1][0])):
            size = max(box[3] - box[1], 1)
            if mine and abs(mine[-1][0] - box[1]) <= size * 0.5:
                mine[-1][1].append((c, box))
            else:
                mine.append([box[1], [(c, box)]])
        for _, row in mine:
            row.sort(key=lambda cb: cb[1][0])
            rows.append(row)
    return rows


def _lines(chars) -> str:
    """Rebuild reading order from characters: top to bottom, left to right, a space where the gap is wide."""
    out = []
    for row in _rows(chars):
        line, last = "", None
        for c, box in row:
            size = max(box[3] - box[1], 1)
            if last is not None and box[0] - last[2] > size * 0.25 and not line.endswith(" ") and c.get_text() != " ":
                line += " "
            line += c.get_text()
            last = box
        out.append(line.rstrip())
    return "\n".join(out)


SAME_COLOUR = 0.15  # text this close to the colour behind it (largest channel difference, 0 to 1) cannot be seen
SQUEEZED = 0.1  # an upright character narrower than this share of its height, or text scaled below 10%, is squeezed
THIN = 1.5  # a filled shape thinner than this (points) is a rule or a line, not something that hides text
SEE_THROUGH_TEXT = 0.1  # text drawn at less than this opacity cannot be seen
SEE_THROUGH_SHAPE = 0.5  # a shape or picture at less than this opacity does not hide what is under it


def _box(points) -> tuple | None:
    if not points:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def _inside(box, x, y) -> bool:
    return box is not None and box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _a85(body: bytes) -> bytes:
    """ASCII85 as PDF stores it: optional <~, then the data, ending ~>."""
    import base64
    body = body.strip()
    body = body[2:] if body.startswith(b"<~") else body
    body = body[:-2] if body.endswith(b"~>") else body
    return base64.a85decode(body, ignorechars=b" \t\n\r\x0b")


_STANDARD = re.compile(r"(Helvetica|Times|Courier)(-[A-Za-z]+)?|Times-Roman|Arial(,[A-Za-z]+)?|TimesNewRoman(,[A-Za-z]+)?")


_EURO = {"Helvetica": 0.667, "Helvetica-Oblique": 0.667, "Helvetica-Bold": 0.722, "Helvetica-BoldOblique": 0.722,
         "Times-Roman": 0.722, "Times-Italic": 0.5, "Times-Bold": 0.722, "Times-BoldItalic": 0.667, "Courier": 0.6,
         "Courier-Bold": 0.6, "Courier-Oblique": 0.6, "Courier-BoldOblique": 0.6}  # as PDFium, the drawing engine, sets it
_TYPICAL = {"Helvetica": 0.556, "Arial": 0.556, "Times": 0.5, "TimesNewRoman": 0.5, "Courier": 0.6, "Symbol": 0.6,
            "ZapfDingbats": 0.8}  # a typical letter's width, as a share of the type size


def _family(spec) -> str:
    from pdfminer.psparser import literal_name
    return re.split(r"[-,]", literal_name(spec.get("BaseFont", "")) or "")[0].replace("Times-Roman", "Times")


def _standard_font(spec, symbols: bool = False) -> bool:
    """A standard font the file does not carry (Helvetica, Times, Courier): its shapes are named by the standard
    encoding even when the file gives no /Encoding. Symbol and ZapfDingbats have their own, so they are left out
    unless `symbols` (for measuring only)."""
    from pdfminer.psparser import literal_name
    from pdfminer.pdftypes import resolve1
    descriptor = resolve1(spec.get("FontDescriptor")) or {}
    carried = any(k in descriptor for k in ("FontFile", "FontFile2", "FontFile3"))
    return (literal_name(spec.get("Subtype")) == "Type1" and not carried
            and bool(_STANDARD.fullmatch(literal_name(spec.get("BaseFont", "")) or "")
                     or symbols and literal_name(spec.get("BaseFont", "")) in ("Symbol", "ZapfDingbats")))


def _font_lies(font, cid) -> bool:
    """A font that names the shape it draws (by its encoding, such as /two) but tells a machine another character
    (through its ToUnicode map, such as 9): a person sees one thing and a machine reads another. Only fonts that name
    their shapes are judged; a font without names (most embedded subsets) is left to the page check."""
    import unicodedata
    try:
        named = getattr(font, "cid2unicode", {}).get(cid)
        told = font.unicode_map.get_unichr(cid) if getattr(font, "unicode_map", None) is not None else None
    except (KeyError, AttributeError, TypeError, ValueError):
        return False
    if not named or told is None or not getattr(font, "names_its_shapes", False):
        return False
    if any(0xE000 <= ord(ch) <= 0xF8FF for ch in told):
        return False  # a symbol font's private codes: not a reading a machine would mistake for text
    if not any(ch.isalnum() or ch in "£$€¥%+-−()–—.,/" for ch in named):
        return False  # symbols and dingbats: their names say little about what a reader should get
    norm = lambda t: unicodedata.normalize("NFKC", t)  # noqa: E731 (ligatures: the fi shape may read as f and i)
    return norm(named) != norm(told)


def _once(chars) -> list:
    """Drop a letter drawn again on top of itself (within 1pt), as some PDF writers make bold: a person sees it once."""
    kept, near = [], {}
    for c in chars:
        text = c.get_text()
        spots = near.setdefault((text, round(c.y0)), [])
        if any(abs(c.x0 - x) < 1 and abs(c.y0 - y) < 1 for x, y in spots):
            continue
        spots.append((c.x0, c.y0))
        kept.append(c)
    return kept


def _words(chars) -> list:
    """The words in reading order, each {"text", "box", "size", "chars"}: a new word at a space, a gap, or a change of
    size or height on the line (a raised footnote mark is a word of its own). "box" is on the page; "size" the height
    of the letters."""
    words = []
    for row in _rows(chars):
        current, last = [], None
        for c, box in row:
            size = max(box[3] - box[1], 1)
            gap = last is not None and box[0] - last[2] > size * 0.25
            jump = last is not None and (abs(size - (last[3] - last[1])) > 0.2 * max(size, last[3] - last[1])
                                         or abs(box[1] - last[1]) > 0.25 * size)
            space = c.get_text().isspace() and not getattr(c, "lie", False)  # a drawn mark a font reads as a space
            if space or gap or jump:
                if current:
                    words.append(current)
                current = [] if space else [(c, box)]
            else:
                current.append((c, box))
            last = box
        if current:
            words.append(current)
    out = []
    for w in words:
        chars_ = [c for c, _ in w]
        heights = sorted(b[3] - b[1] for _, b in w)
        out.append({"text": "".join(c.get_text() for c in chars_), "chars": chars_, "size": heights[len(heights) // 2],
                    "box": (min(c.x0 for c in chars_), min(c.y0 for c in chars_), max(c.x1 for c in chars_),
                            max(c.y1 for c in chars_))})
    return out


def _read_pdf(path: Path) -> dict:
    from pdfminer.converter import PDFPageAggregator
    from pdfminer.layout import LTChar
    from pdfminer.pdfdocument import PDFDocument, PDFEncryptionError, PDFPasswordIncorrect
    from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
    from pdfminer.pdfpage import PDFPage
    from pdfminer.pdfparser import PDFParser
    from pdfminer.pdftypes import PDFObjRef, PDFStream, resolve1
    from pdfminer.psparser import PSLiteral
    from pdfminer.utils import apply_matrix_pt, decode_text

    def segment_points(path, ctm):
        """Every point of a path (end points and curve controls), on the page."""
        out = []
        for seg in path:
            nums = [v for v in seg[1:] if isinstance(v, (int, float))]
            out += [apply_matrix_pt(ctm, (nums[i], nums[i + 1])) for i in range(0, len(nums) - 1, 2)]
        return out

    class Fonts(PDFResourceManager):
        def get_font(self, objid, spec):
            font = super().get_font(objid, spec)
            # only a font whose own file names an encoding is judged by its shape names; without one, the names are
            # a reader's guess (StandardEncoding), not the font's word
            font.names_its_shapes = isinstance(spec, dict) and ("Encoding" in spec or _standard_font(spec))
            if isinstance(spec, dict) and "Widths" not in spec and _standard_font(spec, symbols=True):
                # the reader's own tables for standard fonts lack some named shapes (the euro sign, Symbol's Greek
                # through a map): give a named shape its typical width, so later letters are placed where they are
                # drawn; an empty code (no name) stays 0 wide and is still called squeezed
                measured, typical = font.char_width, _TYPICAL.get(_family(spec), 0.556)
                from pdfminer.psparser import literal_name
                euro = _EURO.get(literal_name(spec.get("BaseFont", "")), 0.667)

                def width(cid, m=measured, f=font, t=typical, e=euro):
                    named = f.cid2unicode.get(cid)
                    return m(cid) or (e if named == "\u20ac" else t if named else 0)
                font.char_width = width
            return font

    class Recorder(PDFPageAggregator):
        """pdfminer's own page reader, noting for each character what a viewer would do with it: its render mode
        (3 and 7 draw nothing), stroke colour, horizontal scaling, the clipping area, any layer switched off, and
        the order in which it and every filled shape or picture were drawn."""

        def begin_page(self, page, ctm):
            self.seq, self.paints, self.layers, self.clip, self.alpha = 0, [], [], None, (1.0, 1.0)
            self.broken = getattr(self, "broken", False)
            self.mode, self.scaling, self.scolor = 0, 100.0, None
            super().begin_page(page, ctm)

        def begin_tag(self, tag, props=None):
            self.layers.append(getattr(tag, "name", "") == "OC" and layer_is_off(props))
            super().begin_tag(tag, props)

        def end_tag(self):
            if self.layers:
                self.layers.pop()
            super().end_tag()

        def render_string(self, textstate, seq, ncs, graphicstate):
            self.mode, self.scaling, self.scolor = textstate.render, textstate.scaling, graphicstate.scolor
            return super().render_string(textstate, seq, ncs, graphicstate)

        def render_char(self, *args, **kwargs):
            adv = super().render_char(*args, **kwargs)
            c = self.cur_item._objs[-1]
            font, cid = (args[1] if len(args) > 1 else kwargs.get("font")), (args[5] if len(args) > 5 else kwargs.get("cid"))
            c.lie = _font_lies(font, cid)
            # a standard font that gives no widths is measured from the reader's own tables, which lack some shapes
            # (the euro sign): a 0 there is the reader's gap, not a squeezed letter
            c.render_mode, c.scaling, c.stroke = self.mode, self.scaling, self.scolor
            c.clip, c.layer_off, c.seq, c.alpha = self.clip, any(self.layers), self.seq, self.alpha
            self.seq += 1
            return adv

        def paint_path(self, gstate, stroke, fill, evenodd, path):
            if fill and self.alpha[0] >= SEE_THROUGH_SHAPE:
                box = _box(segment_points(path, self.ctm))
                if box and box[2] - box[0] >= THIN and box[3] - box[1] >= THIN:
                    self.paints.append((self.seq, box, _rgb(gstate.ncolor), "shape"))
                    self.seq += 1
            return super().paint_path(gstate, stroke, fill, evenodd, path)

        def render_image(self, name, stream):
            attrs = getattr(stream, "attrs", {}) or {}
            if self.alpha[0] >= SEE_THROUGH_SHAPE and not any(k in attrs for k in ("SMask", "Mask", "ImageMask")):
                # a see-through picture hides nothing
                item = self.cur_item
                self.paints.append((self.seq, (item.x0, item.y0, item.x1, item.y1), None, "picture"))
                self.seq += 1
            return super().render_image(name, stream)

    class Interpreter(PDFPageInterpreter):
        """Keeps the clipping area and the fill and stroke opacity (pdfminer ignores both), saved and restored with
        the rest of the graphics state."""

        def init_state(self, ctm):
            super().init_state(ctm)
            self.clip = getattr(self.device, "clip", None)  # a form drawn inside a clipped area stays clipped
            self.alpha = getattr(self.device, "alpha", (1.0, 1.0))

        def do_gs(self, name):
            ext = resolve1(resolve1((self.resources or {}).get("ExtGState")) or {})
            params = resolve1(ext.get(getattr(name, "name", name))) if isinstance(ext, dict) else None
            if isinstance(params, dict):
                fill, stroke = resolve1(params.get("ca")), resolve1(params.get("CA"))
                self.alpha = (float(fill) if isinstance(fill, (int, float)) else self.alpha[0],
                              float(stroke) if isinstance(stroke, (int, float)) else self.alpha[1])
                self.device.alpha = self.alpha

        def do_Do(self, xobjid):
            try:  # a drawing the reader cannot open may be one a viewer repairs and draws over the words
                stream = resolve1(self.xobjmap.get(getattr(xobjid, "name", xobjid)))
                if not isinstance(stream, PDFStream) or not decodes(stream):
                    raise ValueError("not a drawing")
            except Exception:
                self.device.broken = True
                return
            saved = self.device.clip, self.device.alpha
            super().do_Do(xobjid)
            self.device.clip, self.device.alpha = saved

        def get_current_state(self):
            return super().get_current_state() + (self.clip, self.alpha)

        def set_current_state(self, state):
            super().set_current_state(state[:3])
            self.clip = self.device.clip = state[3] if len(state) > 3 else None
            self.alpha = self.device.alpha = state[4] if len(state) > 4 else (1.0, 1.0)

        def _set_clip(self):
            box = _box(segment_points(self.curpath, self.ctm))
            if box is not None and self.clip is not None:
                box = (max(box[0], self.clip[0]), max(box[1], self.clip[1]),
                       min(box[2], self.clip[2]), min(box[3], self.clip[3]))
            if box is not None:
                self.clip = self.device.clip = box

        def do_sh(self, name):
            """A shading fill paints the whole clipping area (or the page): it covers what was drawn before."""
            area = self.clip or (self.device.page_box if getattr(self.device, "page_box", None) else None)
            if area is not None:
                self.device.paints.append((self.device.seq, area, None, "shape"))
                self.device.seq += 1

        def do_W(self):
            self._set_clip()

        def do_W_a(self):
            self._set_clip()

    def text_of(value) -> str:
        value = resolve1(value)
        return decode_text(value) if isinstance(value, bytes) else str(value or "")

    def chars_in(item):
        if isinstance(item, LTChar):
            yield item
        elif hasattr(item, "__iter__"):
            for child in item:
                yield from chars_in(child)

    off, page_properties = set(), {}

    def decodes(stream) -> bool:
        """False when a stream says it is compressed but its bytes do not decompress: pdfminer would quietly drop
        it, while a viewer may repair it and show it."""
        import zlib
        raw = getattr(stream, "rawdata", None)
        if raw is None:
            return True  # already decoded once, so it decoded
        names = [getattr(f, "name", f) for f, _ in stream.get_filters()]
        if not any(n in ("FlateDecode", "Fl") for n in names):
            return True
        if stream.decipher:
            raw = stream.decipher(stream.objid, stream.genno, raw, stream.attrs)
        try:
            for name in names:  # text encodings some writers put before the compression (ReportLab: ASCII85)
                if name in ("FlateDecode", "Fl"):
                    zlib.decompress(raw)
                    return True
                if name in ("ASCII85Decode", "A85"):
                    raw = _a85(raw)
                elif name in ("ASCIIHexDecode", "AHx"):
                    raw = bytes.fromhex(raw.split(b">")[0].decode("ascii", "ignore"))
                else:
                    return True  # another filter first: pdfminer's own decoding decides
        except (zlib.error, ValueError):
            return False
        return True

    def ref_id(value):
        return value.objid if isinstance(value, PDFObjRef) else None

    def layer_is_off(props) -> bool:
        """A layer (optional content group) the file's default view switches off; for a membership dictionary,
        off when every layer it names is off. A layer the file does not register (no /OCProperties entry) is
        treated as shown, as PDF viewers show it."""
        if isinstance(props, PSLiteral):
            props = page_properties.get(props.name)
        ids = [ref_id(props)] if ref_id(props) is not None else []
        value = resolve1(props)
        if isinstance(value, dict) and str(value.get("Type", "")).endswith("OCMD"):
            groups = resolve1(value.get("OCGs"))
            ids = [ref_id(g) for g in (groups if isinstance(groups, list) else [value.get("OCGs")])]
        return bool(ids) and all(i in off for i in ids)

    def kind_of(c, page_box):
        x, y = (c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2
        mode = getattr(c, "render_mode", 0)
        if mode in (3, 7):
            return "invisible text"
        alpha = getattr(c, "alpha", (1.0, 1.0))
        if all(a < SEE_THROUGH_TEXT for a in {0: [alpha[0]], 4: [alpha[0]], 1: [alpha[1]], 5: [alpha[1]]}.get(mode, alpha)):
            return "see-through text"
        if getattr(c, "layer_off", False):
            return "text on a hidden layer"
        if c.x1 <= page_box[0] or c.x0 >= page_box[2] or c.y1 <= page_box[1] or c.y0 >= page_box[3]:
            return "text off the page"
        if getattr(c, "clip", None) is not None and not _inside(c.clip, x, y):
            return "text clipped out of sight"
        if not c.get_text().strip():
            return None
        upright = _upright_box(c)
        if upright[3] - upright[1] < TINY_POINTS:
            return "tiny text"
        if getattr(c, "scaling", 100) < SQUEEZED * 100 or upright[2] - upright[0] < SQUEEZED * (upright[3] - upright[1]):
            return "squeezed text"
        behind, seq = None, getattr(c, "seq", 0)
        for at, box, colour, what in paints:
            if _inside(box, x, y):
                if at > seq:
                    return "text behind a picture" if what == "picture" else "text covered by a shape"
                behind = (colour, what)
        if behind is not None and (behind[1] == "picture" or behind[0] is None):
            return None  # drawn on a picture or a pattern: the colour behind it is not known, so it is not judged
        background = behind[0] if behind else (1.0, 1.0, 1.0)
        inks = {0: [c.graphicstate.ncolor], 4: [c.graphicstate.ncolor], 1: [c.stroke], 5: [c.stroke]}.get(
            mode, [c.graphicstate.ncolor, c.stroke])
        inks = [_rgb(i) for i in inks]
        if not inks or any(i is None for i in inks):
            return None
        if all(max(abs(a - b) for a, b in zip(i, background)) < SAME_COLOUR for i in inks):
            if min(background) >= NEAR_WHITE:
                return "white text" if all(min(i) >= NEAR_WHITE for i in inks) else "very pale text"
            return "text the colour of its background"
        return None

    hidden, visible_pages, pages_words, pages_other, pages_lies = [], [], [], [], []
    with open(path, "rb") as fh:
        parser = PDFParser(fh)
        try:
            doc = PDFDocument(parser)
        except (PDFEncryptionError, PDFPasswordIncorrect):
            return {"text": "", "hidden": [], "unreadable": "encrypted: a person must open it"}
        if not doc.is_extractable:
            return {"text": "", "hidden": [], "unreadable": "its owner has blocked text extraction"}
        layers = resolve1(doc.catalog.get("OCProperties"))
        if isinstance(layers, dict):
            default = resolve1(layers.get("D")) or {}
            groups = [ref_id(g) for g in resolve1(layers.get("OCGs")) or []]
            if str(default.get("BaseState", "")).endswith("OFF"):
                on = {ref_id(g) for g in resolve1(default.get("ON")) or []}
                off = {g for g in groups if g not in on}
            off |= {ref_id(g) for g in resolve1(default.get("OFF")) or []}
            off.discard(None)
        rsrc = Fonts()
        device = Recorder(rsrc, laparams=None)
        interpreter = Interpreter(rsrc, device)
        for n, page in enumerate(PDFPage.create_pages(doc), 1):
            if n > MAX_PDF_PAGES:
                return {"text": "", "hidden": [], "unreadable": f"more than {MAX_PDF_PAGES} pages"}
            contents = page.contents if isinstance(page.contents, list) else [page.contents]
            if not all(decodes(resolve1(c)) for c in contents if isinstance(resolve1(c), PDFStream)):
                return {"text": "", "hidden": [], "unreadable": f"page {n}'s content could not be decompressed: "
                                                                 "a person must open it"}
            device.page_box = tuple(page.cropbox)
            props = resolve1((resolve1(page.resources) or {}).get("Properties"))
            page_properties = props if isinstance(props, dict) else {}
            interpreter.process_page(page)
            if device.broken:
                return {"text": "", "hidden": [], "unreadable": f"a drawing on page {n} could not be opened, so what "
                                                                 "it covers cannot be checked: a person must open it"}
            layout = device.get_result()
            paints = device.paints
            seen, kinds = [], {}
            from src.diligence.page_check import apply, page_matrix
            matrix = page_matrix(page.mediabox, page.rotate)  # pdfminer places every character with this matrix
            corners = [apply(matrix, (px, py)) for px in page.cropbox[0::2] for py in page.cropbox[1::2]]
            page_box = (min(c[0] for c in corners), min(c[1] for c in corners),
                        max(c[0] for c in corners), max(c[1] for c in corners))
            for c in chars_in(layout):
                kind = kind_of(c, page_box)
                if kind:
                    kinds.setdefault(kind, []).append(c)
                else:
                    seen.append(c)
            seen = _once(seen)
            visible_pages.append(seen)
            pages_words.append(_words(seen))
            lies = {k for k, w in enumerate(pages_words[-1]) if any(getattr(c, "lie", False) for c in w["chars"])}
            pages_lies.append(lies)
            if lies:  # the whole word is kept back: a figure with one letter changed is a different figure
                hidden.append(_evidence("text a font reads as other letters", f"page {n}",
                                        " ".join(pages_words[-1][k]["text"].strip() for k in sorted(lies))))
            pages_other.append([(c.x0, c.y0, c.x1, c.y1) for chars in kinds.values() for c in chars])
            for kind, chars in kinds.items():
                text = _lines(chars).strip()
                if text:
                    hidden.append(_evidence(kind, f"page {n}", text))
            for annot in resolve1(page.annots) or []:
                annot = resolve1(annot)
                if isinstance(annot, dict) and text_of(annot.get("Contents")).strip():
                    hidden.append(_evidence("PDF annotation", f"page {n}", text_of(annot.get("Contents"))))
        info = {}
        for d in doc.info:  # the field names are the seller's to choose, so only plain short ones are kept
            info.update({(str(k) if re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,39}", str(k)) else "other field"): text_of(v)
                         for k, v in d.items()})
        hidden += _metadata_evidence(info, "document properties")
        names = resolve1(resolve1(doc.catalog.get("Names", {})).get("EmbeddedFiles", {})) if doc.catalog.get("Names") else {}
        stack = [names] if names else []
        while stack:  # the embedded-file name tree: leaves hold [name, spec, ...], branches hold Kids
            node = resolve1(stack.pop())
            if not isinstance(node, dict):
                continue
            stack += list(resolve1(node.get("Kids")) or [])
            pairs = list(resolve1(node.get("Names")) or [])
            for name in pairs[0::2]:
                hidden.append(_evidence("embedded file", "attachments", text_of(name)))
    # The rules above read the file's drawing instructions. Then the page itself is drawn and read back, so words a
    # person cannot see are caught however they were hidden, and words only in a picture reach the agent.
    from src.diligence.page_check import check_pdf
    sight = check_pdf(path, [[{"text": w["text"], "box": w["box"], "size": w["size"], "chars": w["chars"]} for w in words]
                             for words in pages_words],
                      pages_other, [h["text"] for h in hidden])
    if sight["unreadable"]:
        return {"text": "", "hidden": [], "unreadable": sight["unreadable"]}
    hidden += [_evidence(h["kind"], h["where"], h["text"]) for h in sight["hidden"]]
    pages = []
    for seen, words, drop, picture, lies in zip(visible_pages, pages_words, sight["drop"], sight["picture"], pages_lies):
        gone = {id(c) for k in set(drop) | lies for c in words[k]["chars"]}
        text = _lines([c for c in seen if id(c) not in gone]).rstrip()
        pages.append("\n".join(t for t in (text, picture) if t))
    return {"text": "\n\n".join(p for p in pages if p), "hidden": hidden, "unreadable": None,
            "ocr": sight["ocr_pages"]}


# ---------------------------------------------------------------- Word

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_V = "{urn:schemas-microsoft-com:vml}"
_WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_OFF = {"0", "false", "off"}
_RUN_PROPS = ("vanish", "specVanish", "webHidden", "color", "sz", "highlight", "shd")
PAGE_EDGE_POINTS = 1000  # a shape placed further than this from the page's corner, either way, is off the page
_SHOWN_PARTS = re.compile(r"word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml")
_NO_TEXT_PARTS = re.compile(r"word/(styles|settings|fontTable|webSettings|numbering|stylesWithEffects|people|"
                            r"comments\w*|theme/\w+)\.xml")


def _props(rpr) -> dict:
    """The run properties that can hide text, by name, from one rPr element."""
    if rpr is None:
        return {}
    return {el.tag[len(_W):]: el for el in rpr if el.tag.startswith(_W) and el.tag[len(_W):] in _RUN_PROPS}


class _Styles:
    """Word applies run properties in layers: document defaults, then the paragraph's style (and the styles it is
    based on), then the run's character style, then the run's own settings. A seller can hide text at any layer."""

    def __init__(self, root, theme: dict):
        self.theme, self.defaults, self.styles, self.default_paragraph = theme, {}, {}, None
        if root is None:
            return
        self.defaults = _props(root.find(f"{_W}docDefaults/{_W}rPrDefault/{_W}rPr"))
        for st in root.iter(f"{_W}style"):
            sid, based = st.get(f"{_W}styleId"), st.find(f"{_W}basedOn")
            self.styles[sid] = (based.get(f"{_W}val") if based is not None else None, _props(st.find(f"{_W}rPr")))
            if st.get(f"{_W}type") == "paragraph" and st.get(f"{_W}default", "").lower() in ("1", "true", "on"):
                self.default_paragraph = sid

    def chain(self, sid) -> dict:
        layers, seen = [], set()
        while sid in self.styles and sid not in seen and len(seen) < 50:
            seen.add(sid)
            layers.append(self.styles[sid][1])
            sid = self.styles[sid][0]
        out = {}
        for layer in reversed(layers):
            out.update(layer)
        return out

    def run(self, paragraph_style, rpr) -> dict:
        style = rpr.find(f"{_W}rStyle") if rpr is not None else None
        out = dict(self.defaults)
        out.update(self.chain(paragraph_style or self.default_paragraph))
        out.update(self.chain(style.get(f"{_W}val") if style is not None else None))
        out.update(_props(rpr))
        return out


def _on(props: dict, name: str) -> bool:
    el = props.get(name)
    return el is not None and el.get(f"{_W}val", "true").lower() not in _OFF


def _hex_level(value: str | None) -> float | None:
    """How light a hex colour is, as its darkest channel from 0 (black) to 1 (white)."""
    if not value or not re.fullmatch(r"[0-9A-Fa-f]{6}", value):
        return None
    return min(int(value[i:i + 2], 16) for i in (0, 2, 4)) / 255


def _white_hex(value: str | None) -> bool:
    level = _hex_level(value)
    return level is not None and level >= NEAR_WHITE


def _colour(el, theme: dict) -> str | None:
    """A w:color as hex, theme colours (with Word's tint and shade) included."""
    if el is None:
        return None
    name = el.get(f"{_W}themeColor")
    if name:
        value = theme.get(name)
        if value is None:
            return None
        rgb = [int(value[i:i + 2], 16) for i in (0, 2, 4)]
        try:
            if el.get(f"{_W}themeShade"):
                rgb = [round(c * int(el.get(f"{_W}themeShade"), 16) / 255) for c in rgb]
            if el.get(f"{_W}themeTint"):
                rgb = [round(c + (255 - c) * (1 - int(el.get(f"{_W}themeTint"), 16) / 255)) for c in rgb]
        except ValueError:
            return None
        return "".join(f"{min(max(c, 0), 255):02X}" for c in rgb)
    return el.get(f"{_W}val")


_HIGHLIGHTS = {"black": "000000", "blue": "0000FF", "cyan": "00FFFF", "green": "00FF00", "magenta": "FF00FF",
               "red": "FF0000", "yellow": "FFFF00", "white": "FFFFFF", "darkBlue": "000080", "darkCyan": "008080",
               "darkGreen": "008000", "darkMagenta": "800080", "darkRed": "800000", "darkYellow": "808000",
               "darkGray": "808080", "lightGray": "C0C0C0"}


def _fill(shd) -> str | None:
    """The colour a w:shd paints, or None for no shading ("nil", "auto" or none)."""
    if shd is None or shd.get(f"{_W}val", "") == "nil":
        return None
    if shd.get(f"{_W}val", "") == "solid" and shd.get(f"{_W}color") not in (None, "auto"):
        return shd.get(f"{_W}color")
    fill = shd.get(f"{_W}fill")
    return fill if fill not in (None, "auto") else None


def _run_hidden(props: dict, theme: dict, fill_behind: str | None = None) -> str | None:
    """`fill_behind`: the shading of the paragraph or table cell the run sits in, if any."""
    if _on(props, "vanish") or _on(props, "specVanish") or _on(props, "webHidden"):
        return "hidden Word text"
    highlight = props.get("highlight")
    mark = highlight.get(f"{_W}val", "none") if highlight is not None else "none"
    # What shows behind the words is the innermost layer: the highlight, then the run's own shading, then the
    # paragraph's, then the table cell's.
    behind = _HIGHLIGHTS.get(mark) if mark != "none" else (_fill(props.get("shd")) or fill_behind)
    dark_behind = behind is not None and (_hex_level(behind) or 0) < PALE
    ink = _colour(props.get("color"), theme)
    level = _hex_level(ink)
    if level is not None and behind is not None and _hex_level(behind) is not None and max(
            abs(int(ink[i:i + 2], 16) - int(behind[i:i + 2], 16)) for i in (0, 2, 4)) / 255 < SAME_COLOUR:
        return "text the colour of its background"
    if level is not None and not dark_behind:
        if level >= NEAR_WHITE:
            return "white text"
        if level >= PALE:
            return "very pale text"
    size = props.get("sz")
    try:
        if size is not None and int(size.get(f"{_W}val", "24")) / 2 < TINY_POINTS:
            return "tiny text"
    except ValueError:
        pass
    return None


def _points(style: str, *names) -> list:
    out = []
    for name in names:
        m = re.search(rf"(?:^|;)\s*{name}\s*:\s*(-?[\d.]+)\s*(pt|in|cm|mm|px)?", style or "", re.I)
        if m:
            factor = {"in": 72, "cm": 28.35, "mm": 2.835, "px": 0.75}.get((m.group(2) or "pt").lower(), 1)
            out.append(float(m.group(1)) * factor)
    return out


def _shape_hidden(el) -> str | None:
    """A text box or shape that hides everything in it: switched off, or placed off the page."""
    if el.tag.startswith(_V):
        style = el.get("style") or ""
        if re.search(r"visibility\s*:\s*hidden|display\s*:\s*none", style, re.I):
            return "hidden text box"
        if any(abs(v) > PAGE_EDGE_POINTS for v in _points(style, "margin-left", "margin-top", "left", "top")):
            return "text off the page"
    if el.tag == f"{_WP}anchor" or el.tag == f"{_WP}inline":
        doc_pr = el.find(f"{_WP}docPr")
        if doc_pr is not None and doc_pr.get("hidden", "").lower() in ("1", "true"):
            return "hidden text box"
        for off in el.iter(f"{_WP}posOffset"):
            try:
                if abs(int(off.text or 0)) / 12700 > PAGE_EDGE_POINTS:
                    return "text off the page"
            except ValueError:
                pass
    return None


def _shape_fill(el) -> str | None:
    """The solid fill of a text box or shape, as hex: VML's fillcolor, or DrawingML's solid fill."""
    if el.tag.startswith(_V) and el.get("filled", "t").lower() not in ("f", "false"):
        value = (el.get("fillcolor") or "").lstrip("#")
        if re.fullmatch(r"[0-9A-Fa-f]{6}", value):
            return value.upper()
        if value.lower() in ("black", "white"):
            return {"black": "000000", "white": "FFFFFF"}[value.lower()]
    for child in el:  # a DrawingML shape: its spPr sits beside the text box it fills
        if child.tag.endswith("}spPr"):
            solid = child.find(f"{_A}solidFill/{_A}srgbClr")
            if solid is not None and re.fullmatch(r"[0-9A-Fa-f]{6}", solid.get("val", "")):
                return solid.get("val").upper()
    return None


def _word_text(root, styles: _Styles) -> tuple[str, dict]:
    """Walk a part in order: visible runs into the text, hidden runs into evidence by kind."""
    visible, hidden = [], {}

    def shading(props_el):
        return _fill(props_el.find(f"{_W}shd")) if props_el is not None else None

    def walk(el, para, pstyle, forced, fill=None):
        forced = forced or _shape_hidden(el)
        fill = _shape_fill(el) or fill  # a text box's own fill is the background of the words in it
        if el.tag == f"{_W}tc":  # a table cell's shading is the background of the words in it
            fill = shading(el.find(f"{_W}tcPr")) or fill
        if el.tag == f"{_W}p":
            ppr = el.find(f"{_W}pPr")
            ps = ppr.find(f"{_W}pStyle") if ppr is not None else None
            fill = shading(ppr) or fill
            mine = []
            for child in el:
                walk(child, mine, ps.get(f"{_W}val") if ps is not None else None, forced, fill)
            visible.append("".join(mine))
            return
        if el.tag == f"{_W}r":
            kind = forced or _run_hidden(styles.run(pstyle, el.find(f"{_W}rPr")), styles.theme, fill)
            bits = []
            for child in el:
                if child.tag == f"{_W}t":
                    bits.append(child.text or "")
                elif child.tag == f"{_W}tab":
                    bits.append("\t")
                elif child.tag in (f"{_W}br", f"{_W}cr"):
                    bits.append("\n")
                elif child.tag != f"{_W}rPr":
                    walk(child, para, pstyle, forced)  # text boxes and the like sit inside runs (own background)
            text = "".join(bits)
            if kind:
                hidden.setdefault(kind, []).append(text)
            elif para is not None:
                para.append(text)
            return
        for child in el:
            walk(child, para, pstyle, forced, fill)

    walk(root, None, None, None)
    return "\n".join(p for p in visible if p.strip()), hidden


def _theme(root) -> dict:
    """The theme's light colours, which Word's background1, light1, background2 and light2 point to."""
    out = {"background1": "FFFFFF", "light1": "FFFFFF", "background2": "E7E6E6", "light2": "E7E6E6"}
    if root is None:
        return out
    for slot, names in (("lt1", ("background1", "light1")), ("lt2", ("background2", "light2")),
                        ("dk1", ("text1", "dark1")), ("dk2", ("text2", "dark2"))):
        el = root.find(f".//{_A}{slot}")
        if el is None:
            continue
        for child in el:
            value = child.get("val") if child.tag == f"{_A}srgbClr" else child.get("lastClr")
            if value and re.fullmatch(r"[0-9A-Fa-f]{6}", value):
                out.update({n: value.upper() for n in names})
    return out


def _read_docx(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > MAX_ZIP_MEMBERS or sum(i.file_size for i in infos) > MAX_ZIP_UNCOMPRESSED:
            return {"text": "", "hidden": [], "unreadable": "too large when unpacked (a possible zip bomb)"}
        names = {i.filename for i in infos}
        if "word/document.xml" not in names:
            return {"text": "", "hidden": [], "unreadable": "not a Word document"}
        if any(n.startswith("word/fonts/") and not n.endswith("/") for n in names):
            # its own fonts could draw different words from the text a machine reads, and Word files are not
            # drawn and read back here (see page_check.py), so a person opens it
            return {"text": "", "hidden": [], "unreadable": "it carries its own fonts, which could draw different "
                                                             "words from the text a machine reads: a person must open it"}

        def xml(name):
            return SafeET.fromstring(z.read(name)) if name in names else None

        styles = _Styles(xml("word/styles.xml"), _theme(xml("word/theme/theme1.xml")))
        text, hidden = "", []
        shown = sorted((n for n in names if _SHOWN_PARTS.fullmatch(n)), key=lambda n: (n != "word/document.xml", n))
        for part in shown:  # the body, then headers, footers, footnotes and endnotes: all on the page
            part_text, part_hidden = _word_text(xml(part), styles)
            text += ("\n" if text and part_text else "") + part_text
            where = "document body" if part == "word/document.xml" else part.split("/")[1][:-4]
            hidden += [_evidence(kind, where, " ".join(t for t in texts if t.strip()))
                       for kind, texts in part_hidden.items() if any(t.strip() for t in texts)]
        if "word/comments.xml" in names:
            for comment in xml("word/comments.xml").iter(f"{_W}comment"):
                body = "".join(t.text or "" for t in comment.iter(f"{_W}t"))
                if body.strip():  # the author is the seller's to write, so it is never carried into the evidence
                    hidden.append(_evidence("comment", "comment", body))
        fields = {}
        for part in ("docProps/core.xml", "docProps/app.xml", "docProps/custom.xml"):
            if part in names:
                for el in xml(part).iter():
                    if el.text and el.text.strip() and len(el) == 0:
                        fields[el.tag.split("}")[-1]] = el.text
        hidden += _metadata_evidence(fields, "document properties")
        for part in sorted(names):  # any other part holding words: Word does not show them, so a person reads them
            if (not part.endswith(".xml") or _SHOWN_PARTS.fullmatch(part) or part.startswith(("docProps/", "_rels/"))
                    or "/_rels/" in part or part in ("[Content_Types].xml", "word/comments.xml")):
                continue
            words = " ".join(t.strip() for t in (el.text for el in xml(part).iter()) if t and t.strip())
            if not words:
                continue
            if part.startswith("word/") and not _NO_TEXT_PARTS.fullmatch(part):
                hidden.append(_evidence("text Word does not show", "another part of the file", words))
            else:
                hidden += [dict(h, kind="text Word does not show") for h in
                           _metadata_evidence({"stored data": words}, "another part of the file")]
        hidden += [_evidence("embedded file", "embedded objects", n.split("/", 2)[-1])
                   for n in sorted(names) if n.startswith("word/embeddings/") and not n.endswith("/")]
    return {"text": text, "hidden": hidden, "unreadable": None}
