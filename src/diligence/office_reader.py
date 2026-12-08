"""Messy data rooms (8 Dec 2026): Excel, PowerPoint, email, images and zip archives, read by what they really are.

A seller's data room holds every kind of file, under names that may say nothing about what is inside, so the reader
(file_reader.read_file) first works out what a file really is from its first bytes, not its name. Then, for each kind:

- Excel (.xlsx): the text on visible sheets, rows and columns, as a person sees it. Hidden and very hidden sheets,
  hidden rows and columns, a cell format that shows nothing (";;;"), white, very pale, tiny or background-coloured
  text, comments and words in other parts of the file are kept from the agents and shown to the reviewer.
- PowerPoint (.pptx): the text on each shown slide. Hidden slides, hidden shapes, shapes off the slide, white,
  very pale, tiny or background-coloured text, speaker notes, comments and words in other parts of the file are
  kept from the agents and shown to the reviewer.
- Email (.eml): the headers a person sees and the plain-text body, if it says the same as the web-page version a
  mail program shows; each attachment is read as its own file.
- Images: drawn into a one-page PDF and read by OCR, as a scanned page is (page_check.py).
- Zip archives: each file inside read as its own file, with limits on size, count and depth.
- Old Office and Outlook files, RTF and web pages: withheld for a person to open.

Like the Word reader, these readers follow the file's own rules (styles, themes, sheet and slide settings); they do
not draw the file and read it back, as the PDF page check does. Code, not AI, does all of this.
"""
import colorsys
import datetime
import email
import email.policy
import html as html_text
import re
import tempfile
import zipfile
from pathlib import Path

from defusedxml import ElementTree as SafeET

_S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_XDR = "{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}"

MAX_CELLS = 500_000
MAX_SLIDES = 500
MAX_ATTACHMENTS = 50
MAX_DEPTH = 2  # an archive or email inside an archive or email is read; one more level down is withheld
_THEME_ORDER = ("dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
                "hlink", "folHlink")
_EXCEL_THEME = ("lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
                "hlink", "folHlink")  # Excel numbers its theme colours with light and dark swapped
_INDEXED = {0: "000000", 1: "FFFFFF", 2: "FF0000", 3: "00FF00", 4: "0000FF", 5: "FFFF00", 6: "FF00FF",
            7: "00FFFF", 8: "000000", 9: "FFFFFF", 64: "000000", 65: "FFFFFF"}
_PRESET = {"white": "FFFFFF", "black": "000000"}


def _fr():
    from src.diligence import file_reader
    return file_reader


# ---------------------------------------------------------------- colours, shared by Excel and PowerPoint

def _hex(value) -> str | None:
    value = (value or "").strip().upper()
    if re.fullmatch(r"[0-9A-F]{8}", value):  # Excel's ARGB
        value = value[2:]
    return value if re.fullmatch(r"[0-9A-F]{6}", value) else None


def _theme_colours(root) -> dict:
    out = {"dk1": "000000", "lt1": "FFFFFF", "dk2": "44546A", "lt2": "E7E6E6"}
    if root is None:
        return out
    scheme = root.find(f".//{_A}clrScheme")
    if scheme is None:
        return out
    for slot in _THEME_ORDER:
        el = scheme.find(f"{_A}{slot}")
        if el is None:
            continue
        for child in el:
            value = _hex(child.get("val") if child.tag == f"{_A}srgbClr" else child.get("lastClr"))
            if value:
                out[slot] = value
    return out


