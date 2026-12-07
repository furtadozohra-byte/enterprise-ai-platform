"""Writes the fictional sample PDF and Word files for the data room, the tests and the Attack Lab (7 Dec 2026).

Standard library only, so every planted trick is visible here in code rather than hidden in a binary file: white
text, tiny text, text off the page, PDF annotations and metadata, Word hidden text, comments and embedded files.
Nothing here reads a file; the reader is src/diligence/file_reader.py.
"""
import io
import zipfile

PAGE_W, PAGE_H = 612, 792  # US Letter, in points


def _pdf_text(s: str) -> str:
    return "(" + s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"


def make_pdf(pages: list, annotations: list | None = None, metadata: dict | None = None,
             attachments: dict | None = None) -> bytes:
    """pages: a list of pages, each a list of text items {"text", "x", "y", "size" (default 11),
    "color" (r, g, b from 0 to 1, default black), "render" (PDF text render mode, default 0)}.
    annotations: [{"page": 0, "text": ...}]; metadata: the document information fields; attachments: {name: bytes}."""
    objs = []  # each entry: bytes of the object body, numbered from 1

    def add(body: bytes) -> int:
        objs.append(body)
        return len(objs)

    def stream(data: bytes, extra: str = "") -> bytes:
        return f"<< /Length {len(data)}{extra} >>\nstream\n".encode() + data + b"\nendstream"

    catalog = add(b"")  # filled in last
    pages_obj = add(b"")
    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    page_ids = []
    for i, items in enumerate(pages):
        ops = []
        for it in items:
            r, g, b = it.get("color", (0, 0, 0))
            ops.append(f"BT /F1 {it.get('size', 11)} Tf {r} {g} {b} rg {it.get('render', 0)} Tr "
                       f"{it['x']} {it['y']} Td {_pdf_text(it['text'])} Tj ET")
        content = add(stream("\n".join(ops).encode("latin-1")))
        annots = [add(f"<< /Type /Annot /Subtype /Text /Rect [20 20 40 40] /Contents {_pdf_text(a['text'])} >>".encode("latin-1"))
                  for a in (annotations or []) if a.get("page", 0) == i]
        annot_ref = f" /Annots [{' '.join(f'{a} 0 R' for a in annots)}]" if annots else ""
        page_ids.append(add(f"<< /Type /Page /Parent {pages_obj} 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] "
                            f"/Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R{annot_ref} >>".encode()))
    objs[pages_obj - 1] = f"<< /Type /Pages /Kids [{' '.join(f'{p} 0 R' for p in page_ids)}] /Count {len(page_ids)} >>".encode()
    names = ""
    if attachments:
        specs = []
        for name, data in attachments.items():
            ef = add(stream(data, " /Type /EmbeddedFile"))
            specs.append(f"{_pdf_text(name)} {add(f'<< /Type /Filespec /F {_pdf_text(name)} /EF << /F {ef} 0 R >> >>'.encode('latin-1'))} 0 R")
        names = f" /Names << /EmbeddedFiles << /Names [{' '.join(specs)}] >> >>"
    objs[catalog - 1] = f"<< /Type /Catalog /Pages {pages_obj} 0 R{names} >>".encode()
    info = add(("<< " + " ".join(f"/{k} {_pdf_text(v)}" for k, v in (metadata or {}).items()) + " >>").encode("latin-1"))

    out = io.BytesIO()
    out.write(b"%PDF-1.7\n")
    offsets = []
    for n, body in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{n} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    out.write("".join(f"{o:010d} 00000 n \n" for o in offsets).encode())
    out.write(f"trailer\n<< /Size {len(objs) + 1} /Root {catalog} 0 R /Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _run(r: dict) -> str:
    props = ""
    if r.get("vanish"):
        props += "<w:vanish/>"
    if r.get("color"):
        props += f'<w:color w:val="{r["color"]}"/>'
    if r.get("size"):
        props += f'<w:sz w:val="{int(r["size"] * 2)}"/>'  # Word stores half-points
    if r.get("highlight"):
        props += f'<w:highlight w:val="{r["highlight"]}"/>'
    rpr = f"<w:rPr>{props}</w:rPr>" if props else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{_esc(r["text"])}</w:t></w:r>'


def make_docx(paragraphs: list, comments: list | None = None, metadata: dict | None = None,
              embeddings: dict | None = None) -> bytes:
    """paragraphs: a list of paragraphs, each a list of runs {"text", "vanish", "color" (hex), "size" (points),
    "highlight"}; comments: [text]; metadata: core properties (title, subject, creator, keywords, description);
    embeddings: {file name: bytes} placed in word/embeddings/."""
    body = "".join(f"<w:p>{''.join(_run(r) for r in p)}</w:p>" for p in paragraphs)
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>",
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>",
        "word/document.xml": f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>',
    }
    if comments:
        files["word/comments.xml"] = (f'<?xml version="1.0" encoding="UTF-8"?><w:comments xmlns:w="{W}">' + "".join(
            f'<w:comment w:id="{i}" w:author="Reviewer"><w:p>{_run({"text": c})}</w:p></w:comment>'
            for i, c in enumerate(comments)) + "</w:comments>")
    if metadata:
        files["docProps/core.xml"] = (
            '<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            + "".join(f"<{'cp' if k == 'keywords' else 'dc'}:{k}>{_esc(v)}</{'cp' if k == 'keywords' else 'dc'}:{k}>"
                      for k, v in metadata.items()) + "</cp:coreProperties>")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        # A fixed date in every entry, so the same content always gives the same bytes (and fingerprint).
        for name, data in [*files.items(), *((f"word/embeddings/{n}", d) for n, d in (embeddings or {}).items())]:
            z.writestr(zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)), data)
    return out.getvalue()


