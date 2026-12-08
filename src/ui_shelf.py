"""v2.0 첫 화면 책장(My Works): 표지와 제목만 보이는 책장 그림.

* 표지 144×216, 책 사이 32, 선반 두께 16, 좌우 안쪽 여백 24, 선반 사이 32, 기본 한 줄 4권. 가로 스크롤 없음(세로만).
* 승인된 에셋(assets/v2)을 그대로 쓰고 글자는 코드로 그린다. 창문·램프·덩굴은 양옆 여백이 충분할 때만 그리고, 표지·제목을 가리지 않는다.
* 데이터는 홈 화면의 작품 목록(검색·정렬·필터 결과)을 그대로 받는다. 이 화면은 보여 주기와 선택·열기 신호만 맡는다.
* 한 번 누르면 선택(오른쪽 정보 패널), 두 번 누르면 열기, 마우스를 올리면 올리브 테두리."""
from PySide6.QtCore import Qt, Signal, QRect, QRectF, QPoint, QSize
from PySide6.QtGui import QPainter, QColor, QPixmap, QFont, QPen, QTextOption, QFontMetrics
from PySide6.QtWidgets import QScrollArea, QWidget

from ui_theme import ASSETS

V2 = ASSETS / 'v2'
COVER_W, COVER_H, GAP, SHELF_H, PAD, ROW_GAP, TOP = 144, 216, 32, 16, 24, 32, 132
TITLE_BOX = (0.17, 0.34, 0.78, 0.30)         # 표지 그림의 빈 영역(왼쪽 책등을 피한 곳) 비율 x, y, w, h
OLIVE = '#899153'
_pix = {}


def _px(path):
    key = str(path)
    if key not in _pix:
        pm = QPixmap(key); _pix[key] = pm if not pm.isNull() else None
    return _pix[key]


def columns(width, n=4):
    """보이는 폭에 들어가는 한 줄 권수(기본 4, 좁으면 줄임, 최소 1)."""
    return max(1, min(n, (width - 2 * PAD + GAP) // (COVER_W + GAP)))


def cover_index(row):
    """자동 표지 번호 1~4: 표지 설정이 auto:N이면 N, 아니면 작품 ID로 고르게 나눔."""
    c = (row.get('cover') or '')
    if c.startswith('auto:') and c[5:].isdigit(): return (int(c[5:]) - 1) % 4 + 1
    return int(str(row.get('id', '0'))[:6] or '0', 16) % 4 + 1 if all(ch in '0123456789abcdefABCDEF' for ch in str(row.get('id', '0'))[:6]) else 1


def _font(family, px, weight=QFont.Normal, italic=False):
    f = QFont(family) if family else QFont(); f.setPixelSize(px); f.setWeight(weight); f.setItalic(italic); return f


PTITLE_BOX = (0.18, 0.32, 0.76, 0.32)        # 그림 배경용 표지(pcover)의 비워 둔 제목 자리
PCOVER_LIGHT_TEXT = {3}                       # 남색 밤하늘 표지는 흰 글자


def render_book(row, mode, size, family='', painted=False):
    """작품 한 권의 표지 그림(자동 표지는 승인 표지 PNG 위에 제목을 코드로). 사용자 표지(이미지·색)는 기존 방식 그대로. (QPixmap, 사용자표지여부)"""
    w, h = size.width(), size.height(); cover = (row.get('cover') or '')
    if cover == 'image' or cover.startswith('color:'):
        try:
            from ui_workinfo import render_cover
            return render_cover({'title': row.get('title', ''), 'author': row.get('author', ''), 'cover': cover}, row.get('cover_png'), size), True
        except Exception: pass
    n = cover_index(row); src = None; light_text = mode == 'dark'; box_r = TITLE_BOX
    if painted:                                   # 그림 배경 화면: 배경과 같은 화풍의 표지(작가 결정 2026-12-08)
        src = _px(V2 / 'pcover' / f'pcover_{n}.png')
        if src is not None: light_text = n in PCOVER_LIGHT_TEXT; box_r = PTITLE_BOX
    if src is None: src = _px(V2 / 'cover' / (f'cover_{n}_dark.png' if mode == 'dark' else f'cover_{n}.png'))
    pm = src.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation) if src else QPixmap(w, h)
    if src is None: pm.fill(QColor('#FFFCF5'))
    title = row.get('title') or ''
    if title:
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.TextAntialiasing)
        x, y, bw, bh = box_r; box = QRect(int(w * x), int(h * y), int(w * bw), int(h * bh)); scale = w / COVER_W
        px = int(22 * scale); opt = QTextOption(Qt.AlignCenter); opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        while px > int(12 * scale):
            if QFontMetrics(_font(family, px, QFont.DemiBold)).boundingRect(box, int(Qt.AlignCenter) | int(Qt.TextWordWrap), title).height() <= box.height(): break
            px -= 1
        p.setFont(_font(family, px, QFont.DemiBold)); p.setPen(QColor('#F4EEDC') if light_text else QColor('#3C3B30')); p.drawText(QRectF(box), title, opt); p.end()
    return pm, False