def _lum(value: str, change) -> str:
    """Apply a change to a colour's lightness (HSL), as Office's tints, shades and luminance settings do."""
    r, g, b = (int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = min(max(change(l), 0.0), 1.0)
    return "".join(f"{round(c * 255):02X}" for c in colorsys.hls_to_rgb(h, l, s))


def _contrast_kind(ink: str | None, behind: str | None, size_points: float | None) -> str | None:
    """The same judgement as the Word reader: text the colour of what is behind it, white or very pale text on a
    light background, or text too small to read. `behind` None means the usual white page or sheet."""
    fr = _fr()
    ink_level = fr._hex_level(ink)
    behind_level = fr._hex_level(behind)
    if ink_level is not None and ink_level >= fr.NEAR_WHITE and (behind_level is None or behind_level >= fr.PALE):
        return "white text"
    if ink_level is not None and behind_level is not None and max(
            abs(int(ink[i:i + 2], 16) - int(behind[i:i + 2], 16)) for i in (0, 2, 4)) / 255 < fr.SAME_COLOUR:
        return "text the colour of its background"
    if ink_level is not None and (behind_level is None or behind_level >= fr.PALE):
        if ink_level >= fr.NEAR_WHITE:
            return "white text"
        if ink_level >= fr.PALE:
            return "very pale text"
    if size_points is not None and size_points < fr.TINY_POINTS:
        return "tiny text"
    return None


def _xml(z, names, name):
    return SafeET.fromstring(z.read(name)) if name in names else None


def _rels(z, names, part: str) -> dict:
    """Relationship id to target part, for one part of an Office file."""
    folder, file = part.rsplit("/", 1) if "/" in part else ("", part)
    rel = f"{folder}/_rels/{file}.rels" if folder else f"_rels/{file}.rels"
    root = _xml(z, names, rel)
    out = {}
    if root is None:
        return out
    for r in root.iter(f"{_PR}Relationship"):
        target = r.get("Target") or ""
        if r.get("TargetMode") == "External":
            continue
        parts = (target.lstrip("/").split("/") if target.startswith("/") else (folder.split("/") if folder else []) + target.split("/"))
        resolved = []
        for p in parts:
            if p == "..":
                if resolved:
                    resolved.pop()
            elif p and p != ".":
                resolved.append(p)
        out[r.get("Id")] = "/".join(resolved)
    return out


def _guard_zip(z) -> str | None:
    fr = _fr()
    infos = z.infolist()
    if len(infos) > fr.MAX_ZIP_MEMBERS or sum(i.file_size for i in infos) > fr.MAX_ZIP_UNCOMPRESSED:
        return "too large when unpacked (a possible zip bomb)"
    if any(i.flag_bits & 0x1 for i in infos):
        return "it is password-protected"
    return None


def _sweep(z, names, read: set, skip: re.Pattern, kind: str) -> list:
    """Words in any part of the file not read above: not shown to a person, so kept for the reviewer."""
    fr = _fr()
    out = []
    for part in sorted(names):
        if (not part.endswith(".xml") or part in read or skip.match(part) or part.startswith(("_rels/", "docProps/"))
                or "/_rels/" in part or part == "[Content_Types].xml"):
            continue
        words = " ".join(t.strip() for t in (el.text for el in _xml(z, names, part).iter()) if t and t.strip())
        if words:
            out.append(fr._evidence(kind, "another part of the file", words))
    return out


def _properties(z, names) -> list:
    fr = _fr()
    fields = {}
    for part in ("docProps/core.xml", "docProps/app.xml", "docProps/custom.xml"):
        if part in names:
            for el in _xml(z, names, part).iter():
                if el.text and el.text.strip() and len(el) == 0:
                    fields[el.tag.split("}")[-1]] = el.text
    return fr._metadata_evidence(fields, "document properties")


def _office_notes(names) -> list:
    notes = []
    if any(n.lower().endswith("vbaproject.bin") for n in names):
        notes.append("it carries macros, which were not run")
    if any("externallink" in n.lower() for n in names):
        notes.append("it links to other files outside the data room, which were not read")
    return notes


# ---------------------------------------------------------------- Excel

def _column_number(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]*", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n


def _excel_colour(el, theme: dict) -> str | None:
    if el is None:
        return None
    value = None
    if el.get("rgb"):
        value = _hex(el.get("rgb"))
    elif el.get("theme") is not None:
        try:
            value = theme.get(_EXCEL_THEME[int(el.get("theme"))])
        except (ValueError, IndexError):
            return None
    elif el.get("indexed") is not None:
        try:
            value = _INDEXED.get(int(el.get("indexed")))
        except ValueError:
            return None
    if value and el.get("tint"):
        try:
            tint = float(el.get("tint"))
            value = _lum(value, (lambda l: l * (1 + tint)) if tint < 0 else (lambda l: l * (1 - tint) + tint))
        except ValueError:
            pass
    return value


def _shows_nothing(code: str) -> bool:
    """A number format whose every section is empty (";;;"): the cell's value is not shown."""
    bare = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', lambda m: "x" if m.group(0).startswith('"') and len(m.group(0)) > 2 else "", code)
    sections = bare.split(";")
    return len(sections) >= 3 and all(not s.strip() for s in sections)


class _Book:
    """A workbook's styles: for each cell style, the ink, the fill behind it, the size and whether it shows."""

    def __init__(self, styles, theme: dict):
        self.formats, self.fonts, self.fills, self.xfs = {}, [], [], []
        if styles is None:
            return
        for nf in styles.iter(f"{_S}numFmt"):
            self.formats[nf.get("numFmtId")] = nf.get("formatCode") or ""
        fonts = styles.find(f"{_S}fonts")
        for f in (fonts if fonts is not None else []):
            size = f.find(f"{_S}sz")
            try:
                points = float(size.get("val")) if size is not None else None
            except (TypeError, ValueError):
                points = None
            colour = f.find(f"{_S}color")
            self.fonts.append((_excel_colour(colour, theme) if colour is not None else None, points))
        fills = styles.find(f"{_S}fills")
        for fill in (fills if fills is not None else []):
            pattern = fill.find(f"{_S}patternFill")
            behind = None
            if pattern is not None and pattern.get("patternType") == "solid":
                behind = _excel_colour(pattern.find(f"{_S}fgColor"), theme)
            self.fills.append(behind)
        xfs = styles.find(f"{_S}cellXfs")
        for xf in (xfs if xfs is not None else []):
            self.xfs.append((int(xf.get("fontId") or 0), int(xf.get("fillId") or 0), xf.get("numFmtId") or "0"))

    def kind(self, style: int) -> str | None:
        if not 0 <= style < len(self.xfs):
            return None
        font_id, fill_id, fmt = self.xfs[style]
        code = self.formats.get(fmt, "")
        if code and _shows_nothing(code):
            return "a cell format that shows nothing"
        ink, size = self.fonts[font_id] if 0 <= font_id < len(self.fonts) else (None, None)
        if re.search(r"\[white\]", code or "", re.I):
            ink = "FFFFFF"
        behind = self.fills[fill_id] if 0 <= fill_id < len(self.fills) else None
        return _contrast_kind(ink, behind, size)


def _date(serial: str, code: str, fmt: str) -> str | None:
    """A date cell as a person sees it (Excel stores days since 1899-12-30)."""
    is_date = fmt in {str(i) for i in range(14, 23)} or (code and re.search(r"[dmy]", re.sub(r'"[^"]*"|\[[^\]]*\]', "", code), re.I)
                                                       and not re.search(r"[0#]", code))
    if not is_date:
        return None
    try:
        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(float(serial)))).isoformat()
    except (ValueError, OverflowError):
        return None


