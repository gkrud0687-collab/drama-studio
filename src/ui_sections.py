"""회차·씬 관리 화면 (12-11 v1.13/v1.14).
회차: D 카드+상세(기본) · B 진행 보드 · C 목록 / 씬: A 스토리보드(기본) · B 세로 구성표 · C 목록.
회차 제작 파일형(A안)은 v1.14에서 제외 확정. 카드·선은 Qt 위젯/페인터로 그린다(고정 배경 이미지 없음).
"""
from ui_flow import FlowLayout
import hashlib
from PySide6.QtCore import Qt, QSize, QRect, QRectF, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QFont, QFontMetrics, QBrush
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem, QListView, QStackedWidget,
                               QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QComboBox, QLineEdit, QPushButton,
                               QLabel, QFormLayout, QPlainTextEdit, QSplitter, QStyledItemDelegate, QStyle, QMessageBox, QDialog,
                               QDialogButtonBox, QCheckBox, QSpinBox, QScrollArea, QFrame, QInputDialog, QColorDialog, QCompleter, QGridLayout)
from sections import EP_STATES, SCENE_STATES, SPECIAL
from ui_theme import palette

DATA = Qt.UserRole + 1
SIZES = {'small': (190, 118), 'medium': (230, 150), 'large': (280, 190)}
TAG_COLORS = ('#D6A5B2', '#B6BC9A', '#9EADC5', '#D7B9A0', '#B5ACD0', '#C5D1AB', '#EED583', '#C9C5BB')


def tag_color(text):
    """14: 장소·시간대 컬러 태그. 같은 글자는 항상 같은 색 (해시 기반, 추론 없음)."""
    return TAG_COLORS[int(hashlib.sha256(text.encode('utf-8')).hexdigest(), 16) % len(TAG_COLORS)] if text else '#C9C5BB'


def _confirm(parent, title, text):
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes


class CardDelegate(QStyledItemDelegate):
    """회차·씬 카드. data = dict(kind, number, title, status, color, lines, memo, current)."""
    def __init__(self, page):
        super().__init__(page); self.page = page

    def sizeHint(self, opt, index):
        gs = opt.widget.gridSize() if getattr(opt, 'widget', None) is not None else QSize()
        if gs.isValid() and not gs.isEmpty(): return gs
        w, h = SIZES[self.page.card_size]; return QSize(w + 12, h + 12)

    def paint(self, p, opt, index):
        d = index.data(DATA)
        if not d: return          # 안내 문구 항목은 CardList.paintEvent가 목록 가운데에 그린다
        pal = self.page.pal
        p.save(); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(opt.rect).adjusted(6, 6, -6, -6)
        sel = bool(opt.state & QStyle.State_Selected)
        border = QColor(pal['primary']) if sel else QColor(pal['text']).lighter(250) if pal['mode'] == 'light' else QColor(pal['text']).darker(250)
        p.setPen(QPen(border, 3 if sel or d.get('current') else 1)); p.setBrush(QColor(pal['surface'])); p.drawRoundedRect(r, 8, 8)
        if d.get('current'):   # 25: 현재 집필 위치 강조
            p.setPen(QPen(QColor(pal['secondary']), 2, Qt.DotLine)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(r.adjusted(3, 3, -3, -3), 6, 6)
        # status colour bar + tag (16)
        p.fillRect(QRectF(r.left(), r.top() + 8, 5, r.height() - 16), QColor(d['color']))
        f = QFont(opt.font); f.setPixelSize(13); f.setBold(True); p.setFont(f); fm = QFontMetrics(f)      # Windows 한글 글꼴은 위아래가 길어 칸 높이를 글꼴 높이에 맞춤(잘림 방지)
        st = d['status']; tw = fm.horizontalAdvance(st) + 16; th = fm.height() + 6
        tag = QRectF(r.right() - tw - 8, r.top() + 8, tw, th)
        p.setPen(Qt.NoPen); p.setBrush(QColor(d['color'])); p.drawRoundedRect(tag, th / 2, th / 2)
        p.setPen(QColor('#3C3B30')); p.drawText(tag, Qt.AlignCenter, st)
        p.setPen(QColor(pal['text']))
        f.setPixelSize(15); p.setFont(f); fm = QFontMetrics(f); title_h = max(th, fm.height() + 6)
        p.drawText(QRectF(r.left() + 14, r.top() + 8, r.width() - tw - 30, title_h), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(f"{d['number']}. {d['title']}", Qt.ElideRight, int(r.width() - tw - 30)))
        y = r.top() + 8 + title_h + 4
        img = d.get('image'); right = r.right()
        if img:     # 12-11 (17): 등록한 참고 이미지만 표시 (숨긴 이미지·미등록이면 영역 없음)
            from ui_charimages import source_pixmap, fitted
            ir = QRectF(r.right() - 66, r.top() + 32, 58, 44)
            p.drawPixmap(ir.toRect(), fitted(source_pixmap(img[1], 'scene:' + img[0]), 58, 44)); right = ir.left() - 4
        # colour tags (place / time / io) for scenes (14, 15)
        x = r.left() + 14; f.setBold(False); f.setPixelSize(12); p.setFont(f); fm = QFontMetrics(f); chip_h = fm.height() + 4
        for t in d.get('tags', []):
            if not t: continue
            w = fm.horizontalAdvance(t) + 12
            if x + w > right - 8: break
            p.setPen(Qt.NoPen); p.setBrush(QColor(tag_color(t))); p.drawRoundedRect(QRectF(x, y, w, chip_h), chip_h / 2, chip_h / 2)
            p.setPen(QColor('#3C3B30')); p.drawText(QRectF(x, y, w, chip_h), Qt.AlignCenter, t); x += w + 4
        if d.get('tags'): y += chip_h + 4
        f.setPixelSize(13); p.setFont(f); fm = QFontMetrics(f); lh = fm.height() + 2
        p.setPen(QColor(pal['text']))
        faces = d.get('faces') or []
        bottom_gap = 34 if faces else (26 if d.get('memo') else 6)
        for line in d.get('lines', []):
            if y + lh > r.bottom() - bottom_gap: break
            lw = (right if y < r.top() + 78 else r.right()) - r.left() - 22
            p.drawText(QRectF(r.left() + 14, y, lw, lh), Qt.AlignLeft | Qt.AlignVCenter, fm.elidedText(line, Qt.ElideRight, int(lw))); y += lh
        if faces:   # 12-11 (12)(13): 등장인물 대표 이미지. 예정 인물은 흐리게 + 점선 테두리
            memo_w = min(150, r.width() * 0.6) + 10 if d.get('memo') else 0
            x = r.left() + 14; fy = r.bottom() - 32
            for cid, actual in faces:
                if x + 22 > r.right() - 8 - memo_w: break
                pm = self.page.app.char_icon(cid, QSize(22, 28)).pixmap(QSize(22, 28))
                p.setOpacity(1.0 if actual else 0.45); p.drawPixmap(int(x), int(fy), pm); p.setOpacity(1.0)
                if not actual: p.setPen(QPen(QColor(pal['text']), 1, Qt.DashLine)); p.setBrush(Qt.NoBrush); p.drawRect(QRectF(x, fy, 22, 28))
                x += 25
        if d.get('memo'):   # 19: 포스트잇 메모
            m = QRectF(r.right() - min(150, r.width() * 0.6) - 6, r.bottom() - 26, min(150, r.width() * 0.6), 20)
            p.setPen(Qt.NoPen); p.setBrush(QColor('#F6E7A6')); p.drawRect(m)
            p.setPen(QColor('#3C3B30')); p.drawText(m.adjusted(4, 0, -4, 0), Qt.AlignLeft | Qt.AlignVCenter, fm.elidedText('메모 ' + d['memo'], Qt.ElideRight, int(m.width() - 8)))
        p.restore()


class CardList(QListWidget):
    """카드 흐름 목록. 끌어서 순서 이동(20) 후 orderChanged로 새 ID 순서를 알린다."""
    orderChanged = Signal(list)

    def __init__(self, page):
        super().__init__(); self.page = page
        self.setItemDelegate(CardDelegate(page)); self.setViewMode(QListView.ListMode); self.setFlow(QListView.LeftToRight)
        self.setWrapping(True); self.setResizeMode(QListView.Adjust); self.setUniformItemSizes(True); self.setSpacing(2)
        self.setDragDropMode(QAbstractItemView.InternalMove); self.setDefaultDropAction(Qt.MoveAction); self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.model().rowsMoved.connect(lambda *_: self.orderChanged.emit(self.ids()))

    def ids(self):
        return [self.item(i).data(Qt.UserRole) for i in range(self.count())]

    def fit_grid(self):
        """카드 폭을 목록 폭에 맞춘다(좁은 칸에서 카드가 잘리거나 가로 스크롤이 생기지 않게)."""
        w, h = SIZES[self.page.card_size]
        avail = self.viewport().width() - 16
        cw = min(w, max(150, avail - 16)) if avail > 0 else w
        gs = QSize(cw + 12, h + 12)
        if gs != self.gridSize(): self.setGridSize(gs)
        # 카드 묶음을 목록 가운데로: 남는 가로 폭의 절반을 왼쪽 여백으로
        lm = getattr(self, '_lm', 0)
        total = self.viewport().width() + lm
        n = max(1, total // gs.width())
        want = max(0, (total - n * gs.width()) // 2)
        if want != lm:
            self._lm = want; self.setViewportMargins(want, 0, 0, 0)

    def resizeEvent(self, e):
        super().resizeEvent(e); self.fit_grid()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.count() == 1 and not self.item(0).data(DATA):      # '씬이 없습니다' 같은 안내는 목록 가운데에
            from PySide6.QtGui import QPainter, QColor
            p = QPainter(self.viewport()); p.setPen(QColor(self.page.pal['text']))
            p.drawText(self.viewport().rect().adjusted(16, 16, -16, -16), Qt.AlignCenter | Qt.TextWordWrap, self.item(0).text()); p.end()


class EpisodesPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.episode = None; self.sel = (None, None); self._loading = False
        s = app.settings
        self.card_size = s.get('card_size'); self.pal = palette()
        lay = QVBoxLayout(self)
        top = QHBoxLayout(); lay.addLayout(top)
        from ui_header import PageTitle; top.addWidget(PageTitle('episodes', '회차·씬 관리'))
        self.summary = QLabel(''); self.summary.setObjectName('Muted'); top.addWidget(self.summary, 1)   # 9: 전체 및 현재 회차
        bar = FlowLayout(); lay.addLayout(bar)        # 12-16: 좁은 창에서는 다음 줄로
        self.search = QLineEdit(); self.search.setPlaceholderText('씬 검색 (제목·장소·요약·메모·태그)'); self.search.textChanged.connect(self.fill_scenes); bar.addWidget(self.search, 2)
        self.filter = QComboBox(); self.filter.addItem('모든 상태', None); [self.filter.addItem(x, x) for x in SCENE_STATES]; self.filter.currentIndexChanged.connect(self.fill_scenes); bar.addWidget(self.filter)
        self.ep_view = QComboBox(); [self.ep_view.addItem(n, k) for k, n in (('cards', '회차: 카드+상세'), ('board', '회차: 진행 보드'), ('list', '회차: 목록'))]
        self.sc_view = QComboBox(); [self.sc_view.addItem(n, k) for k, n in (('story', '씬: 스토리보드'), ('table', '씬: 세로 구성표'), ('list', '씬: 목록'))]
        self.size = QComboBox(); [self.size.addItem(n, k) for k, n in (('small', '카드 소'), ('medium', '카드 중'), ('large', '카드 대'))]
        for cb, key in ((self.ep_view, 'episode_view'), (self.sc_view, 'scene_view'), (self.size, 'card_size')):
            cb.setCurrentIndex(max(0, cb.findData(s.get(key)))); cb.currentIndexChanged.connect(lambda _=0, cb=cb, key=key: self.view_changed(cb, key)); bar.addWidget(cb)
        for text, fn in (('상태 색상…', self.edit_colors), ('휴지통 보기', self.show_trash)):
            b = QPushButton(text); b.clicked.connect(fn); bar.addWidget(b)
        self.fold = QPushButton('상세 접기'); self.fold.clicked.connect(self.toggle_detail); bar.addWidget(self.fold)
        split = QSplitter(); lay.addWidget(split, 1)
        # ---------------- episodes
        epw = QWidget(); el = QVBoxLayout(epw); el.setContentsMargins(0, 0, 0, 0); split.addWidget(epw)
        h = QLabel('회차'); h.setObjectName('Heading'); el.addWidget(h)
        er = QHBoxLayout(); el.addLayout(er)
        self.ep_search = QLineEdit(); self.ep_search.setPlaceholderText('회차 검색 (제목·번호·요약·메모·태그)'); self.ep_search.textChanged.connect(self.refresh); er.addWidget(self.ep_search, 1)
        self.ep_filter = QComboBox(); self.ep_filter.addItem('모든 상태', None); [self.ep_filter.addItem(x, x) for x in EP_STATES]; self.ep_filter.currentIndexChanged.connect(self.refresh); er.addWidget(self.ep_filter)
        self.ep_stack = QStackedWidget(); el.addWidget(self.ep_stack, 1)
        self.ep_cards = CardList(self); self.ep_cards.setFlow(QListView.TopToBottom); self.ep_cards.setWrapping(False)
        self.ep_cards.orderChanged.connect(self.episodes_reordered)
        self.ep_board = QWidget(); self.board_lay = QHBoxLayout(self.ep_board); self.board_lists = {}
        for st in EP_STATES:
            col = QVBoxLayout(); lbl = QLabel(st); lbl.setObjectName('Heading'); col.addWidget(lbl)
            lw = QListWidget(); lw.setMinimumWidth(120); col.addWidget(lw, 1); self.board_lists[st] = lw; self.board_lay.addLayout(col)
            lw.currentItemChanged.connect(lambda cur, _prev: cur and self.select('episode', cur.data(Qt.UserRole)))
        board_scroll = QScrollArea(); board_scroll.setWidget(self.ep_board); board_scroll.setWidgetResizable(True)
        self.ep_table = QTableWidget(0, 7); self.ep_table.setHorizontalHeaderLabels(['번호', '제목', '상태', '씬', '글자 수', '목표 글자 수', '목표 분량(분)'])
        self.ep_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.ep_table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.ep_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        for wdg in (self.ep_cards, board_scroll, self.ep_table): self.ep_stack.addWidget(wdg)
        self.ep_cards.currentItemChanged.connect(lambda cur, _p: cur and self.select('episode', cur.data(Qt.UserRole)))
        self.ep_table.currentCellChanged.connect(lambda r, *_: r >= 0 and self.ep_table.item(r, 0) and self.select('episode', self.ep_table.item(r, 0).data(Qt.UserRole)))
        row = FlowLayout(); el.addLayout(row); row2 = FlowLayout(); el.addLayout(row2)     # 12-16: 좁으면 다음 줄로
        for text, fn in (('회차 추가', self.add_episode), ('▲', lambda: self.shift_episode(-1)), ('▼', lambda: self.shift_episode(1)), ('복제…', self.dup_episode), ('문서 가져오기…', self.import_doc), ('휴지통으로', lambda: self.trash('episode'))):
            b = QPushButton(text); b.clicked.connect(fn); (row if text in ('회차 추가', '▲', '▼') else row2).addWidget(b)
            if text == '회차 추가': b.setToolTip('선택한 회차 바로 뒤에 추가합니다. 선택이 없으면 맨 뒤에 추가합니다.')
            if text == '휴지통으로': b.setObjectName('Danger')
            if text in '▲▼': b.setToolTip('선택 회차 순서 위/아래로 이동')
        # ---------------- scenes
        scw = QWidget(); sl = QVBoxLayout(scw); sl.setContentsMargins(0, 0, 0, 0); split.addWidget(scw)
        self.sc_head = QLabel('씬'); self.sc_head.setObjectName('Heading'); sl.addWidget(self.sc_head)
        self.warn = QLabel(''); self.warn.setObjectName('Muted'); self.warn.setWordWrap(True); sl.addWidget(self.warn)
        self.sc_stack = QStackedWidget(); sl.addWidget(self.sc_stack, 1)
        self.sc_cards = CardList(self); self.sc_cards.orderChanged.connect(self.scenes_reordered)
        self.sc_table = QTableWidget(0, 9); self.sc_table.setHorizontalHeaderLabels(['번호', '씬 제목', '장소', '시간대', '내·외부', '상태', '등장인물(실제/예정)', '글자 수', '요약'])
        self.sc_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive); self.sc_table.horizontalHeader().setStretchLastSection(True)
        self.sc_table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.sc_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.sc_list = QListWidget()
        for x in (self.sc_table, self.sc_list): x.setSelectionMode(QAbstractItemView.ExtendedSelection)   # Ctrl·Shift로 여러 씬 선택 → 일괄 변경
        for wdg in (self.sc_cards, self.sc_table, self.sc_list): self.sc_stack.addWidget(wdg)
        self.sc_cards.currentItemChanged.connect(lambda cur, _p: cur and self.select('scene', cur.data(Qt.UserRole)))
        self.sc_list.currentItemChanged.connect(lambda cur, _p: cur and self.select('scene', cur.data(Qt.UserRole)))
        self.sc_table.currentCellChanged.connect(lambda r, *_: r >= 0 and self.sc_table.item(r, 0) and self.select('scene', self.sc_table.item(r, 0).data(Qt.UserRole)))
        for wdg in (self.sc_cards, self.sc_list): wdg.itemDoubleClicked.connect(lambda it: self.open_in_editor(it.data(Qt.UserRole)))   # 26
        self.sc_table.cellDoubleClicked.connect(lambda r, _c: self.open_in_editor(self.sc_table.item(r, 0).data(Qt.UserRole)))
        row = FlowLayout(); sl.addLayout(row); row2 = FlowLayout(); sl.addLayout(row2)
        for text, fn in (('씬 추가', self.add_scene), ('◀', lambda: self.shift_scene(-1)), ('▶', lambda: self.shift_scene(1)), ('다른 회차로…', self.move_scene_other),
                         ('복제…', self.dup_scene), ('일괄 변경…', self.bulk_scenes), ('휴지통으로', lambda: self.trash('scene')), ('대본 집필로 이동', lambda: self.open_in_editor(self.sel[1] if self.sel[0] == 'scene' else None))):
            b = QPushButton(text); b.clicked.connect(fn); (row if text in ('씬 추가', '◀', '▶', '다른 회차로…') else row2).addWidget(b)
            if text == '휴지통으로': b.setObjectName('Danger')
            if text == '대본 집필로 이동': b.setObjectName('Primary')
            if text == '일괄 변경…': b.setToolTip('목록·세로 구성표 보기에서 Ctrl·Shift로 여러 씬을 고른 뒤 상태·태그를 한 번에 바꿉니다.')
        # ---------------- detail (21)
        self.detail = QScrollArea(); self.detail.setWidgetResizable(True); dw = QWidget(); self.detail.setWidget(dw); split.addWidget(self.detail)
        f = QFormLayout(dw); self.form = f
        f.setRowWrapPolicy(QFormLayout.WrapAllRows); f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)   # 좁은 패널에서도 입력칸이 잘리지 않게 이름을 위에
        self.detail.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.detail.setMinimumWidth(260)
        self.d_head = QLabel('선택 항목 정보'); self.d_head.setObjectName('Heading'); f.addRow(self.d_head)
        self.f_title = QLineEdit(); f.addRow('제목', self.f_title)
        self.f_number = QLineEdit(); self.f_number.setPlaceholderText('비우면 자동 번호'); f.addRow('표시 번호', self.f_number)
        self.f_status = QComboBox(); self.f_status.setEditable(True); f.addRow('진행 상태', self.f_status)
        self.f_place = QLineEdit(); f.addRow('장소', self.f_place)
        self.f_io = QComboBox(); self.f_io.addItems(['', '내부', '외부', '내/외부']); f.addRow('내·외부', self.f_io)
        self.f_time = QComboBox(); self.f_time.setEditable(True); self.f_time.addItems(['', '낮', '밤', '아침', '저녁', '새벽', '오후']); f.addRow('시간대', self.f_time)
        self.f_date = QLineEdit(); self.f_date.setPlaceholderText('작품 속 날짜·시간 (선택)'); f.addRow('작품 날짜', self.f_date)
        self.f_special = QComboBox(); self.f_special.setEditable(True); self.f_special.addItems(SPECIAL); f.addRow('특수 표기', self.f_special)
        self.f_tags = QLineEdit(); self.f_tags.setPlaceholderText('쉼표로 구분'); f.addRow('태그', self.f_tags)
        self.f_target = QSpinBox(); self.f_target.setRange(0, 10_000_000); self.f_target.setSpecialValueText('미정'); f.addRow('목표 글자 수', self.f_target)
        self.f_minutes = QSpinBox(); self.f_minutes.setRange(0, 100_000); self.f_minutes.setSuffix(' 분'); self.f_minutes.setSpecialValueText('미정'); f.addRow('목표 분량', self.f_minutes)
        self.f_planned = QListWidget(); self.f_planned.setMaximumHeight(120); f.addRow('예정 등장인물', self.f_planned)
        self.f_actual = QLabel(''); self.f_actual.setWordWrap(True); f.addRow('실제 등장(원고)', self.f_actual)
        iw = QWidget(); il = QVBoxLayout(iw); il.setContentsMargins(0, 0, 0, 0)
        self.f_imgs = QListWidget(); self.f_imgs.setViewMode(QListView.IconMode); self.f_imgs.setIconSize(QSize(72, 54)); self.f_imgs.setMaximumHeight(110)
        self.f_imgs.setToolTip('체크를 끄면 카드에서 숨깁니다. 두 번 누르면 크게 봅니다.'); self.f_imgs.itemChanged.connect(self._img_hidden); self.f_imgs.itemDoubleClicked.connect(self._img_view)
        il.addWidget(self.f_imgs); ir = QHBoxLayout(); il.addLayout(ir)
        self.img_add = QPushButton('이미지 추가…'); self.img_add.clicked.connect(self.add_scene_image); ir.addWidget(self.img_add)
        self.img_del = QPushButton('삭제'); self.img_del.clicked.connect(self.del_scene_image); ir.addWidget(self.img_del); ir.addStretch()
        f.addRow('씬 참고 이미지', iw)
        self.f_sum = QPlainTextEdit(); self.f_sum.setPlaceholderText('직접 입력하는 요약'); self.f_sum.setFixedHeight(80); f.addRow('요약', self.f_sum)
        self.f_memo = QPlainTextEdit(); self.f_memo.setPlaceholderText('포스트잇 메모'); self.f_memo.setFixedHeight(60); f.addRow('메모', self.f_memo)
        self.f_stats = QLabel(''); self.f_stats.setObjectName('Muted'); self.f_stats.setWordWrap(True); f.addRow(self.f_stats)
        b = QPushButton('정보 적용'); b.setObjectName('Primary'); b.clicked.connect(self.apply); f.addRow(b)
        split.setSizes([280, 640, 300])
        if not s.get('sections_detail'): self.detail.hide(); self.fold.setText('상세 펼치기')
        self.ep_stack.setCurrentIndex(self.ep_view.currentIndex()); self.sc_stack.setCurrentIndex(self.sc_view.currentIndex())

    # ------------------------------------------------------------------ settings (27, 28: 기기별)
    def view_changed(self, cb, key):
        self.app.settings.set(key, cb.currentData()); self.app.settings.save()
        self.card_size = self.app.settings.get('card_size')
        self.ep_stack.setCurrentIndex(self.ep_view.currentIndex()); self.sc_stack.setCurrentIndex(self.sc_view.currentIndex())
        self.refresh()

    def toggle_detail(self):
        v = not self.detail.isVisible(); self.detail.setVisible(v); self.fold.setText('상세 접기' if v else '상세 펼치기')
        self.app.settings.set('sections_detail', v); self.app.settings.save()

    # ------------------------------------------------------------------ fill
    def refresh(self):
        self.pal = palette(self.app.settings.get('theme'), self.app.settings.get('mode'))
        w = self.app.work
        for x in (self.ep_cards, self.ep_table, self.sc_cards, self.sc_table, self.sc_list, *self.board_lists.values()):
            x.blockSignals(True); x.clear() if not isinstance(x, QTableWidget) else x.setRowCount(0); x.blockSignals(False)
        if not w: self.summary.setText('열린 작품 없음'); return
        eps = w.episodes(); colors = w.status_colors()
        if self.episode not in [e['id'] for e in eps]: self.episode = self._current_episode() or (eps[0]['id'] if eps else None)
        nums, ewarn = w.numbering()
        num = {i: n for i, n, *_ in nums}
        target = w.info()['target_episodes']
        cur_ep = self._current_episode()
        cur_no = num.get(cur_ep, '-')
        q = self.ep_search.text(); stf = self.ep_filter.currentData(); ep_filtering = bool(q.strip() or stf)
        shown_ids = set(w.search_episodes(q, stf)) if ep_filtering else None
        self.summary.setText(f"회차 {len(eps)}개 · 목표 {target if target is not None else '미정'} · 현재 집필 {cur_no}회"
                             + (f" · 회차 검색 결과 {len(shown_ids)}개" if ep_filtering else ''))
        mins = self.runtime_minutes()
        row = -1
        for e in eps:
            if ep_filtering and e['id'] not in shown_ids: continue
            row += 1
            st = e['meta'].get('status') or '기획 중'; es = w.episode_stats(e['id'])
            tc = e['meta'].get('target_chars')
            tm = e['meta'].get('target_minutes'); pr = w.episode_target(e['id'], mins.get(e['id']))
            prog = (f" / 목표 {tc:,}자 ({pr['chars_pct']}%)" if tc else '') + (f" · 목표 {tm}분" if tm else '')
            d = {'number': num[e['id']], 'title': e['title'], 'status': st, 'color': colors.get(st, '#C9C5BB'), 'current': e['id'] == cur_ep,
                 'lines': [f"씬 {es['scenes']}개 · 완료 {es['done_scenes']}개", f"{es['chars']:,}자{prog}", e['meta'].get('summary', '')],
                 'memo': e['meta'].get('memo', '')}
            it = QListWidgetItem(); it.setData(Qt.UserRole, e['id']); it.setData(DATA, d); it.setToolTip(e['title']); self.ep_cards.addItem(it)
            if e['id'] == self.episode: self.ep_cards.setCurrentItem(it)
            bi = QListWidgetItem(f"{num[e['id']]}. {e['title']}"); bi.setData(Qt.UserRole, e['id']); self.board_lists.get(st, self.board_lists['기획 중']).addItem(bi)
            self.ep_table.insertRow(row)
            for c, v in enumerate((num[e['id']], e['title'], st, str(es['scenes']), f"{es['chars']:,}", f"{tc:,} ({pr['chars_pct']}%)" if tc else '미정',
                                   (f"{tm} ({pr['minutes_pct']}%)" if pr['minutes_pct'] is not None else f"{tm} (예상 미산정)") if tm else '미정')):
                ti = QTableWidgetItem(v); ti.setData(Qt.UserRole, e['id']); self.ep_table.setItem(row, c, ti)
        self.ep_cards.fit_grid(); self.sc_cards.fit_grid()
        self.ep_cards.setDragDropMode(QAbstractItemView.NoDragDrop if ep_filtering else QAbstractItemView.InternalMove)   # 검색 중에는 순서 이동 제한
        if not eps:
            it = QListWidgetItem('회차가 없습니다. "회차 추가"를 눌러 시작하세요.'); it.setFlags(Qt.NoItemFlags); self.ep_cards.addItem(it)
        elif ep_filtering and not shown_ids:
            it = QListWidgetItem('검색 결과가 없습니다.'); it.setFlags(Qt.NoItemFlags); self.ep_cards.addItem(it)
        self.fill_scenes()

    def runtime_minutes(self):
        """예상 러닝타임(분)을 회차 ID별로. 분당 글자 수를 정하지 않았으면 빈 사전(미산정)."""
        from writeaid import runtime, runtime_config
        if not runtime_config(self.app.work)['cpm']: return {}
        rows, _total = runtime(self.app.work)
        return {r['episode']: r['minutes'] for r in rows if r['minutes'] is not None}

    def progress_text(self, episode):
        w = self.app.work; pr = w.episode_target(episode, self.runtime_minutes().get(episode))
        a = f"목표 글자 수 대비 {pr['chars_pct']}% ({pr['chars']:,} / {pr['target_chars']:,}자)" if pr['target_chars'] else '목표 글자 수 미정'
        if not pr['target_minutes']: b = '목표 분량 미정'
        elif pr['minutes'] is None: b = f"목표 분량 {pr['target_minutes']}분 · 예상 시간 미산정 (분석 → 예상 러닝타임에서 기준을 정하면 비교합니다)"
        else: b = f"목표 분량 대비 {pr['minutes_pct']}% (예상 {pr['minutes']}분 / {pr['target_minutes']}분)"
        return a + '\n' + b

    def _current_episode(self):
        sc = getattr(self.app.editor, 'scene', None); w = self.app.work
        if not sc or not w: return None
        r = w.db.execute('SELECT episode_id FROM scene WHERE id=?', (sc,)).fetchone(); return r[0] if r else None

    def fill_scenes(self, *_):
        w = self.app.work
        for x in (self.sc_cards, self.sc_list): x.blockSignals(True); x.clear(); x.blockSignals(False)
        self.sc_table.blockSignals(True); self.sc_table.setRowCount(0); self.sc_table.blockSignals(False)
        if not w or not self.episode: self.sc_head.setText('씬'); self.warn.setText(''); return
        title = next((e['title'] for e in w.episodes() if e['id'] == self.episode), '')
        q = self.search.text(); stf = self.filter.currentData(); filtering = bool(q or stf)
        match = set(w.search_sections(q, status=stf)) if filtering else None
        nums, warn = w.numbering(self.episode); num = {i: n for i, n, *_ in nums}
        colors = w.status_colors(); names = {c['id']: c['name'] for c in w.characters(include_deleted=True)}
        alive = {c['id'] for c in w.characters()}; covers = w.scene_cover_map()
        cur = getattr(self.app.editor, 'scene', None)
        shown = 0
        for s in w.scenes(self.episode):
            if filtering and s['id'] not in match: continue
            m = s['meta']; st = m.get('status') or '미작성'; ss = w.scene_stats(s['id'])
            actual = [names.get(c, '?') for c in ss['actual']]; planned = [names.get(c, '?') for c in m.get('planned', []) if c not in ss['actual']]
            people = ', '.join(actual) + (f" (예정: {', '.join(planned)})" if planned else '')
            d = {'number': num[s['id']], 'title': s['heading'], 'status': st, 'color': colors.get(st, '#C9C5BB'), 'current': s['id'] == cur,
                 'tags': [m.get('place', ''), m.get('time', ''), m.get('io', ''), m.get('special', '')],
                 'lines': [f"{ss['chars']:,}자 · 대사 {ss['dialogues']}", people or '등장인물 없음', m.get('summary', '')], 'memo': m.get('memo', ''),
                 'image': covers.get(s['id']),
                 'faces': [(c, True) for c in ss['actual'] if c in alive] + [(c, False) for c in m.get('planned', []) if c not in ss['actual'] and c in alive]}
            it = QListWidgetItem(); it.setData(Qt.UserRole, s['id']); it.setData(DATA, d); it.setToolTip(s['heading']); self.sc_cards.addItem(it)
            li = QListWidgetItem(f"{num[s['id']]}. {s['heading']}   [{st}]  {ss['chars']:,}자"); li.setData(Qt.UserRole, s['id']); self.sc_list.addItem(li)
            r = self.sc_table.rowCount(); self.sc_table.insertRow(r)
            for c, v in enumerate((num[s['id']], s['heading'], m.get('place', ''), m.get('time', ''), m.get('io', ''), st, people, f"{ss['chars']:,}", m.get('summary', ''))):
                ti = QTableWidgetItem(v); ti.setData(Qt.UserRole, s['id']); self.sc_table.setItem(r, c, ti)
            ti = self.sc_table.item(r, 5); ti.setBackground(QBrush(QColor(d['color']))); ti.setForeground(QBrush(QColor('#3C3B30')))
            if self.sel == ('scene', s['id']): self.sc_cards.setCurrentItem(it)
            shown += 1
        # 검색·필터 중에는 순서 변경 제한 (2-4 정책과 같은 원칙)
        self.sc_cards.setDragDropMode(QAbstractItemView.NoDragDrop if filtering else QAbstractItemView.InternalMove)
        self.sc_head.setText(f"씬 · {title} ({shown}개{' · 검색 결과' if filtering else ''})")
        msgs = []
        for k, n, ids in warn:
            msgs.append(f"번호 {n} 중복" if k == 'duplicate' else f"빠진 번호 {n}")
        self.warn.setText(('번호 안내: ' + ' · '.join(msgs)) if msgs else '')
        if not shown:
            it = QListWidgetItem('씬이 없습니다.' if not filtering else '검색 결과가 없습니다.'); it.setFlags(Qt.NoItemFlags); self.sc_cards.addItem(it)

    # ------------------------------------------------------------------ selection / detail
    def select(self, kind, id):
        if self._loading or not id: return
        w = self.app.work; self.sel = (kind, id)
        if kind == 'episode' and id != self.episode:
            self.episode = id; self.fill_scenes()
        self._loading = True
        try:
            scene = kind == 'scene'
            for wd in (self.f_place, self.f_io, self.f_time, self.f_date, self.f_special, self.f_planned, self.f_imgs, self.img_add, self.img_del): wd.setEnabled(scene)
            self.fill_scene_images(id if scene else None)
            self.f_target.setEnabled(not scene); self.f_minutes.setEnabled(not scene); self.f_minutes.setValue(0)
            self.f_status.clear(); self.f_status.addItems(SCENE_STATES if scene else EP_STATES)
            if scene:
                s = w.db.execute('SELECT heading FROM scene WHERE id=?', (id,)).fetchone()[0]; m = w.scene_meta(id); ss = w.scene_stats(id)
                self.d_head.setText('씬 정보'); self.f_title.setText(s)
                self.f_status.setCurrentText(m.get('status') or '미작성')
                self.f_place.setText(m.get('place', '')); self.f_io.setCurrentText(m.get('io', '')); self.f_time.setCurrentText(m.get('time', ''))
                self.f_date.setText(m.get('story_date', '')); self.f_special.setCurrentText(m.get('special', ''))
                places = sorted({x['meta'].get('place') for e in w.episodes() for x in w.scenes(e['id']) if x['meta'].get('place')})
                self.f_place.setCompleter(QCompleter(places, self.f_place))   # 장소 자동완성 (작품 내부만)
                self.f_planned.clear()
                for c in w.characters():
                    it = QListWidgetItem(c['name']); it.setData(Qt.UserRole, c['id']); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                    it.setCheckState(Qt.Checked if c['id'] in m.get('planned', []) else Qt.Unchecked); self.f_planned.addItem(it)
                names = {c['id']: c['name'] for c in w.characters(include_deleted=True)}
                self.f_actual.setText(', '.join(names.get(c, '?') for c in ss['actual']) or '없음')
                self.f_stats.setText(f"글자 수 {ss['chars']:,} (공백 제외 {ss['nonspace']:,}) · 대사 {ss['dialogues']} · 블록 {ss['blocks']}\n예상 시간은 계산 기준이 확정되지 않아 표시하지 않습니다.")
            else:
                e = next(x for x in w.episodes() if x['id'] == id); m = e['meta']; es = w.episode_stats(id)
                for x in (self.f_place, self.f_date): x.clear()
                for x in (self.f_io, self.f_time, self.f_special): x.setCurrentText('')
                self.d_head.setText('회차 정보'); self.f_title.setText(e['title']); self.f_status.setCurrentText(m.get('status') or '기획 중')
                self.f_target.setValue(m.get('target_chars') or 0); self.f_minutes.setValue(m.get('target_minutes') or 0); self.f_planned.clear(); self.f_actual.setText(f"{len(es['actual'])}명")
                self.f_stats.setText(f"씬 {es['scenes']}개 · 완료 {es['done_scenes']}개 · 글자 수 {es['chars']:,} · 대사 {es['dialogues']}\n{self.progress_text(id)}\n완료 여부는 작가가 직접 지정합니다 (글자 수로 자동 판정하지 않음).")
            m = w.scene_meta(id) if scene else next(x['meta'] for x in w.episodes() if x['id'] == id)
            self.f_number.setText(m.get('number', '')); self.f_tags.setText(', '.join(m.get('tags', [])))
            self.f_sum.setPlainText(m.get('summary', '')); self.f_memo.setPlainText(m.get('memo', ''))
        finally:
            self._loading = False

    # ------------------------------------------------------------------ 씬 참고 이미지 (17)
    def fill_scene_images(self, scene):
        from ui_charimages import source_pixmap, fitted
        from PySide6.QtGui import QIcon
        self.f_imgs.blockSignals(True); self.f_imgs.clear()
        if scene and self.app.work:
            for x in self.app.work.scene_images(scene, with_png=True):
                it = QListWidgetItem(QIcon(fitted(source_pixmap(x['png'], 'scene:' + x['sha256']), 72, 54)), x['title'] or '이미지')
                it.setData(Qt.UserRole, x['id']); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Unchecked if x['hidden'] else Qt.Checked)
                self.f_imgs.addItem(it)
        self.f_imgs.blockSignals(False)

    def add_scene_image(self):
        from ui_charimages import pick_image, REF_LONG_SIDE
        kind, id = self.sel; w = self.app.work
        if kind != 'scene' or not w: return
        data = pick_image(self, REF_LONG_SIDE)
        if not data: return
        try: w.add_scene_image(id, data)
        except ValueError: QMessageBox.warning(self, '씬 참고 이미지', '한 씬에 10장, 한 작품에 400장까지 등록할 수 있습니다.'); return
        self.app.changed(); self.fill_scene_images(id); self.fill_scenes()

    def del_scene_image(self):
        it = self.f_imgs.currentItem(); kind, id = self.sel
        if not it or kind != 'scene' or not _confirm(self, '씬 참고 이미지 삭제', '이 이미지를 작품에서 지웁니다. 원본 파일은 그대로입니다.'): return
        self.app.work.delete_scene_image(it.data(Qt.UserRole), confirmed=True); self.app.changed(); self.fill_scene_images(id); self.fill_scenes()

    def _img_hidden(self, it):
        self.app.work.set_scene_image(it.data(Qt.UserRole), hidden=it.checkState() != Qt.Checked); self.app.changed(); self.fill_scenes()

    def _img_view(self, it):
        from ui_charimages import ImageViewer
        ImageViewer(self.app.work.scene_image_png(it.data(Qt.UserRole)), it.text(), self).exec()

    def apply(self):
        kind, id = self.sel; w = self.app.work
        if not kind or not w: return
        tags = [x.strip() for x in self.f_tags.text().split(',') if x.strip()]
        base = {'number': self.f_number.text().strip(), 'status': self.f_status.currentText().strip(), 'summary': self.f_sum.toPlainText(), 'memo': self.f_memo.toPlainText(), 'tags': tags}
        try:
            if kind == 'scene':
                planned = [self.f_planned.item(i).data(Qt.UserRole) for i in range(self.f_planned.count()) if self.f_planned.item(i).checkState() == Qt.Checked]
                w.update_scene_info(id, self.f_title.text(), dict(base, place=self.f_place.text(), io=self.f_io.currentText(), time=self.f_time.currentText(),
                                                                    story_date=self.f_date.text(), special=self.f_special.currentText(), planned=planned))
            else:
                w.update_episode(id, self.f_title.text(), dict(base, target_chars=self.f_target.value() or None, target_minutes=self.f_minutes.value() or None))
        except ValueError as e:
            QMessageBox.warning(self, '적용 실패', f'입력값을 확인해 주세요. 제목은 비울 수 없고, 표시 번호는 글자·숫자 12자 이내입니다. ({e})'); return
        self.app.changed(); self.refresh()

    # ------------------------------------------------------------------ actions
    def episodes_reordered(self, ids):
        self.app.work.reorder_episodes([i for i in ids if i]); self.app.changed(); self.refresh()

    def scenes_reordered(self, ids):
        self.app.work.reorder_scenes(self.episode, [i for i in ids if i]); self.app.changed(); self.refresh()

    def shift_episode(self, d):
        w = self.app.work
        if not w or self.sel[0] != 'episode': return
        ids = [e['id'] for e in w.episodes()]; i = ids.index(self.sel[1]); j = i + d
        if 0 <= j < len(ids): ids[i], ids[j] = ids[j], ids[i]; self.episodes_reordered(ids)

    def shift_scene(self, d):
        w = self.app.work
        if not w or self.sel[0] != 'scene' or self.search.text() or self.filter.currentData(): return
        ids = [s['id'] for s in w.scenes(self.episode)]
        if self.sel[1] not in ids: return
        i = ids.index(self.sel[1]); j = i + d
        if 0 <= j < len(ids): ids[i], ids[j] = ids[j], ids[i]; self.scenes_reordered(ids)

    def add_episode(self):
        w = self.app.work
        if not w: return
        after = self.sel[1] if self.sel[0] == 'episode' else None
        ids = [x['id'] for x in w.episodes()]
        title = f'{len(ids) + 1}회' if after not in ids or after == ids[-1] else '새 회차'
        e = w.insert_episode(title, after if after in ids else None)
        self.episode = e; self.sel = ('episode', e); self.app.changed(); self.refresh(); self.select('episode', e)

    def import_doc(self):
        """TXT·DOCX 가져오기: 미리보기 확인 후 지금 작품 뒤에 새 회차·씬으로 추가."""
        from ui_docimport import DocImportDialog
        if not self.app.work: return False
        dlg = DocImportDialog(self.app, self)
        if dlg.exec() != QDialog.Accepted: return False
        new = getattr(dlg, 'new', [])
        if new: self.episode = new[0]; self.sel = ('episode', new[0])
        self.refresh(); self.app.toast(f'회차 {len(new)}개를 가져왔습니다 (원본 파일은 그대로)'); return True

    def add_scene(self):
        w = self.app.work
        if not w: return
        if not self.episode:
            QMessageBox.information(self, '씬 추가', '먼저 회차를 추가해 주세요.'); return
        ids = [s['id'] for s in w.scenes(self.episode)]
        new = w.add_scene(self.episode, f'S#{len(ids) + 1}.')
        if self.sel[0] == 'scene' and self.sel[1] in ids:   # 선택 위치 뒤에 삽입
            ids.insert(ids.index(self.sel[1]) + 1, new); w.reorder_scenes(self.episode, ids)
        self.sel = ('scene', new); self.app.changed(); self.refresh(); self.select('scene', new)

    def move_scene_other(self):
        w = self.app.work
        if not w or self.sel[0] != 'scene': return
        eps = [e for e in w.episodes() if e['id'] != self.episode]
        if not eps: QMessageBox.information(self, '다른 회차로 이동', '옮길 수 있는 다른 회차가 없습니다.'); return
        name, ok = QInputDialog.getItem(self, '다른 회차로 이동', '옮길 회차', [e['title'] for e in eps], 0, False)
        if not ok: return
        target = eps[[e['title'] for e in eps].index(name)]['id']; st = w.scene_stats(self.sel[1])
        if not _confirm(self, '다른 회차로 이동', f"씬을 '{name}' 끝으로 옮깁니다. 원고 {st['blocks']}블록({st['chars']:,}자)과 인물 연결은 그대로 유지되고, 두 회차의 번호·통계가 다시 계산됩니다."): return
        self.app.editor_flush(); w.move_scene_to(self.sel[1], target, confirmed=True); self.episode = target; self.app.changed(); self.refresh()

    def dup_scene(self):
        w = self.app.work
        if not w or self.sel[0] != 'scene': return
        d = QDialog(self); d.setWindowTitle('씬 복제'); l = QVBoxLayout(d)
        body = QCheckBox('원고 포함'); info = QCheckBox('장소·시간·요약 등 정보 포함'); planned = QCheckBox('예정 등장인물 포함')
        for c in (body, info, planned): c.setChecked(True); l.addWidget(c)
        l.addWidget(QLabel('새 씬 ID로 만들고 원본은 그대로 둡니다. 실제 등장인물은 복제된 원고에서 다시 집계합니다.'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); l.addWidget(bb)
        if d.exec() != QDialog.Accepted: return
        self.app.editor_flush(); new = w.duplicate_scene_into(self.sel[1], body=body.isChecked(), info=info.isChecked(), planned=planned.isChecked())
        self.sel = ('scene', new); self.app.changed(); self.refresh()

    def dup_episode(self):
        w = self.app.work
        if not w or self.sel[0] != 'episode': return
        d = QDialog(self); d.setWindowTitle('회차 복제'); l = QVBoxLayout(d)
        body = QCheckBox('원고 포함'); info = QCheckBox('요약·메모·태그·상태·목표, 씬 정보·예정 등장인물 포함')
        for c in (body, info): c.setChecked(True); l.addWidget(c)
        l.addWidget(QLabel('선택한 회차와 그 안의 씬을 새 ID로 복제해 바로 뒤에 놓습니다. 씬 제목은 항상 복제하고, 원본은 그대로 둡니다.'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); l.addWidget(bb)
        if d.exec() != QDialog.Accepted: return
        self.app.editor_flush(); new = w.duplicate_episode(self.sel[1], body=body.isChecked(), info=info.isChecked())
        self.episode = new; self.sel = ('episode', new); self.app.changed(); self.refresh()

    def selected_scenes(self):
        """지금 보기에서 고른 씬들(목록·세로 구성표는 여러 개, 카드는 하나)."""
        v = self.sc_stack.currentWidget()
        if v is self.sc_table: ids = [self.sc_table.item(r.row(), 0).data(Qt.UserRole) for r in self.sc_table.selectionModel().selectedRows()]
        elif v is self.sc_list: ids = [it.data(Qt.UserRole) for it in self.sc_list.selectedItems()]
        else: ids = []
        if not ids and self.sel[0] == 'scene': ids = [self.sel[1]]
        return [i for i in dict.fromkeys(ids) if i]

    def bulk_scenes(self):
        w = self.app.work; ids = self.selected_scenes() if w else []
        if not ids: QMessageBox.information(self, '씬 일괄 변경', '바꿀 씬을 먼저 고르세요. 목록·세로 구성표 보기에서 Ctrl·Shift로 여러 개를 고를 수 있습니다.'); return
        d = QDialog(self); d.setWindowTitle('씬 일괄 변경'); f = QFormLayout(d)
        f.addRow(QLabel(f'고른 씬 {len(ids)}개의 상태·태그를 바꿉니다. 원고와 다른 정보는 그대로입니다.'))
        st = QComboBox(); st.addItem('바꾸지 않음', None); [st.addItem(x, x) for x in SCENE_STATES]; f.addRow('진행 상태', st)
        add = QLineEdit(); add.setPlaceholderText('쉼표로 구분'); f.addRow('태그 더하기', add)
        rem = QLineEdit(); rem.setPlaceholderText('쉼표로 구분'); f.addRow('태그 빼기', rem)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); f.addRow(bb)
        d.st, d.add, d.rem = st, add, rem; self._bulk_dialog = d
        if d.exec() != QDialog.Accepted: return
        split = lambda t: [x.strip() for x in t.split(',') if x.strip()]
        n = w.bulk_scene_meta(ids, status=st.currentData(), add_tags=split(add.text()), remove_tags=split(rem.text()))
        self.app.changed(); self.refresh(); self.app.toast(f'씬 {n}개를 바꿨습니다' if n else '바뀐 씬이 없습니다')

    def trash(self, kind):
        w = self.app.work
        if not w or self.sel[0] != kind: return
        imp = w.trash_impact(kind, self.sel[1]); what = '회차' if kind == 'episode' else '씬'
        text = (f"선택한 {what}을(를) 휴지통으로 옮깁니다.\n포함: 씬 {imp['scenes']}개 · 원고 {imp['blocks']}블록 · {imp['chars']:,}자\n"
                "원고는 삭제되지 않으며 휴지통에서 복원할 수 있습니다. 자동 영구 삭제는 꺼져 있습니다.")
        if not _confirm(self, f'{what} 휴지통 이동', text): return
        self.app.editor_flush(); w.trash_section(kind, self.sel[1], confirmed=True)
        if kind == 'scene' and self.app.editor.scene == self.sel[1]: self.app.editor.load_scene(None)
        if kind == 'episode' and self.app.editor.scene and self._current_episode() is None: self.app.editor.load_scene(None)
        self.sel = (None, None); self.app.changed(); self.refresh()

    def show_trash(self):
        w = self.app.work
        if not w: return
        items = w.trashed_sections()
        d = QDialog(self); d.setWindowTitle('회차·씬 휴지통'); l = QVBoxLayout(d)
        lst = QListWidget(); l.addWidget(lst)
        for x in items:
            x = dict(x, name=x.get('name') or x['title']); it = QListWidgetItem(('회차  ' if x['kind'] == 'episode' else '씬  ') + x['title']); it.setData(Qt.UserRole, x); lst.addItem(it)
        if not items: l.addWidget(QLabel('휴지통이 비어 있습니다.'))
        note = QLabel('자동으로 영구 삭제되지 않습니다. 복원한 씬이 휴지통에 있는 회차에 속해 있으면 그 회차도 복원해야 보입니다. "영구 삭제…"는 작가가 제목을 직접 입력해야만 실행됩니다.')
        note.setWordWrap(True); l.addWidget(note)
        bb = QDialogButtonBox(); rb = bb.addButton('선택 복원', QDialogButtonBox.AcceptRole); pb = bb.addButton('영구 삭제…', QDialogButtonBox.ActionRole)
        pb.setObjectName('Danger'); bb.addButton('닫기', QDialogButtonBox.RejectRole); l.addWidget(bb)
        bb.rejected.connect(d.reject)
        def restore():
            it = lst.currentItem()
            if not it: return
            x = it.data(Qt.UserRole); w.restore_section(x['kind'], x['id']); lst.takeItem(lst.row(it)); self.app.changed(); self.refresh()
        rb.clicked.connect(restore)
        def purge():
            it = lst.currentItem()
            if not it: QMessageBox.information(d, '영구 삭제', '먼저 휴지통의 항목을 하나 고르세요.'); return
            x = it.data(Qt.UserRole); kind = x['kind']; what = '회차' if kind == 'episode' else '씬'
            name = x['name']; imp = w.purge_impact(kind, x['id'])
            typed, ok = QInputDialog.getText(d, f'{what} 영구 삭제', f"되돌릴 수 없습니다.\n지워지는 내용: 씬 {imp['scenes']}개 · 원고 {imp['blocks']}블록 · {imp['chars']:,}자 (이미지·북마크·수정 표시 포함)\n"
                f"이 {what}를 가리키던 기획 자료·할 일의 연결 {imp['links']}개는 끊기고 자료 자체는 남습니다.\n작가가 저장해 둔 '원고 버전'에는 지운 원고가 그대로 남아 있습니다.\n"
                f"삭제 전에 작품 백업을 따로 만듭니다.\n확인하려면 {what} 제목 '{name}'을 그대로 입력하세요.")
            if not ok: return
            if typed != name: QMessageBox.warning(d, '영구 삭제', '제목이 맞지 않아 삭제하지 않았습니다.'); return
            if not self.app.flush_all(ask=False): QMessageBox.warning(d, '영구 삭제', '먼저 저장하지 못해 삭제하지 않았습니다.'); return
            try:
                with self.app.store.write_guard(w.id): self.app.store.manual_backup(w.id)
            except Exception: QMessageBox.warning(d, '영구 삭제', '사전 백업을 만들지 못해 삭제하지 않았습니다.'); return
            try: n = w.purge_section(kind, x['id'], typed, confirmed=True)
            except ValueError: QMessageBox.warning(d, '영구 삭제', '삭제하지 못했습니다. 작품은 바뀌지 않았습니다.'); return
            lst.takeItem(lst.row(it)); self.app.changed(); self.refresh(); self.app.toast(f"{what} 영구 삭제 · 씬 {n['scenes']}개, 원고 {n['blocks']}블록")
        pb.clicked.connect(purge); self._trash_dialog = (d, lst, purge)
        d.resize(520, 420); d.exec()

    def edit_colors(self):
        """진행 상태 색상: 기본 제공 + 사용자 변경 (12-11). 작품 데이터에 저장."""
        w = self.app.work
        if not w: return
        d = QDialog(self); d.setWindowTitle('진행 상태 색상'); g = QGridLayout(d); btns = {}
        def paint(b, st): b.setStyleSheet(f"background:{w.status_colors()[st]}; color:#3C3B30;")
        for i, st in enumerate(list(EP_STATES) + [x for x in SCENE_STATES if x not in EP_STATES]):
            g.addWidget(QLabel(st), i, 0); b = QPushButton(w.status_colors()[st]); paint(b, st); g.addWidget(b, i, 1); btns[st] = b
            def pick(_=False, st=st, b=b):
                c = QColorDialog.getColor(QColor(w.status_colors()[st]), d, st)
                if c.isValid(): w.set_status_color(st, c.name().upper()); b.setText(c.name().upper()); paint(b, st); self.app.changed()
            b.clicked.connect(pick)
        reset = QPushButton('기본 색상으로'); g.addWidget(reset, len(btns), 0)
        def do_reset():
            w.reset_status_colors(); self.app.changed()
            for st, b in btns.items(): b.setText(w.status_colors()[st]); paint(b, st)
        reset.clicked.connect(do_reset)
        close = QPushButton('닫기'); close.clicked.connect(d.accept); g.addWidget(close, len(btns), 1)
        d.exec(); self.refresh()

    def open_in_editor(self, scene):
        if not scene: return
        self.app.open_scene(scene)
