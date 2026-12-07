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
INK_CONTRAST = 30  # a letter's box on the drawn page must vary by this much (0 to 255) to show any ink: below the
#   contrast of the palest text the rules let through (PALE in file_reader), so readable grey text always passes
INK_TRIM = 0.15  # each side of a letter's own part trimmed by this share before looking, so a neighbour's ink is not counted
MIN_OWN = 0.3  # a letter whose box is covered by other letters except for less than this (points) shows no ink of its own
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


def _ocr_pages(path: Path, pages: int, letters: list | None = None, flatten: bool = False, only=None) -> tuple:
    """For each page, the words OCR reads on the drawn page: (text, confidence, box in the PDF's own coordinates); and,
    for each letter box in `letters` (per page, boxes in the same coordinates), whether the drawn page shows any ink
    there (None: the letter has no part of its own to look at). A letter a machine reads but the page draws with no ink
    (a blank glyph) is not seen by a person. `flatten`: read the pages in `only` again in plain black and white, as a
    picture or shading behind the text can make OCR lose it; light text stays white, so nothing faint is revealed."""
    data = path.read_bytes()
    letters = letters or [[] for _ in range(pages)]
    print_ = hashlib.sha256(data + repr((letters, flatten, sorted(only or []))).encode()).hexdigest()
    if print_ in _CACHE:
        return _CACHE[print_]
    import ctypes

    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_c
    import tesserocr
    from PIL import Image
    out, inked = [], []
    doc = pdfium.PdfDocument(data)
    try:
        with tesserocr.PyTessBaseAPI(path=_tessdata(), lang="eng") as api:
            for n in range(min(len(doc), pages)):
                if only is not None and n + 1 not in only:
                    out.append([])
                    inked.append([])
                    continue
                page = doc[n]
                image = page.render(scale=RENDER_DPI / 72, may_draw_forms=True).to_pil().convert("L")
                if flatten:
                    image = image.point(lambda v: 0 if v < 128 else 255)
                width, height = image.size
                x, y = ctypes.c_double(), ctypes.c_double()
                matrix = page_matrix(page.get_mediabox(), page.get_rotation())

                def to_page(px, py):  # PDFium maps a pixel back to the page; then the page is placed as pdfminer places it
                    pdfium_c.FPDF_DeviceToPage(page.raw, 0, 0, width, height, 0, int(px), int(py),
                                               ctypes.byref(x), ctypes.byref(y))
                    return apply(matrix, (x.value, y.value))

                def read(turn):
                    """OCR the page turned a quarter turn at a time; boxes mapped back to the unturned picture."""
                    turned = image if turn == 0 else image.transpose(
                        {90: Image.Transpose.ROTATE_90, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_270}[turn])
                    api.SetImage(turned)
                    api.Recognize()
                    found = []
                    for item in tesserocr.iterate_level(api.GetIterator(), tesserocr.RIL.WORD):
                        text = item.GetUTF8Text(tesserocr.RIL.WORD) or ""
                        box = item.BoundingBox(tesserocr.RIL.WORD)
                        if not text.strip() or not box:
                            continue
                        pixels = [_unturn(turn, px, py, width, height)
                                  for px, py in ((box[0], box[1]), (box[2], box[1]), (box[0], box[3]), (box[2], box[3]))]
                        corners = [to_page(px, py) for px, py in pixels]
                        xs, ys = [c[0] for c in corners], [c[1] for c in corners]
                        found.append((text, item.Confidence(tesserocr.RIL.WORD), (min(xs), min(ys), max(xs), max(ys))))
                    return found

                def score(found):
                    return sum(1 for t, conf, _ in found if conf >= 70 and len(_key(t)) >= 3)

                # A page may be drawn sideways or upside down (a turned scan, or text set at an angle): if the upright
                # reading is thin, the other three quarter turns are tried and the clearest reading kept.
                words = read(0)
                if score(words) < 5 or (words and sum(w[1] for w in words) / len(words) < 70):
                    for turn in (90, 180, 270):
                        other = read(turn)
                        if score(other) > score(words):
                            words = other
                out.append(words)
                back = _inverse(matrix)

                def to_pixel(px, py):  # the other way: pdfminer's place on the page, back to a pixel
                    ux, uy = apply(back, (px, py))
                    dx, dy = ctypes.c_int(), ctypes.c_int()
                    pdfium_c.FPDF_PageToDevice(page.raw, 0, 0, width, height, 0, ux, uy, ctypes.byref(dx), ctypes.byref(dy))
                    return dx.value, dy.value

                marks = []
                for box in (letters[n] if n < len(letters) else []):
                    if box is None or box == "skip":
                        marks.append(box == "skip")  # None: covered by other letters, no ink of its own to show
                        continue
                    corners = [to_pixel(px, py) for px in (box[0], box[2]) for py in (box[1], box[3])]
                    left, right = min(c[0] for c in corners), max(c[0] for c in corners)
                    top, bottom = min(c[1] for c in corners), max(c[1] for c in corners)
                    trim_x, trim_y = (right - left) * INK_TRIM, 0  # not the top or bottom: "_" sits at the bottom
                    area = (max(0, int(left + trim_x)), max(0, int(top + trim_y)),
                            min(width, int(right - trim_x) + 1), min(height, int(bottom - trim_y) + 1))
                    if area[2] - area[0] < 1 or area[3] - area[1] < 1:
                        marks.append(True)  # off the drawn page or too small to judge: the code rules decide
                        continue
                    low, high = image.crop(area).getextrema()
                    marks.append(high - low >= INK_CONTRAST)
                inked.append(marks)
    finally:
        doc.close()
    if len(_CACHE) > 256:
        _CACHE.clear()
    _CACHE[print_] = (out, inked)
    return out, inked