def read_xlsx(path: Path) -> dict:
    fr = _fr()
    with zipfile.ZipFile(path) as z:
        problem = _guard_zip(z)
        if problem:
            return {"text": "", "hidden": [], "unreadable": problem}
        names = {i.filename for i in z.infolist()}
        if "xl/workbook.xml" not in names:
            return {"text": "", "hidden": [], "unreadable": "not an Excel workbook"}
        workbook = _xml(z, names, "xl/workbook.xml")
        rels = _rels(z, names, "xl/workbook.xml")
        theme = _theme_colours(_xml(z, names, "xl/theme/theme1.xml"))
        book = _Book(_xml(z, names, "xl/styles.xml"), theme)
        strings = []  # each shared string as pieces of (text, ink or None, size or None)
        shared = _xml(z, names, "xl/sharedStrings.xml")
        for si in (shared.iter(f"{_S}si") if shared is not None else []):
            runs = si.findall(f"{_S}r")
            if runs:
                pieces = []
                for r in runs:
                    props = r.find(f"{_S}rPr")
                    colour = props.find(f"{_S}color") if props is not None else None
                    size = props.find(f"{_S}sz") if props is not None else None
                    try:
                        points = float(size.get("val")) if size is not None else None
                    except (TypeError, ValueError):
                        points = None
                    pieces.append(("".join(t.text or "" for t in r.iter(f"{_S}t")),
                                   _excel_colour(colour, theme) if colour is not None else None, points))
                strings.append(pieces)
            else:
                strings.append([("".join(t.text or "" for t in si.iter(f"{_S}t")), None, None)])
        text, hidden, read, cells = [], [], {"xl/workbook.xml", "xl/styles.xml", "xl/sharedStrings.xml"}, 0
        sheets = workbook.find(f"{_S}sheets")
        for number, sheet in enumerate(sheets if sheets is not None else [], 1):
            part = rels.get(sheet.get(f"{_R}id"))
            if not part or part not in names:
                continue
            read.add(part)
            root = _xml(z, names, part)
            state = sheet.get("state") or "visible"
            sheet_hidden = {"hidden": "hidden sheet", "veryHidden": "very hidden sheet"}.get(state)
            hidden_columns = set()
            for col in root.iter(f"{_S}col"):
                try:
                    width = float(col.get("width")) if col.get("width") is not None else None
                    if col.get("hidden") in ("1", "true") or width == 0:
                        hidden_columns.update(range(int(col.get("min")), int(col.get("max")) + 1))
                except (TypeError, ValueError):
                    continue
            shown, kept = [f"Sheet {number}: {sheet.get('name') or ''}".strip()], {}
            for row in root.iter(f"{_S}row"):
                try:
                    row_hidden = row.get("hidden") in ("1", "true") or (row.get("customHeight") in ("1", "true")
                                                                        and float(row.get("ht") or 1) == 0)
                except ValueError:
                    row_hidden = False
                line = []
                for c in row.iter(f"{_S}c"):
                    cells += 1
                    if cells > MAX_CELLS:
                        return {"text": "", "hidden": [], "unreadable": f"more than {MAX_CELLS:,} cells to check"}
                    try:
                        style = int(c.get("s") or 0)
                    except ValueError:
                        style = 0
                    kind_type, value = c.get("t"), c.find(f"{_S}v")
                    pieces = []
                    if kind_type == "s" and value is not None:
                        try:
                            pieces = strings[int(value.text)]
                        except (ValueError, IndexError, TypeError):
                            pieces = []
                    elif kind_type == "inlineStr":
                        pieces = [("".join(t.text or "" for t in c.iter(f"{_S}t")), None, None)]
                    elif value is not None and value.text is not None:
                        shown_value = value.text
                        if kind_type == "b":
                            shown_value = "TRUE" if value.text == "1" else "FALSE"
                        elif kind_type not in ("str", "e"):
                            _, _, fmt = book.xfs[style] if 0 <= style < len(book.xfs) else (0, 0, "0")
                            shown_value = _date(value.text, book.formats.get(fmt, ""), fmt) or value.text
                        pieces = [(shown_value, None, None)]
                    cell_kind = sheet_hidden or ("hidden row" if row_hidden else None) or (
                        "hidden column" if _column_number(c.get("r") or "") in hidden_columns else None) or book.kind(style)
                    for words, ink, size in pieces:
                        if not words.strip():
                            continue
                        _, fill_id, _ = book.xfs[style] if 0 <= style < len(book.xfs) else (0, 0, "0")
                        piece_kind = cell_kind or (_contrast_kind(ink, book.fills[fill_id] if 0 <= fill_id < len(book.fills)
                                                                  else None, size) if (ink or size) else None)
                        if piece_kind:
                            kept.setdefault(piece_kind, []).append(words)
                        else:
                            line.append(words)
                if line:
                    shown.append(" | ".join(line))
            if sheet_hidden and kept:
                kept = {sheet_hidden: [w for ws in kept.values() for w in ws]}
            hidden += [fr._evidence(k, f"sheet {number}", " ".join(ws)) for k, ws in kept.items()]
            if not sheet_hidden and len(shown) > 1:
                text.append("\n".join(shown))
            elif not sheet_hidden:
                text.append(shown[0])
            for drawing_id, target in _rels(z, names, part).items():  # text boxes drawn on the sheet
                if target.startswith("xl/drawings/") and target in names:
                    read.add(target)
                    for anchor in _xml(z, names, target):
                        props = anchor.find(f".//{_XDR}cNvPr")
                        words = " ".join(t.text or "" for t in anchor.iter(f"{_A}t")).strip()
                        if not words:
                            continue
                        if sheet_hidden or (props is not None and props.get("hidden") in ("1", "true")):
                            hidden.append(fr._evidence(sheet_hidden or "hidden text box", f"sheet {number}", words))
                        else:
                            text.append(words)
                elif target.startswith("xl/comments") and target in names:
                    read.add(target)
                    for comment in _xml(z, names, target).iter(f"{_S}comment"):
                        body = "".join(t.text or "" for t in comment.iter(f"{_S}t"))
                        if body.strip():
                            hidden.append(fr._evidence("comment", "comment", body))
        names_el = workbook.find(f"{_S}definedNames")
        for dn in (names_el if names_el is not None else []):  # a named value stored in the workbook, not on a sheet
            value = (dn.text or "").strip()
            if '"' in value and re.search(r"[A-Za-z]{3}", value):
                hidden.append(fr._evidence("text the spreadsheet does not show", "another part of the file", value))
        hidden += _sweep(z, names, read, re.compile(r"xl/(theme|styles|calcChain|printerSettings|charts|chartsheets|"
                                                     r"drawings/vmlDrawing|persons)"), "text the spreadsheet does not show")
        hidden += _properties(z, names)
        hidden += [fr._evidence("embedded file", "embedded objects", n.split("/", 2)[-1])
                   for n in sorted(names) if n.startswith("xl/embeddings/") and not n.endswith("/")]
        notes = _office_notes(names)
    return {"text": "\n\n".join(t for t in text if t.strip()), "hidden": hidden, "unreadable": None, "notes": notes}


