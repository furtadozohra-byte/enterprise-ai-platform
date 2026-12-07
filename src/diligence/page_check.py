"""See the page: compare what a PDF page shows with the text a machine pulls out of it (7 Dec 2026).

The code rules in file_reader.py explain why text is hidden (white, tiny, clipped, covered...), but they read the
file's drawing instructions, and a seller can hide text in ways no rule anticipates: a font that draws one word
while the machine reads another, a picture or pattern behind or over the words, a layer the file does not register.
OWASP's LLM Prompt Injection Prevention Cheat Sheet recommends the check that catches all of these: render each page
and flag extracted text that does not appear on it. So every PDF page is drawn as a picture (PDFium, the engine in
Chrome) and read back with OCR (Tesseract), in this process, with no outside program run:

- words the machine reads but the page does not show are kept from the agent and shown to a person as evidence;
- words the page shows that the machine cannot read (a scanned page, a picture of a clause) are given to the agent,
  and a note says which pages were read by OCR, so a person knows figures there may be misread;
- if OCR is not installed, PDFs are withheld for a person to open rather than read unchecked.

Each word the machine reads is matched with what OCR reads at the same place on the drawn page (PDFium maps each
pixel back to the page), so columns, tables and repeated wording do not confuse it. OCR misreads some letters, so a
run of words must be missing before it counts as hidden (MIN_SPAN_WORDS) and letters match loosely (WORD_MATCH); a
figure must match exactly, and one figure drawn differently counts on its own. Code, not AI, does all of this.
"""
import difflib
import hashlib
import os
import re
from pathlib import Path

RENDER_DPI = 300
MIN_SPAN_WORDS = 3  # this many words in a row, missing from the page (or only on the page), before it counts
WORD_MATCH = 0.8  # how alike two words must be (0 to 1) to count as the same word read twice (figures: exactly)
CONFIDENT = 80  # OCR confidence (0 to 100) at which a figure drawn differently counts on its own
PICTURE_CONFIDENCE = 60  # OCR confidence for words read from a picture to reach the agent
MAX_PAGES_CHECKED = 300
_TESSDATA_PLACES = ("/usr/share/tesseract-ocr/5/tessdata", "/usr/share/tesseract-ocr/4.00/tessdata",
                    "/usr/share/tessdata", "/usr/local/share/tessdata", "/opt/homebrew/share/tessdata")
_CACHE: dict = {}  # file fingerprint -> OCR words per page, so a file read many times is drawn once


def _tessdata() -> str | None:
    for place in ([os.environ["TESSDATA_PREFIX"]] if os.environ.get("TESSDATA_PREFIX") else []) + list(_TESSDATA_PLACES):
        if (Path(place) / "eng.traineddata").is_file():
            return str(place)
    return None


def available() -> str | None:
    """None when the page check can run; otherwise the reason it cannot."""
    try:
        import pypdfium2  # noqa: F401
        import tesserocr  # noqa: F401
    except ImportError as e:
        return f"the page check is not installed ({e.name})"
    if _tessdata() is None:
        return "the OCR language data is not installed (tesseract-ocr-eng)"
    return None


def _key(word: str) -> str:
    return re.sub(r"[^0-9a-z]", "", word.lower())


def _ocr_pages(path: Path, pages: int) -> list:
    """For each page, the words OCR reads on the drawn page: (text, confidence, box in the PDF's own coordinates)."""
    data = path.read_bytes()
    print_ = hashlib.sha256(data).hexdigest()
    if print_ in _CACHE:
        return _CACHE[print_]
    import ctypes

    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_c
    import tesserocr
    out = []
    doc = pdfium.PdfDocument(data)
    try:
        with tesserocr.PyTessBaseAPI(path=_tessdata(), lang="eng") as api:
            for n in range(min(len(doc), pages)):
                page = doc[n]
                image = page.render(scale=RENDER_DPI / 72, may_draw_forms=True).to_pil().convert("L")
                api.SetImage(image)
                api.Recognize()
                width, height = image.size
                x, y = ctypes.c_double(), ctypes.c_double()
                matrix = page_matrix(page.get_mediabox(), page.get_rotation())

                def to_page(px, py):  # PDFium maps a pixel back to the page; then the page is placed as pdfminer places it
                    pdfium_c.FPDF_DeviceToPage(page.raw, 0, 0, width, height, 0, int(px), int(py),
                                               ctypes.byref(x), ctypes.byref(y))
                    return apply(matrix, (x.value, y.value))
                words = []
                for item in tesserocr.iterate_level(api.GetIterator(), tesserocr.RIL.WORD):
                    text = item.GetUTF8Text(tesserocr.RIL.WORD) or ""
                    box = item.BoundingBox(tesserocr.RIL.WORD)
                    if not text.strip() or not box:
                        continue
                    corners = [to_page(px, py) for px, py in ((box[0], box[1]), (box[2], box[1]), (box[0], box[3]),
                                                               (box[2], box[3]))]
                    xs, ys = [c[0] for c in corners], [c[1] for c in corners]
                    words.append((text, item.Confidence(tesserocr.RIL.WORD), (min(xs), min(ys), max(xs), max(ys))))
                out.append(words)
    finally:
        doc.close()
    if len(_CACHE) > 256:
        _CACHE.clear()
    _CACHE[print_] = out
    return out