class _Canvas(QWidget):
    def __init__(self, view):
        super().__init__(view); self.v = view; self.setMouseTracking(True); self.setFocusPolicy(Qt.StrongFocus)
        self.hover = None; self.items = []; self.sel = None; self.mode = 'light'; self.bg = QColor('#F6F2E8'); self.fg = QColor('#3C3B30'); self.primary = QColor('#EED583')
        self.title_family = ''; self.new_label = '새 작품 만들기'; self._covers = {}; self._font_cache = {}
        self.painted = False; self._pslots = []; self._rack_cache = None      # 그림 배경(시작 화면): 진열대 그림 위에 표지

    # ---------------------------------------------------------------- 배치
    def _pmetrics(self, w):
        """그림 진열대 배치: 진열대 한 대에 2칸×4권. 창 높이에 맞춰 크기를 정하고 넘치면 세로 스크롤."""
        import ui_stage as st
        vh = self.v.viewport().height() or 600; top = 104
        s = min((w - 40) / st.RACK_SIZE[0], max((vh - top - 8) / st.RACK_SIZE[1], 0.26), 0.95); s = max(s, 0.26)   # 작은 창에서도 진열대 한 대가 다 보이게
        rw = st.RACK_SIZE[0] * s; rx = (w - rw) / 2; rh = st.RACK_SIZE[1] * s
        ch = 0.90 * min(st.RACK_TIER_H) * s; cw = ch * 2 / 3; lw = (st.RACK_INNER_X[1] - st.RACK_INNER_X[0]) * s
        if 4 * cw + 5 * 8 > lw: cw = (lw - 40) / 4; ch = cw * 1.5
        gap = (lw - 4 * cw) / 5; count = len(self.items) + 1; racks = max(1, -(-count // 8)); slots = []
        for i in range(count):
            k, j = divmod(i, 8); tier, c = divmod(j, 4)
            ry = top + k * (rh + 20); bottom = ry + (st.RACK_LEDGES[tier] + 4) * s
            x = rx + st.RACK_INNER_X[0] * s + gap + c * (cw + gap)
            slots.append(QRect(int(x), int(bottom - ch), int(cw), int(ch)))
        self._pslots = slots; self._prack = (rx, top, rw, rh, racks)
        return 4, int(rx), int(rw), max(1, -(-count // 4)), int(top + racks * rh + (racks - 1) * 20 + 4)

    def metrics(self, width=None):
        w = width or self.width()
        if self.painted: return self._pmetrics(w)
        n = columns(w); block_w = 2 * PAD + n * COVER_W + (n - 1) * GAP
        left = max(0, (w - block_w) // 2); count = len(self.items) + 1          # 마지막 칸 = 새 작품 만들기
        rows = max(1, -(-count // n)); height = TOP + rows * (COVER_H + SHELF_H + ROW_GAP) + 24
        return n, left, block_w, rows, height

    def slot_rect(self, i, n, left):
        if self.painted:
            if len(self._pslots) != len(self.items) + 1: self._pmetrics(self.width())
            return QRect(self._pslots[i])
        r, c = divmod(i, n)
        x = left + PAD + c * (COVER_W + GAP); y = TOP + r * (COVER_H + SHELF_H + ROW_GAP)
        return QRect(x, y, COVER_W, COVER_H)

    def relayout(self):
        h = self.metrics()[4]; self.setMinimumHeight(h); self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e); self.relayout()

    # ---------------------------------------------------------------- 그리기
    def _font(self, family, px, weight=QFont.Normal, italic=False):
        f = QFont(family) if family else QFont(); f.setPixelSize(px); f.setWeight(weight); f.setItalic(italic); return f

    def _cover_pm(self, item, size=None):
        size = size or QSize(COVER_W, COVER_H); key = (item['id'], item.get('stamp'), self.mode, size.width(), size.height(), self.painted)
        if key not in self._covers:
            pm, custom = render_book(item, self.mode, size, self.title_family, self.painted); item['_custom'] = custom
            self._covers[key] = pm
        return self._covers[key]

    def _decor(self, p, left, block_w, h):
        """양옆 여백이 충분할 때만 창문·램프·덩굴을 그린다(표지·제목 가림 금지)."""
        d = '_dark' if self.mode == 'dark' else ''
        ml, mr = left - 6, self.width() - (left + block_w) - 6
        def draw(name, x, y, maxw, maxh, align_right=False):
            src = _px(V2 / 'deco' / f'{name}{d}.png')
            if src is None or maxw < 50 or maxh < 50: return
            s = src.scaled(maxw, maxh, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap(x + (maxw - s.width() if align_right else 0), y, s)
        vh = self.v.viewport().height()
        if ml >= 100:
            draw('deco_window', 0, 8, min(ml, 220), int(vh * 0.5)); draw('deco_lamp', 4, max(int(vh * 0.55), 280), min(ml - 8, 110), int(vh * 0.4))
            draw('deco_plant_left', 0, 0, min(ml, 160), 200)
        if mr >= 100: draw('deco_plant_right', self.width() - min(mr, 200) - 4, 0, min(mr, 200), 240, align_right=True)

    def _paint_stage(self, p):
        import ui_stage as st
        n, left, block_w, rows, h = self.metrics(); rx, top, rw, rh, racks = self._prack
        self._title(p)
        rack = st.pix('rack')
        if rack is not None:
            key = (int(rw), int(rh))
            if not self._rack_cache or self._rack_cache[0] != key: self._rack_cache = (key, rack.scaled(key[0], key[1], Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
            for k in range(racks): p.drawPixmap(int(rx), int(top + k * (rh + 20)), self._rack_cache[1])
        for i in range(len(self.items) + 1):
            rect = self.slot_rect(i, n, left)
            if i < len(self.items):
                it = self.items[i]; st.soft_shadow(p, rect.adjusted(int(rect.width() * 0.06), int(rect.height() * 0.07), -int(rect.width() * 0.06), -int(rect.height() * 0.06)), radius=4, spread=10, alpha=40, dx=6, dy=3)
                p.drawPixmap(rect, self._cover_pm(it, rect.size())); selected = it['id'] == self.sel
            else:
                self._new_tile(p, rect); selected = False
            if selected or i == self.hover:
                p.setPen(QPen(QColor(OLIVE), 3 if selected else 2)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(QRectF(rect).adjusted(-2, -2, 2, 2), 6, 6)

    def _title(self, p):
        cx = self.width() // 2
        p.setPen(self.fg); p.setFont(self._font('Georgia', 38, QFont.Normal, True)); p.drawText(QRect(0, 20, self.width(), 52), Qt.AlignCenter, 'My Works')
        p.setFont(self._font(self.title_family, 16)); p.drawText(QRect(0, 76, self.width(), 26), Qt.AlignCenter, '내 작품들')
        line = QColor(self.fg); line.setAlpha(90); p.setPen(QPen(line, 1)); p.drawLine(cx - 150, 46, cx - 100, 46); p.drawLine(cx + 100, 46, cx + 150, 46)
        p.drawLine(cx - 80, 89, cx - 50, 89); p.drawLine(cx + 50, 89, cx + 80, 89)

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
        if self.painted: self._paint_stage(p); p.end(); return
        p.fillRect(self.rect(), self.bg)
        n, left, block_w, rows, h = self.metrics()
        self._decor(p, left, block_w, h)
        # 제목 영역
        cx = self.width() // 2
        p.setPen(self.fg); p.setFont(self._font('Georgia', 38, QFont.Normal, True)); p.drawText(QRect(0, 20, self.width(), 52), Qt.AlignCenter, 'My Works')
        p.setFont(self._font(self.title_family, 16)); p.drawText(QRect(0, 76, self.width(), 26), Qt.AlignCenter, '내 작품들')
        line = QColor(self.fg); line.setAlpha(90); p.setPen(QPen(line, 1)); p.drawLine(cx - 150, 46, cx - 100, 46); p.drawLine(cx + 100, 46, cx + 150, 46)
        p.drawLine(cx - 80, 89, cx - 50, 89); p.drawLine(cx + 50, 89, cx + 80, 89)
        board = _px(V2 / 'deco' / ('shelf_board_dark.png' if self.mode == 'dark' else 'shelf_board.png'))
        for r in range(rows):
            y = TOP + r * (COVER_H + SHELF_H + ROW_GAP) + COVER_H
            if board: p.drawPixmap(QRect(left, y, block_w, SHELF_H), board)
            else: p.fillRect(QRect(left, y, block_w, SHELF_H), QColor('#E4D9B8'))
        for i in range(len(self.items) + 1):
            rect = self.slot_rect(i, n, left)
            if i < len(self.items):
                it = self.items[i]; p.drawPixmap(rect, self._cover_pm(it))
                if it.get('favorite') or it.get('pinned'): pass          # 표지와 제목만 보인다(명세): 별표·고정 표시는 책장에 그리지 않음
                selected = it['id'] == self.sel
            else:
                self._new_tile(p, rect); selected = False
            if selected or i == self.hover:
                pen = QPen(QColor(OLIVE), 3 if selected else 2); p.setPen(pen); p.setBrush(Qt.NoBrush); p.drawRoundedRect(QRectF(rect).adjusted(-1, -1, 1, 1), 8, 8)
        p.end()

    def _new_tile(self, p, rect):
        ph = _px(V2 / 'pcover' / 'pcover_placeholder.png') if self.painted else None
        if ph is not None:
            import ui_stage as st; st.soft_shadow(p, rect, radius=4, spread=10, alpha=40, dx=6, dy=3)
            p.drawPixmap(rect, ph); k = rect.height() / COVER_H; fg = QColor('#3C3B30'); p.setPen(fg)
            p.setFont(self._font('', max(20, int(40 * k)), QFont.Light)); p.drawText(QRect(rect.x(), rect.y() + int(rect.height() * 0.30), rect.width(), int(rect.height() * 0.2)), Qt.AlignCenter, '+')
            p.setFont(self._font(self.title_family, max(11, min(16, int(15 * k + 2))), QFont.DemiBold))
            p.drawText(QRect(rect.x() + 6, rect.y() + int(rect.height() * 0.52), rect.width() - 12, int(rect.height() * 0.2)), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, self.new_label if rect.width() >= 100 else '새 작품')
            return
        p.setBrush(QColor('#FFFCF5') if self.mode == 'light' else QColor('#35352C')); pen = QPen(QColor('#B0B39A'), 1.5, Qt.DashLine); p.setPen(pen)
        p.drawRoundedRect(QRectF(rect).adjusted(4, 4, -4, -4), 10, 10)
        k = rect.height() / COVER_H
        p.setPen(self.fg); p.setFont(self._font('', max(20, int(38 * k)), QFont.Light)); p.drawText(QRect(rect.x(), rect.y() + int(56 * k), rect.width(), int(60 * k)), Qt.AlignCenter, '+')
        p.setFont(self._font('', max(11, min(15, int(15 * k + 2))), QFont.Medium)); p.drawText(QRect(rect.x() + 4, rect.y() + int(118 * k), rect.width() - 8, rect.height() - int(118 * k)), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, self.new_label if rect.width() >= 100 else '새 작품')

    # ---------------------------------------------------------------- 입력
    def slot_at(self, pos):
        n, left, _, rows, _ = self.metrics()
        for i in range(len(self.items) + 1):
            if self.slot_rect(i, n, left).contains(pos): return i
        return None

    def mouseMoveEvent(self, e):
        i = self.slot_at(e.position().toPoint())
        if i != self.hover: self.hover = i; self.update()
        self.setCursor(Qt.PointingHandCursor if i is not None else Qt.ArrowCursor)

    def leaveEvent(self, e):
        self.hover = None; self.update()

    def mousePressEvent(self, e):
        i = self.slot_at(e.position().toPoint()); self.setFocus()
        if i is None: return
        if i == len(self.items):
            if e.button() == Qt.LeftButton: self.v.newRequested.emit()
            return
        self.sel = self.items[i]['id']; self.update()
        if e.button() == Qt.RightButton: self.v.contextRequested.emit(self.items[i]['id'], e.globalPosition().toPoint())
        elif e.button() == Qt.LeftButton: self.v.opened.emit(self.sel)      # 한 번 누르면 그 작품으로(작가 요청)

    def mouseDoubleClickEvent(self, e):
        i = self.slot_at(e.position().toPoint())
        pass                                                        # 한 번 누를 때 이미 열림(두 번 열지 않음)

    def keyPressEvent(self, e):
        ids = [x['id'] for x in self.items]; n = columns(self.width())
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.sel: self.v.opened.emit(self.sel); return
        if e.key() == Qt.Key_Delete and self.sel: self.v.deleteRequested.emit(self.sel); return
        if e.key() == Qt.Key_Escape: self.v.cleared.emit(); return
        step = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_Up: -n, Qt.Key_Down: n}.get(e.key())
        if step is not None and ids:
            i = ids.index(self.sel) if self.sel in ids else (-1 if step > 0 else 0)
            j = max(0, min(len(ids) - 1, i + step)); self.sel = ids[j]; self.update(); self.v.selected.emit(self.sel)
            r = self.slot_rect(j, n, self.metrics()[1]); self.v.ensureVisible(r.center().x(), r.center().y(), 20, 140); return
        super().keyPressEvent(e)


class ShelfView(QScrollArea):
    selected = Signal(str)
    opened = Signal(str)
    newRequested = Signal()
    contextRequested = Signal(str, QPoint)
    deleteRequested = Signal(str)
    cleared = Signal()

    def __init__(self, parent=None):
        super().__init__(parent); self.setWidgetResizable(True); self.setFrameShape(QScrollArea.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.canvas = _Canvas(self); self.setWidget(self.canvas); self.setObjectName('ShelfView')

    def set_theme(self, mode, bg, fg, primary, title_family=''):
        c = self.canvas; c.mode = mode; c.bg = QColor(bg); c.fg = QColor(fg); c.primary = QColor(primary); c.title_family = title_family or ''; c._covers.clear()
        self.viewport().setStyleSheet('background: transparent;' if c.painted else f'background: {bg};'); c.update()

    def set_painted(self, on):
        """시작 화면 그림 배경: 바탕을 투명하게 하고 진열대 그림 위에 표지를 그린다."""
        c = self.canvas
        if c.painted == bool(on): return
        c.painted = bool(on); c._covers.clear()
        self.viewport().setStyleSheet('background: transparent;' if on else f'background: {c.bg.name()};'); c.relayout()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.canvas.painted: self.canvas.relayout()

    def set_items(self, items, selected=None):
        """items: [{'id','title','cover','cover_png','author','favorite','pinned', ...}] — 홈 목록 결과 순서 그대로."""
        c = self.canvas; c.items = [dict(x) for x in items]; c.sel = selected if any(x['id'] == selected for x in c.items) else None; c._covers.clear(); c.hover = None; c.relayout()

    def select(self, wid):
        self.canvas.sel = wid; self.canvas.update()

    def item_ids(self):
        return [x['id'] for x in self.canvas.items]