# ---------------------------------------------------------------- PowerPoint

class _Deck:
    """A presentation's colours: its theme, the master's colour map, and each slide's background."""

    def __init__(self, z, names):
        self.z, self.names = z, names
        self.cache = {}

    def chain(self, slide_part: str) -> list:
        """The slide, its layout and its master, each as (part, root)."""
        out, part = [], slide_part
        for _ in range(3):
            root = _xml(self.z, self.names, part)
            if root is None:
                break
            out.append((part, root))
            nxt = next((t for t in _rels(self.z, self.names, part).values()
                        if re.match(r"ppt/slide(Layout|Master)s/", t)), None)
            if not nxt:
                break
            part = nxt
        return out

    def theme(self, master_part: str) -> dict:
        target = next((t for t in _rels(self.z, self.names, master_part).values() if t.startswith("ppt/theme/")), None)
        return _theme_colours(_xml(self.z, self.names, target) if target else None)


def _ppt_colour(el, theme: dict, colour_map: dict) -> str | None:
    """A DrawingML colour (srgbClr, schemeClr, sysClr or prstClr, with lumMod, lumOff, tint and shade) as hex."""
    if el is None:
        return None
    value = None
    if el.tag == f"{_A}srgbClr":
        value = _hex(el.get("val"))
    elif el.tag == f"{_A}schemeClr":
        name = el.get("val") or ""
        value = theme.get(colour_map.get(name, name))
    elif el.tag == f"{_A}sysClr":
        value = _hex(el.get("lastClr"))
    elif el.tag == f"{_A}prstClr":
        value = _PRESET.get(el.get("val") or "")
    if not value:
        return None
    mod, off = 1.0, 0.0
    for change in el:
        try:
            amount = int(change.get("val") or 0) / 100000
        except ValueError:
            continue
        name = change.tag.split("}")[-1]
        if name == "lumMod":
            mod = amount
        elif name == "lumOff":
            off = amount
        elif name == "tint":
            value = _lum(value, lambda l, a=amount: l * a + (1 - a))
        elif name == "shade":
            value = _lum(value, lambda l, a=amount: l * a)
    if mod != 1.0 or off:
        value = _lum(value, lambda l: l * mod + off)
    return value