def _unturn(turn: int, px: float, py: float, width: int, height: int) -> tuple:
    """A pixel in the picture turned by PIL's ROTATE_90, 180 or 270, mapped back to the unturned picture."""
    if turn == 90:
        return width - 1 - py, px
    if turn == 180:
        return width - 1 - px, height - 1 - py
    if turn == 270:
        return py, height - 1 - px
    return px, py


def page_matrix(mediabox, rotate) -> tuple:
    """The matrix pdfminer applies to a page (its origin moved to 0,0 and its /Rotate applied), so boxes from the
    drawn page and from pdfminer can be compared in the same coordinates."""
    x0, y0, x1, y1 = mediabox
    return {90: (0, -1, 1, 0, -y0, x1), 180: (-1, 0, 0, -1, x1, y1), 270: (0, 1, -1, 0, y1, -x0)}.get(
        int(rotate or 0) % 360, (1, 0, 0, 1, -x0, -y0))


def _own_parts(boxes: list) -> list:
    """Each letter's box less the parts other letters on the same line cover (its widest uncovered stretch), or None
    if less than MIN_OWN is left: blank letters drawn over a visible word must not borrow that word's ink."""
    rows = {}
    for i, b in enumerate(boxes):
        if b is not None:
            rows.setdefault(round((b[1] + b[3]) / 2 / 2), []).append(i)  # a rough line key; neighbours checked below
    out = []
    for i, b in enumerate(boxes):
        if b is None:  # a letter the reader cannot measure (no width given): not judged here
            out.append("skip")
            continue
        key = round((b[1] + b[3]) / 2 / 2)
        cover = []
        for k in (key - 1, key, key + 1):
            for j in rows.get(k, []):
                o = boxes[j]
                if j == i or o[2] <= b[0] or o[0] >= b[2]:
                    continue
                if min(b[3], o[3]) - max(b[1], o[1]) > 0.5 * min(b[3] - b[1], o[3] - o[1]):
                    cover.append((max(o[0], b[0]), min(o[2], b[2])))
        free, start = [], b[0]
        for lo, hi in sorted(cover):
            if lo > start:
                free.append((start, lo))
            start = max(start, hi)
        if start < b[2]:
            free.append((start, b[2]))
        best = max(free, key=lambda f: f[1] - f[0], default=None)
        out.append(None if best is None or best[1] - best[0] < MIN_OWN else (best[0], b[1], best[1], b[3]))
    return out


