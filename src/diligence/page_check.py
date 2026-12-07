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

OCR misreads some words, so a run of words must be missing before it counts as hidden (MIN_SPAN_WORDS), and each word
is matched loosely (WORD_MATCH). Code, not AI, does all of this.
"""
import difflib
import hashlib
import os
import re
from pathlib import Path

RENDER_DPI = 300
MIN_SPAN_WORDS = 3  # this many words in a row, missing from the page (or only on the page), before it counts
WORD_MATCH = 0.8  # how alike two words must be (0 to 1) to count as the same word read twice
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
    """OCR words for each page, in reading order."""
    data = path.read_bytes()
    print_ = hashlib.sha256(data).hexdigest()
    if print_ in _CACHE:
        return _CACHE[print_]
    import pypdfium2 as pdfium
    import tesserocr
    out = []
    doc = pdfium.PdfDocument(data)
    try:
        with tesserocr.PyTessBaseAPI(path=_tessdata(), lang="eng") as api:
            for n in range(min(len(doc), pages, MAX_PAGES_CHECKED)):
                image = doc[n].render(scale=RENDER_DPI / 72, may_draw_forms=True).to_pil().convert("L")
                api.SetImage(image)
                out.append(api.GetUTF8Text().split())
    finally:
        doc.close()
    if len(_CACHE) > 256:
        _CACHE.clear()
    _CACHE[print_] = out
    return out


def _spans(keys: list, other: list) -> list:
    """Runs of at least MIN_SPAN_WORDS positions in `keys` that have no match in `other`, as (start, end)."""
    other_set = set(other)
    loose = list(keys)
    for i, k in enumerate(loose):  # an OCR misreading of a word still counts as the word
        if k and k not in other_set:
            close = difflib.get_close_matches(k, other_set, n=1, cutoff=WORD_MATCH)
            if close:
                loose[i] = close[0]
    matcher = difflib.SequenceMatcher(None, loose, other, autojunk=False)
    gaps, last = [], 0
    for block in matcher.get_matching_blocks():
        if block.a - last >= MIN_SPAN_WORDS:
            gaps.append((last, block.a))
        last = block.a + block.size
    return gaps


def check_pdf(path: Path, page_texts: list, already_hidden: list) -> dict:
    """Compare each page's extracted visible text with what the rendered page shows.

    `page_texts`: the visible text per page, after the code rules. `already_hidden`: text the code rules already kept
    back, so OCR of faint text they caught is not handed back to the agent. Returns {"pages": new text per page,
    "hidden": evidence, "ocr_pages": page numbers read by OCR, "unreadable": None or the reason}."""
    reason = available()
    if reason:
        return {"pages": page_texts, "hidden": [], "ocr_pages": [],
                "unreadable": f"not checked against its rendered pages ({reason}): a person must open it"}
    seen = _ocr_pages(Path(path), len(page_texts))
    caught = {_key(w) for text in already_hidden for w in str(text).split()} - {""}
    pages, hidden, ocr_pages = [], [], []
    for n, text in enumerate(page_texts, 1):
        shown = seen[n - 1] if n - 1 < len(seen) else []
        shown_keys = [_key(w) for w in shown]
        shown_keys_clean = [k for k in shown_keys if k]
        words = [(m.start(), m.end(), _key(m.group())) for m in re.finditer(r"\S+", text)]
        words = [w for w in words if w[2]]
        keys = [w[2] for w in words]
        # Words the machine reads that the page does not show.
        cut = []
        for start, end in _spans(keys, shown_keys_clean):
            a, b = words[start][0], words[end - 1][1]
            hidden.append({"kind": "text the page does not show", "where": f"page {n}", "text": text[a:b]})
            cut.append((a, b))
        for a, b in reversed(cut):
            text = text[:a] + text[b:]
        # Words the page shows that the machine cannot read: a scanned page, or a picture of text.
        shown_words = [w for w in shown if _key(w)]
        extra = []
        for start, end in _spans(shown_keys_clean, keys):
            run = shown_words[start:end]
            if sum(_key(w) in caught for w in run) * 2 >= len(run):
                continue  # faint text the code rules already kept back: not handed to the agent again
            extra.append(" ".join(run))
        if extra:
            text = (text.rstrip() + "\n" if text.strip() else "") + "\n".join(extra)
            ocr_pages.append(n)
        pages.append(text)
    return {"pages": pages, "hidden": hidden, "ocr_pages": ocr_pages, "unreadable": None}