def _solid(el, theme, colour_map):
    """The colour of a solidFill (or a background/fill reference) inside `el`, if any."""
    if el is None:
        return None
    fill = el.find(f"{_A}solidFill")
    if fill is not None and len(fill):
        return _ppt_colour(fill[0], theme, colour_map)
    return None


def _background(chain, theme, colour_map) -> tuple[str | None, bool]:
    """The slide's background as hex, and whether it could be worked out (a picture or gradient cannot)."""
    for _, root in chain:
        bg = root.find(f"{_P}cSld/{_P}bg")
        if bg is None:
            continue
        props = bg.find(f"{_P}bgPr")
        if props is not None:
            colour = _solid(props, theme, colour_map)
            return colour, colour is not None
        ref = bg.find(f"{_P}bgRef")
        if ref is not None and len(ref):
            colour = _ppt_colour(ref[0], theme, colour_map)
            return colour, colour is not None
        return None, False
    return theme.get(colour_map.get("bg1", "lt1")), True


def _default_ink(chain, placeholder: str | None, presentation, theme, colour_map) -> str | None:
    """The colour text takes when its run sets none: the master's title or body style for placeholders, the
    presentation's default text style otherwise, else the master's text colour."""
    master = chain[-1][1] if chain else None
    styles = master.find(f"{_P}txStyles") if master is not None else None
    style = None
    if styles is not None and placeholder is not None:
        style = styles.find(f"{_P}titleStyle" if placeholder in ("title", "ctrTitle") else f"{_P}bodyStyle")
    elif presentation is not None:
        style = presentation.find(f"{_P}defaultTextStyle")
    if style is not None:
        props = style.find(f".//{_A}lvl1pPr/{_A}defRPr")
        colour = _solid(props, theme, colour_map)
        if colour:
            return colour
    return theme.get(colour_map.get("tx1", "dk1"))


