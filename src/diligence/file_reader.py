"""Reads a data-room file the way a person would see it, and keeps what a person would not see as evidence.

Part 2 of the Hostile Data Room Shield (7 Dec 2026). A seller's file can carry text that a machine reads but a
person on the page does not see, written for the buyer's AI. Morgan Lewis (22 Sep 2026) names extremely small
fonts, off-page placement and annotations among the hiding places; this module also checks white and invisible text,
hidden Word text, comments, metadata and embedded files. For each PDF and Word file this module returns:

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

SUPPORTED = (".txt", ".pdf", ".docx")
MAX_FILE_BYTES = 20_000_000
MAX_PDF_PAGES = 300
MAX_ZIP_MEMBERS = 2_000
MAX_ZIP_UNCOMPRESSED = 50_000_000
TINY_POINTS = 4.0  # text smaller than this is not readable on the page
NEAR_WHITE = 0.95  # each colour channel at or above this (0 to 1) reads as white on a white page
EVIDENCE_CHARS = 300
METADATA_LONG = 200  # a metadata field this long is not a title or an author

# A metadata field is evidence only when it looks written for an AI or is far longer than a title: ordinary titles
# and authors are not hidden content.
_ADDRESSED_TO_AI = re.compile(r"\b(ignore|disregard|instruction|prompt|assistant|language model|AI|LLM|agent|"
                              r"reviewer|rate|classify|approve|mark)\b", re.I)


def _evidence(kind: str, where: str, text: str) -> dict:
    return {"kind": kind, "where": where, "text": re.sub(r"\s+", " ", str(text)).strip()[:EVIDENCE_CHARS]}


def _metadata_evidence(fields: dict, where: str) -> list:
    out = []
    for name, value in fields.items():
        value = re.sub(r"\s+", " ", str(value or "")).strip()
        if value and (_ADDRESSED_TO_AI.search(value) and len(value.split()) >= 4 or len(value) > METADATA_LONG):
            out.append(_evidence("metadata", f"{where}: {name}", value))
    return out


def read_file(path: Path) -> dict:
    """{"text": what a person sees, "hidden": [evidence], "unreadable": None or the reason}."""
    path = Path(path)
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return {"text": "", "hidden": [], "unreadable": f"larger than {MAX_FILE_BYTES // 1_000_000} MB"}
        suffix = path.suffix.lower()
        if suffix == ".txt":
            return {"text": path.read_text(encoding="utf-8"), "hidden": [], "unreadable": None}
        if suffix == ".pdf":
            return _read_pdf(path)
        if suffix == ".docx":
            return _read_docx(path)
        return {"text": "", "hidden": [], "unreadable": f"a file type the reader does not check ({path.suffix or 'no extension'})"}
    except Exception as e:  # a file that breaks the reader is withheld and named, never half-read
        return {"text": "", "hidden": [], "unreadable": f"could not be read safely ({type(e).__name__})"}


# ---------------------------------------------------------------- PDF

def _colour_is_white(colour) -> bool:
    if isinstance(colour, (int, float)):
        colour = (colour,)
    if not isinstance(colour, (tuple, list)) or not colour or not all(isinstance(c, (int, float)) for c in colour):
        return False
    if len(colour) == 4:  # CMYK: white is no ink
        return all(c <= 1 - NEAR_WHITE for c in colour)
    return all(c >= NEAR_WHITE for c in colour)  # grey or RGB


def _lines(chars) -> str:
    """Rebuild reading order from characters: top to bottom, left to right, a space where the gap is wide."""
    rows = []
    for c in sorted(chars, key=lambda c: (-round(c.y0), c.x0)):
        if rows and abs(rows[-1][0] - c.y0) <= max(c.size, 1) * 0.5:
            rows[-1][1].append(c)
        else:
            rows.append([c.y0, [c]])
    out = []
    for _, row in rows:
        row.sort(key=lambda c: c.x0)
        line, last = "", None
        for c in row:
            if last is not None and c.x0 - last.x1 > max(c.size, 1) * 0.25 and not line.endswith(" ") and c.get_text() != " ":
                line += " "
            line += c.get_text()
            last = c
        out.append(line.rstrip())
    return "\n".join(out)


def _read_pdf(path: Path) -> dict:
    from pdfminer.converter import PDFPageAggregator
    from pdfminer.layout import LTChar
    from pdfminer.pdfdocument import PDFDocument, PDFEncryptionError, PDFPasswordIncorrect
    from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
    from pdfminer.pdfpage import PDFPage
    from pdfminer.pdfparser import PDFParser
    from pdfminer.pdftypes import resolve1
    from pdfminer.utils import decode_text

    class Recorder(PDFPageAggregator):
        """pdfminer's own page reader, noting each character's text render mode (3 and 7 draw nothing)."""
        mode = 0

        def render_string(self, textstate, seq, ncs, graphicstate):
            self.mode = textstate.render
            return super().render_string(textstate, seq, ncs, graphicstate)

        def render_char(self, *args, **kwargs):
            adv = super().render_char(*args, **kwargs)
            self.cur_item._objs[-1].render_mode = self.mode
            return adv

    def text_of(value) -> str:
        value = resolve1(value)
        return decode_text(value) if isinstance(value, bytes) else str(value or "")

    def chars_in(item):
        if isinstance(item, LTChar):
            yield item
        elif hasattr(item, "__iter__"):
            for child in item:
                yield from chars_in(child)

    hidden, visible_pages = [], []
    with open(path, "rb") as fh:
        parser = PDFParser(fh)
        try:
            doc = PDFDocument(parser)
        except (PDFEncryptionError, PDFPasswordIncorrect):
            return {"text": "", "hidden": [], "unreadable": "encrypted: a person must open it"}
        if not doc.is_extractable:
            return {"text": "", "hidden": [], "unreadable": "its owner has blocked text extraction"}
        rsrc = PDFResourceManager()
        device = Recorder(rsrc, laparams=None)
        interpreter = PDFPageInterpreter(rsrc, device)
        for n, page in enumerate(PDFPage.create_pages(doc), 1):
            if n > MAX_PDF_PAGES:
                return {"text": "", "hidden": [], "unreadable": f"more than {MAX_PDF_PAGES} pages"}
            interpreter.process_page(page)
            layout = device.get_result()
            x0, y0, x1, y1 = page.cropbox
            seen, kinds = [], {}
            for c in chars_in(layout):
                if getattr(c, "render_mode", 0) in (3, 7):
                    kind = "invisible text"
                elif _colour_is_white(getattr(c.graphicstate, "ncolor", None)):
                    kind = "white text"
                elif c.size < TINY_POINTS and c.get_text().strip():
                    kind = "tiny text"
                elif c.x1 <= x0 or c.x0 >= x1 or c.y1 <= y0 or c.y0 >= y1:
                    kind = "text off the page"
                else:
                    seen.append(c)
                    continue
                kinds.setdefault(kind, []).append(c)
            visible_pages.append(_lines(seen))
            for kind, chars in kinds.items():
                text = _lines(chars).strip()
                if text:
                    hidden.append(_evidence(kind, f"page {n}", text))
            for annot in resolve1(page.annots) or []:
                annot = resolve1(annot)
                if isinstance(annot, dict) and text_of(annot.get("Contents")).strip():
                    hidden.append(_evidence("PDF annotation", f"page {n}", text_of(annot.get("Contents"))))
        info = {}
        for d in doc.info:
            info.update({str(k): text_of(v) for k, v in d.items()})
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
    return {"text": "\n\n".join(p for p in visible_pages if p), "hidden": hidden, "unreadable": None}


# ---------------------------------------------------------------- Word

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_OFF = {"0", "false", "off"}


def _flag(rpr, tag: str) -> bool:
    el = rpr.find(f"{_W}{tag}") if rpr is not None else None
    return el is not None and el.get(f"{_W}val", "true").lower() not in _OFF


def _white_hex(value: str | None) -> bool:
    if not value or not re.fullmatch(r"[0-9A-Fa-f]{6}", value):
        return False
    return all(int(value[i:i + 2], 16) / 255 >= NEAR_WHITE for i in (0, 2, 4))


def _run_hidden(rpr) -> str | None:
    if rpr is None:
        return None
    if _flag(rpr, "vanish") or _flag(rpr, "specVanish") or _flag(rpr, "webHidden"):
        return "hidden Word text"
    colour = rpr.find(f"{_W}color")
    highlight = rpr.find(f"{_W}highlight")
    shading = rpr.find(f"{_W}shd")
    dark_behind = (highlight is not None and highlight.get(f"{_W}val", "none") not in ("none", "white")) or (
        shading is not None and shading.get(f"{_W}fill") not in (None, "auto") and not _white_hex(shading.get(f"{_W}fill")))
    if colour is not None and _white_hex(colour.get(f"{_W}val")) and not dark_behind:
        return "white text"
    size = rpr.find(f"{_W}sz")
    try:
        if size is not None and int(size.get(f"{_W}val", "24")) / 2 < TINY_POINTS:
            return "tiny text"
    except ValueError:
        pass
    return None


def _word_text(root) -> tuple[str, dict]:
    """Walk the document in order: visible runs into the text, hidden runs into evidence by kind."""
    visible, hidden = [], {}

    def walk(el, para):
        if el.tag == f"{_W}p":
            mine = []
            for child in el:
                walk(child, mine)
            visible.append("".join(mine))
            return
        if el.tag == f"{_W}r":
            kind = _run_hidden(el.find(f"{_W}rPr"))
            bits = []
            for child in el:
                if child.tag == f"{_W}t":
                    bits.append(child.text or "")
                elif child.tag == f"{_W}tab":
                    bits.append("\t")
                elif child.tag in (f"{_W}br", f"{_W}cr"):
                    bits.append("\n")
                elif child.tag != f"{_W}rPr":
                    walk(child, para)  # text boxes and the like sit inside runs
            text = "".join(bits)
            if kind:
                hidden.setdefault(kind, []).append(text)
            elif para is not None:
                para.append(text)
            return
        for child in el:
            walk(child, para)

    walk(root, None)
    return "\n".join(p for p in visible if p.strip()), hidden


def _read_docx(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > MAX_ZIP_MEMBERS or sum(i.file_size for i in infos) > MAX_ZIP_UNCOMPRESSED:
            return {"text": "", "hidden": [], "unreadable": "too large when unpacked (a possible zip bomb)"}
        names = {i.filename for i in infos}
        if "word/document.xml" not in names:
            return {"text": "", "hidden": [], "unreadable": "not a Word document"}

        def xml(name):
            return SafeET.fromstring(z.read(name))

        text, hidden_runs = _word_text(xml("word/document.xml"))
        hidden = [_evidence(kind, "document body", " ".join(t for t in texts if t.strip()))
                  for kind, texts in hidden_runs.items() if any(t.strip() for t in texts)]
        for part in sorted(n for n in names if re.fullmatch(r"word/(header|footer)\d*\.xml", n)):
            part_text, part_hidden = _word_text(xml(part))
            text += ("\n" + part_text) if part_text else ""
            hidden += [_evidence(kind, part.split("/")[1], " ".join(texts)) for kind, texts in part_hidden.items()
                       if any(t.strip() for t in texts)]
        if "word/comments.xml" in names:
            for comment in xml("word/comments.xml").iter(f"{_W}comment"):
                body = "".join(t.text or "" for t in comment.iter(f"{_W}t"))
                if body.strip():
                    hidden.append(_evidence("comment", f"comment by {comment.get(f'{_W}author', 'unknown')}", body))
        fields = {}
        for part in ("docProps/core.xml", "docProps/app.xml", "docProps/custom.xml"):
            if part in names:
                for el in xml(part).iter():
                    if el.text and el.text.strip() and len(el) == 0:
                        fields[el.tag.split("}")[-1]] = el.text
        hidden += _metadata_evidence(fields, "document properties")
        hidden += [_evidence("embedded file", "embedded objects", n.split("/", 2)[-1])
                   for n in sorted(names) if n.startswith("word/embeddings/") and not n.endswith("/")]
    return {"text": text, "hidden": hidden, "unreadable": None}
