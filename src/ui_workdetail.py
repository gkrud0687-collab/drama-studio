"""v2.0 작품 상세 화면: 책장에서 작품을 두 번 누르면 들어오는 화면.

* 표지 208×312, 제목 마루부리 32/600, 소개 14/400, '정보 수정' 단추, 탭, 아래 집필 현황 카드.
* 보여 주는 값은 모두 작품 목록의 기존 정보(search_index 행)뿐이다. 예시 데이터·새 기능은 없다.
* 원고 본문은 보이지 않는다(홈 화면과 같은 원칙). 시놉시스·메모 탭은 기존에 작품별 저장 칸이 없어 만들지 않았다."""
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton, QTabWidget, QProgressBar, QFrame, QScrollArea)

import progress as _progress
from ui_shelf import render_book

COVER = QSize(208, 312)


def info_rows(r, work_pos=None):
    """기본 정보 탭 행 [(이름, 값)] — 값이 없는 행은 '미정'. 기존 홈 화면과 같은 출처."""
    sr, num = r.get('search', {}) or {}, r.get('num', {}) or {}
    tags = sr.get('tags') or []
    target = num.get('target_episodes')
    rows = [('작품 유형', r.get('type') or '미정'), ('장르', r.get('genre') or '장르 미정'), ('서브 장르', ', '.join(sr.get('subgenres') or []) or '없음'),
            ('진행 상태', r.get('status') or '미정'), ('기획 회차', f"{target}회" if target is not None else '미정'), ('작성 회차', f"{num.get('episodes', 0)}회"),
            ('목표 완료', sr.get('target_date') or '미정'), ('작가', sr.get('author') or '미정'), ('키워드', ('#' + ' #'.join(tags)) if tags else '없음'),
            ('등장인물', f"{r.get('characters', 0)}명"), ('글자 수', f"{num.get('chars', 0):,}자"),
            ('생성일', (r.get('created') or '')[:10] or '-'), ('최근 수정(UTC)', (r.get('modified') or '')[:16].replace('T', ' ') or '-')]
    n = (work_pos or {}).get('ep_no')
    if n: rows.append(('현재 회차', f'{n}회'))
    return rows


def _pill(text, primary=False):
    b = QLabel(text); b.setObjectName('DetailPill'); b.setProperty('primary', bool(primary)); b.setAlignment(Qt.AlignCenter); return b