def _shape_texts(tree, slide_size, theme, colour_map, behind, behind_known, chain, presentation):
    """Walk a slide's shapes: (visible paragraphs, {kind: [hidden words]})."""
    visible, hidden = [], {}
    width, height = slide_size

    def place(xfrm, transform):
        off, ext = (xfrm.find(f"{_A}off"), xfrm.find(f"{_A}ext")) if xfrm is not None else (None, None)
        if off is None or ext is None:
            return None
        try:
            x, y, cx, cy = (int(off.get("x")), int(off.get("y")), int(ext.get("cx")), int(ext.get("cy")))
        except (TypeError, ValueError):
            return None
        sx, sy, dx, dy = transform
        return (x * sx + dx, y * sy + dy, cx * sx, cy * sy)

    def walk(el, forced, transform):
        tag = el.tag.split("}")[-1]
        props = next((found for found in (el.find(f"{_P}{wrap}/{_P}cNvPr") for wrap in ("nvSpPr", "nvGrpSpPr",
                      "nvGraphicFramePr", "nvCxnSpPr", "nvPicPr")) if found is not None), None)
        if props is not None and props.get("hidden") in ("1", "true"):
            forced = forced or "hidden shape"
        if tag == "grpSp":
            g = el.find(f"{_P}grpSpPr/{_A}xfrm")
            box = place(g, transform)
            if box and (box[0] + box[2] <= 0 or box[1] + box[3] <= 0 or box[0] >= width or box[1] >= height):
                forced = forced or "text off the slide"
            new = transform
            if g is not None and box:
                ch_off, ch_ext = g.find(f"{_A}chOff"), g.find(f"{_A}chExt")
                try:
                    cx0, cy0 = int(ch_off.get("x")), int(ch_off.get("y"))
                    cw, chh = int(ch_ext.get("cx")) or 1, int(ch_ext.get("cy")) or 1
                    sx, sy = box[2] / cw, box[3] / chh
                    new = (sx, sy, box[0] - cx0 * sx, box[1] - cy0 * sy)
                except (AttributeError, TypeError, ValueError):
                    pass
            for child in el:
                walk(child, forced, new)
            return
        if tag in ("sp", "graphicFrame", "cxnSp"):
            xfrm = el.find(f"{_P}spPr/{_A}xfrm") if tag != "graphicFrame" else el.find(f"{_P}xfrm")
            box = place(xfrm, transform)
            if box and (box[0] + box[2] <= 0 or box[1] + box[3] <= 0 or box[0] >= width or box[1] >= height):
                forced = forced or "text off the slide"
            fill = _solid(el.find(f"{_P}spPr"), theme, colour_map)
            if fill is None:
                ref = el.find(f"{_P}style/{_A}fillRef")
                if ref is not None and (ref.get("idx") or "0") != "0" and len(ref):
                    fill = _ppt_colour(ref[0], theme, colour_map)
            ph = el.find(f".//{_P}nvPr/{_P}ph")
            placeholder = (ph.get("type") or "body") if ph is not None else None
            base_ink = _default_ink(chain, placeholder, presentation, theme, colour_map)
            for body in el.iter(f"{_P}txBody"):
                paragraph(body, forced, fill if fill else (behind if behind_known else None), fill is not None or behind_known, base_ink)
            for cell in el.iter(f"{_A}tc"):  # tables
                cell_fill = _solid(cell.find(f"{_A}tcPr"), theme, colour_map) or (fill if fill else (behind if behind_known else None))
                body = cell.find(f"{_A}txBody")
                if body is not None:
                    paragraph(body, forced, cell_fill, cell_fill is not None or behind_known, base_ink)
            return
        for child in el:
            walk(child, forced, transform)

    def paragraph(body, forced, behind_here, known, base_ink):
        level_default = body.find(f"{_A}lstStyle/{_A}lvl1pPr/{_A}defRPr")
        shape_ink = _solid(level_default, theme, colour_map) or base_ink
        for p in body.iter(f"{_A}p"):
            p_default = p.find(f"{_A}pPr/{_A}defRPr")
            p_ink = _solid(p_default, theme, colour_map) or shape_ink
            words = []
            for run in p:
                if run.tag not in (f"{_A}r", f"{_A}fld"):
                    continue
                t = run.find(f"{_A}t")
                piece = t.text if t is not None and t.text else ""
                if not piece:
                    continue
                props = run.find(f"{_A}rPr")
                ink = _solid(props, theme, colour_map) or p_ink
                size = None
                if props is not None and props.get("sz"):
                    try:
                        size = int(props.get("sz")) / 100
                    except ValueError:
                        size = None
                kind = forced or (_contrast_kind(ink, behind_here, size) if known else _contrast_kind(None, None, size))
                if kind:
                    hidden.setdefault(kind, []).append(piece)
                else:
                    words.append(piece)
            if "".join(words).strip():
                visible.append("".join(words))

    walk(tree, None, (1.0, 1.0, 0.0, 0.0))
    return visible, hidden