def _inverse(matrix) -> tuple:
    a, b, c, d, e, f = matrix
    det = a * d - b * c
    return (d / det, -b / det, -c / det, a / det, (c * f - d * e) / det, (b * e - a * f) / det)


def apply(matrix, point) -> tuple:
    a, b, c, d, e, f = matrix
    return a * point[0] + c * point[1] + e, b * point[0] + d * point[1] + f


def _near(a, b, margin) -> bool:
    return not (a[2] + margin < b[0] or b[2] + margin < a[0] or a[3] + margin < b[1] or b[3] + margin < a[1])


def _overlap(a, b) -> float:
    """How much two boxes overlap, as a share of the smaller one (0 to 1)."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1.0
    return w * h / smaller


_LOOK_ALIKE = str.maketrans("lio", "110")


def _numbers(text: str) -> list:
    """The numbers in a word, as OCR or a machine reads it: runs of digits, commas and points, punctuation dropped, with
    the shapes OCR mixes up in small print read as digits (l, i and 1; o and 0)."""
    mapped = text.lower().translate(_LOOK_ALIKE)
    return [re.sub(r"[.,]", "", t) for t in re.split(r"[^0-9.,]+", mapped) if re.sub(r"[.,]", "", t)]


def _same(word: str, ocr_word: str) -> bool:
    key, ocr_key = _key(word), _key(ocr_word)
    if not key or not ocr_key:
        return False
    if any(ch.isdigit() for ch in key):  # a figure: its numbers must be whole numbers the drawn page shows, in a row, so
        # £2,000,000 does not pass inside a drawn £12,000,000, nor £2,000 inside £2,000,000; only the shapes OCR mixes
        # up in small print are allowed (l, i and 1; o and 0), never one digit for another
        # and in the same order and number: £9,000,000/£9,000,000 does not pass for a drawn £2,000,000/£9,000,000
        shown, read = _numbers(ocr_word), _numbers(word)
        return bool(read) and any(shown[k:k + len(read)] == read for k in range(len(shown) - len(read) + 1))
    return key in ocr_key or difflib.SequenceMatcher(None, key, ocr_key).ratio() >= WORD_MATCH


def _matches(words: list, ocr: list) -> list:
    """For each machine word: (shown on the drawn page, OCR read something there with confidence).

    Each word OCR reads confirms only the machine word(s) that fit it best, so a hidden word stacked on its visible twin
    is not confirmed by its twin. A line drawn twice as bold is read once: the reader drops a letter drawn on top of itself first."""
    keys = [_key(w["text"]) for w in words]
    near = []
    for w in words:
        box = w["box"]
        margin = max(box[3] - box[1], 1) * 0.35
        near.append([j for j, o in enumerate(ocr) if _near(box, o[2], margin)])
    claims = {}  # OCR word -> [(fit, machine word)]
    split = set()
    for i, (key, js) in enumerate(zip(keys, near)):
        figure = any(ch.isdigit() for ch in key)
        # a figure is confirmed only by an OCR word drawn over it, never by a neighbour that happens to read the same
        single = [j for j in js if _same(words[i]["text"], ocr[j][0])
                  and (not figure or _overlap(words[i]["box"], ocr[j][2]) >= 0.5)]
        if figure and single:  # and only by the OCR word drawn most squarely over it, in a tightly set row or cell
            best = max(_overlap(words[i]["box"], ocr[j][2]) for j in single)
            single = [j for j in single if _overlap(words[i]["box"], ocr[j][2]) >= best - 0.05]
        if not single and key:  # one machine word read by OCR as two or more pieces
            pieces = sorted((j for j in js if not figure or _overlap(words[i]["box"], ocr[j][2]) >= 0.5),
                            key=lambda j: ocr[j][2][0])
            if _same(words[i]["text"], "".join(ocr[j][0] for j in pieces)):
                single = pieces
                split.add(i)
        for j in single:
            claims.setdefault(j, []).append((_overlap(words[i]["box"], ocr[j][2]), i))
    claimed, grouped = {i for fits in claims.values() for _, i in fits}, set()
    for j, o in enumerate(ocr):  # digits set apart (spaced out, or letter-spaced) that OCR reads as one number
        group = [i for i, key in enumerate(keys) if i not in claimed and any(ch.isdigit() for ch in key)
                 and _overlap(words[i]["box"], o[2]) >= 0.3]  # a lone digit's box reaches past its ink
        if len(group) > 1 and "".join(n for i in group for n in _numbers(words[i]["text"])) == "".join(_numbers(o[0])):
            grouped.update(group)  # shown together, as one number
    for j, fits in list(claims.items()):  # several figures read from one OCR word: together, in reading order, they
        # must be a run of its numbers, so two figures swapped across a break the page does not show are not confirmed
        figures = sorted(i for f, i in fits if f >= 0.5 and i not in split  # words drawn inside it, not beside it
                         and any(ch.isdigit() for ch in keys[i]))
        if len(figures) > 1:
            joined, shown = [n for i in figures for n in _numbers(words[i]["text"])], _numbers(ocr[j][0])
            if not any(shown[k:k + len(joined)] == joined for k in range(len(shown) - len(joined) + 1)):
                claims[j] = [(f, i) for f, i in fits if i not in figures]
    kept = set(grouped)
    for j, fits in claims.items():
        if not fits:
            continue
        best = max(f for f, _ in fits)
        kept.update(i for f, i in fits if f >= best - 0.05)
    out = []
    for i, (key, js) in enumerate(zip(keys, near)):
        confident = any(ocr[j][1] >= CONFIDENT for j in js)
        out.append((not key or i in kept, confident))
    return out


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
    letters = [_own_parts([None if getattr(c, "width_unknown", False) else (c.x0, c.y0, c.x1, c.y1)
                           for w in words for c in w.get("chars", []) if not c.get_text().isspace()])
               for words in pages_words]
    seen, inked = _ocr_pages(Path(path), len(pages_words), letters)
    caught = {_key(w) for text in already_hidden for w in str(text).split()} - {""}
    out = dict(empty, unreadable=None)
    for n, words in enumerate(pages_words, 1):
        ocr = seen[n - 1] if n - 1 < len(seen) else []
        checks = _matches(words, ocr)
        if sum(1 for ok, _ in checks if not ok) >= MIN_SPAN_WORDS:  # a picture or shading behind the text can lose OCR
            plain = _ocr_pages(Path(path), len(pages_words), flatten=True, only={n})[0][n - 1]
            # a word counts as shown if either reading shows it; each reading still lets one OCR word confirm only
            # the machine word that fits it best, so a hidden twin is not confirmed by either
            checks = [(a[0] or b[0], a[1] or b[1]) for a, b in zip(checks, _matches(words, plain))]
        marks = iter(inked[n - 1] if n - 1 < len(inked) else [])
        blank = []  # per word: does the drawn page show no ink for any of its letters?
        for w in words:
            letters_here = [c for c in w.get("chars", []) if not c.get_text().isspace()]
            blank.append(not all([next(marks, True) for _ in letters_here]))
        def raised_mark(k):  # a figure much smaller than the words either side of it: a footnote mark
            sides = [words[m].get("size") or 0 for m in (k - 1, k + 1) if 0 <= m < len(words)]
            return bool(sides) and (words[k].get("size") or 0) < 0.8 * max(sides)
        missing = [not c[0] or blank[k] for k, c in enumerate(checks)]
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
            figure_run = [k for k in run if (any(ch.isdigit() for ch in words[k]["text"]) and checks[k][1]
                                             and not raised_mark(k)) or blank[k]]
            if len(run) >= MIN_SPAN_WORDS or figure_run:  # a figure drawn differently, or letters with no ink, count alone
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