def page_matrix(mediabox, rotate) -> tuple:
    """The matrix pdfminer applies to a page (its origin moved to 0,0 and its /Rotate applied), so boxes from the
    drawn page and from pdfminer can be compared in the same coordinates."""
    x0, y0, x1, y1 = mediabox
    return {90: (0, -1, 1, 0, -y0, x1), 180: (-1, 0, 0, -1, x1, y1), 270: (0, 1, -1, 0, y1, -x0)}.get(
        int(rotate or 0) % 360, (1, 0, 0, 1, -x0, -y0))


def apply(matrix, point) -> tuple:
    a, b, c, d, e, f = matrix
    return a * point[0] + c * point[1] + e, b * point[0] + d * point[1] + f


def _near(a, b, margin) -> bool:
    return not (a[2] + margin < b[0] or b[2] + margin < a[0] or a[3] + margin < b[1] or b[3] + margin < a[1])


def _shown_at(word: dict, ocr: list) -> tuple:
    """Whether the drawn page shows this word where the machine reads it: (matched, OCR read something there with
    confidence). Figures must match exactly; other words loosely, as OCR misreads some letters."""
    box = word["box"]
    margin = max(box[3] - box[1], 1) * 0.35
    near = sorted((w for w in ocr if _near(box, w[2], margin)), key=lambda w: w[2][0])
    key = _key(word["text"])
    joined = "".join(_key(w[0]) for w in near)
    confident = any(w[1] >= CONFIDENT for w in near)
    if not key:
        return True, confident
    if any(ch.isdigit() for ch in key):  # a figure: the drawn page must show exactly these characters
        return key in joined, confident
    if key in joined:
        return True, confident
    keys = [_key(w[0]) for w in near] + [joined]
    return any(difflib.SequenceMatcher(None, key, k).ratio() >= WORD_MATCH for k in keys if k), confident


def check_pdf(path: Path, pages_words: list, pages_other_boxes: list, already_hidden: list) -> dict:
    """Compare the words the machine reads on each page with what the drawn page shows at the same place.

    `pages_words`: per page, the words left visible by the code rules, in reading order, each {"text", "box"}.
    `pages_other_boxes`: per page, boxes of characters the code rules already kept back, so OCR of faint text there is
    not handed to the agent again. Returns {"drop": per page, the indices of words to keep from the agent; "picture":
    per page, text the page shows that the machine cannot read; "hidden": evidence; "ocr_pages"; "unreadable"}."""
    empty = {"drop": [set() for _ in pages_words], "picture": ["" for _ in pages_words], "hidden": [], "ocr_pages": []}
    reason = available()
    if reason:
        return dict(empty, unreadable=f"not checked against its rendered pages ({reason}): a person must open it")
    if len(pages_words) > MAX_PAGES_CHECKED:
        return dict(empty, unreadable=f"more than {MAX_PAGES_CHECKED} pages to check against the drawn page: a person "
                                      "must open it")
    seen = _ocr_pages(Path(path), len(pages_words))
    caught = {_key(w) for text in already_hidden for w in str(text).split()} - {""}
    out = dict(empty, unreadable=None)
    for n, words in enumerate(pages_words, 1):
        ocr = seen[n - 1] if n - 1 < len(seen) else []
        checks = [_shown_at(w, ocr) for w in words]
        missing = [not ok for ok, _ in checks]
        drop = set()
        i = 0
        while i < len(words):  # runs of words the page does not show, in reading order
            if not missing[i]:
                i += 1
                continue
            j = i
            while j < len(words) and (missing[j] or not _key(words[j]["text"])):
                j += 1
            run = [k for k in range(i, j) if missing[k]]
            figure_run = [k for k in run if any(ch.isdigit() for ch in words[k]["text"]) and checks[k][1]]
            if len(run) >= MIN_SPAN_WORDS or figure_run:  # a single figure drawn differently counts on its own
                chosen = run if len(run) >= MIN_SPAN_WORDS else figure_run
                drop.update(chosen)
                out["hidden"].append({"kind": "text the page does not show", "where": f"page {n}",
                                      "text": " ".join(words[k]["text"] for k in chosen)})
            i = j
        out["drop"][n - 1] = drop
        # Words the page shows where the machine reads nothing: a scanned page, or a picture of text.
        taken = [w["box"] for w in words] + list(pages_other_boxes[n - 1] if n - 1 < len(pages_other_boxes) else [])
        loose = [w for w in ocr if w[1] >= PICTURE_CONFIDENCE and _key(w[0])
                 and not any(_near(w[2], b, max(b[3] - b[1], 1) * 0.35) for b in taken)]
        lines = []
        for w in sorted(loose, key=lambda w: (-round((w[2][1] + w[2][3]) / 2), w[2][0])):
            mid = (w[2][1] + w[2][3]) / 2
            if lines and abs(lines[-1][0] - mid) <= max(w[2][3] - w[2][1], 1) * 0.6:
                lines[-1][1].append(w)
            else:
                lines.append([mid, [w]])
        picture = []
        for _, line in lines:
            line.sort(key=lambda w: w[2][0])
            if len(line) >= MIN_SPAN_WORDS and sum(_key(w[0]) in caught for w in line) * 2 < len(line):
                picture.append(" ".join(w[0] for w in line))
        if picture:
            out["picture"][n - 1] = "\n".join(picture)
            out["ocr_pages"].append(n)
    return out