def read_pptx(path: Path) -> dict:
    fr = _fr()
    with zipfile.ZipFile(path) as z:
        problem = _guard_zip(z)
        if problem:
            return {"text": "", "hidden": [], "unreadable": problem}
        names = {i.filename for i in z.infolist()}
        if "ppt/presentation.xml" not in names:
            return {"text": "", "hidden": [], "unreadable": "not a PowerPoint presentation"}
        presentation = _xml(z, names, "ppt/presentation.xml")
        size = presentation.find(f"{_P}sldSz")
        try:
            slide_size = (int(size.get("cx")), int(size.get("cy")))
        except (AttributeError, TypeError, ValueError):
            slide_size = (12192000, 6858000)
        rels = _rels(z, names, "ppt/presentation.xml")
        deck = _Deck(z, names)
        text, hidden, read = [], [], {"ppt/presentation.xml"}
        ids = presentation.find(f"{_P}sldIdLst")
        slides = [rels.get(s.get(f"{_R}id")) for s in (ids if ids is not None else [])]
        if len(slides) > MAX_SLIDES:
            return {"text": "", "hidden": [], "unreadable": f"more than {MAX_SLIDES} slides to check"}
        for number, part in enumerate(slides, 1):
            if not part or part not in names:
                continue
            read.add(part)
            chain = deck.chain(part)
            root = chain[0][1]
            master_part, master = chain[-1]
            theme = deck.theme(master_part)
            cmap_el = master.find(f"{_P}clrMap")
            colour_map = dict(cmap_el.attrib) if cmap_el is not None else {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}
            behind, known = _background(chain, theme, colour_map)
            tree = root.find(f"{_P}cSld/{_P}spTree")
            forced = "hidden slide" if root.get("show") in ("0", "false") else None
            visible, kinds = _shape_texts(tree, slide_size, theme, colour_map, behind, known, chain, presentation) if tree is not None else ([], {})
            if forced:
                words = visible + [w for ws in kinds.values() for w in ws]
                if any(w.strip() for w in words):
                    hidden.append(fr._evidence("hidden slide", f"slide {number}", " ".join(words)))
            else:
                text.append("\n".join([f"Slide {number}:"] + visible))
                hidden += [fr._evidence(k, f"slide {number}", " ".join(ws)) for k, ws in kinds.items() if any(w.strip() for w in ws)]
            for target in _rels(z, names, part).values():
                if target.startswith("ppt/notesSlides/") and target in names:
                    read.add(target)
                    notes_root = _xml(z, names, target)
                    words = []
                    for sp in notes_root.iter(f"{_P}sp"):
                        ph = sp.find(f".//{_P}nvPr/{_P}ph")
                        if ph is not None and ph.get("type") in ("sldImg", "sldNum", "hdr", "ftr", "dt"):
                            continue
                        words += [t.text for t in sp.iter(f"{_A}t") if t.text]
                    if " ".join(words).strip():
                        hidden.append(fr._evidence("speaker notes", f"slide {number}", " ".join(words)))
                elif target.startswith("ppt/comments/") and target in names:
                    read.add(target)
                    body = " ".join(t.text for t in _xml(z, names, target).iter() if t.text and t.text.strip()
                                    and t.tag.split("}")[-1] in ("text", "t"))
                    if body.strip():
                        hidden.append(fr._evidence("comment", "comment", body))
                elif target.startswith("ppt/diagrams/drawing") and target in names:  # SmartArt, as drawn
                    read.add(target)
                    words = " ".join(t.text for t in _xml(z, names, target).iter(f"{_A}t") if t.text)
                    if words.strip():
                        (hidden.append(fr._evidence("hidden slide", f"slide {number}", words)) if forced
                         else text.append(words))
        hidden += _sweep(z, names, read, re.compile(r"ppt/(slideLayouts|slideMasters|theme|notesMasters|handoutMasters|"
                                                     r"presProps|viewProps|tableStyles|charts|diagrams|commentAuthors|"
                                                     r"authors|notesSlides|comments|slides/)"),
                         "text the presentation does not show")
        hidden += _properties(z, names)
        hidden += [fr._evidence("embedded file", "embedded objects", n.split("/", 2)[-1])
                   for n in sorted(names) if n.startswith("ppt/embeddings/") and not n.endswith("/")]
        notes = _office_notes(names)
    return {"text": "\n\n".join(t for t in text if t.strip()), "hidden": hidden, "unreadable": None, "notes": notes}


# ---------------------------------------------------------------- images, archives and email

def read_image(path: Path) -> dict:
    """An image (a scan, a photo of a page) drawn into a one-page PDF and read as a scanned page is."""
    fr = _fr()
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 60_000_000  # larger is refused (a decompression bomb), not read
    with Image.open(path) as img:
        frames = []
        for i in range(min(getattr(img, "n_frames", 1), fr.MAX_PDF_PAGES)):
            img.seek(i)
            frame = img.convert("L")
            longest = max(frame.size)
            if longest > 3300:  # about A4 at 300 dots per inch
                frame = frame.resize((max(1, round(frame.size[0] * 3300 / longest)), max(1, round(frame.size[1] * 3300 / longest))))
            frames.append(frame)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "image.pdf"
        frames[0].save(pdf, "PDF", resolution=300.0, save_all=len(frames) > 1, append_images=frames[1:])
        out = fr.read_file(pdf)
    if out.get("unreadable"):
        out["unreadable"] = out["unreadable"].replace("PDF", "image")
    return out


