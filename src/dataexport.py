"""09 자료 출력: 인물 프로필·작품 기획(설정 자료)을 PDF·DOCX·TXT(+인물은 XLSX·CSV)로 만든다.

* 파일은 작가가 고른 위치에만 쓴다(쓰기는 화면 쪽 safe_write). 이 모듈은 바이트만 만든다. 네트워크 없음.
* 비밀·메모 항목과 이미지는 기본 제외. 작가가 고르면 넣는다.
* 원본(작품)은 읽기만 한다. AI 요약·평가 없음. 작가가 쓴 글자 그대로 옮긴다.
* 문서 정보(작성자·제목·수정자)는 비운다. XLSX/DOCX 안에 시각 정보도 남기지 않는다.
"""
import csv, io
from xml.sax.saxutils import escape
from characters import GROUPS, KEYS
from planning import DOCS

GROUP_NAMES = {'A': '기본', 'B': '외형', 'C': '사회', 'D': '성격', 'E': '취향·생활', 'F': '관계·과거', 'G': '말투·행동', 'H': '서사', 'I': '이미지', 'J': '메모'}
PRIVATE_KEYS = ('F:비밀', 'J:작가 메모')            # 09: 비밀·메모 기본 제외
CHAR_FORMATS = (('pdf', 'PDF'), ('docx', 'DOCX (Word, 편집용)'), ('txt', 'TXT (UTF-8 글자만)'), ('xlsx', 'XLSX (표, 한 줄에 한 인물)'), ('csv', 'CSV (UTF-8 표)'))
PLAN_FORMATS = (('pdf', 'PDF'), ('docx', 'DOCX (Word, 편집용)'), ('txt', 'TXT (UTF-8 글자만)'))
SUFFIX = {'pdf': '.pdf', 'docx': '.docx', 'txt': '.txt', 'xlsx': '.xlsx', 'csv': '.csv'}
FILTERS = {'pdf': 'PDF (*.pdf)', 'docx': 'Word (*.docx)', 'txt': 'Text (*.txt)', 'xlsx': 'Excel (*.xlsx)', 'csv': 'CSV (*.csv)'}
NOTE = '작가가 직접 입력한 내용만 담았습니다.'
_DUP = {k.split(':', 1)[1] for k in KEYS if sum(1 for x in KEYS if x.split(':', 1)[1] == k.split(':', 1)[1]) > 1}


def clean(s):
    """XML 1.0에서 쓸 수 없는 제어 문자를 뺀다 (DOCX·XLSX·PDF 모두 같은 글자)."""
    return ''.join(c for c in str(s) if c in '\t\n\r' or ord(c) >= 0x20)


def label(key):
    g, k = key.split(':', 1)
    return f'{k}({GROUP_NAMES[g]})' if k in _DUP else k


def default_keys():
    return [k for k in KEYS if k not in PRIVATE_KEYS]


# ====================================================================== 자료 모으기
def char_sections(work, cids, keys, *, skip_empty=True, images=False, custom=False):
    """인물마다 {'title', 'rows': [(항목, 값)], 'image': png|None}. 고른 항목 순서는 KEYS 순서."""
    keys = [k for k in KEYS if k in set(keys) and k != 'A:이름']; out = []        # 이름은 제목으로 쓴다
    for cid in cids:
        p = work.profile(cid); rows = []
        for k in keys:
            v = clean(p.get(k, '')).strip()
            if v or not skip_empty: rows.append((label(k), v))
        if custom and hasattr(work, 'char_fields'):
            rows += [(clean(f['name']), clean(f['value']).strip()) for f in work.char_fields(cid) if f['value'].strip() or not skip_empty]
        img = work.main_image(cid) if images and hasattr(work, 'main_image') else None
        out.append({'title': clean(p['A:이름']), 'rows': rows, 'image': img})
    return out


def char_table(work, cids, keys, custom=False):
    """표 형식: 머리줄(이름 + 고른 항목), 인물마다 한 줄."""
    keys = [k for k in KEYS if k in set(keys) and k != 'A:이름']
    head = ['이름'] + [label(k) for k in keys]; rows = []; extra = []
    if custom and hasattr(work, 'char_field_names'):
        extra = [n for n in work.char_field_names()]
    head += [clean(n) for n in extra]
    for cid in cids:
        p = work.profile(cid); r = [clean(p['A:이름'])] + [clean(p.get(k, '')) for k in keys]
        if extra:
            m = {f['name']: f['value'] for f in work.char_fields(cid)}; r += [clean(m.get(n, '')) for n in extra]
        rows.append(r)
    return head, rows


