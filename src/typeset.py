"""대본 조판 (08·09): 선택 양식으로 PDF·미리보기·인쇄를 같은 계산으로 만든다.
페이지 수는 '선택 양식의 실제 조판 기준'이다 (추정이 아님). 원고는 읽기만 한다."""
from PySide6.QtCore import Qt, QSizeF, QRectF, QBuffer, QIODevice, QMarginsF
from PySide6.QtGui import (QTextDocument, QTextCursor, QTextBlockFormat, QTextCharFormat, QFont, QFontDatabase, QTextOption,
                           QPdfWriter, QPageSize, QPageLayout, QPainter, QImage, QColor, QAbstractTextDocumentLayout)
from templates import PAPERS, parenthesize

FALLBACK_FONTS = ('Malgun Gothic', '맑은 고딕', 'Noto Sans CJK KR', 'Noto Sans KR', 'Apple SD Gothic Neo', 'Noto Serif CJK KR')
RES = 300   # PDF·미리보기 조판 해상도(dpi)


def resolve_font(name):
    """설치된 글꼴만 쓴다. 없으면 설치된 한글 글꼴로 바꾸고 바뀐 이름을 알려 준다 (08: 설치된 한글 글꼴)."""
    fams = set(QFontDatabase.families())
    if name in fams: return name, False
    for f in FALLBACK_FONTS:
        if f in fams: return f, True
    return QFont().defaultFamily(), True


class Layout:
    def __init__(self, work, t, device, episodes=None, scenes=None):
        self.t = t; self.dpi = device.logicalDpiX()
        pw, ph = PAPERS[t['paper']]
        if t['landscape']: pw, ph = ph, pw
        mm = lambda v: v / 25.4 * self.dpi
        self.page = QSizeF(mm(pw), mm(ph)); self.ml, self.mr, self.mt, self.mb = mm(t['margin_left']), mm(t['margin_right']), mm(t['margin_top']), mm(t['margin_bottom'])
        self.content = QSizeF(self.page.width() - self.ml - self.mr, self.page.height() - self.mt - self.mb)
        self.font_name, self.substituted = resolve_font(t['font'])
        doc = QTextDocument(); doc.documentLayout().setPaintDevice(device); doc.setDocumentMargin(0)
        self.base = QFont(self.font_name); self.base.setPointSizeF(t['font_pt']); self.base.setStretch(int(t['stretch']))
        if t['letter_spacing']: self.base.setLetterSpacing(QFont.AbsoluteSpacing, t['letter_spacing'] / 72 * self.dpi)
        doc.setDefaultFont(self.base)
        opt = QTextOption(); opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere if t['wrap'] == 'word' else QTextOption.WrapAnywhere); doc.setDefaultTextOption(opt)
        doc.setPageSize(self.content)
        self.tab_scale = self._tab_scale(device)
        self.doc = doc; self._fill(work.script_items(t, episodes, scenes), mm)
        self.pages = doc.documentLayout().pageCount() if not doc.isEmpty() else 0

    @staticmethod
    def _tab_scale(device):
        """Qt 탭 위치 단위가 기기 해상도와 다를 수 있어(화면 배율 등) 실제로 재서 맞춘다."""
        d = QTextDocument(); d.documentLayout().setPaintDevice(device); d.setDocumentMargin(0); d.setPageSize(QSizeF(1e6, 1e6))
        c = QTextCursor(d); bf = QTextBlockFormat(); bf.setTabPositions([QTextOption.Tab(1000.0, QTextOption.LeftTab)]); c.setBlockFormat(bf); c.insertText('A\tB')
        x = d.firstBlock().layout().lineAt(0).cursorToX(2)
        x = x[0] if isinstance(x, tuple) else x
        return x / 1000.0 if x > 0 else 1.0

    def _fill(self, items, mm):
        t = self.t; cur = QTextCursor(self.doc); first = True
        align = {'left': Qt.AlignLeft, 'center': Qt.AlignHCenter, 'right': Qt.AlignRight}

        def block(fmt_align=Qt.AlignLeft, left=0.0, indent=0.0, brk=False, tabs=None):
            nonlocal first
            bf = QTextBlockFormat(); bf.setLineHeight(t['line_spacing'], 1)   # 1 = ProportionalHeight
            bf.setAlignment(fmt_align); bf.setLeftMargin(left); bf.setTextIndent(indent)
            if tabs: bf.setTabPositions(tabs)
            if brk and not first: bf.setPageBreakPolicy(QTextBlockFormat.PageBreak_AlwaysBefore)
            if first: cur.setBlockFormat(bf); first = False
            else: cur.insertBlock(bf)

        def run(text, bold=False, italic=False):
            cf = QTextCharFormat(); f = QFont(self.base); f.setBold(bold); f.setItalic(italic); cf.setFont(f); cur.insertText(text, cf)
        pending_break = False
        for kind, body, label, brk in items:
            if kind == 'pagebreak': pending_break = True; continue
            brk = brk or pending_break; pending_break = False
            if kind == 'episode': block(Qt.AlignHCenter, brk=brk); run(body, bold=True); continue
            if kind == 'heading': block(brk=brk); run(body, bold=t['heading_bold']); continue
            if kind == 'gap': block(); continue
            s = t['styles'][kind]
            if kind == 'dialogue' and t['speaker_layout'] == 'column':
                w = mm(t['speaker_width'] + s['indent'])
                block(Qt.AlignLeft, left=w, indent=-w, tabs=[QTextOption.Tab(w / self.tab_scale, QTextOption.LeftTab)])
                run(label, bold=t['speaker_bold']); run('\t'); run(body, s['bold'], s['italic']); continue
            if kind == 'dialogue':
                block(Qt.AlignHCenter if t['speaker_layout'] == 'above_center' else Qt.AlignLeft); run(label, bold=t['speaker_bold'])
                block(Qt.AlignLeft, left=mm(s['indent'])); run(body, s['bold'], s['italic']); continue
            block(align[s['align']], left=mm(s['indent']))
            run(parenthesize(body) if kind == 'parenthetical' else body, s['bold'], s['italic'])

    def render_page(self, p, i):
        """i번째 쪽(0부터)을 페이지 왼쪽 위 원점 기준으로 그린다."""
        t = self.t; cw, ch = self.content.width(), self.content.height()
        p.save(); p.translate(self.ml, self.mt); p.setClipRect(QRectF(0, 0, cw, ch)); p.translate(0, -i * ch)
        ctx = QAbstractTextDocumentLayout.PaintContext(); ctx.clip = QRectF(0, i * ch, cw, ch); ctx.palette.setColor(ctx.palette.ColorRole.Text, QColor('#000000'))
        self.doc.documentLayout().draw(p, ctx); p.restore()
        f = QFont(self.base); f.setPixelSize(max(4, int(max(6.0, t['font_pt'] - 2) / 72 * self.dpi))); p.setFont(f); p.setPen(QColor('#000000'))
        top = QRectF(self.ml, 0, cw, self.mt); bot = QRectF(self.ml, self.mt + ch, cw, self.mb)
        num = str(i + 1)
        if t['header']: p.drawText(top, Qt.AlignVCenter | Qt.AlignLeft, t['header'])
        if t['footer']: p.drawText(bot, Qt.AlignVCenter | Qt.AlignLeft, t['footer'])
        if t['page_number'] == 'top_right': p.drawText(top, Qt.AlignVCenter | Qt.AlignRight, num)
        elif t['page_number'] == 'bottom_right': p.drawText(bot, Qt.AlignVCenter | Qt.AlignRight, num)
        elif t['page_number'] == 'bottom_center': p.drawText(bot, Qt.AlignVCenter | Qt.AlignHCenter, num)