def _nested(data: bytes, suffix: str, depth: int) -> dict:
    """Read a file found inside an archive or an email, as its own file."""
    fr = _fr()
    if depth >= MAX_DEPTH:
        return {"text": "", "hidden": [], "unreadable": "another archive or email inside one already opened twice"}
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / ("inner" + suffix)
        target.write_bytes(data)
        return fr.read_file(target, depth=depth + 1)


def _safe_suffix(name: str) -> str:
    suffix = Path(str(name or "")).suffix.lower()
    return suffix if re.fullmatch(r"\.[a-z0-9]{1,5}", suffix) else ""


def _merge(label: str, name: str, where: str, inner: dict, text: list, hidden: list, notes: list) -> None:
    """Fold one inner file's reading into the outer one. Its evidence keeps its kind; its place becomes the
    outer one's, since a person finds it by opening that file. The file's own name goes only with its text (a
    person sees it when opening the archive or email), never into the notes, which reach the reviewer's pack."""
    if inner.get("unreadable"):
        notes.append(f"{label} was withheld (not read: {inner['unreadable']})")
        return
    if inner.get("text", "").strip():
        text.append(f"{label} ({name[:80]}):\n{inner['text']}")
    hidden.extend(dict(h, where=where) for h in inner.get("hidden") or [] if isinstance(h, dict))
    notes.extend(f"{label}: {n}" for n in inner.get("notes") or [])


def read_zip(path: Path, depth: int = 0) -> dict:
    with zipfile.ZipFile(path) as z:
        problem = _guard_zip(z)
        if problem:
            return {"text": "", "hidden": [], "unreadable": problem}
        files = [i for i in z.infolist() if not i.is_dir()]
        text, hidden, notes = [], [], []
        for number, info in enumerate(files, 1):
            leaf = info.filename.replace("\\", "/").rsplit("/", 1)[-1]
            if not leaf or leaf.startswith(".") or info.filename.startswith("__MACOSX/"):
                continue
            inner = _nested(z.read(info), _safe_suffix(leaf), depth)  # the name is never used as a path
            _merge(f"File {number} in the archive", leaf, f"archive file {number}", inner, text, hidden, notes)
    return {"text": "\n\n".join(text), "hidden": hidden, "unreadable": None,
            "notes": [f"an archive of {len(files)} file(s), each read as its own file"] + notes}


def _html_words(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|head)\b.*?</\1>|<!--.*?-->", " ", html)
    return re.sub(r"\s+", " ", html_text.unescape(re.sub(r"<[^>]+>", " ", html))).strip()


def _words(text: str) -> list:
    return re.findall(r"[a-z0-9£$€%]+", text.lower())


def read_eml(path: Path, depth: int = 0) -> dict:
    message = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
    head = [f"{h}: {message[h]}" for h in ("From", "To", "Cc", "Date", "Subject") if message[h]]
    plain = message.get_body(preferencelist=("plain",))
    web = message.get_body(preferencelist=("html",))
    plain_text = plain.get_content() if plain is not None else None
    if web is not None:
        web_text = _html_words(web.get_content())
        if plain_text is None:
            return {"text": "", "hidden": [], "unreadable": "an email with only a web-page body, which can hide text: "
                                                           "a person must open it"}
        plain_words, web_words = _words(plain_text), _words(web_text)
        if set(plain_words) ^ set(web_words):
            return {"text": "", "hidden": [], "unreadable": "its plain-text and web-page versions say different things "
                                                           "(a mail program shows the web page): a person must open it"}
    text, hidden, notes = ["\n".join(head) + ("\n\n" + plain_text.strip() if plain_text else "")], [], []
    attachments = list(message.iter_attachments())
    if len(attachments) > MAX_ATTACHMENTS:
        return {"text": "", "hidden": [], "unreadable": f"more than {MAX_ATTACHMENTS} attachments"}
    for number, part in enumerate(attachments, 1):
        try:
            data = part.get_payload(decode=True) or b""
        except Exception:  # an attachment that cannot be decoded is named, never half-read
            notes.append(f"attachment {number} was withheld (not read: it could not be decoded)")
            continue
        name = str(part.get_filename() or "")
        inner = _nested(data, _safe_suffix(name), depth)
        _merge(f"Attachment {number}", name, f"attachment {number}", inner, text, hidden, notes)
    if attachments:
        notes.insert(0, f"an email with {len(attachments)} attachment(s), each read as its own file")
    return {"text": "\n\n".join(t for t in text if t.strip()), "hidden": hidden, "unreadable": None, "notes": notes}