def plan_parts(work):
    """고를 수 있는 기획 출력 묶음 (이름, 기본 선택). 자유 메모는 기본 제외."""
    parts = [(n, True) for n in ('로그라인', '작품 소개') + DOCS] + [('회차 줄거리', True)]
    parts += [(c, c != '자유 메모') for c in work.categories()]
    return parts


def plan_sections(work, parts, *, include_secret=False):
    """작품 기획 자료. 문서는 원본 그대로, 자료는 '제목: 본문'. 비밀 자료는 기본 제외. 빈 묶음은 뺀다."""
    parts = list(parts); out = []; cats = set(work.categories())
    for name in parts:
        if name in ('로그라인', '작품 소개') + DOCS:
            body = clean(work.planning_doc(name)).strip()
            if body: out.append({'title': name, 'rows': [('', body)], 'image': None})
        elif name == '회차 줄거리':
            rows = [(clean(t), clean(s).strip()) for _, t, s in work.episode_summaries() if s.strip()]
            if rows: out.append({'title': name, 'rows': rows, 'image': None})
        elif name in cats:
            from planning import field_lines
            rows = [(clean(m['title']) + (' (비밀)' if m.get('secret') else ''), '\n'.join(x for x in [clean(m['body']).strip()] + [clean(f) for f in field_lines(m)] if x))
                    for m in work.materials(name, include_secret=include_secret)]
            if rows: out.append({'title': name, 'rows': rows, 'image': None})
    return out


# ====================================================================== 형식별 만들기
def txt_bytes(title, sections, note=NOTE):
    lines = [clean(title), '']
    for s in sections:
        lines += [f"■ {s['title']}"]
        for k, v in s['rows']:
            lines.append(v if not k else f'{k}: {v}' if '\n' not in v else f'{k}:\n{v}')
        lines.append('')
    lines.append(note)
    return ('\r\n'.join('\n'.join(lines).split('\n')) + '\r\n').encode('utf-8')


def _safe_cell(v):
    """CSV를 표 프로그램으로 열 때 수식으로 실행되지 않도록 =,+,-,@ 로 시작하면 앞에 ' 를 붙인다."""
    v = clean(v)
    return "'" + v if v[:1] in ('=', '+', '-', '@', '\t', '\r') else v


def csv_bytes(head, rows):
    buf = io.StringIO(newline='')
    wr = csv.writer(buf, lineterminator='\r\n'); wr.writerow([_safe_cell(h) for h in head])
    for r in rows: wr.writerow([_safe_cell(v) for v in r])
    return buf.getvalue().encode('utf-8-sig')            # 엑셀에서 한글이 깨지지 않도록 BOM


def xlsx_bytes(head, rows, title='인물 목록'):
    from address_export import xlsx_bytes as _x
    return _x(rows, title, head=head, widths=[14] + [20] * (len(head) - 1))


def html(title, sections, note=NOTE, image_src=None):
    """미리보기·PDF용 HTML. image_src(i)는 이미지 주소(리소스 이름)를 돌려준다."""
    out = [f'<h2>{escape(clean(title))}</h2>']
    for i, s in enumerate(sections):
        out.append(f"<h3>{escape(s['title'])}</h3>")
        if s.get('image') and image_src: out.append(f'<p><img src="{image_src(i)}" width="120"></p>')
        if all(not k for k, _ in s['rows']):
            out += [f'<p>{escape(v).replace(chr(10), "<br>")}</p>' for _, v in s['rows']]
        elif s['rows']:
            out.append('<table border="1" cellspacing="0" cellpadding="4" width="100%">')
            out += [f'<tr><td width="22%"><b>{escape(k)}</b></td><td>{escape(v).replace(chr(10), "<br>")}</td></tr>' for k, v in s['rows']]
            out.append('</table>')
        else: out.append('<p>(고른 항목에 적힌 내용이 없습니다)</p>')
    out.append(f'<p style="font-size:9pt">{escape(note)}</p>')
    return ''.join(out)


