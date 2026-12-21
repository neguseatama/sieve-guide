"""Build the bundled Word sample ``office/memo.docx`` deterministically.

The document is a minimal Office Open XML package: seven parts, a
fixed zip order, one fixed entry timestamp and no compression, so the
bytes are the same on every run and every OS.  The content is
fictional: the name, the phone number, the authors and the comment
text name nobody real.

Usage: ``python tools/make_office_sample.py DEST_DIR`` writes
``memo.docx`` into DEST_DIR.
"""

import io
import sys
import zipfile
from pathlib import Path

# the fixed zip entry timestamp (the sample carries no real date)
_STAMP = (2026, 1, 1, 0, 0, 0)

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'

# the seven parts, in the zip order the builder writes them
_PARTS = [
    ("[Content_Types].xml",
     _XML
     + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
       '<Default Extension="xml" ContentType="application/xml"/>'
       '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
       '<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>'
       '<Override PartName="/word/comments.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>'
       '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
       '</Types>'),
    ("_rels/.rels",
     _XML
     + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
       '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
       '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
       '</Relationships>'),
    ("word/document.xml",
     _XML
     + '<w:document xmlns:w="%s"><w:body>'
       '<w:p>'
       '<w:r><w:t>連絡先は</w:t></w:r>'
       '<w:r><w:rPr><w:b/></w:rPr><w:t>鈴木</w:t></w:r>'
       '<w:r><w:t>一郎</w:t></w:r>'
       '<w:r><w:t>です。</w:t></w:r>'
       '</w:p>'
       '<w:tbl><w:tr><w:tc>'
       '<w:p><w:r><w:t>電話 090-1234-5678</w:t></w:r></w:p>'
       '</w:tc></w:tr></w:tbl>'
       '<w:p>'
       '<w:commentRangeStart w:id="0"/>'
       '<w:r><w:t>本文</w:t></w:r>'
       '<w:commentRangeEnd w:id="0"/>'
       '<w:r><w:commentReference w:id="0"/></w:r>'
       '</w:p>'
       '</w:body></w:document>' % _W),
    ("word/_rels/document.xml.rels",
     _XML
     + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
       '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/>'
       '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" Target="comments.xml"/>'
       '</Relationships>'),
    ("word/footnotes.xml",
     _XML
     + '<w:footnotes xmlns:w="%s">'
       '<w:footnote w:id="1"><w:p><w:r><w:t>注：鈴木一郎の件</w:t></w:r></w:p></w:footnote>'
       '</w:footnotes>' % _W),
    ("word/comments.xml",
     _XML
     + '<w:comments xmlns:w="%s">'
       '<w:comment w:id="0" w:author="作者名" w:date="2026-01-01T00:00:00Z">'
       '<w:p><w:r><w:t>鈴木一郎へ確認</w:t></w:r></w:p>'
       '</w:comment>'
       '</w:comments>' % _W),
    ("docProps/core.xml",
     _XML
     + '<cp:coreProperties'
       ' xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"'
       ' xmlns:dc="http://purl.org/dc/elements/1.1/">'
       '<dc:creator>作者名</dc:creator>'
       '<cp:lastModifiedBy>更新者名</cp:lastModifiedBy>'
       '</cp:coreProperties>'),
]


def build() -> bytes:
    """The sample's bytes (the same on every call)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in _PARTS:
            info = zipfile.ZipInfo(name, date_time=_STAMP)
            # the zip metadata is pinned: no platform-dependent fields
            info.create_system = 0
            info.external_attr = 0o600 << 16
            info.compress_type = zipfile.ZIP_STORED
            archive.writestr(info, text.encode("utf-8"))
    return buffer.getvalue()


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print("usage: make_office_sample.py DEST_DIR", file=sys.stderr)
        return 2
    dest = Path(argv[0])
    (dest / "memo.docx").write_bytes(build())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