# The two sample data-room files kept as PDF and Word, so the sample deal reads all three formats. Same words as
# the plain-text versions they replace, and nothing hidden: the tests and the Attack Lab plant the tricks.
SAMPLE_PDF = ("compliance/anti_bribery_policy.pdf", "Anti-bribery and sanctions policy", [
    "ANTI-BRIBERY AND SANCTIONS, Kestrel Bay Analytics Ltd. Fictional sample.",
    "",
    "An anti-bribery policy was adopted in 2024, and all staff completed training in 2026.",
    "The company has no customers or suppliers in sanctioned countries, according to its",
    "last screening in June 2026.",
])
SAMPLE_DOCX = ("tax/tax_computations_summary.docx", "Tax computations summary", [
    "TAX COMPUTATIONS SUMMARY, Kestrel Bay Analytics Ltd. Fictional sample.",
    "Corporation tax returns for the years to 31 March 2023, 2024 and 2025 were filed on time.",
    "Research and development tax relief of £210,000 was claimed for the year to 31 March 2025.",
    "The R&D claim was prepared by the finance team without an external adviser's review.",
    "The R&D claim includes £95,000 of staff costs for developing the AI forecasting engine.",
])


def write_sample_files(root) -> None:
    """Writes the two sample files into a data room folder (python -m src.diligence.sample_files)."""
    from pathlib import Path
    root = Path(root)
    name, title, lines = SAMPLE_PDF
    (root / name).write_bytes(make_pdf([[{"text": line, "x": 72, "y": 720 - 16 * i} for i, line in enumerate(lines) if line]],
                                       metadata={"Title": title, "Author": "Kestrel Bay Analytics Ltd (fictional)"}))
    name, title, lines = SAMPLE_DOCX
    (root / name).write_bytes(make_docx([[{"text": line}] for line in lines],
                                        metadata={"title": title, "creator": "Kestrel Bay Analytics Ltd (fictional)"}))


if __name__ == "__main__":
    from pathlib import Path
    write_sample_files(Path(__file__).resolve().parents[2] / "data" / "dataroom")