def docx_bytes(title, sections, note=NOTE):
    from docx import Document
    from docx.shared import Pt, Mm
    from docx.oxml.ns import qn
    d = Document(); cp = d.core_properties; cp.author = ''; cp.last_modified_by = ''; cp.comments = ''; cp.title = ''
    st = d.styles['Normal']; st.font.name = '맑은 고딕'; st.font.size = Pt(10); st.element.rPr.rFonts.set(qn('w:eastAsia'), '맑은 고딕')
    d.add_heading(clean(title), level=1)
    for s in sections:
        d.add_heading(s['title'], level=2)
        if s.get('image'):
            try: d.add_picture(io.BytesIO(s['image']), width=Mm(30))
            except Exception: d.add_paragraph('(이미지를 넣지 못했습니다)')
        if all(not k for k, _ in s['rows']):
            for _, v in s['rows']: d.add_paragraph(v)
        elif s['rows']:
            t = d.add_table(rows=0, cols=2); t.style = 'Table Grid'
            for k, v in s['rows']:
                c = t.add_row().cells; c[0].text = k; c[1].text = v
                for r in c[0].paragraphs[0].runs: r.bold = True
        else: d.add_paragraph('(고른 항목에 적힌 내용이 없습니다)')
    p = d.add_paragraph(note); p.runs[0].font.size = Pt(8)
    buf = io.BytesIO(); d.save(buf); return _strip_times(buf.getvalue())


def _strip_times(raw):
    """DOCX 안 docProps/core.xml의 작성·수정 시각을 비운다 (기기·시간 흔적 최소화)."""
    import re, zipfile
    src = zipfile.ZipFile(io.BytesIO(raw)); buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == 'docProps/core.xml':
                data = re.sub(rb'<dcterms:(created|modified)[^>]*>[^<]*</dcterms:\1>', b'', data)
                data = re.sub(rb'<cp:revision>[^<]*</cp:revision>', b'', data)
            zi = zipfile.ZipInfo(info.filename, date_time=(2026, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, data)
    return buf.getvalue()


def pdf_bytes(title, sections, note=NOTE):
    """A4 세로, 설치된 한글 글꼴. 이미지가 있으면 문서 리소스로 넣는다(외부 주소 없음)."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QMarginsF, QSizeF, QUrl, QRectF
    from PySide6.QtGui import QPdfWriter, QPageSize, QPageLayout, QTextDocument, QFont, QPainter, QImage
    from typeset import resolve_font
    ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.WriteOnly)
    w = QPdfWriter(buf); w.setResolution(300); w.setCreator(''); w.setTitle('')
    w.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait, QMarginsF(18, 18, 18, 18), QPageLayout.Millimeter))
    doc = QTextDocument(); doc.setDefaultFont(QFont(resolve_font('맑은 고딕')[0], 10))
    for i, s in enumerate(sections):
        if s.get('image'):
            img = QImage.fromData(s['image'])
            if not img.isNull(): doc.addResource(QTextDocument.ImageResource, QUrl(f'img{i}'), img)
    doc.setHtml(html(title, sections, note, image_src=lambda i: f'img{i}'))
    p = QPainter(w); scale = w.resolution() / 96.0
    doc.setPageSize(QSizeF(w.width() / scale, w.height() / scale)); p.scale(scale, scale)
    h = doc.pageSize().height()
    for i in range(doc.pageCount()):
        if i: w.newPage()
        p.save(); p.translate(0, -h * i); doc.drawContents(p, QRectF(0, h * i, doc.pageSize().width(), h)); p.restore()
    p.end(); buf.close()
    return bytes(ba)


def build(fmt, title, sections=None, table=None):
    """형식 하나로 바이트를 만든다. table=(head, rows)는 XLSX·CSV용."""
    if fmt == 'txt': return txt_bytes(title, sections)
    if fmt == 'docx': return docx_bytes(title, sections)
    if fmt == 'pdf': return pdf_bytes(title, sections)
    if fmt == 'csv': return csv_bytes(*table)
    if fmt == 'xlsx': return xlsx_bytes(*table)
    raise ValueError('unsupported format')
