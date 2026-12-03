"""호칭표 출력 (3-6: PDF/XLSX). 사용자가 고른 경로에만 쓴다. 네트워크 없음.

XLSX는 외부 라이브러리 없이 최소 OOXML(공유 문자열 없이 inline string)로 만든다.
"""
import zipfile, io
from xml.sax.saxutils import escape

HEAD = ('부르는 사람', '듣는 사람', '호칭', '적용 범위', '메모')


def _clean(s):
    # XML 1.0에서 허용하지 않는 제어 문자를 뺀다
    return ''.join(c for c in str(s) if c in '\t\n\r' or ord(c) >= 0x20)


def _col(i):
    s = ''
    i += 1
    while i: i, r = divmod(i - 1, 26); s = chr(65 + r) + s
    return s


def xlsx_bytes(rows, title='호칭표', head=HEAD, widths=(16, 16, 18, 26, 40)):
    data = [tuple(head)] + [tuple(r) for r in rows]
    cols = ''.join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1))
    sheet = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
             f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><cols>{cols}</cols><sheetData>']
    for r, row in enumerate(data, 1):
        style = ' s="1"' if r == 1 else ''
        cells = ''.join(f'<c r="{_col(c)}{r}"{style}><v>{v}</v></c>' if isinstance(v, int) and not isinstance(v, bool) and r > 1 else
                        f'<c r="{_col(c)}{r}" t="inlineStr"{style}><is><t xml:space="preserve">{escape(_clean(v))}</t></is></c>' for c, v in enumerate(row))
        sheet.append(f'<row r="{r}">{cells}</row>')
    sheet.append('</sheetData></worksheet>')
    files = {
        '[Content_Types].xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
        '_rels/.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        'xl/workbook.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
            f'<sheet name="{escape(_clean(title))[:31]}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        'xl/_rels/workbook.xml.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        'xl/styles.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Malgun Gothic"/></font><font><b/><sz val="11"/><name val="Malgun Gothic"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
            '<cellXfs count="2"><xf fontId="0"/><xf fontId="1" applyFont="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
        'xl/worksheets/sheet1.xml': ''.join(sheet)}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED   # 시각 정보 남기지 않음
            z.writestr(info, text.encode('utf-8'))
    return buf.getvalue()


def html_table(rows, title, head=HEAD, footer='작가가 직접 입력한 호칭만 담았습니다.'):
    hd = ''.join(f'<th>{escape(h)}</th>' for h in head)
    body = ''.join('<tr>' + ''.join(f'<td>{escape(_clean(v))}</td>' for v in r) + '</tr>' for r in rows)
    return (f'<h2>{escape(_clean(title))}</h2><table border="1" cellspacing="0" cellpadding="4" width="100%">'
            f'<tr>{hd}</tr>{body}</table><p style="font-size:9pt">{escape(footer)}</p>')


def pdf_bytes(rows, title='호칭표'):
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMarginsF, QSizeF, QRectF
    from PySide6.QtGui import QPdfWriter, QPageSize, QPageLayout, QTextDocument, QFont, QPainter
    from typeset import resolve_font
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly)
    w = QPdfWriter(buf); w.setResolution(300); w.setCreator(''); w.setTitle('')
    w.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Landscape, QMarginsF(15, 15, 15, 15), QPageLayout.Millimeter))
    doc = QTextDocument(); doc.setDefaultFont(QFont(resolve_font('맑은 고딕')[0], 10)); doc.setHtml(html_table(rows, title))
    p = QPainter(w); scale = w.resolution() / 96.0
    doc.setPageSize(QSizeF(w.width() / scale, w.height() / scale)); p.scale(scale, scale)
    h = doc.pageSize().height()
    for i in range(doc.pageCount()):
        if i: w.newPage()
        p.save(); p.translate(0, -i * h); doc.drawContents(p, QRectF(0, i * h, doc.pageSize().width(), h)); p.restore()
    p.end(); buf.close(); return bytes(ba)