def _writer(t, target):
    pw, ph = PAPERS[t['paper']]
    w = QPdfWriter(target); w.setResolution(RES); w.setCreator(''); w.setTitle('')
    w.setPageLayout(QPageLayout(QPageSize(QSizeF(pw, ph), QPageSize.Millimeter), QPageLayout.Landscape if t['landscape'] else QPageLayout.Portrait, QMarginsF(0, 0, 0, 0)))
    return w


def layout(work, t, episodes=None, scenes=None):
    """미리보기·페이지 수용 조판 (PDF와 같은 해상도)."""
    buf = QBuffer(); buf.open(QIODevice.WriteOnly)
    w = _writer(t, buf); lay = Layout(work, t, w, episodes, scenes); lay._keep = (buf, w); return lay


def pdf_bytes(work, t, episodes=None, scenes=None):
    buf = QBuffer(); buf.open(QIODevice.WriteOnly)
    w = _writer(t, buf); lay = Layout(work, t, w, episodes, scenes)
    p = QPainter(w)
    try:
        for i in range(max(1, lay.pages)):
            if i: w.newPage()
            lay.render_page(p, i)
    finally:
        p.end()
    buf.close(); return bytes(buf.data()), lay


def preview_image(lay, i, width_px=620):
    k = width_px / lay.page.width(); img = QImage(int(lay.page.width() * k), int(lay.page.height() * k), QImage.Format_RGB32); img.fill(QColor('#FFFFFF'))
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.TextAntialiasing); p.scale(k, k)
    try:
        if lay.pages: lay.render_page(p, i)
    finally:
        p.end()
    return img


def print_to(printer, work, t, episodes=None, scenes=None):
    """사용자가 인쇄 창에서 고른 장치로만 보낸다."""
    pw, ph = PAPERS[t['paper']]
    printer.setPageLayout(QPageLayout(QPageSize(QSizeF(pw, ph), QPageSize.Millimeter), QPageLayout.Landscape if t['landscape'] else QPageLayout.Portrait, QMarginsF(0, 0, 0, 0)))
    printer.setFullPage(True)
    lay = Layout(work, t, printer, episodes, scenes); p = QPainter(printer)
    try:
        for i in range(max(1, lay.pages)):
            if i: printer.newPage()
            lay.render_page(p, i)
    finally:
        p.end()
    return lay.pages