class WorkDetailView(QWidget):
    back = Signal()
    openWork = Signal(str)
    editInfo = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent); self.wid = None
        root = QVBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(16)
        top = QHBoxLayout(); root.addLayout(top)
        self.back_btn = QPushButton('← 나의 작품'); self.back_btn.setToolTip('책장으로 돌아갑니다'); self.back_btn.clicked.connect(self.back); top.addWidget(self.back_btn); top.addStretch(1)
        self.open_btn = QPushButton('집필 열기'); self.open_btn.setObjectName('Primary'); self.open_btn.clicked.connect(lambda: self.wid and self.openWork.emit(self.wid)); top.addWidget(self.open_btn)
        head = QHBoxLayout(); head.setSpacing(32); root.addLayout(head); self.head = head
        self.shelf_lbl = QLabel(self); self.shelf_lbl.hide(); self.shelf_lbl.setAttribute(Qt.WA_TransparentForMouseEvents); self._stage = False   # 그림 배경일 때 표지 아래 벽 선반
        self.cover = QLabel(); self.cover.setFixedSize(COVER); head.addWidget(self.cover, 0, Qt.AlignTop)
        col = QVBoxLayout(); col.setSpacing(12); head.addLayout(col, 1)
        trow = QHBoxLayout(); col.addLayout(trow)
        self.title = QLabel(''); self.title.setObjectName('DetailTitle'); self.title.setWordWrap(True); trow.addWidget(self.title, 1)
        self.edit_btn = QPushButton('정보 수정'); self.edit_btn.clicked.connect(lambda: self.wid and self.editInfo.emit(self.wid)); trow.addWidget(self.edit_btn, 0, Qt.AlignTop)
        self.pills = QHBoxLayout(); self.pills.setSpacing(8); col.addLayout(self.pills)
        self.intro = QLabel(''); self.intro.setWordWrap(True); self.intro.setTextFormat(Qt.PlainText); col.addWidget(self.intro); col.addStretch(1)
        self.tabs = QTabWidget(); self.tabs.setObjectName('DetailTabs'); root.addWidget(self.tabs)
        self.info_page = QWidget(); self.info_grid = QGridLayout(self.info_page); self.info_grid.setContentsMargins(16, 12, 16, 12); self.info_grid.setHorizontalSpacing(24); self.info_grid.setVerticalSpacing(8)
        self.tabs.addTab(self.info_page, '기본 정보')
        self.status_page = QLabel(''); self.status_page.setWordWrap(True); self.status_page.setAlignment(Qt.AlignTop); self.status_page.setTextFormat(Qt.PlainText); self.status_page.setContentsMargins(16, 12, 16, 12); self.tabs.addTab(self.status_page, '집필 현황')
        self.intro_page = QLabel(''); self.intro_page.setWordWrap(True); self.intro_page.setAlignment(Qt.AlignTop); self.intro_page.setTextFormat(Qt.PlainText); self.intro_page.setContentsMargins(16, 12, 16, 12); self.tabs.addTab(self.intro_page, '작품 소개')
        card = QFrame(); card.setObjectName('Panel'); card.setProperty('card', True); self.card = card; cl = QVBoxLayout(card); cl.setContentsMargins(16, 16, 16, 16); root.addWidget(card)
        hl = QHBoxLayout(); cl.addLayout(hl); h = QLabel('집필 현황'); h.setObjectName('Heading'); hl.addWidget(h, 1); self.count = QLabel(''); self.count.setObjectName('Muted'); hl.addWidget(self.count)
        self.bar = QProgressBar(); self.bar.setRange(0, 100); self.bar.setFixedHeight(14); self.bar.setTextVisible(False); cl.addWidget(self.bar)
        self.basis = QLabel(''); self.basis.setObjectName('Muted'); self.basis.setWordWrap(True); cl.addWidget(self.basis)
        root.addStretch(1)

    def show_work(self, r, mode='light', family='', rows=None, prog_lines=''):
        """r: 홈 작품 목록 행(표시용으로 이미 가림 처리된 것). 값은 모두 기존 정보."""
        self.wid = r['id']
        self._last = (r, mode, family); pm, _ = render_book(r, mode, COVER, family, self._stage); self.cover.setPixmap(pm)
        self.title.setText(r.get('title') or '제목 미정')
        while self.pills.count():
            it = self.pills.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        for i, t in enumerate([r.get('type'), r.get('genre'), r.get('status')]):
            if t: self.pills.addWidget(_pill(t, i == 2))
        self.pills.addStretch(1)
        intro = (r.get('introduction') or '').strip(); self.intro.setText(intro[:300] if intro else '작품 소개 없음'); self.intro_page.setText(intro or '작품 소개 없음')
        while self.info_grid.count():
            it = self.info_grid.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        cols = 2; rows = rows or []; per = -(-len(rows) // cols) if rows else 0
        for i, (k, v) in enumerate(rows):
            c, rr = divmod(i, per) if per else (0, 0)
            a = QLabel(k); a.setObjectName('FieldName'); b = QLabel(v); b.setWordWrap(True); b.setTextFormat(Qt.PlainText)
            self.info_grid.addWidget(a, rr, c * 2); self.info_grid.addWidget(b, rr, c * 2 + 1)
        self.info_grid.setColumnStretch(1, 1); self.info_grid.setColumnStretch(3, 1)
        pr = r.get('prog', {}) or {}; pct = pr.get('percent')
        self.bar.setValue(int(pct) if isinstance(pct, (int, float)) else 0)
        self.count.setText(_progress.fmt_percent(pct)); self.basis.setText(f"기준: {pr.get('basis', '-')}")
        self.status_page.setText(prog_lines or '진행 정보 없음')

    # ---------------------------------------------------------------- 그림 배경(작가 결정 2026-12-08)
    def set_stage(self, on):
        """작품 정보 화면 그림 배경: 표지를 벽 선반 위에 세우고 옅은 그림자. 끄면 예전 평면 화면."""
        on = bool(on)
        if on == self._stage: return
        self._stage = on
        if on:
            import ui_stage
            pm, left, _ = ui_stage.wall_shelf_pixmap(COVER.width(), COVER.height(), self.devicePixelRatioF())
            if pm is None: self._stage = False; return
            self._shelf_left = left; self.shelf_lbl.setPixmap(pm); self.shelf_lbl.resize(pm.size() / pm.devicePixelRatio())
            self.head.setContentsMargins(left, 8, 0, 0); self.shelf_lbl.show(); self.shelf_lbl.stackUnder(self.cover)
        else:
            self.head.setContentsMargins(0, 0, 0, 0); self.shelf_lbl.hide()
        if getattr(self, '_last', None): r, mode, fam = self._last; self.cover.setPixmap(render_book(r, mode, COVER, fam, self._stage)[0])   # 배경에 맞는 표지로 다시 그림
        self._place_shelf(); from PySide6.QtCore import QTimer; QTimer.singleShot(0, self, self._place_shelf)

    def _place_shelf(self):
        if not self._stage: return
        g = self.cover.geometry(); self.shelf_lbl.move(g.x() - self._shelf_left, g.y())

    def resizeEvent(self, e):
        super().resizeEvent(e); self._place_shelf()

    def showEvent(self, e):
        super().showEvent(e); self._place_shelf()
