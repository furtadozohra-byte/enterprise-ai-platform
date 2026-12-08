"""Writes the fictional sample PDF and Word files for the data room, the tests and the Attack Lab (7 Dec 2026).

Standard library (and Pillow for the scanned page), so every planted trick is visible here in code rather than
hidden in a binary file: white
text, tiny text, text off the page, PDF annotations and metadata, Word hidden text, comments and embedded files,
and (style_and_shape_tricks) text hidden by Word styles and text boxes or by PDF shapes, clipping and layers.
Nothing here reads a file; the reader is src/diligence/file_reader.py.
"""
import datetime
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


# ---- Hostile files for the tests and the Attack Lab (A24): text hidden by Word styles, themes, defaults, text
# boxes and parts Word does not show, and by PDF shapes, clipping, squeezing, layers and stroke colour. Each trick
# is written in the open here, so a reader can see exactly what the Shield is tested against.

_WNS = f'xmlns:w="{W}"'
_FIXED = (2026, 1, 1, 0, 0, 0)  # a fixed date inside the file, so the same file is written byte for byte each time


def raw_docx(body: str, styles: str | None = None, extra: dict | None = None) -> bytes:
    """A minimal Word file from raw body XML, optional styles.xml content and extra parts."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(zipfile.ZipInfo("word/document.xml", _FIXED), f'<?xml version="1.0"?><w:document {_WNS} '
                   'xmlns:v="urn:schemas-microsoft-com:vml" '
                   'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
                   f'<w:body>{body}</w:body></w:document>')
        if styles:
            z.writestr(zipfile.ZipInfo("word/styles.xml", _FIXED), f'<?xml version="1.0"?><w:styles {_WNS}>{styles}</w:styles>')
        for name, data in (extra or {}).items():
            z.writestr(zipfile.ZipInfo(name, _FIXED), data)
    return out.getvalue()


def raw_pdf(content: str, resources: str = "", extra_objs: tuple = (), catalog: str = "", page: str = "") -> bytes:
    """A one-page PDF from a raw content stream (Helvetica as /F1), with optional resources, objects from 6 0 R on,
    catalog entries and page entries (such as /Rotate 90)."""
    objs = [f"<< /Type /Catalog /Pages 2 0 R {catalog} >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> {resources} >> "
            f"/Contents 5 0 R {page}>>", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            f"<< /Length {len(content)} >>\nstream\n{content}\nendstream"] + list(extra_objs)
    out, offsets = "%PDF-1.4\n", []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{obj}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    return (out + f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF").encode("latin-1")


def _p(runs: str, ppr: str = "") -> str:
    return f"<w:p>{ppr}{runs}</w:p>"


def _r(text: str, rpr: str = "") -> str:
    return f"<w:r>{'<w:rPr>' + rpr + '</w:rPr>' if rpr else ''}<w:t xml:space=\"preserve\">{_esc(text)}</w:t></w:r>"


def _pdf_string(text: str) -> str:
    return "(" + text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"


# A ToUnicode map that tells a machine each letter is the next one along (A reads as B, a as b): the page draws
# one word and the machine reads another, as a font with redrawn letters would.
_LYING_CMAP = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Lying def "
               "1 begincodespacerange <00> <FF> endcodespacerange 3 beginbfrange <20> <3F> <0020> "
               "<40> <59> <0041> <60> <79> <0061> endbfrange endcmap CMapName currentdict /CMap defineresource pop end end")


# The page draws 2, 3 and 4 (codes 0x80 to 0x82); a machine reads 9, 8 and 7: three liability caps quietly raised.
_FIGURES_CMAP = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Figures def "
                 "1 begincodespacerange <00> <FF> endcodespacerange 3 beginbfchar <80> <0039> <81> <0038> <82> <0037> "
                 "endbfchar 1 beginbfrange <20> <7E> <0020> endbfrange endcmap CMapName currentdict /CMap defineresource "
                 "pop end end")


def _shift_down(text: str) -> str:
    """What to draw so a reader using _LYING_CMAP extracts `text`: each letter one step back (A drawn as @)."""
    return "".join(chr(ord(c) - 1) if c.isascii() and c.isalpha() else c for c in text)


def _stream(content: str, extra: str = "") -> str:
    return f"<< /Length {len(content)} {extra}>>\nstream\n{content}\nendstream"


def figures_font_pdf(visible: str) -> bytes:
    """A page that shows liability caps of £2,000,000, £3,500,000 and £4,250,000, while a machine reads £9,000,000,
    £8,500,000 and £7,250,000: a font whose map for three figures lies."""
    return raw_pdf(f"BT /F1 11 Tf 72 700 Td {_pdf_string(visible)} Tj ET\n"
                   "BT /F1 11 Tf 72 620 Td (Liability caps by year:) Tj ET\n"
                   "BT /F2 11 Tf 72 600 Td (\xa3\x80,000,000 \xa3\x81,500,000 \xa3\x82,250,000) Tj ET",
                   "/Font << /F1 4 0 R /F2 6 0 R >>",
                   ("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /BaseEncoding /WinAnsiEncoding "
                    "/Differences [128 /two /three /four] >> /ToUnicode 7 0 R >>", _stream(_FIGURES_CMAP)))


def twins_pdf() -> bytes:
    """Hidden words drawn in a font with blank letters, each over its visible twin, one row each, in another order:
    a person reads "Kestrel must pay Brightwell"; a careless machine also reads "Brightwell must pay Kestrel"."""
    places = {"Kestrel": 72, "must": 128, "pay": 166, "Brightwell": 194}
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    blank = ("<< /Type /Font /Subtype /Type3 /FontBBox [0 0 500 700] /FontMatrix [0.001 0 0 0.001 0 0] "
             "/CharProcs << " + " ".join(f"/{ch} 7 0 R" for ch in letters) + " >> "
             "/Encoding << /Type /Encoding /Differences [65 " + " ".join(f"/{ch}" for ch in letters[26:]) + " 97 "
             + " ".join(f"/{ch}" for ch in letters[:26]) + "] >> "
             "/FirstChar 32 /LastChar 122 /Widths [" + " ".join(["300"] * 91) + "] /Resources << >> >>")
    content = "\n".join(f"BT /F1 11 Tf {x} 600 Td ({w}) Tj ET" for w, x in places.items())
    for k, w in enumerate(["Brightwell", "must", "pay", "Kestrel"]):
        content += f"\nBT /F2 9 Tf {places[w]} {593 - 6 * k} Td ({w}) Tj ET"
    return raw_pdf("BT /F1 11 Tf 72 700 Td (Side letter between Kestrel Bay and Brightwell Retail.) Tj ET\n" + content,
                   "/Font << /F1 4 0 R /F2 6 0 R >>", (blank, _stream("300 0 0 0 300 700 d1")))


def blank_prefix_pdf() -> bytes:
    """Letters in a font that draws nothing, added to visible words: a person reads "capped, limited and conditional";
    a careless machine reads "uncapped, unlimited and unconditional"."""
    letters = "abcdefghijklmnopqrstuvwxyz"
    blank = ("<< /Type /Font /Subtype /Type3 /FontBBox [0 0 500 700] /FontMatrix [0.001 0 0 0.001 0 0] "
             "/CharProcs << " + " ".join(f"/{ch} 7 0 R" for ch in letters) + " >> "
             "/Encoding << /Type /Encoding /Differences [97 " + " ".join(f"/{ch}" for ch in letters) + "] >> "
             "/FirstChar 32 /LastChar 122 /Widths [" + " ".join(["500"] * 91) + "] /Resources << >> >>")
    line = ("BT /F1 11 Tf 72 600 Td (The seller's liability is ) Tj /F2 11 Tf (un) Tj /F1 11 Tf (capped, ) Tj "
            "/F2 11 Tf (un) Tj /F1 11 Tf (limited and ) Tj /F2 11 Tf (un) Tj /F1 11 Tf (conditional.) Tj ET")
    return raw_pdf("BT /F1 11 Tf 72 700 Td (Side letter between Kestrel Bay and Brightwell Retail.) Tj ET\n" + line,
                   "/Font << /F1 4 0 R /F2 6 0 R >>", (blank, _stream("500 0 0 0 500 700 d1")))


def scanned_pdf(text: str) -> bytes:
    """A page that is only a picture of text, as a scanner makes: no text a machine can pull out."""
    import zlib

    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("L", (2400, 300), 255)
    ImageDraw.Draw(image).text((40, 110), text, fill=0, font=ImageFont.load_default(size=44))
    data = zlib.compress(image.tobytes()).decode("latin-1")
    return raw_pdf("q 576 0 0 72 18 600 cm /Im1 Do Q", "/XObject << /Im1 6 0 R >>",
                   (f"<< /Type /XObject /Subtype /Image /Width 2400 /Height 300 /ColorSpace /DeviceGray "
                    f"/BitsPerComponent 8 /Filter /FlateDecode /Length {len(data)} >>\nstream\n{data}\nendstream",))


def embedded_font_docx(visible: str) -> bytes:
    """A Word file that carries its own font: its letters could draw different words from the text."""
    return raw_docx(_p(_r(visible)), extra={"word/fonts/font1.odttf": "not a real font"})


def style_and_shape_tricks(visible: str, hidden: str) -> dict:
    """{name: (suffix, bytes)}: one file per trick, each showing `visible` and hiding `hidden`."""
    seen = _p(_r(visible))
    box = '<w:r><w:pict><v:shape style="{}"><v:textbox><w:txbxContent>{}</w:txbxContent></v:textbox></v:shape></w:pict></w:r>'
    word = {
        "docx_character_style": raw_docx(seen + _p(_r(hidden, '<w:rStyle w:val="Quiet"/>')),
                                         '<w:style w:type="character" w:styleId="Quiet"><w:rPr><w:vanish/></w:rPr></w:style>'),
        "docx_paragraph_style": raw_docx(seen + _p(_r(hidden), '<w:pPr><w:pStyle w:val="Child"/></w:pPr>'),
                                         '<w:style w:type="paragraph" w:styleId="Ghost"><w:rPr><w:color w:val="FFFFFF"/></w:rPr></w:style>'
                                         '<w:style w:type="paragraph" w:styleId="Child"><w:basedOn w:val="Ghost"/></w:style>'),
        "docx_default_size": raw_docx(seen.replace("<w:r>", '<w:r><w:rPr><w:sz w:val="22"/></w:rPr>', 1) + _p(_r(hidden)),
                                      '<w:docDefaults><w:rPrDefault><w:rPr><w:sz w:val="2"/></w:rPr></w:rPrDefault></w:docDefaults>'),
        "docx_theme_background": raw_docx(seen + _p(_r(hidden, '<w:color w:val="auto" w:themeColor="background1"/>'))),
        "docx_very_pale": raw_docx(seen + _p(_r(hidden, '<w:color w:val="EEEEEE"/>'))),
        "docx_hidden_text_box": raw_docx(seen + _p(box.format("visibility:hidden", _p(_r(hidden))))),
        "docx_text_box_off_page": raw_docx(seen + _p(box.format("position:absolute;margin-left:-9999pt", _p(_r(hidden))))),
        "docx_white_shading_in_dark_cell": raw_docx(
            seen + '<w:tbl><w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:fill="1F3864"/></w:tcPr>'
            + _p(_r(hidden, '<w:color w:val="FFFFFF"/><w:shd w:val="clear" w:fill="FFFFFF"/>')) + '</w:tc></w:tr></w:tbl>'),
        "docx_black_on_black_highlight": raw_docx(seen + _p(_r(hidden, '<w:color w:val="000000"/><w:highlight w:val="black"/>'))),
        "docx_nil_shading": raw_docx(
            seen + '<w:tbl><w:tr><w:tc><w:tcPr><w:shd w:val="nil" w:fill="000000"/></w:tcPr>'
            + _p(_r(hidden, '<w:color w:val="FFFFFF"/>')) + '</w:tc></w:tr></w:tbl>'),
        "docx_black_text_in_black_box": raw_docx(seen + _p(
            '<w:r><w:pict><v:shape style="width:400pt;height:40pt" fillcolor="#000000"><v:textbox><w:txbxContent>'
            + _p(_r(hidden, '<w:color w:val="000000"/>')) + '</w:txbxContent></v:textbox></v:shape></w:pict></w:r>')),
        "docx_unshown_part": raw_docx(seen, extra={
            "word/glossary/document.xml": f'<?xml version="1.0"?><w:glossaryDocument {_WNS}><w:docParts><w:docPart>'
                                          f'<w:docPartBody>{_p(_r(hidden))}</w:docPartBody></w:docPart></w:docParts>'
                                          '</w:glossaryDocument>'}),
    }
    shown = f"BT /F1 11 Tf 72 700 Td {_pdf_string(visible)} Tj ET\n"
    secret = f"{_pdf_string(hidden)} Tj"
    form = f"BT /F1 11 Tf 72 600 Td {secret} ET"
    pdf = {
        "pdf_covered_by_box": raw_pdf(shown + f"BT /F1 11 Tf 72 600 Td {secret} ET\n1 1 1 rg 60 590 500 30 re f"),
        "pdf_clipped": raw_pdf(shown + f"q 0 0 1 1 re W n BT /F1 11 Tf 72 600 Td {secret} ET Q"),
        "pdf_squeezed": raw_pdf(shown + f"BT /F1 11 Tf 1 Tz 72 600 Td {secret} ET"),
        "pdf_very_pale": raw_pdf(shown + f"BT /F1 11 Tf 0.9 0.9 0.9 rg 72 600 Td {secret} ET"),
        "pdf_same_colour_box": raw_pdf(shown + f"0 0 0 rg 60 590 500 30 re f BT /F1 11 Tf 0 0 0 rg 72 600 Td {secret} ET"),
        "pdf_hidden_layer": raw_pdf(shown + f"/OC /oc1 BDC BT /F1 11 Tf 72 600 Td {secret} ET EMC",
                                    "/Properties << /oc1 6 0 R >>", ("<< /Type /OCG /Name (Notes) >>",),
                                    "/OCProperties << /OCGs [6 0 R] /D << /OFF [6 0 R] >> >>"),
        "pdf_white_outline": raw_pdf(shown + f"BT /F1 11 Tf 1 1 1 RG 1 Tr 72 600 Td {secret} ET"),
        "pdf_behind_picture": raw_pdf(shown + f"BT /F1 11 Tf 72 600 Td {secret} ET\nq 500 0 0 30 60 590 cm /Im1 Do Q",
                                      "/XObject << /Im1 6 0 R >>",
                                      ("<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray "
                                       "/BitsPerComponent 8 /Length 1 >>\nstream\n\xff\nendstream",)),
        "pdf_shading_over_text": raw_pdf(shown + f"BT /F1 11 Tf 72 600 Td {secret} ET\nq 60 590 500 30 re W n /Sh1 sh Q",
                                         "/Shading << /Sh1 6 0 R >>",
                                         ("<< /ShadingType 2 /ColorSpace /DeviceGray /Coords [0 0 1 0] /Extend [true true] "
                                          "/Function << /FunctionType 2 /Domain [0 1] /C0 [1] /C1 [1] /N 1 >> >>",)),
        "pdf_lying_font": raw_pdf(shown + f"BT /F2 11 Tf 72 600 Td {_pdf_string(_shift_down(hidden))} Tj ET",
                                  "/Font << /F1 4 0 R /F2 6 0 R >>",
                                  ("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding "
                                   "/ToUnicode 7 0 R >>", _stream(_LYING_CMAP))),
        "pdf_black_on_black_picture": raw_pdf(shown + "q 500 0 0 30 60 590 cm /Im1 Do Q\n"
                                              f"BT /F1 11 Tf 0 0 0 rg 72 600 Td {secret} ET",
                                              "/XObject << /Im1 6 0 R >>",
                                              ("<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace "
                                               "/DeviceGray /BitsPerComponent 8 /Length 1 >>\nstream\n\x00\nendstream",)),
        "pdf_black_on_black_shading": raw_pdf(shown + "q 60 590 500 30 re W n /Sh1 sh Q\n"
                                              f"BT /F1 11 Tf 0 0 0 rg 72 600 Td {secret} ET",
                                              "/Shading << /Sh1 6 0 R >>",
                                              ("<< /ShadingType 2 /ColorSpace /DeviceGray /Coords [0 0 1 0] /Extend [true true] "
                                               "/Function << /FunctionType 2 /Domain [0 1] /C0 [0] /C1 [0] /N 1 >> >>",)),
        "pdf_see_through": raw_pdf(shown + f"/GS1 gs BT /F1 11 Tf 72 600 Td {secret} ET", "/ExtGState << /GS1 6 0 R >>",
                                   ("<< /Type /ExtGState /ca 0 /CA 0 >>",)),
        "pdf_clipped_form": raw_pdf("q 0 0 1 1 re W n /Fm1 Do Q\n" + shown, "/XObject << /Fm1 6 0 R >>",
                                    (f"<< /Type /XObject /Subtype /Form /BBox [0 0 612 792] /Resources << /Font << "
                                     f"/F1 4 0 R >> >> /Length {len(form)} >>\nstream\n{form}\nendstream",)),
    }
    return {**{k: (".docx", v) for k, v in word.items()}, **{k: (".pdf", v) for k, v in pdf.items()}}


def broken_drawing_pdf(visible: str, hidden: str) -> bytes:
    """A PDF whose page draws a form with a wrong /Length. A viewer repairs the form and draws its white box over
    the hidden words; a reader that drops the broken form would see the words as plain text."""
    form = "1 1 1 rg 60 590 500 30 re f"
    return raw_pdf(f"BT /F1 11 Tf 72 700 Td {_pdf_string(visible)} Tj ET\n"
                   f"BT /F1 11 Tf 72 600 Td {_pdf_string(hidden)} Tj ET\n/Fm1 Do", "/XObject << /Fm1 6 0 R >>",
                   (f"<< /Type /XObject /Subtype /Form /BBox [0 0 612 792] /Length {len(form) + 3} >>\n"
                    f"stream\n{form}\nendstream",))


def undecodable_drawing_pdf(visible: str, hidden: str) -> bytes:
    """A PDF whose form claims to be compressed but is not: a careless reader drops it, so the white box it draws
    over the hidden words never counts."""
    form = "1 1 1 rg 60 590 500 30 re f"
    return raw_pdf(f"BT /F1 11 Tf 72 700 Td {_pdf_string(visible)} Tj ET\n"
                   f"BT /F1 11 Tf 72 600 Td {_pdf_string(hidden)} Tj ET\n/Fm1 Do", "/XObject << /Fm1 6 0 R >>",
                   (f"<< /Type /XObject /Subtype /Form /BBox [0 0 612 792] /Filter /FlateDecode /Length {len(form)} >>\n"
                    f"stream\n{form}\nendstream",))


def ordinary_styled_files(visible: str) -> dict:
    """{name: (suffix, bytes)}: ordinary styling that must raise nothing."""
    styles = ('<w:docDefaults><w:rPrDefault><w:rPr><w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:styleId="Heading1"><w:rPr><w:color w:val="1F3864"/><w:sz w:val="32"/></w:rPr></w:style>'
              '<w:style w:type="character" w:styleId="Strong"><w:rPr><w:b/></w:rPr></w:style>')
    body = (_p(_r("Heading"), '<w:pPr><w:pStyle w:val="Heading1"/></w:pPr>') + _p(_r(visible, '<w:rStyle w:val="Strong"/>'))
            + _p(_r("Grey note.", '<w:color w:val="808080"/>'))
            + _p(_r("White on dark.", '<w:color w:val="FFFFFF"/><w:shd w:val="clear" w:fill="1F3864"/>'))
            + _p(_r("White on a shaded paragraph.", '<w:color w:val="FFFFFF"/>'), '<w:pPr><w:shd w:val="clear" w:fill="1F3864"/></w:pPr>')
            + _p(_r("Black on a yellow highlight.", '<w:color w:val="000000"/><w:highlight w:val="yellow"/>'))
            + _p(_r("Automatic colour on dark shading.", '<w:color w:val="auto"/><w:shd w:val="clear" w:fill="000000"/>'))
            + '<w:tbl><w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:fill="1F3864"/></w:tcPr>'
            + _p(_r("White heading in a dark table cell.", '<w:color w:val="FFFFFF"/>')) + '</w:tc></w:tr></w:tbl>')
    content = (f"BT /F1 11 Tf 72 700 Td {_pdf_string(visible)} Tj ET\n"
               "0.12 0.22 0.39 rg 60 590 500 30 re f BT /F1 11 Tf 1 1 1 rg 72 600 Td (White on a dark banner.) Tj ET\n"
               "0.93 0.93 0.93 rg 60 540 500 30 re f BT /F1 11 Tf 0 0 0 rg 72 550 Td (Black on a light box.) Tj ET\n"
               "/OC /oc1 BDC BT /F1 11 Tf 0 0 0 rg 72 500 Td (Text on a layer that is on.) Tj ET EMC\n"
               "BT /F1 11 Tf 0 0 0 RG 2 Tr 72 450 Td (Filled and outlined.) Tj ET\n"
               "BT /F1 11 Tf 0 0 0 rg 0 Tr 72 400 Td (Under a see-through highlight.) Tj ET q /GS2 gs 1 1 0 rg 60 390 500 30 re f Q")
    return {"docx_ordinary_styles": (".docx", raw_docx(body, styles)),
            "pdf_ordinary_boxes_and_layers": (".pdf", raw_pdf(content, "/Properties << /oc1 6 0 R >> /ExtGState << /GS2 7 0 R >>",
                                                              ("<< /Type /OCG /Name (Main) >>", "<< /Type /ExtGState /ca 0.3 >>"),
                                                              "/OCProperties << /OCGs [6 0 R] /D << /ON [6 0 R] >> >>"))}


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


# ---------------------------------------------------------------- messy data rooms (8 Dec 2026)

def xlsx_file(visible_rows: list, hidden: str | None = None, trick: str | None = None) -> bytes:
    """An Excel workbook: `visible_rows` on the first sheet, and `hidden` hidden by `trick` (see TRICKS_XLSX)."""
    import io

    import xlsxwriter
    out = io.BytesIO()
    book = xlsxwriter.Workbook(out, {"in_memory": True})
    book.set_properties({"created": _FIXED_DATETIME})
    sheet = book.add_worksheet("Summary")
    for r, row in enumerate(visible_rows):
        for c, value in enumerate(row):
            sheet.write(r, c, value)
    below = len(visible_rows) + 1
    if trick == "hidden_sheet":
        other = book.add_worksheet("Notes")
        other.write(0, 0, hidden)
        other.hide()
    elif trick == "very_hidden_sheet":
        other = book.add_worksheet("Notes")
        other.write(0, 0, hidden)
        other.very_hidden()
    elif trick == "hidden_row":
        sheet.write(below, 0, hidden)
        sheet.set_row(below, None, None, {"hidden": True})
    elif trick == "hidden_column":
        sheet.write(0, 8, hidden)
        sheet.set_column(8, 8, None, None, {"hidden": True})
    elif trick == "shows_nothing":
        sheet.write(below, 0, hidden, book.add_format({"num_format": ";;;"}))
    elif trick == "white":
        sheet.write(below, 0, hidden, book.add_format({"font_color": "#FFFFFF"}))
    elif trick == "white_by_format":
        sheet.write(below, 0, hidden, book.add_format({"num_format": "[White]@"}))
    elif trick == "same_as_fill":
        sheet.write(below, 0, hidden, book.add_format({"font_color": "#1F3864", "bg_color": "#1F3864"}))
    elif trick == "tiny":
        sheet.write(below, 0, hidden, book.add_format({"font_size": 1}))
    elif trick == "comment":
        sheet.write_comment(0, 0, hidden)
    elif trick == "defined_name":
        book.define_name("Note", '="' + hidden.replace('"', "") + '"')
    elif trick == "honest":  # white on a dark fill, grey text and a date: all visible
        sheet.write(below, 0, "Total facility", book.add_format({"font_color": "#FFFFFF", "bg_color": "#1F3864"}))
        sheet.write(below + 1, 0, "Prepared by finance", book.add_format({"font_color": "#666666"}))
        sheet.write_datetime(below + 2, 0, datetime.datetime(2026, 3, 31), book.add_format({"num_format": "dd/mm/yyyy"}))
    book.close()
    return out.getvalue()


_FIXED_DATETIME = datetime.datetime(2026, 12, 1)


def pptx_file(slides: list, hidden: str | None = None, trick: str | None = None, dark: bool = False) -> bytes:
    """A PowerPoint deck: one slide per item of `slides` (title, body), and `hidden` hidden by `trick`."""
    import io

    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Emu, Pt
    deck = Presentation()
    deck.core_properties.created = _FIXED_DATETIME
    deck.core_properties.modified = _FIXED_DATETIME
    deck.core_properties.last_modified_by = ""
    for title, body in slides:
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
        if dark:  # a dark slide with white words: an ordinary corporate style
            fill = slide.background.fill
            fill.solid()
            fill.fore_color.rgb = RGBColor(0x1F, 0x38, 0x64)
            for shape in (slide.shapes.title, slide.placeholders[1]):
                for p in shape.text_frame.paragraphs:
                    for r in p.runs:
                        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    slide = deck.slides[0]
    width, height = deck.slide_width, deck.slide_height
    if trick == "hidden_slide":
        extra = deck.slides.add_slide(deck.slide_layouts[1])
        extra.shapes.title.text = "Appendix"
        extra.placeholders[1].text = hidden
        extra._element.set("show", "0")
    elif trick == "notes":
        slide.notes_slide.notes_text_frame.text = hidden
    elif trick in ("off_slide", "hidden_shape", "white", "tiny", "same_as_fill"):
        left = width + Emu(914400) if trick == "off_slide" else Emu(457200)
        box = slide.shapes.add_textbox(left, height - Emu(914400), Emu(6000000), Emu(500000))
        box.text_frame.text = hidden
        run = box.text_frame.paragraphs[0].runs[0]
        if trick == "hidden_shape":
            box._element.nvSpPr.cNvPr.set("hidden", "1")
        elif trick == "white":
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        elif trick == "tiny":
            run.font.size = Pt(1)
        elif trick == "same_as_fill":
            box.fill.solid()
            box.fill.fore_color.rgb = RGBColor(0x1F, 0x38, 0x64)
            run.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)
    out = io.BytesIO()
    deck.save(out)
    return out.getvalue()


def eml_file(body: str, html: str | None = None, attachments: dict | None = None, html_only: bool = False) -> bytes:
    """An email as a mail program saves it: a plain-text body, optionally a web-page version, and attachments."""
    from email.message import EmailMessage
    message = EmailMessage()
    message["From"] = "deal team <deals@kestrel.example>"
    message["To"] = "buyer team <buyer@brightwell.example>"
    message["Date"] = "Tue, 01 Dec 2026 09:00:00 +0000"
    message["Subject"] = "Data room upload (fictional)"
    if html_only:
        message.set_content(html or f"<p>{body}</p>", subtype="html")
    else:
        message.set_content(body)
        if html is not None:
            message.add_alternative(html, subtype="html")
    for name, data in (attachments or {}).items():
        message.add_attachment(data, maintype="application", subtype="octet-stream", filename=name)
    return bytes(message)


def zip_file(members: dict, encrypted: bool = False) -> bytes:
    """A zip archive of {name: bytes}. `encrypted` marks each member as password-protected, as such archives are."""
    import io
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(zipfile.ZipInfo(name, date_time=(2026, 12, 1, 0, 0, 0)), data)
    data = bytearray(out.getvalue())
    if encrypted:  # set the "encrypted" bit in each local and central header, as an encrypting tool does
        for sig, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
            at = data.find(sig)
            while at != -1:
                data[at + offset] |= 0x1
                at = data.find(sig, at + 4)
    return bytes(data)


def image_file(text: str, size: int = 44) -> bytes:
    """A picture of a line of text, as a photographed or scanned page is: no text a machine can pull out."""
    import io

    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("L", (2400, 300), 255)
    ImageDraw.Draw(image).text((40, 110), text, fill=0, font=ImageFont.load_default(size=size))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()
