"""v1.42 screens. Every screen reads the same canonical IDs from StudioProject.
Screens not implemented yet say so plainly (no fake data, no fake security status)."""
from ui_flow import FlowLayout
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QTimer, QSize
from PySide6.QtGui import QIcon, QPixmap, QKeySequence, QShortcut, QColor
from PySide6.QtWidgets import (QStackedWidget, 
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton, QListWidget, QListWidgetItem,
    QTreeWidget, QTreeWidgetItem, QLineEdit, QComboBox, QTabWidget, QFormLayout, QScrollArea, QFrame,
    QMessageBox, QInputDialog, QFileDialog, QPlainTextEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QCheckBox, QSpinBox, QDialog, QDialogButtonBox, QAbstractItemView, QListView, QToolButton)
from core import TYPES
from characters import GROUPS, ROLES, Duplicate
from works import STATES
import progress
from ui_theme import asset_path, icon_file, THEME_NAMES, MENUS, ROLE_COLORS, APP_VERSION, ASSETS
from ui_editor import ScriptEditor, KIND_NAMES


def panel(layout_cls=QVBoxLayout):
    w = QFrame(); w.setObjectName('Panel'); lay = layout_cls(w); lay.setContentsMargins(16, 16, 16, 16); lay.setSpacing(8)
    return w, lay


def label(text, name=None, wrap=True):
    l = QLabel(text); l.setWordWrap(wrap)
    if name: l.setObjectName(name)
    return l


def confirm(parent, title, text):
    """12-15: 삭제·영구 삭제·복원은 중앙 확인창."""
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes


class EmptyState(QWidget):
    def __init__(self, asset_id, title, text, mode='light'):
        super().__init__()
        lay = QVBoxLayout(self); lay.addStretch()
        p = asset_path(asset_id, mode)
        if p:
            img = QLabel(); img.setPixmap(QPixmap(str(p)).scaled(220, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation)); img.setAlignment(Qt.AlignCenter); lay.addWidget(img)
        t = label(title, 'Heading'); t.setAlignment(Qt.AlignCenter); lay.addWidget(t)
        m = label(text, 'Muted'); m.setAlignment(Qt.AlignCenter); lay.addWidget(m)
        lay.addStretch()


class NotImplementedPage(QWidget):
    def __init__(self, title, asset_id, detail, mode):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(label(title, 'Title'))
        lay.addWidget(EmptyState(asset_id, '아직 구현되지 않은 화면입니다', detail, mode), 1)


NOT_IMPLEMENTED = {
}


# ======================================================================= home
HOME_VIEWS = (('bookshelf', '책장(그림)'), ('shelf', '책장형'), ('gallery', '카드형'), ('list', '목록형'))
HOME_SIZES = (('small', '작게'), ('medium', '보통'), ('large', '크게'))
HOME_FIELDS = (('type', '대본 유형'), ('genre', '메인 장르'), ('status', '진행 상태'), ('modified', '최근 수정일'), ('subgenres', '서브 장르'),
               ('episodes', '작성/목표 회차'), ('chars', '글자 수'), ('created', '생성일'), ('author', '작가명'), ('tags', '키워드'), ('target_date', '목표일'),
               ('characters', '등장인물 수'), ('favorite', '즐겨찾기'), ('intro', '작품 소개'), ('current', '현재 회차'))      # 12-5 표시 항목 (v1.99 추가 3개)
RECENT_COUNTS = (3, 6, 9, 12)


class CenterList(QListWidget):
    """카드·책장 모양일 때 표지 묶음이 목록 가운데에 오도록 왼쪽 여백을 자동으로 둔다(목록형은 여백 0)."""
    def _center(self):
        gs = self.gridSize(); lm = getattr(self, '_lm', 0)
        want = 0
        if self.viewMode() == QListView.IconMode and gs.width() > 0:
            total = self.viewport().width() + lm; n = max(1, total // gs.width()); want = max(0, (total - n * gs.width()) // 2)
        if want != lm: self._lm = want; self.setViewportMargins(want, 0, 0, 0)

    def resizeEvent(self, e):
        super().resizeEvent(e); self._center()

    def setGridSize(self, s):
        super().setGridSize(s); self._center()

    def setViewMode(self, m):
        super().setViewMode(m); self._center()


class HomePage(QWidget):
    openWork = Signal(str)

    def __init__(self, app):
        super().__init__(); self.app = app
        self.body = QWidget(); lay = QVBoxLayout(self.body); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(12)      # v2.0: 책장 화면과 작품 상세 화면이 한 쪽에서 번갈아 나옴
        trow = QHBoxLayout(); lay.addLayout(trow); from ui_header import PageTitle; self.page_title = PageTitle('home', '작품 관리'); trow.addWidget(self.page_title, 1); trow.addStretch(0)
        self.hide_btn = QPushButton('제목·표지 숨김'); self.hide_btn.setCheckable(True); self.hide_btn.setChecked(bool(app.settings.get('hide_titles')))
        self.hide_btn.setToolTip('옆 사람에게 작품 제목·표지·소개가 보이지 않게 화면 표시만 가립니다. 작품은 바뀌지 않으며 암호화가 아닙니다.')
        self.hide_btn.toggled.connect(self.set_hidden); trow.addWidget(self.hide_btn)
        b = QPushButton('화면 가리기'); b.setToolTip('지금 화면 전체를 바로 가립니다 (Ctrl+Shift+L, 암호화 아님)'); b.clicked.connect(lambda: app.cover_screen()); trow.addWidget(b); self.cover_btn = b
        b = QPushButton('종료'); b.setToolTip('저장한 뒤 프로그램을 닫습니다'); b.clicked.connect(lambda: app.close()); trow.addWidget(b); self.exit_btn = b
        from PySide6.QtWidgets import QToolButton as _TB
        self.stage_menu_btn = _TB(); self.stage_menu_btn.setObjectName('StageMenu'); self.stage_menu_btn.setText('메뉴'); self.stage_menu_btn.setToolTip('새 작품·백업·내보내기·검색 도구·보기·제목 숨김·화면 가리기·종료')
        self.stage_menu_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon); self.stage_menu_btn.clicked.connect(self._stage_menu); self.stage_menu_btn.hide(); trow.addWidget(self.stage_menu_btn)
        self._stage = None
        self.dev_note = label('가상 데이터 전용 개발 버전 · 실제 원고 입력 금지 (최종 보안 검증 전)', 'Muted'); self.dev_note.setObjectName('DevNote'); self.dev_note.setWordWrap(False); lay.addWidget(self.dev_note, 0, Qt.AlignLeft)
        grid = QGridLayout(); grid.setSpacing(12); lay.addLayout(grid, 1); self._grid = grid
        # recent / works list
        w, l = panel(); grid.addWidget(w, 0, 0, 2, 1)
        self.works_heading = label('작품 목록', 'Heading'); l.addWidget(self.works_heading)
        self.action_row = FlowLayout(); l.addLayout(self.action_row)      # UI 개정: 주요 동작을 위쪽에 모음 (기능은 그대로)
        b = QPushButton('새 작품 만들기'); b.setObjectName('Primary'); b.clicked.connect(self.new_work); self.action_row.addWidget(b); self._action_btns = [b]
        b = QPushButton('선택 작품 열기'); b.clicked.connect(self.open_selected); self.action_row.addWidget(b); self._action_btns.append(b)
        b = QPushButton('작품 백업'); b.clicked.connect(self.backup_selected); self.action_row.addWidget(b); self._action_btns.append(b)
        b = QPushButton('내보내기'); b.clicked.connect(lambda: self.app.go('export')); self.action_row.addWidget(b); self._action_btns.append(b)
        self.tools_btn = QPushButton('검색·정리 도구 더 보기'); self.tools_btn.setCheckable(True); self.tools_btn.setToolTip('검색, 필터, 폴더, 휴지통, 보기 설정을 펼치거나 접습니다 (기능은 그대로)')
        self.tools_btn.toggled.connect(lambda _on: self._apply_shelf_layout()); self.action_row.addWidget(self.tools_btn)
        from ui_worksearch import SearchBar
        self.sb = SearchBar(app, self); self.sb.changed.connect(self.fill); l.addWidget(self.sb)
        self.sb.up.clicked.connect(lambda: self.move_selected(-1)); self.sb.down.clicked.connect(lambda: self.move_selected(1))
        self._index = ([], [])
        self.works = CenterList(); self.works.model().rowsMoved.connect(lambda *_: self._save_drag_order()); self.works.itemDoubleClicked.connect(lambda it: it.data(Qt.UserRole) and self.openWork.emit(it.data(Qt.UserRole)))
        import ui_states; self._empty_msg = ''; ui_states.attach(self.works, lambda: self._empty_msg, lambda: 'search' if self._empty_msg.startswith('검색') else 'works' if self._empty_msg.startswith('작품이') else None)          # 빈 목록 안내는 목록 가운데에 줄바꿈해서(칸 크기에 잘리지 않게)
        self.works.currentItemChanged.connect(lambda *_: self.show_detail())
        self.more_btn = QPushButton('폴더·진행 보드 더 보기'); self.more_btn.setCheckable(True); self.more_btn.setToolTip('가상 폴더와 진행 보드를 펼치거나 접습니다 (기능은 그대로)'); l.addWidget(self.more_btn)
        self.more_box = QWidget(); frow = QHBoxLayout(self.more_box); frow.setContentsMargins(0, 0, 0, 0); l.addWidget(self.more_box)      # 2-9 가상 폴더 (실제 저장 위치는 그대로) — 화면 정리: 기본은 접어 둠
        self.more_box.setVisible(False)
        def _more(on): self.more_box.setVisible(bool(on)); self.more_btn.setText('폴더·진행 보드 접기' if on else '폴더·진행 보드 더 보기')
        self.more_btn.toggled.connect(_more)
        self.folder = QComboBox(); self.folder.setToolTip('가상 폴더로 거르기'); self.folder.activated.connect(lambda _: self.fill()); frow.addWidget(QLabel('폴더')); frow.addWidget(self.folder, 1)
        b = QPushButton('폴더 관리…'); b.clicked.connect(self.manage_folders); frow.addWidget(b)
        b = QPushButton('진행 보드…'); b.clicked.connect(self.progress_board); frow.addWidget(b)   # 2-6
        self.chip_row = FlowLayout(); l.addLayout(self.chip_row); self._chip = ''; self._chip_sig = None; self._chip_btns = {}      # 상태 칩(전체·상태별 개수)
        self.works.setContextMenuPolicy(Qt.CustomContextMenu); self.works.customContextMenuRequested.connect(self.context_menu)
        self.works.itemSelectionChanged.connect(self._sel_info)
        from ui_shelf import ShelfView
        self.shelf_alert = label('', 'Muted'); self.shelf_alert.setWordWrap(True); self.shelf_alert.hide(); l.addWidget(self.shelf_alert)   # 책장 보기에서도 목표일 임박 알림(기존 기능) 표시
        self.works_stack = QStackedWidget(); self.works_stack.addWidget(self.works); self.shelf = ShelfView(); self.works_stack.addWidget(self.shelf); l.addWidget(self.works_stack, 1)
        self.shelf.selected.connect(self._shelf_select); self.shelf.opened.connect(self._shelf_pick); self.shelf.newRequested.connect(self.new_work)
        self.shelf.contextRequested.connect(self._shelf_context); self.shelf.deleteRequested.connect(lambda i: self.trash_selected()); self.shelf.cleared.connect(self.clear_selection)
        self.sel_info = label('', 'Muted'); l.addWidget(self.sel_info)
        row = FlowLayout(); l.addLayout(row)          # 12-16: 좁은 창에서는 단추가 다음 줄로
        self.trash_btn = QPushButton('휴지통으로 이동'); self.trash_btn.setObjectName('Danger'); self.trash_btn.clicked.connect(self.trash_selected); row.addWidget(self.trash_btn)
        self.show_trash = QCheckBox('휴지통 보기'); self.show_trash.toggled.connect(self.refresh); row.addWidget(self.show_trash)
        tb = QPushButton('휴지통 관리…'); tb.clicked.connect(lambda: app.open_trash()); row.addWidget(tb); self.tb_btn = tb
        if not app.settings.get('home_v2'):          # v2.0: 예전 기본(책장형) 사용자는 새 책장(그림)으로 한 번만 옮김. 카드형·목록형 선택은 그대로 둠
            if app.settings.get('home_view') == 'shelf': app.settings.set('home_view', 'bookshelf')
            app.settings.set('home_v2', True); app.settings.save()
        self.view_mode = QComboBox()       # 2-3: 책장형 기본, 카드형·목록형
        for k, n in HOME_VIEWS: self.view_mode.addItem(n, k)
        self.view_mode.setCurrentIndex(max(0, self.view_mode.findData(app.settings.get('home_view'))))
        self.view_mode.currentIndexChanged.connect(self._view_changed); row.addWidget(self.view_mode)
        self.size_mode = QComboBox()
        for k, n in HOME_SIZES: self.size_mode.addItem(n, k)
        self.size_mode.setCurrentIndex(max(0, self.size_mode.findData(app.settings.get('home_size'))))
        self.size_mode.currentIndexChanged.connect(self._view_changed); row.addWidget(self.size_mode)
        self.fields_btn = QPushButton('표시 항목…'); self.fields_btn.clicked.connect(self.choose_fields); row.addWidget(self.fields_btn)
        # status cards
        w, l = panel(); grid.addWidget(w, 0, 1)
        l.addWidget(label('저장 상태', 'Heading'))
        self.save_info = label(''); l.addWidget(self.save_info)
        l.addWidget(label('기기 동기화', 'Heading'))
        self.sync_info = label(''); l.addWidget(self.sync_info)
        # 12-5 D안 상세 패널 (접기·펼치기)
        w, l = panel(); grid.addWidget(w, 1, 1); self.detail_panel = w
        head = QHBoxLayout(); l.addLayout(head)
        head.addWidget(label('선택 작품 상세', 'Heading'), 1)
        self.fold = QPushButton('접기'); self.fold.clicked.connect(self._toggle_fold); head.addWidget(self.fold)
        self.detail_body = QWidget(); db = QHBoxLayout(self.detail_body); db.setContentsMargins(0, 0, 0, 0); l.addWidget(self.detail_body, 1)
        self.cover_lbl = QLabel(); self.cover_lbl.setFixedSize(120, 180); db.addWidget(self.cover_lbl, 0, Qt.AlignTop)
        col = QVBoxLayout(); db.addLayout(col, 1)
        self.detail_text = label('작품을 선택하세요.'); self.detail_text.setTextFormat(Qt.PlainText); col.addWidget(self.detail_text)
        brow = FlowLayout(); col.addLayout(brow)       # 12-16: 좁으면 다음 줄로
        self.info_btn = QPushButton('상세 정보·표지 수정'); self.info_btn.clicked.connect(self.edit_info); brow.addWidget(self.info_btn)
        self.fav_btn = QPushButton('즐겨찾기'); self.fav_btn.clicked.connect(self.toggle_favorite); brow.addWidget(self.fav_btn)
        self.pin_btn = QPushButton('상단 고정'); self.pin_btn.clicked.connect(self.toggle_pinned); brow.addWidget(self.pin_btn)
        srow = QHBoxLayout(); col.addLayout(srow)
        self.status = QComboBox(); self.status.addItems(STATES); self.status.activated.connect(self.change_status); srow.addWidget(self.status, 1)
        self.hist_btn = QPushButton('상태 이력…'); self.hist_btn.clicked.connect(self.status_history); srow.addWidget(self.hist_btn)
        col.addStretch()
        self.status_panel = grid.itemAtPosition(0, 1).widget()
        self.home_cards = {}
        # 2-9 아래쪽 카드는 3열 격자에 사용자가 정한 순서대로 놓는다(숨긴 카드는 자리를 비우지 않음).
        self.card_grid = QGridLayout(); self.card_grid.setSpacing(12); lay.addLayout(self.card_grid)
        # 2-1 마지막 작품(이어서 집필)·최근 작품. 원고 본문은 보여 주지 않는다.
        w, l = panel(); self.home_cards['last'] = w
        l.addWidget(label('마지막 작품', 'Heading'))
        h = QHBoxLayout(); l.addLayout(h); self.last_cover = QLabel(); self.last_cover.setFixedSize(60, 90); h.addWidget(self.last_cover, 0, Qt.AlignTop)
        self.last_text = label(''); self.last_text.setTextFormat(Qt.PlainText); h.addWidget(self.last_text, 1)
        self.last_btn = QPushButton('이어서 집필'); self.last_btn.setObjectName('Primary'); self.last_btn.clicked.connect(self.continue_writing); l.addWidget(self.last_btn)
        w, l = panel(); self.home_cards['recent'] = w
        hh = QHBoxLayout(); l.addLayout(hh); hh.addWidget(label('최근 작품', 'Heading'), 1)
        self.recent_n = QComboBox()
        for n in RECENT_COUNTS: self.recent_n.addItem(f'{n}개', n)
        self.recent_n.setCurrentIndex(max(0, self.recent_n.findData(app.settings.get('home_recent_count'))))
        self.recent_n.currentIndexChanged.connect(self._recent_count); hh.addWidget(self.recent_n)
        b = QPushButton('기록 모두 지우기'); b.clicked.connect(self.clear_recent); hh.addWidget(b)
        self.recent = QListWidget(); self.recent.setViewMode(QListView.IconMode); self.recent.setFlow(QListView.LeftToRight); self.recent.setWrapping(False)
        self.recent.setIconSize(QSize(48, 72)); self.recent.setGridSize(QSize(110, 118)); self.recent.setFixedHeight(132); self.recent.setMovement(QListView.Static); self.recent.setWordWrap(True)
        self.recent.itemDoubleClicked.connect(lambda it: it.data(Qt.UserRole) and self.openWork.emit(it.data(Qt.UserRole)))
        self.recent.setContextMenuPolicy(Qt.CustomContextMenu); self.recent.customContextMenuRequested.connect(self._recent_menu)
        l.addWidget(self.recent)
        # 2-9 작품 현황 (전체 통계·집필 중·즐겨찾기·고정·진행률·목표일·최근 백업·저장 공간)
        w, l = panel(); self.home_cards['overview'] = w
        l.addWidget(label('작품 현황', 'Heading'))
        ar = QHBoxLayout(); l.addLayout(ar)
        self.alert_label = label('', 'Muted'); self.alert_label.setWordWrap(True); ar.addWidget(self.alert_label, 1)
        self.alert_days = QComboBox(); self.alert_days.setToolTip('목표일이 가까운 작품을 홈에서 알려 줍니다. 안내만 하며 작품 상태는 바뀌지 않습니다.')
        import dashboard as _d
        for n in _d.ALERT_DAYS: self.alert_days.addItem('임박 알림 끔' if n == 0 else f'목표일 {n}일 전부터 알림', n)
        self.alert_days.setCurrentIndex(max(0, self.alert_days.findData(app.settings.get('deadline_alert_days')))); self.alert_days.currentIndexChanged.connect(self._alert_days); ar.addWidget(self.alert_days)
        self.overview = QListWidget(); self.overview.setWordWrap(True); self.overview.setMinimumHeight(150); self.overview.setMaximumHeight(220)
        self.overview.itemDoubleClicked.connect(lambda it: it.data(Qt.UserRole) and self.openWork.emit(it.data(Qt.UserRole))); l.addWidget(self.overview)
        # 12-4 A안 + C안 메모·할 일: 오늘의 집필량·목표, 오늘의 메모, 할 일, 이어서 집필
        w, l = panel(); self.home_cards['today'] = w
        l.addWidget(label('오늘의 집필량 및 목표', 'Heading')); self.today_text = label(''); self.today_text.setTextFormat(Qt.PlainText); l.addWidget(self.today_text)
        r = QHBoxLayout(); l.addLayout(r)
        self.continue_btn = QPushButton('이어서 집필'); self.continue_btn.setObjectName('Primary'); self.continue_btn.clicked.connect(self.continue_writing); r.addWidget(self.continue_btn)
        b = QPushButton('집필 기록'); b.clicked.connect(lambda: self.app.go('records')); r.addWidget(b)
        w, l = panel(); self.home_cards['memo'] = w
        l.addWidget(label('오늘의 메모', 'Heading'))
        self.memo_text = label(''); self.memo_text.setTextFormat(Qt.PlainText); self.memo_text.setStyleSheet('background: #FBF3CF; color: #3C3B30; border-radius: 6px; padding: 8px;'); l.addWidget(self.memo_text)
        w, l = panel(); self.home_cards['todo'] = w
        l.addWidget(label('할 일 목록', 'Heading')); self.todo_list = QListWidget(); self.todo_list.setMaximumHeight(120); self.todo_list.itemChanged.connect(self._todo_toggled); l.addWidget(self.todo_list)
        self.home_cards['status'] = self.status_panel; self.home_cards['detail'] = self.detail_panel
        for k in ('last', 'recent', 'overview', 'today', 'memo', 'todo'): self.home_cards[k].layout().addStretch(1)     # 옆 카드와 높이를 맞출 때 제목이 가운데로 뜨지 않게 위쪽 정렬
        b = QPushButton('시작 화면 카드 표시…'); b.clicked.connect(self.card_settings); lay.addWidget(b, 0, Qt.AlignRight); self.card_btn = b
        grid.setColumnStretch(0, 3); grid.setColumnStretch(1, 2)
        from ui_workdetail import WorkDetailView
        self.detail_view = WorkDetailView(); self.view_stack = QStackedWidget(); self.view_stack.addWidget(self.body); self.view_stack.addWidget(self.detail_view)
        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0); outer.addWidget(self.view_stack)
        self.detail_view.back.connect(self._detail_back); self.detail_view.openWork.connect(self._detail_open); self.detail_view.editInfo.connect(self._detail_edit)
        self._rows = {}; self._folders = None; self.apply_hidden(); self._view_changed()
        # 2-9 단축키 후보: 이 화면 안에서만
        for key, fn in (('Ctrl+N', self.new_work), ('F2', self.edit_info), ('F5', self.refresh), ('Ctrl+D', self.duplicate_selected), ('Ctrl+Shift+B', self.backup_selected)):
            QShortcut(QKeySequence(key), self, activated=fn, context=Qt.WidgetWithChildrenShortcut)
        for key, fn in (('Return', self.open_selected), ('Enter', self.open_selected), ('Delete', self.trash_selected), ('Escape', self.works.clearSelection), ('Ctrl+A', self.works.selectAll)):
            QShortcut(QKeySequence(key), self.works, activated=fn, context=Qt.WidgetShortcut)

    HOME_CARDS = (('status', '저장 상태·기기 동기화'), ('detail', '선택 작품 상세'), ('last', '마지막 작품'), ('recent', '최근 작품'), ('overview', '작품 현황'),
                  ('today', '오늘의 집필량 및 목표'), ('memo', '오늘의 메모'), ('todo', '할 일 목록'))

    def apply_hidden(self):
        """숨김 적용 + 아래쪽 카드를 정한 순서로 3열 격자에 다시 놓는다."""
        import dashboard
        hidden = set(self.app.settings.get('home_hidden'))
        for k, w in self.home_cards.items(): w.setVisible(k not in hidden)
        for k in dashboard.CARD_KEYS: self.card_grid.removeWidget(self.home_cards[k])
        shown = [k for k in dashboard.clean_order(self.app.settings.get('home_card_order')) if k not in hidden]
        for i, k in enumerate(shown): self.card_grid.addWidget(self.home_cards[k], i // 3, i % 3)
        for c in range(3): self.card_grid.setColumnStretch(c, 1)
        self._apply_shelf_layout()

    def card_order(self):
        import dashboard
        return dashboard.clean_order(self.app.settings.get('home_card_order'))

    def card_settings(self):
        """12-4·2-9: 카드 표시·숨김과 아래쪽 카드 순서 (기기별 저장). 숨김은 자료 삭제가 아니다. 새 작품·불러오기 단추는 항상 남는다."""
        import dashboard
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QListWidgetItem
        d = QDialog(self); d.setWindowTitle('시작 화면 카드'); v = QVBoxLayout(d)
        hidden = set(self.app.settings.get('home_hidden')); names = dict(self.HOME_CARDS)
        lst = QListWidget(); v.addWidget(label('체크를 끄면 숨깁니다. 아래쪽 카드는 끌어서 놓거나 위/아래 단추로 순서를 바꿉니다.', 'Muted')); v.addWidget(lst)
        lst.setDragDropMode(QAbstractItemView.InternalMove); lst.setDefaultDropAction(Qt.MoveAction)
        def add(k):
            it = QListWidgetItem(names[k] + ('  (위쪽 고정)' if k in dashboard.TOP_KEYS else '')); it.setData(Qt.UserRole, k)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Unchecked if k in hidden else Qt.Checked); lst.addItem(it)
        def fill(order, hid):
            nonlocal hidden; hidden = hid; lst.clear()
            for k in dashboard.TOP_KEYS + tuple(order): add(k)
        fill(self.card_order(), hidden)
        def move(step):
            r = lst.currentRow(); t = r + step; top = len(dashboard.TOP_KEYS)
            if r < top or not top <= t < lst.count(): return
            it = lst.takeItem(r); lst.insertItem(t, it); lst.setCurrentRow(t)
        def keep_top(*_):      # 위쪽 고정 카드는 끌어도 늘 맨 위에 있다
            top = list(dashboard.TOP_KEYS); items = [lst.item(i) for i in range(lst.count())]
            if [it.data(Qt.UserRole) for it in items[:len(top)]] == top: return
            order = sorted(range(len(items)), key=lambda i: (items[i].data(Qt.UserRole) not in top, top.index(items[i].data(Qt.UserRole)) if items[i].data(Qt.UserRole) in top else i))
            state = [(items[i].data(Qt.UserRole), items[i].checkState()) for i in order]
            lst.blockSignals(True); lst.clear()
            for k, cs in state: add(k); lst.item(lst.count() - 1).setCheckState(cs)
            lst.blockSignals(False)
        lst.model().rowsMoved.connect(lambda *_: QTimer.singleShot(0, d, keep_top))
        row = QHBoxLayout(); v.addLayout(row)
        for text, fn in (('위로', lambda: move(-1)), ('아래로', lambda: move(1)), ('기본값으로', lambda: fill(dashboard.CARD_KEYS, set()))):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        row.addStretch(); self._card_dialog = (d, lst, move); self._card_keep_top = keep_top
        v.addWidget(label('숨겨도 자료는 지워지지 않습니다. 저장 오류 안내는 숨김과 상관없이 상태 표시줄에 나옵니다.', 'Muted'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); v.addWidget(bb)
        if d.exec() != QDialog.Accepted: return
        items = [lst.item(i) for i in range(lst.count())]
        st = self.app.settings
        st.set('home_hidden', [it.data(Qt.UserRole) for it in items if it.checkState() != Qt.Checked])
        st.set('home_card_order', [it.data(Qt.UserRole) for it in items if it.data(Qt.UserRole) in dashboard.CARD_KEYS]); st.save(); self.apply_hidden()

    def refresh_overview(self):
        """2-9 작품 현황. 색인 숫자만 쓰고 원고 본문은 보지 않는다."""
        import dashboard, shutil
        from PySide6.QtWidgets import QListWidgetItem
        from ui_storage import local_time, human_size
        st = self.app.store
        try: free = human_size(shutil.disk_usage(st.root).free)
        except OSError: free = '확인 불가'
        try: used = human_size(sum(p.stat().st_size for p in st.root.iterdir() if p.is_file() and not p.is_symlink()))
        except OSError: used = '확인 불가'
        last = st.last_backup_time()
        al = dashboard.deadline_alerts(self._index[0], days=self.app.settings.get('deadline_alert_days'))
        self.alert_label.setText(('⚠ ' + dashboard.alert_text(al)) if al else ''); self.alert_label.setVisible(bool(al))
        if hasattr(self, 'shelf_alert'): self.shelf_alert.setText(self.alert_label.text()); self._apply_shelf_layout()
        self.overview.clear()
        for key, name, text, wid in dashboard.summary(self._index[0], last_backup_text=local_time(last) if last else '', free_text=free, used_text=used):
            it = QListWidgetItem(f'{name}: {text}'); it.setData(Qt.UserRole, wid); it.setData(Qt.UserRole + 1, key)
            if wid: it.setToolTip('두 번 누르면 작품을 엽니다')
            self.overview.addItem(it)

    # ------------------------------------------------------------ 2-1 최근·마지막 작품
    def recent_rows(self):
        hidden = self.app.settings.get('home_recent_hidden'); opened = self.app.settings.get('recent_opened')
        stamp = lambda r: max(r.get('worked') or r.get('modified') or '', opened.get(r['id'], ''))
        rows = [r for r in self._index[0] if not r.get('archived') and not (r['id'] in hidden and hidden[r['id']] >= stamp(r))]
        rows.sort(key=stamp, reverse=True); return rows[:self.app.settings.get('home_recent_count')]

    def refresh_recent(self):
        from ui_workinfo import render_cover
        self.recent.clear()
        for r0 in self.recent_rows():
            r = self._show(r0)
            it = QListWidgetItem(QIcon(render_cover({'title': r['title'], 'author': '', 'cover': r.get('cover')}, r.get('cover_png'), QSize(48, 72))),
                                 f"{r['title']}\n{r['type']} · {r['status']}\n{(r.get('modified') or '')[:10]}")
            it.setData(Qt.UserRole, r0['id']); it.setToolTip(r['title']); self.recent.addItem(it)
        if not self.recent.count(): it = QListWidgetItem('최근 작품 기록이 없습니다.'); it.setFlags(Qt.NoItemFlags); self.recent.addItem(it)
        # 마지막 작품: 표지·제목·유형·장르·상태·작업 위치·수정일
        last = self.app.settings.get('last_work'); r = next((x for x in self._index[0] if x['id'] == last), None)
        self.last_btn.setEnabled(bool(r)); r = self._show(r) if r else r
        if not r:
            self.last_text.setText('마지막으로 연 작품이 없습니다.'); self.last_cover.clear(); return
        self.last_cover.setPixmap(render_cover({'title': r['title'], 'author': '', 'cover': r.get('cover')}, r.get('cover_png'), QSize(60, 90)))
        from ui_theme import MENUS
        pos = self.app.settings.get('work_pos').get(last, {}); where = dict((k, n) for k, n, _ in MENUS).get(pos.get('menu'), '')
        if self.app.work and self.app.work.id == last and self.app.editor.scene:
            row = self.app.work.db.execute('SELECT heading FROM scene WHERE id=?', (self.app.editor.scene,)).fetchone()
            if row: where = (where + ' · ' if where else '') + row[0]
        elif pos.get('scene'): where = (where + ' · ' if where else '') + '마지막 씬 기억됨'
        self.last_text.setText('\n'.join([r['title'], f"{r['type']} · {r.get('genre') or '장르 미정'} · {r['status']}",
                                          f"작업 위치: {where or '처음부터'}", f"수정: {(r.get('modified') or '')[:16].replace('T', ' ')} (UTC)"]))

    def _alert_days(self, *_):
        self.app.settings.set('deadline_alert_days', self.alert_days.currentData()); self.app.settings.save(); self.refresh_overview()

    def _recent_count(self, *_):
        self.app.settings.set('home_recent_count', self.recent_n.currentData()); self.app.settings.save(); self.refresh_recent()

    def _recent_menu(self, pos):
        from PySide6.QtWidgets import QMenu
        it = self.recent.itemAt(pos)
        if not it or not it.data(Qt.UserRole): return
        m = QMenu(self); m.addAction('열기', lambda: self.openWork.emit(it.data(Qt.UserRole))); m.addAction('최근 목록에서 숨기기', lambda: self.hide_recent(it.data(Qt.UserRole)))
        m.exec(self.recent.viewport().mapToGlobal(pos))

    def hide_recent(self, id):
        """개별 숨기기: 다시 작업하면 다시 나타난다. 작품에는 영향 없음."""
        r = next((x for x in self._index[0] if x['id'] == id), None)
        if not r: return
        opened = self.app.settings.get('recent_opened')
        h = dict(self.app.settings.get('home_recent_hidden')); h[id] = max(r.get('worked') or r.get('modified') or '', opened.get(id, ''))
        self.app.settings.set('home_recent_hidden', h); self.app.settings.save(); self.refresh_recent()

    def clear_recent(self):
        if not confirm(self, '최근 작품 기록 지우기', '최근 작품 기록을 모두 지울까요?\n작품과 원고는 지워지지 않습니다.'): return
        h = dict(self.app.settings.get('home_recent_hidden'))
        opened = self.app.settings.get('recent_opened')
        for r in self._index[0]: h[r['id']] = max(r.get('worked') or r.get('modified') or '', opened.get(r['id'], ''))
        self.app.settings.set('home_recent_hidden', h); self.app.settings.save(); self.refresh_recent()

    def refresh_today(self):
        w = self.app.work
        self.todo_list.blockSignals(True); self.todo_list.clear()
        if not w:
            self.today_text.setText('작품을 열면 오늘의 집필량과 목표가 보입니다.'); self.memo_text.setText('작품을 열면 메모가 보입니다.')
            self.continue_btn.setEnabled(False); self.todo_list.blockSignals(False); return
        self.continue_btn.setEnabled(True)
        lines = [f"{w.info()['title']} · 오늘 {w.today_amount():,}자 (마지막 저장 기준)"]
        for g in w.goals()[:3]:
            v, t, ratio, ok = w.goal_progress(g)
            lines.append(f"{g['title']}: " + ('달성' if ok else (f'{int(ratio * 100)}% · 목표까지 {t - v:,}' if g['kind'] != 'check' else '진행 중')))
        if len(lines) == 1: lines.append('목표 없음 · 집필 기록 화면에서 정할 수 있습니다.')
        self.today_text.setText('\n'.join(lines))
        memos = w.materials('자유 메모'); self.memo_text.setText((memos[0]['title'] + '\n' + memos[0]['body'][:160]) if memos else '메모가 없습니다.')
        for td in w.todos(include_done=False)[:5]:
            it = QListWidgetItem(td['text']); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Unchecked); it.setData(Qt.UserRole, td['id']); self.todo_list.addItem(it)
        if not self.todo_list.count(): it = QListWidgetItem('남은 할 일이 없습니다.'); it.setFlags(Qt.NoItemFlags); self.todo_list.addItem(it)
        self.todo_list.blockSignals(False)

    def _todo_toggled(self, it):
        id = it.data(Qt.UserRole)
        if id and self.app.work: self.app.work.set_todo(id, done=it.checkState() == Qt.Checked); self.app.changed(); self.refresh_today()

    def continue_work(self, id):
        if not (self.app.work and self.app.work.id == id): self.app.open_work(id, go_editor=False)
        if self.app.work and self.app.work.id == id: self.continue_writing()

    def backup_selected(self):
        """2-3 백업(일괄 가능): 작품 파일 사본을 데이터 폴더 안에 만든다. 열린 작품은 먼저 저장."""
        import ui_bulk
        ids = self.selected_ids()
        def one(id):
            if self.app.work and self.app.work.id == id and not self.app.flush_all(ask=True): raise IOError('save')
            with self.app.store.write_guard(id): self.app.store.manual_backup(id)
        res = ui_bulk.run(self, '백업 만들기', ids, one, name=lambda id: self._rows.get(id, {}).get('title', id[:8]), fail_text='백업하지 못함')
        QMessageBox.information(self, '백업 만들기', ui_bulk.summary(res, '백업'))

    def open_data_folder(self):
        """2-3 저장 폴더 열기: 작가가 지정한 데이터 폴더만 운영체제 파일 탐색기로 연다(파일 실행·통신 없음)."""
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.app.store.root)))

    def continue_writing(self):
        """이어서 집필: 마지막으로 연 씬, 없으면 첫 씬. 열린 작품이 없으면 마지막 작품을 연다."""
        if not self.app.work:
            last = self.app.settings.get('last_work')
            if last and last in self._rows: self.app.open_work(last, go_editor=False)
        w = self.app.work
        if not w: return
        sid = self.app.editor.scene or next((s['id'] for e in w.episodes() for s in w.scenes(e['id'])), None)
        if sid: self.app.open_scene(sid)
        else: self.app.go('episodes')

    def _cover_size(self):
        view, size = self.view_mode.currentData(), self.size_mode.currentData()
        f = {'small': .75, 'medium': 1.0, 'large': 1.25}.get(size, 1.0)
        base = {'bookshelf': (80, 120), 'shelf': (80, 120), 'gallery': (120, 180), 'list': (32, 48)}[view]
        return QSize(int(base[0] * f), int(base[1] * f))

    def _view_changed(self, *_):
        view = self.view_mode.currentData(); icon = view != 'list'
        self.works_stack.setCurrentIndex(1 if view == 'bookshelf' else 0)
        self.works.setViewMode(QListView.IconMode if icon else QListView.ListMode)
        cs = self._cover_size(); self.works.setIconSize(cs)
        self.works.setResizeMode(QListView.Adjust); self.works.setMovement(QListView.Static); self.works.setWordWrap(True)
        n = len(self.app.settings.get('shelf_fields' if view == 'shelf' else 'home_fields'))
        extra = 20 * (n if view == 'shelf' else min(n, 4))
        self.works.setGridSize(QSize(cs.width() + 30, cs.height() + 60 + extra) if icon else QSize())
        s = self.app.settings
        if s.get('home_view') != view or s.get('home_size') != self.size_mode.currentData():
            s.set('home_view', view); s.set('home_size', self.size_mode.currentData()); s.save()
        self._apply_shelf_layout(); self.refresh()

    def choose_fields(self):
        """2-3 표시 항목 선택: 책장형은 유형·장르·상태, 카드·목록형은 추가 항목까지."""
        from PySide6.QtWidgets import QMenu
        shelf = self.view_mode.currentData() == 'shelf'; key = 'shelf_fields' if shelf else 'home_fields'
        cur = set(self.app.settings.get(key)); m = QMenu(self)
        for k, n in (HOME_FIELDS[:3] if shelf else HOME_FIELDS):
            a = m.addAction(n); a.setCheckable(True); a.setChecked(k in cur)
            a.toggled.connect(lambda on, k=k: self.set_field(key, k, on))
        m.addSeparator(); m.addAction('표시 순서 바꾸기…', self.order_fields); m.addAction('진행 상태 색…', self.edit_state_colors)
        m.exec(self.fields_btn.mapToGlobal(self.fields_btn.rect().bottomLeft()))

    def ordered_fields(self, fields):
        """2-3·12-5 목록 열 순서: 작가가 정한 순서(home_field_order)를 먼저, 정하지 않은 항목은 기본 순서로 뒤에."""
        order = [x for x in self.app.settings.get('home_field_order') if x in fields]
        return order + [x for x in fields if x not in order]

    def order_fields(self):
        """표시 항목의 순서를 끌어서 또는 위/아래 단추로 바꾼다 (기기별 저장, 작품은 바뀌지 않음)."""
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QListWidgetItem
        shelf = self.view_mode.currentData() == 'shelf'; key = 'shelf_fields' if shelf else 'home_fields'
        names = dict(HOME_FIELDS); cur = self.ordered_fields(self.app.settings.get(key))
        d = QDialog(self); d.setWindowTitle('표시 항목 순서'); v = QVBoxLayout(d)
        v.addWidget(label('끌어서 놓거나 위/아래 단추로 순서를 바꿉니다. 체크한 표시 항목만 나옵니다.', 'Muted'))
        lst = QListWidget(); lst.setDragDropMode(QAbstractItemView.InternalMove); lst.setDefaultDropAction(Qt.MoveAction); v.addWidget(lst)
        for k in cur:
            it = QListWidgetItem(names[k]); it.setData(Qt.UserRole, k); lst.addItem(it)
        if cur: lst.setCurrentRow(0)
        def move(step):
            r = lst.currentRow(); t = r + step
            if r < 0 or not 0 <= t < lst.count(): return
            it = lst.takeItem(r); lst.insertItem(t, it); lst.setCurrentRow(t)
        row = QHBoxLayout(); v.addLayout(row)
        for text, fn in (('위로', lambda: move(-1)), ('아래로', lambda: move(1)), ('기본 순서로', lambda: self._reset_field_order(d))):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        row.addStretch(); self._order_dialog = (d, lst, move)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); v.addWidget(bb)
        if d.exec() != QDialog.Accepted: return
        picked = [lst.item(i).data(Qt.UserRole) for i in range(lst.count())]
        keep = [x for x in self.app.settings.get('home_field_order') if x not in picked]       # 이 화면에 없는 항목의 순서 기록은 유지
        self.app.settings.set('home_field_order', picked + keep); self.app.settings.save(); self._view_changed()

    def _reset_field_order(self, dlg):
        self.app.settings.set('home_field_order', []); self.app.settings.save(); dlg.accept(); self._view_changed()

    def set_field(self, key, k, on):
        cur = [x for x in self.app.settings.get(key) if x != k] + ([k] if on else [])
        self.app.settings.set(key, [x for x, _ in HOME_FIELDS if x in cur]); self.app.settings.save(); self._view_changed()

    # ------------------------------------------------------------ 2-1 제목·표지 숨김 모드 (화면 표시만, 암호화 아님)
    def hidden(self): return bool(self.app.settings.get('hide_titles'))

    def _show(self, r):
        import privacy
        return privacy.mask_row(r) if self.hidden() else r

    def set_hidden(self, on):
        self.app.settings.set('hide_titles', bool(on)); self.app.settings.save()
        if self.hide_btn.isChecked() != bool(on): self.hide_btn.setChecked(bool(on))
        self.fill(); self.refresh_recent(); self.show_detail(); self.app.refresh_tabs(); self.app.refresh_work_label()
        self.app.toast('제목·표지 숨김 모드를 켰습니다 (화면 표시만 가림, 암호화 아님)' if on else '제목·표지 숨김 모드를 껐습니다')

    def field_text(self, r, k):
        sr, num = r.get('search', {}), r.get('num', {})
        if k == 'type': return r['type']
        if k == 'genre': return r.get('genre') or '장르 미정'
        if k == 'status': return r['status']
        if k == 'modified': return '수정 ' + ((r.get('modified') or '')[:10] or '-')
        if k == 'subgenres': return ', '.join(sr.get('subgenres') or []) or '서브 장르 없음'
        if k == 'episodes': return f"회차 {num.get('episodes', 0)}/{num.get('target_episodes') if num.get('target_episodes') is not None else '미정'}"
        if k == 'chars': return f"{num.get('chars', 0):,}자"
        if k == 'created': return '생성 ' + ((r.get('created') or '')[:10] or '-')
        if k == 'author': return sr.get('author') or '작가 미정'
        if k == 'tags': return '#' + ' #'.join(sr.get('tags')) if sr.get('tags') else '키워드 없음'
        if k == 'target_date': return '목표일 ' + (sr.get('target_date') or '미정')
        if k == 'characters': return f"인물 {r.get('characters', 0)}명"
        if k == 'favorite': return '★ 즐겨찾기' if r.get('favorite') else ''
        if k == 'current':      # 마지막으로 작업한 회차의 순번 (이 PC 기록, 숫자만)
            n = self.app.settings.get('work_pos').get(r['id'], {}).get('ep_no')
            return f'현재 {n}회' if n else '현재 회차 기록 없음'
        if k == 'intro':
            t = ' '.join((r.get('introduction') or '').split()); return (t[:40] + '…' if len(t) > 40 else t) or '작품 소개 없음'
        return ''

    # ------------------------------------------------------------ v2.0 책장(그림) 보기
    def _is_book(self):
        return self.view_mode.currentData() == 'bookshelf'

    def _apply_shelf_layout(self):
        """책장(그림) 보기: 표지와 제목만 크게 보이고 검색·정리 도구·저장 상태는 '더 보기' 안에 접힌다. 선택하면 오른쪽에 정보 패널이 열린다."""
        if not hasattr(self, 'shelf'): return
        book = self._is_book(); more = (not book) or self.tools_btn.isChecked() or self.show_trash.isChecked()
        self.tools_btn.setVisible(book); self.page_title.setVisible(not book); self.works_heading.setVisible(not book)
        for w in (self.sb, self.more_btn, self.trash_btn, self.show_trash, self.tb_btn, self.size_mode, self.fields_btn): w.setVisible(more)
        self.more_box.setVisible(more and self.more_btn.isChecked())
        hidden = set(self.app.settings.get('home_hidden'))
        if hasattr(self, 'home_cards'):
            self.home_cards['status'].setVisible(more and 'status' not in hidden)
            sel = bool(self.selected()); self.home_cards['detail'].setVisible('detail' not in hidden and (not book or sel))
            import dashboard
            for k in dashboard.CARD_KEYS: self.home_cards[k].setVisible(k not in hidden and more)         # 책장 보기: 하단 카드도 '더 보기' 안에
            for b in getattr(self, '_chip_btns', {}).values(): b.setVisible(more)
            right = (not book) or sel or more
            self._grid.setColumnStretch(0, 3 if right else 1); self._grid.setColumnStretch(1, 2 if right else 0)
        self.works_stack.setMinimumHeight(380 if book else 0)
        if hasattr(self, 'card_btn'): self.card_btn.setVisible(more)
        # 그림 시작 화면: 단추 줄을 오른쪽 위 '메뉴' 하나로 모음(기능은 메뉴 안에 그대로). 검색·정리 도구를 펼치면 예전 단추 줄로 돌아옴
        clean = getattr(self, '_stage', None) == 'start' and book and not more
        for w in [self.hide_btn, self.cover_btn, self.exit_btn, self.view_mode] + self._action_btns: w.setVisible(not clean)
        self.tools_btn.setVisible(book and not clean); self.stage_menu_btn.setVisible(clean)              # 책장 보기: 카드 설정도 '더 보기' 안에(카드가 그때만 보이므로)
        self.shelf_alert.setVisible(book and not more and bool(self.alert_label.text()))

    def _sync_shelf(self, res):
        """홈 목록 결과(검색·정렬·필터 반영)를 책장에 그대로 넘긴다. 제목 가리기 설정도 따른다."""
        if not self._is_book(): return
        import fontprefs, ui_theme
        s = self.app.settings; pal = ui_theme.palette(s.get('theme'), s.get('mode'))
        try: fam = fontprefs.title_family(s, fontprefs.families())
        except Exception: fam = ''
        self.shelf.set_theme(s.get('mode'), pal['bg'], pal['text'], pal['primary'], fam)
        items = []
        for r0, _hit in res:
            r = self._show(r0); items.append({'id': r0['id'], 'title': r['title'], 'cover': r.get('cover') if r.get('cover_set', True) else '', 'cover_png': r.get('cover_png'), 'author': r.get('author', ''), 'favorite': r['favorite'], 'pinned': r.get('pinned')})
        self.shelf.set_items(items, self.selected())

    def open_detail_view(self, wid):
        """책장에서 두 번 누르면 작품 상세 화면(명세 v2.0). 집필로 들어가려면 '집필 열기'나 선택 작품 열기."""
        import fontprefs, progress
        r0 = self._rows.get(wid)
        if not r0: return
        self._select_work(wid); r = self._show(r0); s = self.app.settings
        try: fam = fontprefs.title_family(s, fontprefs.families())
        except Exception: fam = ''
        from ui_workdetail import info_rows
        pr = r.get('prog', {}) or {}
        lines = f"진행률: {progress.fmt_percent(pr.get('percent'))} ({pr.get('basis', '-')})\n일정: {progress.schedule_lines(r.get('search', {}), pr)}"
        if not r.get('cover_set', True): r = dict(r, cover='')          # 표지를 고르지 않은 작품: 책장과 같은 그림(작품마다 다르게)
        self.detail_view.show_work(r, s.get('mode'), fam, info_rows(r, s.get('work_pos').get(wid)), lines)
        self.view_stack.setCurrentIndex(1)
        self._stage_changed()

    def _shelf_pick(self, wid):
        """시작 화면에서 책을 누르면 그 작품을 열고 작품 정보 화면으로(메뉴가 다시 보임)."""
        if hasattr(self.app, 'pick_work'): self.app.pick_work(wid)
        else: self.open_detail_view(wid)

    def _detail_back(self):
        if hasattr(self.app, 'show_start'): self.app.show_start()
        else: self.close_detail_view()

    def _detail_open(self, wid):
        w = getattr(self.app, 'work', None)
        if w is not None and w.id == wid: self.app.go('write')     # 이미 연 작품: 다시 열지 않고 집필로
        else: self.openWork.emit(wid)

    def close_detail_view(self):
        self.view_stack.setCurrentIndex(0)
        self._stage_changed()

    def _stage_changed(self):
        f = getattr(self.app, 'update_stage', None)
        if f and hasattr(self.app, 'stage_root'): f()

    def _stage_menu(self):
        """시작 화면 '메뉴': 단추 줄에 있던 기능을 그대로 모은 것(새 기능 없음)."""
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction('새 작품 만들기', self.new_work)
        a = m.addAction('선택 작품 열기', self.open_selected); a.setEnabled(bool(self.selected()))
        m.addAction('작품 백업', self.backup_selected); m.addAction('내보내기', lambda: self.app.go('export'))
        m.addSeparator(); m.addAction('검색·정리 도구 펼치기', lambda: self.tools_btn.setChecked(True))
        vm = m.addMenu('보기 바꾸기')
        for i in range(self.view_mode.count()):
            a = vm.addAction(self.view_mode.itemText(i)); a.setCheckable(True); a.setChecked(i == self.view_mode.currentIndex()); a.triggered.connect(lambda _=False, j=i: self.view_mode.setCurrentIndex(j))
        m.addSeparator()
        a = m.addAction('제목·표지 숨김'); a.setCheckable(True); a.setChecked(self.hide_btn.isChecked()); a.toggled.connect(self.hide_btn.setChecked)
        m.addAction('화면 가리기', lambda: self.app.cover_screen()); m.addAction('종료', lambda: self.app.close())
        m.exec(self.stage_menu_btn.mapToGlobal(self.stage_menu_btn.rect().bottomLeft()))

    def set_stage(self, kind):
        """그림 배경 단계(ui_stage): 'start'면 책장을 진열대 그림으로, 'detail'이면 표지를 벽 선반 위에."""
        self._stage = kind
        try:
            import ui_icons, ui_theme
            ic = ui_icons.icon('tool_more', '#3C3B30', 20)
            if ic is not None: self.stage_menu_btn.setIcon(ic)
        except Exception: pass
        self._apply_shelf_layout()
        if hasattr(self, 'shelf'): self.shelf.set_painted(kind == 'start')
        if hasattr(self, 'detail_view'): self.detail_view.set_stage(kind == 'detail')

    def _detail_edit(self, wid):
        self._select_work(wid); self.edit_info(); self.open_detail_view(wid) if wid in self._rows else None

    def _select_work(self, wid):
        for i in range(self.works.count()):
            it = self.works.item(i)
            if it.data(Qt.UserRole) == wid:
                self.works.clearSelection(); self.works.setCurrentItem(it); it.setSelected(True); return True
        return False

    def _shelf_select(self, wid):
        self._select_work(wid); self._apply_shelf_layout()

    def _shelf_context(self, wid, gpos):
        self._select_work(wid); self._apply_shelf_layout(); self.context_menu(self.works.viewport().mapFromGlobal(gpos))

    def clear_selection(self):
        self.works.clearSelection(); self.works.setCurrentItem(None); self.shelf.select(None); self._apply_shelf_layout(); self.view_stack.setCurrentIndex(0)

    def _toggle_fold(self):
        if self._is_book():           # 책장 보기: 정보 패널을 닫으면 책장이 다시 넓게 보인다
            self.clear_selection(); return
        v = not self.detail_body.isVisible(); self.detail_body.setVisible(v); self.fold.setText('접기' if v else '펼치기')

    def refresh(self):
        trash = self.show_trash.isChecked()
        self.trash_btn.setText('선택 작품 복원' if trash else '휴지통으로 이동'); self.trash_btn.setObjectName('Primary' if trash else 'Danger'); self.trash_btn.setStyle(self.trash_btn.style())
        self._index = self.app.store.search_index(trash=trash)     # 2-4: 휴지통은 따로 검색
        self.sb.index_rows = self._index[0]
        if not trash:
            from worksearch import merge_order
            order = merge_order(self.app.settings.get('work_order'), [r['id'] for r in self._index[0]])
            if order != self.app.settings.get('work_order'): self.app.settings.set('work_order', order); self.app.settings.save()
        self.fill()
        self.save_info.setText(self.app.save_status_text())
        self.sync_info.setText('켜짐 · 같은 공유기 안 수동 동기화\n단추를 누른 동안에만 통신합니다 (시험 기능).' if self.app.settings.get('sync_enabled') else '꺼짐 · 이 프로그램은 네트워크 통신을 하지 않습니다.')
        if not trash: self.refresh_recent(); self.refresh_overview()
        self.refresh_today()

    def _sync_chips(self, rows):
        """상태 칩: '전체 (N)'과 지금 작품에 있는 상태별 개수. 누르면 그 상태만 보이고 다시 누르면 전체."""
        from collections import Counter
        cnt = Counter(r['status'] for r in rows); sig = (len(rows), tuple(sorted(cnt.items())))
        if sig != self._chip_sig:
            self._chip_sig = sig
            while self.chip_row.count():
                it = self.chip_row.takeAt(0); w = it.widget() if it else None
                if w is not None: w.setParent(None); w.deleteLater()
            self._chip_btns = {}
            if self._chip and self._chip not in cnt: self._chip = ''
            for key, text in [('', f'전체 ({len(rows)})')] + [(s, f'{s} ({cnt[s]})') for s in STATES if cnt.get(s)]:
                b = QPushButton(text); b.setObjectName('Chip'); b.setCheckable(True); b.clicked.connect(lambda _=False, k=key: self._set_chip(k)); self.chip_row.addWidget(b); self._chip_btns[key] = b
        for k, b in self._chip_btns.items(): b.setChecked(k == self._chip)

    def _set_chip(self, key):
        self._chip = key if key != self._chip else ''; self.fill()

    def fill(self):
        """색인을 다시 열지 않고 검색·필터·정렬만 다시 적용한다 (실시간 검색)."""
        from ui_workinfo import render_cover
        import worksearch as ws
        cur = self.selected()
        self.works.blockSignals(True); self.works.clear(); self._rows = {}; self._empty_msg = ''
        trash = self.show_trash.isChecked(); view = self.view_mode.currentData(); gallery = view != 'list'
        fields = self.ordered_fields(self.app.settings.get('shelf_fields' if view == 'shelf' else 'home_fields')); cs = self._cover_size()
        rows, errors = self._index
        st = self.sb.state(); res = ws.apply(rows, order=self.app.settings.get('work_order'), **st)
        self._sync_chips(rows)
        if self._chip: res = [(r, h) for r, h in res if r['status'] == self._chip]
        fsel = self._fill_folders([r['id'] for r in rows]) if not trash else None
        if fsel == '__unfiled__': res = [(r, h) for r, h in res if not self.folders().folders_of(r['id'])]
        elif fsel: inside = self.folders().works_in(fsel); res = [(r, h) for r, h in res if r['id'] in inside]
        if st['sort'] != 'free': res = [x for x in res if x[0].get('pinned')] + [x for x in res if not x[0].get('pinned')]     # 상단 고정 (즐겨찾기와 별개)
        for r0, hit in res:
            self._rows[r0['id']] = r0; r = self._show(r0)
            extra = [t for t in (self.field_text(r, k) for k in fields) if t]
            text = f"{'[고정] ' if r.get('pinned') else ''}{'★ ' if r['favorite'] else ''}{r['title']}" + (('\n' + '\n'.join(extra[:4] if view == 'gallery' else extra)) if gallery and extra else ''.join(f'   ·  {x}' for x in extra) if extra else '')
            if hit and hit != ['현재 제목']: text += ('\n' if gallery else '   ') + '[일치: ' + ', '.join(hit) + ']'
            try: icon = QIcon(render_cover({'title': r['title'], 'author': r.get('author', ''), 'cover': r.get('cover')}, r.get('cover_png'), cs))
            except Exception: icon = QIcon(render_cover({'title': r['title'], 'author': '', 'cover': 'auto:1'}, None, cs))   # 손상 표지 자동 대체
            it = QListWidgetItem(icon, text)
            it.setData(Qt.UserRole, r['id']); it.setToolTip(f"{r['title']} · {r['type']} · {r['status']}" + (' · 일치: ' + ', '.join(hit) if hit else '')); self.works.addItem(it)
            sc = (self.app.settings.get('work_state_colors') or {}).get(r['status'])
            if sc: it.setBackground(QColor(sc).lighter(150) if not gallery else QColor(sc).lighter(160))
            if r['id'] == cur: self.works.setCurrentItem(it)
        if not rows and trash:
            self._empty_msg = '휴지통이 비어 있습니다.'
        elif not rows:
            self._empty_msg = '작품이 없습니다.\n"새 작품 만들기"를 눌러 가상 작품을 만들어 보세요.'
        elif not res:
            self._empty_msg = '검색 결과가 없습니다.\n검색어를 지우거나 필터를 초기화해 보세요.'
        self.sb.show_result(len(res), len([r for r in rows if not r['archived']]) if not trash else len(rows))
        free = st['sort'] == 'free' and not self.sb.filtering() and not trash and not gallery and bool(res)
        self.works.setDragDropMode(QAbstractItemView.InternalMove if free else QAbstractItemView.NoDragDrop)
        self.works.setSelectionMode(QAbstractItemView.ExtendedSelection)      # 2-9 여러 작품 선택 (Ctrl·Shift)
        self.works.blockSignals(False)
        if errors:
            it = QListWidgetItem(f'열 수 없는 작품 파일 {len(errors)}개 (비밀번호 불일치 또는 손상). 원본은 변경하지 않았습니다.'); it.setFlags(Qt.NoItemFlags); self.works.addItem(it)
        self._sync_shelf(res); self.show_detail()

    def _visible_ids(self):
        return [self.works.item(i).data(Qt.UserRole) for i in range(self.works.count()) if self.works.item(i).data(Qt.UserRole)]

    def _save_order(self, ids):
        """자유 정렬 자동 저장 (작품 ID만, 기기 설정). 보이지 않는 작품의 자리는 그대로 둔다."""
        order = self.app.settings.get('work_order'); shown = set(ids)
        slots = [i for i, x in enumerate(order) if x in shown]; new = list(order)
        for pos, id in zip(slots, ids): new[pos] = id
        self.app.settings.set('work_order', new); self.app.settings.save()

    def _save_drag_order(self):
        if self.works.dragDropMode() == QAbstractItemView.InternalMove: self._save_order(self._visible_ids())

    def move_selected(self, step):
        """갤러리·목록 공통: 선택 작품을 한 칸 위·아래로 (자유 정렬, 검색·필터 중에는 막힘)."""
        if self.sb.sort.currentData() != 'free' or self.sb.filtering(): return
        ids = self._visible_ids(); sel = [it.data(Qt.UserRole) for it in self.works.selectedItems() if it.data(Qt.UserRole)] or ([self.selected()] if self.selected() else [])
        if not sel: return
        idx = sorted(ids.index(x) for x in sel)
        if (step < 0 and idx[0] == 0) or (step > 0 and idx[-1] == len(ids) - 1): return
        for i in (idx if step < 0 else reversed(idx)): ids[i], ids[i + step] = ids[i + step], ids[i]
        self._save_order(ids); self.fill()
        for i in range(self.works.count()):
            if self.works.item(i).data(Qt.UserRole) in sel: self.works.item(i).setSelected(True)

    def show_detail(self):
        """12-5 표시 항목: 제목·장르·진행 상태·전체 및 현재 회차·최근 수정일·즐겨찾기·작품 소개·등장인물 수. 원고 본문은 보이지 않는다."""
        from ui_workinfo import render_cover
        r = self._rows.get(self.selected())
        if hasattr(self, 'shelf'): self.shelf.select(self.selected()); self._apply_shelf_layout()
        for b in (self.info_btn, self.fav_btn, self.pin_btn, self.status, self.hist_btn): b.setEnabled(bool(r) and not self.show_trash.isChecked())
        if not r:
            self.detail_text.setText('작품을 선택하세요.'); self.cover_lbl.clear(); self.cover_lbl.setVisible(False); return
        r = self._show(r)
        self.cover_lbl.setVisible(True); self.cover_lbl.setPixmap(render_cover({'title': r['title'], 'author': r.get('author', ''), 'cover': r.get('cover')}, r.get('cover_png'), QSize(120, 180)))
        mod = (r.get('modified') or '')[:16].replace('T', ' ')
        target = r.get('target_episodes'); eps = r.get('episodes', 0)
        self.detail_text.setText('\n'.join([
            r['title'], f"{r['type']} · {r.get('genre') or '장르 미정'}", f"진행 상태: {r['status']}",
            f"회차: 현재 {eps}개 / 전체 목표 {target if target is not None else '미정'}", f"최근 수정(UTC): {mod or '-'}",
            f"즐겨찾기: {'예' if r['favorite'] else '아니요'} · 등장인물 {r.get('characters', 0)}명",
            (lambda m: f"수정 표시 남음 {m['revmarks_open']}/{m['revmarks']} · 북마크 {m['bookmarks']} · 미회수 복선 {m['foreshadow_open'] if m.get('foreshadow_open') is not None else '-'}" if m else '수정 표시·북마크: -')(r.get('marks')),
            f"진행률: {progress.fmt_percent(r.get('prog', {}).get('percent'))} ({r.get('prog', {}).get('basis', '-')})",
            f"일정: {progress.schedule_lines(r.get('search', {}), r.get('prog', {}))}", '',
            (r.get('introduction') or '작품 소개 없음')[:300]]))
        self.fav_btn.setText('즐겨찾기 해제' if r['favorite'] else '즐겨찾기'); self.pin_btn.setText('고정 해제' if r.get('pinned') else '상단 고정')
        fs = {f['id']: f['name'] for f, _ in self.folders().folders()}
        names = [fs[x] for x in self.folders().folders_of(r['id']) if x in fs]
        self.detail_text.setText(self.detail_text.text() + '\n\n폴더: ' + (', '.join(names) if names else '미분류'))
        self.status.setCurrentText(r['status'])

    def _apply(self, fn):
        id = self.selected()
        if not id: return
        if self.app.work and self.app.work.id == id:
            fn(self.app.work); self.app.changed(); self.app.refresh_work_label(); self.app.refresh_tabs()
        else:
            self.app.with_work(id, lambda w: (fn(w), w.save()))
        self.refresh()

    def toggle_favorite(self):
        r = self._rows.get(self.selected())
        if r: self._apply(lambda w: w.set_favorite(not r['favorite']))

    def toggle_pinned(self):
        r = self._rows.get(self.selected())
        if r: self._apply(lambda w: w.set_pinned(not r.get('pinned')))

    # ---------------------------------------------------------- 2-9 가상 폴더·여러 작품 일괄 작업·비교
    def folders(self):
        from workfolders import WorkFolders
        if self._folders is None or self._folders.store is not self.app.store: self._folders = WorkFolders(self.app.store)
        return self._folders

    def _fill_folders(self, ids):
        f = self.folders(); cur = self.folder.currentData(); counts = f.counts(ids)
        self.folder.blockSignals(True); self.folder.clear(); self.folder.addItem(f'전체 ({len(ids)})', None)
        self.folder.addItem(f'미분류 ({len(f.unfiled(ids))})', '__unfiled__')
        from ui_workextras import swatch
        for x, depth in f.folders():
            self.folder.addItem(swatch(x['color']), '    ' * depth + f"{x['name']} ({counts.get(x['id'], 0)})", x['id'])
        i = self.folder.findData(cur) if cur else 0; self.folder.setCurrentIndex(max(0, i)); self.folder.blockSignals(False)
        if f.error: self.sel_info.setText('폴더 정보 파일을 읽지 못해 폴더 없이 보여 줍니다 (파일은 그대로 둠).')
        return self.folder.currentData()

    def manage_folders(self):
        from ui_workextras import FolderDialog
        f = self.folders()
        if f.error: QMessageBox.warning(self, '폴더', '폴더 정보 파일을 읽지 못했습니다. 손상을 막기 위해 고치지 않습니다.'); return
        FolderDialog(f, f.counts([r['id'] for r in self._index[0]]), self).exec(); self.fill()

    def selected_ids(self):
        ids = [it.data(Qt.UserRole) for it in self.works.selectedItems() if it.data(Qt.UserRole)]
        return ids or ([self.selected()] if self.selected() else [])

    def _sel_info(self):
        n = len([it for it in self.works.selectedItems() if it.data(Qt.UserRole)])
        self.sel_info.setText(f'{n}개 선택 (우클릭: 한꺼번에 바꾸기·비교)' if n > 1 else '')

    def batch(self, title, fn, needs_closed=False):
        """여러 작품에 같은 변경. 원고는 바꾸지 않는다. 대상 수·변경 수·실패를 따로 알려 준다."""
        from ui_workextras import batch_report
        import ui_bulk
        ids = self.selected_ids()
        def one(id):
            if self.app.work and self.app.work.id == id:
                if needs_closed: raise ui_bulk.Skip('지금 열려 있는 작품')
                fn(self.app.work); self.app.changed()
            else: self.app.with_work(id, lambda w: (fn(w), w.save()))
        res = ui_bulk.run(self, title, ids, one, name=lambda id: self._rows.get(id, {}).get('title', id[:8]), fail_text='저장하지 못함')
        self.refresh()
        if len(ids) > 1 or res['failed']: batch_report(self, title, res['done'], res['failed'], res['cancelled'])

    def batch_folder(self, fid, on):
        f = self.folders(); ids = self.selected_ids()
        f.assign(ids, fid, on)
        try: f.save()
        except (OSError, ValueError): QMessageBox.warning(self, '폴더', '폴더 정보를 저장하지 못했습니다.'); return
        self.fill()

    def context_menu(self, pos):
        from PySide6.QtWidgets import QMenu
        ids = self.selected_ids()
        if not ids or self.show_trash.isChecked(): return
        rows = [self._rows[i] for i in ids if i in self._rows]; n = len(ids); m = QMenu(self)
        m.addSection(f'{n}개 선택' if n > 1 else rows[0]['title'] if rows else '')
        if n == 1:   # 2-3 빠른 메뉴: 열기·이어서 집필·상세 정보·기본 정보/표지
            m.addAction('열기', self.open_selected); m.addAction('이어서 집필', lambda i=ids[0]: self.continue_work(i))
            m.addAction('상세 정보·기본 정보·표지 수정…', self.edit_info); m.addSeparator()
        allf = lambda k: all(r.get(k) for r in rows)
        m.addAction('즐겨찾기 해제' if allf('favorite') else '즐겨찾기', lambda: self.batch('즐겨찾기', lambda w, v=not allf('favorite'): w.set_favorite(v)))
        m.addAction('고정 해제' if allf('pinned') else '상단 고정', lambda: self.batch('상단 고정', lambda w, v=not allf('pinned'): w.set_pinned(v)))
        sm = m.addMenu('진행 상태 바꾸기')
        for stt in STATES: sm.addAction(stt, lambda v=stt: self.batch('진행 상태', lambda w: w.set_status(v)))
        fm = m.addMenu('폴더')
        for x, depth in self.folders().folders():
            inside = all(x['id'] in self.folders().folders_of(i) for i in ids)
            act = fm.addAction(('    ' * depth) + x['name']); act.setCheckable(True); act.setChecked(inside)
            act.triggered.connect(lambda _=False, fid=x['id'], on=not inside: self.batch_folder(fid, on))
        if not self.folders().folders(): fm.addAction('폴더 관리에서 먼저 폴더를 만드세요').setEnabled(False)
        m.addAction('보관함에서 꺼내기' if allf('archived') else '보관함으로', lambda: self.batch('보관함', lambda w, v=not allf('archived'): w.set_archived(v)))
        if n == 1:   # 2-8 작품별 재정의: 열 때 이동할 곳, 위치 기록 지우기
            import workpos
            om = m.addMenu('열 때 이동할 곳'); cur = self.app.settings.get('work_open_target').get(ids[0])
            act = om.addAction('전체 기본값 따르기'); act.setCheckable(True); act.setChecked(cur is None)
            act.triggered.connect(lambda _=False, i=ids[0]: self.set_open_target(i, None))
            for k, name in workpos.TARGETS:
                act = om.addAction(name); act.setCheckable(True); act.setChecked(cur == k)
                act.triggered.connect(lambda _=False, i=ids[0], k=k: self.set_open_target(i, k))
            a = m.addAction('위치 기록 지우기', lambda i=ids[0]: self.forget_position(i)); a.setEnabled(ids[0] in self.app.settings.get('work_pos'))
            m.addAction('복제…', self.duplicate_selected)   # 2-7
        m.addAction('백업 만들기', self.backup_selected)
        m.addAction('저장 폴더 열기', self.open_data_folder)
        m.addSeparator()
        a = m.addAction('작품 비교…', self.compare); a.setEnabled(2 <= n <= 4)
        m.addAction('휴지통으로…', self.trash_many)
        m.exec(self.works.viewport().mapToGlobal(pos))

    def duplicate_selected(self):
        """2-7 작품 복제. 열린 작품이면 먼저 저장하고, 저장에 실패하면 복제하지 않는다."""
        from ui_dupwork import DuplicateDialog
        import dupwork
        id = self.selected(); r = self._rows.get(id)
        if not id or not r: return
        if self.app.work and self.app.work.id == id and not self.app.flush_all(ask=True):
            QMessageBox.warning(self, '작품 복제', '열린 작품을 저장하지 못해 복제를 멈췄습니다. 원본은 그대로입니다.'); return
        d = DuplicateDialog(self, self.app.store, r['title'])
        if d.exec() != QDialog.Accepted: return
        try: new = dupwork.duplicate_work(self.app.store, id, d.name, d.groups, d.template)
        except OSError: QMessageBox.warning(self, '작품 복제', '저장 공간이 부족하거나 파일을 쓸 수 없어 복제하지 못했습니다. 만들다 만 복제본은 남기지 않았습니다.'); return
        except Exception as e: QMessageBox.warning(self, '작품 복제', f'복제하지 못했습니다. 원본은 그대로이고 만들다 만 복제본은 남기지 않았습니다. ({e})'); return
        self.refresh(); self.app.toast(f"'{d.name}' 복제본을 만들었습니다")
        if d.open_after: self.openWork.emit(new)

    def progress_board(self):
        from ui_progress import ProgressBoard
        self.refresh(); ProgressBoard(self).exec(); self.refresh()

    def status_history(self):
        from ui_progress import StatusHistoryDialog
        id = self.selected()
        if not id: return
        def run(w):
            d = StatusHistoryDialog(self, w); d.exec()
            if d.changed:
                if self.app.work and self.app.work.id == id: self.app.changed()
                else: w.save()
        self.app.with_work(id, run); self.refresh()

    def set_open_target(self, id, target):
        import workpos
        workpos.set_work_target(self.app.settings, id, target); self.app.settings.save()
        self.app.toast('이 작품을 열 때 ' + (dict(workpos.TARGETS)[target] + '(으)로 이동합니다' if target else '전체 기본값을 따릅니다'))

    def forget_position(self, id):
        import workpos
        if self.app.work and self.app.work.id == id: self.app._skip_remember = True
        workpos.forget(self.app.settings, id); self.app.settings.save()
        self.app.toast('위치 기록을 지웠습니다. 원고는 그대로입니다.')

    def compare(self):
        from workcompare import compare_row
        from ui_workextras import WorkCompareDialog
        ids = self.selected_ids()
        if not 2 <= len(ids) <= 4: QMessageBox.information(self, '작품 비교', '작품을 2~4개 골라 주세요.'); return
        rows = []
        for id in ids: self.app.with_work(id, lambda w: rows.append(compare_row(w)))
        WorkCompareDialog(rows, self).exec()

    def trash_many(self):
        ids = self.selected_ids()
        if len(ids) <= 1: return self.trash_selected()
        if not confirm(self, '휴지통으로 이동', f'선택한 작품 {len(ids)}개를 휴지통으로 옮깁니다. 원고는 삭제되지 않으며 복원할 수 있습니다.'): return
        self.batch('휴지통으로 이동', lambda w: w.trash(True), needs_closed=True)

    def change_status(self, *_):
        v = self.status.currentText(); r = self._rows.get(self.selected())
        if r and r['status'] != v: self._apply(lambda w: w.set_status(v))

    def edit_info(self):
        from ui_workinfo import WorkInfoDialog
        id = self.selected()
        if not id: return
        holder = {}
        def run(w):
            d = WorkInfoDialog(self, w); holder['ok'] = d.exec() == QDialog.Accepted
        if self.app.work and self.app.work.id == id:
            run(self.app.work)
            if holder['ok']: self.app.changed(); self.app.refresh_work_label(); self.app.refresh_tabs()
        else:
            def other(w):
                run(w)
                if holder['ok']: w.save()
            self.app.with_work(id, other)
        self.refresh()

    def selected(self):
        it = self.works.currentItem(); return it.data(Qt.UserRole) if it else None

    def open_selected(self):
        if self.selected(): self.openWork.emit(self.selected())

    def new_work(self):
        from ui_newwork import NewWorkDialog
        d = NewWorkDialog(self, self.app.store)
        if d.exec() != QDialog.Accepted or not d.created: return
        id = d.created; self.refresh(); self.openWork.emit(id)
        if not (self.app.work and self.app.work.id == id): return
        # 2-2 생성 후 이동 화면 선택 (기획/인물/편집기/상세)
        if d.after == 'info':
            self.app.go('home'); self.refresh()
            for i in range(self.works.count()):
                if self.works.item(i).data(Qt.UserRole) == id: self.works.setCurrentRow(i)
            self.edit_info()
        elif d.after == 'write' and not self.app.editor.scene:
            self.app.go('episodes'); self.app.toast('회차와 씬을 만들면 바로 집필할 수 있습니다')
        else: self.app.go(d.after)

    def trash_selected(self):
        id = self.selected()
        if not id: return
        if self.show_trash.isChecked():
            if not confirm(self, '작품 복원', '선택한 작품을 휴지통에서 복원합니다.'): return
            self.app.with_work(id, lambda w: (w.trash(False), w.save())); self.refresh(); return
        if self.app.work and self.app.work.id == id:
            QMessageBox.information(self, '휴지통으로 이동', '지금 열려 있는 작품입니다. 다른 작품을 열거나 프로그램을 다시 시작한 뒤 이동해 주세요.'); return
        if not confirm(self, '휴지통으로 이동', '선택한 작품을 휴지통으로 옮깁니다. 원고는 삭제되지 않으며 복원할 수 있습니다.'): return
        self.app.with_work(id, lambda w: (w.trash(True), w.save()))
        self.refresh()


# ======================================================================= editor
class EditorPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.scene = None
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout(); lay.addLayout(head)
        self.back_btn = QToolButton(); self.back_btn.setObjectName('Mini'); self.back_btn.setToolTip('이전 화면으로 (Alt+←) — 씬을 더 추가하려면 회차·씬 화면으로 돌아가세요')
        self.back_btn.clicked.connect(lambda: app.nav_step(-1) or app.go('episodes')); head.addWidget(self.back_btn, 0, Qt.AlignTop)
        from app_main import glyph_icon; self.back_btn.setIcon(glyph_icon('back', app.pal_text() if hasattr(app, 'pal_text') else '#444')); self.back_btn.setIconSize(QSize(18, 18))
        col = QVBoxLayout(); head.addLayout(col, 1)
        self.title = label('씬을 선택하세요', 'Title'); col.addWidget(self.title)
        col.addWidget(label('전문 편집기 · 모든 보기는 같은 원고를 참조합니다', 'Muted'))
        from ui_editorviews import VIEWS, SCOPES
        self.view_mode = QComboBox(); [self.view_mode.addItem(n, k) for k, n in VIEWS]; self.view_mode.setToolTip('보기 전환 (원고는 그대로)')
        self.scope_mode = QComboBox(); [self.scope_mode.addItem(n, k) for k, n in SCOPES]; self.scope_mode.setToolTip('문서형·씬 카드형에서 보여 줄 범위')
        self.view_mode.setCurrentIndex(max(0, self.view_mode.findData(app.settings.get('editor_view'))))
        self.scope_mode.setCurrentIndex(max(0, self.scope_mode.findData(app.settings.get('editor_scope'))))
        self.view_mode.currentIndexChanged.connect(self.change_view); self.scope_mode.currentIndexChanged.connect(self.change_view)
        vrow = FlowLayout(); vrow.setContentsMargins(0, 0, 0, 0); self._view_row = vrow     # 12-16: 좁으면 다음 줄로
        vrow.addWidget(label('보기', 'Muted')); vrow.addWidget(self.view_mode); vrow.addWidget(self.scope_mode)
        pv = QPushButton('출력 미리보기'); pv.clicked.connect(self.output_preview); vrow.addWidget(pv)
        from PySide6.QtWidgets import QMenu
        ds = QToolButton(); ds.setText('보기 설정'); ds.setPopupMode(QToolButton.InstantPopup); dm = QMenu(ds); self.disp_actions = {}
        for key, name in (('editor_kind_tint', '대사·지문 구분 표시'), ('editor_line_highlight', '현재 줄 강조'), ('editor_line_numbers', '줄 번호'), ('editor_revmarks', '수정 표시 보이기'), ('editor_toolbar', '도구 모음 펼치기')):
            a = dm.addAction(name); a.setCheckable(True); a.setChecked(app.settings.get(key)); a.toggled.connect(lambda on, k=key: self.set_display(k, on)); self.disp_actions[key] = a
        sm = dm.addMenu('줄 간격'); self.spacing_actions = {}
        for v in (100, 130, 160, 200):
            a = sm.addAction(f'{v}%'); a.setCheckable(True); a.setChecked(app.settings.get('editor_line_spacing') == v); a.triggered.connect(lambda _=False, v=v: self.set_display('editor_line_spacing', v)); self.spacing_actions[v] = a
        dm.addAction('블록별 서식…').triggered.connect(lambda: app.block_style_dialog())
        ds.setMenu(dm); vrow.addWidget(ds); self.display_btn = ds
        self.full_btn = QPushButton('전체 화면'); self.full_btn.setToolTip('창을 전체 화면으로 바꾸고 집중 모드로 집필 (다시 누르면 원래대로)'); self.full_btn.clicked.connect(self.toggle_fullscreen); vrow.addWidget(self.full_btn); vrow.addStretch(1)
        fr = QPushButton('찾기·바꾸기'); fr.setToolTip('Ctrl+F / Ctrl+H'); fr.clicked.connect(app.find_replace); head.addWidget(fr)
        vb = QPushButton('원고 버전'); vb.setToolTip('이름을 붙여 원고 상태를 저장하고 비교·씬 복원'); vb.clicked.connect(lambda: app.open_versions()); vrow.insertWidget(vrow.count() - 1, vb)
        bk = QPushButton('북마크'); bk.setToolTip('지금 커서 위치를 북마크로 저장 (목록은 집필 기록 → 집필 보조)'); bk.clicked.connect(self.add_bookmark); self._mark_btns = [bk]
        rv = QPushButton('수정 표시'); rv.setToolTip('고칠 곳 표시: 선택한 글자(없으면 그 줄)에 표시와 메모를 남깁니다. 원고 글자는 바꾸지 않습니다. 목록은 집필 보조 → 수정 표시'); rv.clicked.connect(self.add_revmark); self._mark_btns.append(rv)
        # 작가 요청 2026-12-08: 위에는 쓰면서 바로 쓰는 것만, 나머지(보기·출력·버전·전체 화면 등)는 '더 보기'로 접기 (기능은 그대로)
        st0 = dict(app.settings.get('fold_state') or {})
        self.more_btn = QToolButton(); self.more_btn.setText('더 보기'); self.more_btn.setObjectName('FoldMore'); self.more_btn.setCheckable(True)
        self.more_btn.setToolTip('보기 전환·출력 미리보기·보기 설정·전체 화면·원고 버전·서식 초기화·확대/축소'); head.addWidget(self.more_btn)
        self.focus_btn = QPushButton('집중 모드'); self.focus_btn.setObjectName('Primary'); self.focus_btn.clicked.connect(app.toggle_focus); head.addWidget(self.focus_btn)
        self.more_box = QWidget(); self.more_box.setLayout(vrow); lay.addWidget(self.more_box)
        self.more_btn.setChecked(bool(st0.get('writemore', False))); self.more_box.setVisible(self.more_btn.isChecked()); self.more_btn.toggled.connect(self._more_toggled)
        self.toolbar = QWidget(); bar = QHBoxLayout(self.toolbar); bar.setContentsMargins(0, 0, 0, 0); lay.addWidget(self.toolbar)
        self.kind = QComboBox(); self.kind.addItems([KIND_NAMES[k] for k in ('action', 'speaker', 'parenthetical', 'transition', 'other')])
        self.kind.setToolTip('블록 유형 (Ctrl+1 지문 · Ctrl+2 화자 · Ctrl+3 괄호 지문 · Ctrl+4 전환 · Ctrl+5 기타)')
        self.kind.activated.connect(lambda i: self.editor.set_kind(['action', 'speaker', 'parenthetical', 'transition', 'other'][i]))
        bar.addWidget(self.kind)
        import dialogue_types
        self.dtype = QComboBox(); [self.dtype.addItem(n, k) for k, n in dialogue_types.DTYPES]
        self.dtype.setToolTip('대사 유형 (대사 줄에서만, 작가가 직접 지정 · 원고 글자는 바뀌지 않음)'); self.dtype.setAccessibleName('대사 유형')
        self.dtype.activated.connect(lambda i: self.editor.set_dtype(self.dtype.itemData(i)))
        bar.addWidget(self.dtype)
        rf = QPushButton('서식 초기화'); rf.setToolTip('선택한 대사의 대사 유형을 일반으로 (글자는 그대로, 실행 취소 가능)'); rf.clicked.connect(self.reset_format); vrow.insertWidget(vrow.count() - 1, rf); self.reset_btn = rf
        self.tool_buttons = []
        for name, tip, fn in (('undo', '실행 취소 (Ctrl+Z)', lambda: self.editor.undo()), ('redo', '다시 실행 (Ctrl+Y)', lambda: self.editor.redo()),
                              ('zoom_in', '확대', lambda: self.zoom(1)), ('zoom_out', '축소', lambda: self.zoom(-1))):
            b = QPushButton(); b.setObjectName('IconBtn'); b.setToolTip(tip); b.setAccessibleName(tip); b.setProperty('icon_name', name)
            b.clicked.connect(fn); self.tool_buttons.append(b)
            if name.startswith('zoom'): vrow.insertWidget(vrow.count() - 1, b)
            else: bar.addWidget(b)
        for b_ in self._mark_btns: bar.addWidget(b_)
        bar.addSpacing(8)
        self.enter_hint = label('Enter: 다음 블록 · Shift+Enter: 줄바꿈 · 화자 줄에서 이름 입력 후 Enter', 'Muted', False); bar.addWidget(self.enter_hint, 1)
        self.enter_hint.setWordWrap(True); self.enter_hint.setMinimumWidth(120)        # 12-16: 좁은 창에서는 줄바꿈
        from PySide6.QtWidgets import QSizePolicy
        self.enter_hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred); self.enter_hint.setMinimumWidth(0)   # 좁은 창에서 집필 화면 단추가 잘리지 않게 (안내 글은 툴팁에도)
        ph = asset_path('character_placeholder_neutral') or next(iter(sorted((ASSETS / 'character_placeholder').glob('*.png'))), None)
        self.editor = ScriptEditor(candidates=self.candidates, name_of=self.name_of, candidate_icon=lambda c: self.app.char_icon(c['id']))   # 12-7 대표 이미지
        self.editor.committed.connect(self.schedule_sync)
        self.editor.kindChanged.connect(self.kind_changed)
        self.editor.cursorPositionChanged.connect(self.app.update_status)
        from PySide6.QtWidgets import QStackedWidget
        from ui_editorviews import DocView, SceneCards
        self.doc_view = DocView(); self.cards_view = SceneCards()
        for v in (self.doc_view, self.cards_view): v.openScene.connect(self.open_in_script)
        self.views = QStackedWidget(); self.views.addWidget(self.editor); self.views.addWidget(self.doc_view); self.views.addWidget(self.cards_view)
        lay.addWidget(self.views, 1)
        self.toolbar.setVisible(app.settings.get('editor_toolbar'))
        self.editor.apply_display(app.settings.get('editor_kind_tint'), app.settings.get('editor_line_highlight'), app.settings.get('editor_line_numbers'), app.settings.get('editor_line_spacing'))
        self.sync_timer = QTimer(self); self.sync_timer.setSingleShot(True); self.sync_timer.timeout.connect(self.sync_now)
        self.empty = EmptyState('empty_scenes', '씬이 없습니다', '회차·씬 화면에서 회차와 씬을 먼저 만들어 주세요.', app.mode)
        lay.addWidget(self.empty); self.empty.hide()
        self.set_enabled(False)

    def _more_toggled(self, on):
        self.more_box.setVisible(on)
        st = self.app.settings; fs = dict(st.get('fold_state') or {}); fs['writemore'] = bool(on); st.set('fold_state', fs); st.save()

    def apply_icons(self, mode):
        import ui_icons
        from ui_theme import palette
        col = palette(self.app.settings.get('theme'), mode)['text']
        svg = {'undo': 'action_undo', 'redo': 'action_redo', 'zoom_in': 'tool_plus', 'zoom_out': 'tool_minus'}
        for b in self.tool_buttons:
            si = ui_icons.icon(svg.get(b.property('icon_name'), ''), col, 20)             # v2.0: 도구 단추 32×32, 선 아이콘 20px
            if si is not None: b.setIcon(si); b.setIconSize(QSize(20, 20)); b.setFixedSize(32, 32); continue
            f = icon_file(b.property('icon_name'), mode)
            if f: b.setIcon(QIcon(str(f)))
            else: b.setText(b.toolTip())

    def set_enabled(self, on):
        self.editor.setEnabled(on); self.editor.setVisible(on); self.empty.setVisible(not on)

    def candidates(self, q):
        return self.app.work.speaker_candidates(q, self.scene, include_archived=self.app.settings.get('char_archived_autocomplete')) if self.app.work and self.scene else []

    def name_of(self, sid):
        return self.app.char_name(sid)

    def kind_changed(self, kind):
        idx = ['action', 'speaker', 'parenthetical', 'transition', 'other']
        k = 'speaker' if kind == 'dialogue' else kind
        if k in idx: self.kind.setCurrentIndex(idx.index(k))
        self.dtype.setEnabled(kind == 'dialogue'); self.dtype.setCurrentIndex(max(0, self.dtype.findData(self.editor.dtype())))
        self.app.update_status()

    def zoom(self, d):
        self.app.zoom = max(50, min(300, self.app.zoom + 10 * d)); self.app.apply_editor_settings(); self.app.update_status()

    # ------------------------------------------------------------ 12-7 보기 전환·표시 설정
    def change_view(self, *_):
        """보기를 바꿔도 원고는 그대로. 바꾸기 전에 편집 중인 내용을 먼저 반영한다."""
        view = self.view_mode.currentData(); st = self.app.settings
        if view != 'script' and not self.flush():
            self.view_mode.blockSignals(True); self.view_mode.setCurrentIndex(0); self.view_mode.blockSignals(False); return
        st.set('editor_view', view); st.set('editor_scope', self.scope_mode.currentData()); st.save()
        self.scope_mode.setEnabled(view != 'script'); self.toolbar.setEnabled(view == 'script')
        self.views.setCurrentIndex({'script': 0, 'doc': 1, 'cards': 2}[view]); self.refresh_view()

    def refresh_view(self):
        from ui_editorviews import scene_ids
        view = self.view_mode.currentData(); w = self.app.work
        if view == 'script' or not w: return
        ids = scene_ids(w, self.scope_mode.currentData(), self.scene)
        if view == 'doc':
            from ui_theme import palette
            p = palette(self.app.settings.get('theme'), self.app.mode)
            self.doc_view.show_scenes(w, ids, {'heading_bg': p.get('primary_soft', p.get('surface', '#F2EBC8')), 'text': p.get('text', '#3C3B30'), 'muted': p.get('secondary', '#8A8778')})
        else: self.cards_view.show_scenes(w, ids, self.scene)

    def open_in_script(self, sid):
        self.view_mode.setCurrentIndex(0); self.app.open_scene(sid)

    def set_display(self, key, value):
        st = self.app.settings; st.set(key, value); st.save()
        if key == 'editor_toolbar': self.toolbar.setVisible(value); return
        if key == 'editor_revmarks': self.refresh_marks(); return
        if key == 'editor_line_spacing':
            for v, a in self.spacing_actions.items(): a.setChecked(v == value)
        self.editor.apply_display(st.get('editor_kind_tint'), st.get('editor_line_highlight'), st.get('editor_line_numbers'), st.get('editor_line_spacing'))
        if key == 'editor_line_spacing' and self.scene: self.reload_scene()

    def reload_scene(self):
        """줄 간격 같은 표시 설정을 다시 적용 (먼저 반영, 커서 위치 유지)."""
        if not self.flush(): return
        pos = self.editor.textCursor().position(); self.editor.set_rows(self.app.work.blocks(self.scene))
        from PySide6.QtGui import QTextCursor
        c = self.editor.textCursor(); c.setPosition(min(pos, self.editor.document().characterCount() - 1)); self.editor.setTextCursor(c)

    def reset_format(self):
        n = self.editor.reset_format()
        self.app.toast(f'대사 {n}개의 서식을 일반으로 되돌렸습니다 (글자는 그대로)' if n else '되돌릴 서식이 없습니다')

    def add_bookmark(self):
        """10 북마크: 지금 씬·커서 위치 (이름은 선택)."""
        import writeaid
        if not self.app.work or not self.scene: QMessageBox.information(self, '북마크', '먼저 씬을 열어 주세요.'); return
        self.app.editor_flush()
        name, ok = QInputDialog.getText(self, '북마크', '북마크 이름 (비워도 됩니다)')
        if not ok: return
        try: writeaid.add_bookmark(self.app.work, self.scene, self.editor.textCursor().position(), name[:100])
        except ValueError: QMessageBox.warning(self, '북마크', '북마크를 더 만들 수 없습니다 (작품당 300개).'); return
        self.app.changed(); self.app.toast('북마크 저장')

    def refresh_marks(self):
        import writeaid
        marks = [(m['pos'], m['length']) for m in writeaid.revmarks(self.app.work, include_done=False, scene=self.scene)] if self.app.work and self.scene else []
        self.editor.set_marks(marks, self.app.settings.get('editor_revmarks'))

    def add_revmark(self):
        """10 수정 표시: 선택 범위(없으면 커서 줄)와 메모. 원고 글자는 그대로."""
        import writeaid
        if not self.app.work or not self.scene: QMessageBox.information(self, '수정 표시', '먼저 씬을 열어 주세요.'); return False
        c = self.editor.textCursor()
        if c.hasSelection(): pos, ln, ex = c.selectionStart(), c.selectionEnd() - c.selectionStart(), c.selectedText()
        else: pos, ln, ex = c.block().position(), 0, c.block().text()
        self.app.editor_flush()
        note, ok = QInputDialog.getText(self, '수정 표시', '무엇을 고칠지 메모 (비워도 됩니다)')
        if not ok: return False
        try: writeaid.add_revmark(self.app.work, self.scene, pos, ln, note[:500], ex.replace('\u2029', ' ')[:80])
        except ValueError: QMessageBox.warning(self, '수정 표시', '수정 표시를 더 만들 수 없습니다 (작품당 1,000개).'); return False
        self.app.changed(); self.refresh_marks(); self.app.toast('수정 표시 추가'); return True

    def toggle_fullscreen(self):
        """12-7 전체 화면 집필: 창 전체 화면 + 집중 모드(자동완성 유지)."""
        win = self.app
        if win.isFullScreen():
            win.showNormal(); self.full_btn.setText('전체 화면')
            if win.focus_mode: win.toggle_focus()
        else:
            if not win.focus_mode: win.toggle_focus()
            win.showFullScreen(); self.full_btn.setText('전체 화면 종료')

    def output_preview(self):
        """12-7 출력 미리보기: 현재 회차(없으면 작품 전체)를 대본 출력 화면에서 미리 본다. 원고는 바뀌지 않는다."""
        if not self.app.work or not self.flush(): return
        from ui_editorviews import scene_ids
        ids = set(scene_ids(self.app.work, 'episode', self.scene)) if self.scene else None
        self.app.go('export'); ex = self.app.pages['export']; ex.tabs.setCurrentIndex(0)
        if ids: ex.select_scenes(ids)
        ex.preview()

    def load_scene(self, scene):
        if not self.flush(): return False
        self.scene = scene
        if not scene:
            self.title.setText('씬을 선택하세요'); self.set_enabled(False); return True
        w = self.app.work
        heading = w.db.execute('SELECT heading FROM scene WHERE id=?', (scene,)).fetchone()[0]
        self.title.setText(heading); self.editor.set_rows(w.blocks(scene)); self.set_enabled(True); self.refresh_marks()
        self.editor.setFocus(); self.app.refresh_reference(); self.app.update_status()
        if self.view_mode.currentData() != 'script': self.refresh_view()
        return True

    def schedule_sync(self):
        if self.scene: self.sync_timer.start(400); self.app.set_save_state('편집 중 · 자동 저장 대기')

    def sync_now(self):
        """Push confirmed editor content into the canonical DB (not yet to disk; the 3-second
        Autosave writes to disk). Composing text is never pushed (13-3)."""
        if not self.scene or not self.app.work: return True
        if self.editor.composing: self.sync_timer.start(400); return False
        try:
            ids = self.app.work.sync_scene(self.scene, self.editor.rows())
            self.editor.apply_ids(ids); self.app.autosave.changed(); self.app.update_status(); self.app.schedule_draft()
            return True
        except Exception as ex:
            self.app.set_save_state('원고 반영 실패 · 입력 내용은 화면에 유지됨', error=True)
            return False

    def flush(self):
        if self.sync_timer.isActive(): self.sync_timer.stop()
        return self.sync_now()


# ======================================================================= characters
CHAR_VIEWS = (('all', '전체 (보관함 제외)'), ('favorite', '즐겨찾기'), ('recent', '최근 열람'), ('unused', '미사용 (대사 없음)'),
              ('norel', '관계 미등록'), ('temporary', '임시 등록'), ('archived', '보관함'))


class CharactersPage(QWidget):
    """3-4 인물 목록 + 03-11 인물 편의: 보기 필터, 고정·즐겨찾기·보관함, 여러 명 선택 일괄 작업, 빠른 수정, 비교, 템플릿,
    개별 백업, 작성 현황, 메모·할 일, 등장 씬(원고 이동), 최근 열람·작업 위치 기억, 화면 전용 단축키."""
    def __init__(self, app):
        super().__init__(); self.app = app; self.cid = None; self.fields = {}; self.period = None
        from ui_charextras import MemoTab, ScenesTab, CompletionTab
        from ui_speech import PeriodsTab, SpeechTab, LinesTab
        lay = QHBoxLayout(self)
        left = QVBoxLayout(); lay.addLayout(left, 2)       # 작가 그림(2026-12-09): 목록 넓게, 프로필 좁게
        from ui_header import PageTitle; left.addWidget(PageTitle('characters', '등장인물'))
        self.search = QLineEdit(); self.search.setPlaceholderText('이름·초성 검색 (Ctrl+F)'); self.search.setClearButtonEnabled(True); self.search.textChanged.connect(self.refresh); left.addWidget(self.search)
        import charsearch       # 3-5 검색 범위·정확히·필터·정렬
        opts = QWidget(); ov = QVBoxLayout(opts); ov.setContentsMargins(0, 0, 0, 0)     # 작가 요청 2026-12-08: 설정 줄 묶음 접기
        srow = QHBoxLayout(); ov.addLayout(srow)
        self.scope = QComboBox(); [self.scope.addItem(n, k) for k, n in charsearch.SCOPES]; self.scope.setCurrentIndex(max(0, self.scope.findData(app.settings.get('char_search_scope'))))
        self.exact = QCheckBox('정확히'); self.exact.setChecked(app.settings.get('char_search_exact'))
        self.filter_btn = QPushButton('필터…'); self.filter_btn.clicked.connect(self.edit_filters); self.filters = dict(charsearch.EMPTY_FILTERS)
        self.saved_btn = QPushButton('저장'); self.saved_btn.setToolTip('저장 필터'); self.saved_btn.clicked.connect(self.saved_filters_dialog)
        srow.addWidget(self.scope, 1); srow.addWidget(self.exact); srow.addWidget(self.filter_btn); srow.addWidget(self.saved_btn)
        orow = QHBoxLayout(); ov.addLayout(orow)
        self.sort = QComboBox(); [self.sort.addItem(n, k) for k, n in charsearch.SORTS]; self.sort.setCurrentIndex(max(0, self.sort.findData(app.settings.get('char_sort'))))
        self.desc = QCheckBox('내림차순'); self.desc.setChecked(app.settings.get('char_sort_desc'))
        orow.addWidget(QLabel('정렬')); orow.addWidget(self.sort, 1); orow.addWidget(self.desc)
        for wdg, sig in ((self.scope, self.scope.currentIndexChanged), (self.exact, self.exact.toggled), (self.sort, self.sort.currentIndexChanged), (self.desc, self.desc.toggled)):
            sig.connect(self._search_opts)
        frow = QHBoxLayout(); ov.addLayout(frow)
        self.view = QComboBox(); [self.view.addItem(n, k) for k, n in CHAR_VIEWS]; self.view.setCurrentIndex(max(0, self.view.findData(app.settings.get('char_view'))))
        self.view.currentIndexChanged.connect(self._view_filter); frow.addWidget(QLabel('보기')); frow.addWidget(self.view, 1)
        from ui_charimages import RATIO_NAMES, THUMB_NAMES
        vrow = QHBoxLayout(); ov.addLayout(vrow)
        self.thumb = QComboBox(); [self.thumb.addItem(n, k) for k, n in THUMB_NAMES.items()]; self.thumb.setCurrentIndex(max(0, self.thumb.findData(app.settings.get('char_thumb_size'))))
        self.ratio = QComboBox(); [self.ratio.addItem(n, k) for k, n in RATIO_NAMES.items()]; self.ratio.setCurrentIndex(max(0, self.ratio.findData(app.settings.get('char_image_ratio'))))
        vrow.addWidget(QLabel('크기')); vrow.addWidget(self.thumb); vrow.addWidget(QLabel('비율')); vrow.addWidget(self.ratio)
        self.thumb.currentIndexChanged.connect(self._view_changed); self.ratio.currentIndexChanged.connect(self._view_changed)
        from ui_charlist import DISPLAYS, GROUPINGS, CharTable
        drow = QHBoxLayout(); ov.addLayout(drow)
        self.display = QComboBox(); [self.display.addItem(n, k) for k, n in DISPLAYS]; self.display.setCurrentIndex(max(0, self.display.findData(app.settings.get('char_display'))))
        self.group = QComboBox(); [self.group.addItem(n, k) for k, n in GROUPINGS]; self.group.setCurrentIndex(max(0, self.group.findData(app.settings.get('char_group'))))
        drow.addWidget(QLabel('표시')); drow.addWidget(self.display, 1); drow.addWidget(QLabel('묶기')); drow.addWidget(self.group, 1)
        self.display.currentIndexChanged.connect(self._display_changed); self.group.currentIndexChanged.connect(self._display_changed)
        from ui_fold import FoldSection
        self.opts_fold = FoldSection('검색·보기 설정', opts, 'charopts', app.settings, False); left.addWidget(self.opts_fold)
        self.list = QListWidget(); self.list.setSelectionMode(QAbstractItemView.ExtendedSelection); self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.list.currentItemChanged.connect(self.select)
        self.list.itemSelectionChanged.connect(self._sel_count); self.list.setContextMenuPolicy(Qt.CustomContextMenu); self.list.customContextMenuRequested.connect(self.context_menu)
        self.list.itemClicked.connect(self._header_clicked)
        self.list.itemClicked.connect(lambda it: it.data(Qt.UserRole) and self.show_profile(True))
        self.list.viewport().installEventFilter(self)       # 2026-12-09: 목록 폭이 바뀌면 묶음 제목 줄 폭도 다시 맞춤(아이콘이 제목 옆으로 밀리던 문제)
        import ui_states        # 12-16 (19)(20) 빈 목록·검색 결과 없음 안내
        ui_states.attach(self.list, lambda: '' if not self.app.work else ('휴지통이 비어 있습니다.' if self.show_trash.isChecked() else
                         '검색 결과가 없습니다. 검색어를 지우거나 필터·보기를 바꿔 보세요.' if (self.search.text().strip() or any(self.filters.values()) or self.view.currentData() != 'all') else
                         '아직 등록한 인물이 없습니다. 아래 "인물 추가"를 눌러 주세요.'), lambda: 'search' if self.app.work and (self.search.text().strip() or any(self.filters.values()) or self.view.currentData() != 'all') else 'characters' if self.app.work and not self.show_trash.isChecked() else None)
        self.table = CharTable(self); self.table.itemSelectionChanged.connect(self._table_sel); self.table.doubleClicked.connect(lambda _: self.open_detail()); self.table.clicked.connect(lambda _: self.cid and self.show_profile(True))
        self.table.customContextMenuRequested.connect(self.context_menu)
        from PySide6.QtWidgets import QStackedWidget
        self.list_stack = QStackedWidget(); self.list_stack.addWidget(self.list); self.list_stack.addWidget(self.table)
        left.addWidget(self.list_stack, 1)
        self.count = label('', 'Muted'); left.addWidget(self.count)
        row = QHBoxLayout(); left.addLayout(row)
        from PySide6.QtWidgets import QMenu, QToolButton
        b = QToolButton(); b.setText('인물 추가'); b.setObjectName('Primary'); b.setPopupMode(QToolButton.MenuButtonPopup); b.clicked.connect(self.add)
        m = QMenu(b); m.addAction('빠른 등록 (이름만)  Ctrl+N', self.add); m.addAction('임시 인물로 등록', lambda: self.add(temporary=True))
        m.addAction('여러 명 한 번에 등록…', self.bulk_add); m.addAction('템플릿으로 등록…', self.add_from_template); m.addAction('미등록 화자에서 등록…', self.from_unregistered)
        b.setMenu(m); row.addWidget(b); self.add_btn = b
        b = QPushButton('복제'); b.setToolTip('Ctrl+D'); b.clicked.connect(self.dup); row.addWidget(b)
        self.trash_btn = QPushButton('휴지통으로'); self.trash_btn.setObjectName('Danger'); self.trash_btn.setToolTip('Delete'); self.trash_btn.clicked.connect(self.trash); row.addWidget(self.trash_btn)
        row2 = QHBoxLayout(); left.addLayout(row2)
        b = QPushButton('인물 비교…'); b.clicked.connect(self.compare); row2.addWidget(b)
        b = QToolButton(); b.setText('도구'); b.setPopupMode(QToolButton.InstantPopup); m = QMenu(b)
        m.addAction('선택 인물을 템플릿으로 저장…', self.save_template); m.addAction('템플릿 지우기…', self.delete_template); m.addSeparator()
        m.addAction('개별 백업 파일로 저장…', self.export_backup); m.addAction('개별 백업 불러오기…', self.import_backup); m.addSeparator()
        m.addAction('역할 색…', self.edit_role_colors); self.cols_menu = m.addMenu('표형 열 고르기'); self.cols_menu.aboutToShow.connect(self._fill_cols_menu); m.addSeparator()
        m.addAction('인물 프로필 출력…', self.export_profiles)
        m.addAction('출연 현황표…', self.appearance_table)
        m.addAction('이름 중복 검사…', self.name_scan)
        m.addAction('선택 인물 정보 수정 이력…', self.profile_history)
        m.addAction('인물 휴지통 관리…', self.trash_manager)
        self.arch_ac = m.addAction('보관함 인물도 화자 자동완성에 포함'); self.arch_ac.setCheckable(True); self.arch_ac.setChecked(app.settings.get('char_archived_autocomplete'))
        self.arch_ac.toggled.connect(self._arch_ac)
        b.setMenu(m); row2.addWidget(b); self.tools_btn = b; row2.addStretch()
        self.show_trash = QCheckBox('휴지통 보기'); self.show_trash.toggled.connect(self.refresh); left.addWidget(self.show_trash)
        # 작가 제안 2026-12-09: 처음엔 인물 목록이 화면 전체, 인물을 누르면 오른쪽에 자세한 내용(× 로 닫기)
        self.profile_box = QWidget(); right = QVBoxLayout(self.profile_box); right.setContentsMargins(0, 0, 0, 0); lay.addWidget(self.profile_box, 1); self.right_box = right
        self._profile_open = False; self.profile_box.hide()
        top = QHBoxLayout(); right.addLayout(top)
        from ui_charimages import ClickLabel, RefImagesPanel
        pcol = QVBoxLayout(); top.addLayout(pcol)
        self.photo = ClickLabel(self.view_photo); self.photo.setFixedSize(120, 160); self.photo.setAlignment(Qt.AlignCenter); pcol.addWidget(self.photo, 0, Qt.AlignHCenter)
        # 작가 요청 2026-12-09: 등록·지우기 단추를 사진 안 오른쪽 아래 작은 아이콘으로 (글자는 툴팁·접근성 이름)
        self.photo_btn = QToolButton(self.photo); self.photo_btn.setText('대표 이미지…'); self.photo_btn.clicked.connect(self.pick_photo)
        self.photo_del = QToolButton(self.photo); self.photo_del.setText('지우기'); self.photo_del.clicked.connect(self.delete_photo)
        for i_, b_ in enumerate((self.photo_del, self.photo_btn)):
            b_.setObjectName('PhotoBtn'); b_.setToolButtonStyle(Qt.ToolButtonIconOnly); b_.setFixedSize(28, 28); b_.setCursor(Qt.PointingHandCursor)
            b_.move(120 - 32 * (i_ + 1), 160 - 32)
        col = QVBoxLayout(); top.addLayout(col, 1)
        self.name = QLineEdit(); self.name.setPlaceholderText('이름 (F2)')
        nrow = QHBoxLayout(); nrow.addWidget(self.name, 1); col.addLayout(nrow)
        self.profile_close = QToolButton(); self.profile_close.setObjectName('Mini'); self.profile_close.setText('×'); self.profile_close.setToolTip('자세한 내용 닫기 (목록 넓게 보기)')
        self.profile_close.setAccessibleName('자세한 내용 닫기'); self.profile_close.clicked.connect(lambda: self.show_profile(False)); nrow.addWidget(self.profile_close, 0, Qt.AlignTop)
        rrow = FlowLayout(); col.addLayout(rrow)       # 12-16
        self.role = QComboBox(); self.role.addItems(ROLES); rrow.addWidget(self.role)
        self.fav_cb = QCheckBox('즐겨찾기'); self.pin_cb = QCheckBox('목록 위 고정'); self.temp_cb = QCheckBox('임시')
        for k, cb in (('favorite', self.fav_cb), ('pinned', self.pin_cb), ('temporary', self.temp_cb)):
            cb.toggled.connect(lambda v, k=k: self.set_flag(k, v)); cb.setParent(self); cb.hide()     # 화면에는 아래 별·⋯ 메뉴로 (기능 그대로)
        # 작가 요청 2026-12-09: 체크 상자 3개가 지저분 → 즐겨찾기는 별 단추, 고정·임시는 '⋯' 메뉴
        self.star_btn = QToolButton(); self.star_btn.setObjectName('Mini'); self.star_btn.setCheckable(True); self.star_btn.setToolTip('즐겨찾기'); self.star_btn.setText('☆')
        self.star_btn.toggled.connect(lambda v: self.fav_cb.isChecked() != v and self.fav_cb.setChecked(v)); self.fav_cb.toggled.connect(self._sync_star)
        rrow.addWidget(self.star_btn)
        self.flag_btn = QToolButton(); self.flag_btn.setObjectName('Mini'); self.flag_btn.setText('⋯'); self.flag_btn.setToolTip('목록 위 고정 · 임시 인물'); self.flag_btn.setPopupMode(QToolButton.InstantPopup); self.flag_btn.setStyleSheet('QToolButton::menu-indicator{image:none;width:0px;}')
        fm_ = QMenu(self.flag_btn); self.flag_btn.setMenu(fm_)
        for cb in (self.pin_cb, self.temp_cb):
            a_ = fm_.addAction(cb.text()); a_.setCheckable(True); a_.toggled.connect(lambda v, cb=cb: cb.isChecked() != v and cb.setChecked(v))
            cb.toggled.connect(lambda v, a_=a_: a_.isChecked() != v and a_.setChecked(v))
        fm_.aboutToShow.connect(lambda: [a_.setChecked(cb.isChecked()) for a_, cb in zip(fm_.actions(), (self.pin_cb, self.temp_cb))])
        rrow.addWidget(self.flag_btn); rrow.addStretch()
        prow2 = QHBoxLayout(); col.addLayout(prow2)
        self.period_box = QComboBox(); self.period_box.currentIndexChanged.connect(self._period_changed)
        prow2.addWidget(QLabel('시기')); prow2.addWidget(self.period_box, 1)
        self.period_note = label('', 'Muted'); col.addWidget(self.period_note)
        self.usage = label('', 'Muted'); col.addWidget(self.usage)
        img_tip = '이미지는 직접 고른 로컬 파일(PNG·JPG·JPEG·WEBP)만 씁니다. 작품 안에 암호화된 사본으로 저장하고 원본 파일은 바꾸지 않습니다. 등록하지 않으면 기본 실루엣을 보여 줍니다.'
        self._img_tip = img_tip; self.photo.setToolTip(img_tip)      # 좁은 프로필 칸: 안내 글은 마우스를 올리면 보임
        col.addStretch()
        from ui_fold import PickTabs      # 작가 요청 2026-12-08: 탭 20칸 → 자주 쓰는 탭만 줄에, 나머지는 '탭 더 보기'
        self.tabs = PickTabs('chartabs', app.settings, (0, 1, 3, 5)); right.addWidget(self.tabs, 1)
        names = {'A': '기본', 'B': '외형', 'C': '사회', 'D': '성격', 'E': '취향·생활', 'F': '관계·과거', 'G': '말투·행동', 'H': '서사', 'I': '이미지', 'J': '메모'}
        self.field_tab = {}
        for g, s in GROUPS.items():
            page = QWidget(); f = QFormLayout(); f.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            ph = QHBoxLayout(page); ph.addLayout(f, 1); ph.addStretch(0)
            form_box = page; form_box.setMaximumWidth(400)      # 작가 요청: 입력칸이 화면 끝까지 길지 않게
            for k in s.split('|'):
                key = g + ':' + k
                if key in ('A:이름', 'A:역할'): continue
                e = QLineEdit(); self.fields[key] = e; f.addRow(k, e)   # 작가 그림: 입력칸 약 300px
            hold = QWidget(); hh = QHBoxLayout(hold); hh.setContentsMargins(0, 0, 0, 0); hh.addWidget(page, 1, Qt.AlignTop); hh.addStretch(0)
            sc = QScrollArea(); sc.setWidgetResizable(True); sc.setWidget(hold); self.field_tab[g] = self.tabs.addTab(sc, names[g])
        self.refs = RefImagesPanel(self); self.tabs.addTab(self.refs, '참고 이미지')
        self.completion = CompletionTab(self); self.tabs.addTab(self.completion, '작성 현황')
        self.memo = MemoTab(self); self.tabs.addTab(self.memo, '메모·할 일')
        self.scenes = ScenesTab(self); self.tabs.addTab(self.scenes, '등장 씬')
        self.periods_tab = PeriodsTab(self); self.tabs.addTab(self.periods_tab, '시기별 프로필')
        self.speech = SpeechTab(self); self.tabs.addTab(self.speech, '말투·호칭')
        self.lines = LinesTab(self); self.tabs.addTab(self.lines, '대사')
        from ui_charviews import MagazineTab, BoardTab, HistoryTab          # 12-8 잡지형 전체 열람·요약 보드·수정 이력
        self.magazine = MagazineTab(self); self.tabs.addTab(self.magazine, '전체 보기')
        self.board = BoardTab(self); self.tabs.addTab(self.board, '요약 보드')
        from ui_charfields import CharFieldsTab
        self.fields_tab = CharFieldsTab(self); self.tabs.addTab(self.fields_tab, '내 항목')
        self.history_tab = HistoryTab(self); self.tabs.addTab(self.history_tab, '수정 이력')
        self.tabs.setCurrentIndex(min(app.settings.get('char_tab'), self.tabs.count() - 1)); self.tabs.currentChanged.connect(self._tab_changed)
        b = QPushButton('변경 적용'); b.setObjectName('Primary'); b.clicked.connect(self.apply); right.addWidget(b)
        # 03-11 단축키 후보: 이 화면 안에서만 (편집기와 충돌 방지). Ctrl+F는 전역 찾기가 이 화면에서 검색창으로 보낸다.
        for key, fn in (('Ctrl+N', self.add), ('Ctrl+D', self.dup), ('F2', self.rename_focus), ('F5', self.refresh)):
            QShortcut(QKeySequence(key), self, activated=fn, context=Qt.WidgetWithChildrenShortcut)
        for key, fn in (('Delete', self.trash), ('Return', self.open_detail), ('Enter', self.open_detail), ('Escape', self.clear_filter)):
            QShortcut(QKeySequence(key), self.list, activated=fn, context=Qt.WidgetShortcut); QShortcut(QKeySequence(key), self.table, activated=fn, context=Qt.WidgetShortcut)
        self.show_photo()

    # ---------------------------------------------------------- helpers
    def wid(self): return self.app.work.id if self.app.work else None

    def selected_ids(self):
        ids = [it.data(Qt.UserRole) for it in self.list.selectedItems() if it.data(Qt.UserRole)]
        return ids or ([self.cid] if self.cid else [])

    def focus_search(self): self.search.setFocus(); self.search.selectAll()
    def rename_focus(self):
        if self.cid: self.show_profile(True); self.name.setFocus(); self.name.selectAll()
    def open_detail(self):
        if self.cid: self.show_profile(True); self.tabs.setCurrentIndex(0); self.name.setFocus()
    def clear_filter(self):
        if self.search.text(): self.search.clear()
        else: self.list.clearSelection()

    def focus_field(self, key):
        g = key.split(':')[0]
        if key == 'A:역할': self.role.setFocus(); return
        if self.cid: self.show_profile(True)
        if g in self.field_tab: self.tabs.setCurrentIndex(self.field_tab[g])
        e = self.fields.get(key)
        if e: e.setFocus()

    def _view_filter(self, *_):
        s = self.app.settings; s.set('char_view', self.view.currentData()); s.save(); self.refresh()

    def _tab_changed(self, i):
        s = self.app.settings; s.set('char_tab', i); s.save(); self.refresh_char_views()

    def refresh_char_views(self):
        """지금 보이는 읽기 전용 보기 탭만 다시 그린다 (같은 인물 ID·같은 원본)."""
        w = self.app.work; cur = self.tabs.currentWidget()
        if cur not in (self.magazine, self.board, self.history_tab): return
        if not (w and self.cid):
            if hasattr(cur, 'view'): cur.view.setHtml('<p>인물을 고르세요.</p>')
            return
        cur.show_char(w, self.cid, w.profile_at(self.cid, self.period))

    def _arch_ac(self, v):
        s = self.app.settings; s.set('char_archived_autocomplete', bool(v)); s.save()

    def _sel_count(self):
        n = len(self.list.selectedItems()); total = getattr(self, '_total', self.list.count())
        self.count.setText(f'인물 {total}명' + (f' · {n}명 선택 (우클릭: 한꺼번에 바꾸기)' if n > 1 else ''))

    def _remember(self, cid):
        s = self.app.settings; w = self.wid()
        if not w: return
        rec = dict(s.get('char_recent')); lst = [c for c in rec.get(w, []) if c != cid]; rec[w] = ([cid] + lst)[:10]
        last = dict(s.get('char_last')); last[w] = cid
        s.set('char_recent', rec); s.set('char_last', last); s.save()

    # ---------------------------------------------------------- images (3-2, 3-4, 12-8)
    def _view_changed(self, *_):
        s = self.app.settings; s.set('char_thumb_size', self.thumb.currentData()); s.set('char_image_ratio', self.ratio.currentData()); s.save(); self.refresh()

    def _sync_star(self, on=None):
        on = self.fav_cb.isChecked(); self.star_btn.blockSignals(True); self.star_btn.setChecked(on); self.star_btn.blockSignals(False)
        self.star_btn.setText('★' if on else '☆'); self._star_icon()

    def _star_icon(self):
        try:
            import ui_icons
            from ui_theme import palette
            pal = palette(self.app.settings.get('theme'), self.app.mode)
            ic = ui_icons.icon('star', pal['text'], 18)
            if ic is not None: self.star_btn.setIcon(ic); self.star_btn.setText('')
            for b_, nm in ((self.photo_btn, 'action_edit'), (self.photo_del, 'action_trash')):
                ic = ui_icons.icon(nm, pal['text'], 16)
                if ic is not None: b_.setIcon(ic); b_.setIconSize(QSize(16, 16))
        except Exception: pass

    def show_photo(self):
        from ui_charimages import char_pixmap
        w = self.app.work; period = getattr(self, 'period', None)
        png = (w.period_image(period) or w.main_image(self.cid)) if (w and self.cid and period) else (w.main_image(self.cid) if (w and self.cid) else None)
        own = bool(w and period and w.period_image(period))
        self.photo.setPixmap(char_pixmap(png, QSize(120, 160), self.app.settings.get('char_image_ratio')))
        what = '시기 이미지' if period else '대표 이미지'
        self.photo_btn.setText(f'{what} 바꾸기…' if (own if period else png) else f'{what} 등록…'); self.photo_del.setEnabled(own if period else bool(png))
        self.photo_btn.setEnabled(bool(w and self.cid)); self.photo_del.setVisible(self.photo_del.isEnabled())
        self.photo_btn.setToolTip(self.photo_btn.text().rstrip('…') + ' — ' + self._img_tip); self.photo_btn.setAccessibleName(self.photo_btn.text())
        self.photo_del.setToolTip(f'{what} 지우기'); self.photo_del.setAccessibleName(f'{what} 지우기'); self._star_icon()

    def view_photo(self):
        from ui_charimages import ImageViewer
        w = self.app.work
        if w and self.cid: ImageViewer(w.main_image(self.cid), self.name.text(), self).exec()

    def pick_photo(self):
        from ui_charimages import pick_image, MAIN_LONG_SIDE
        w = self.app.work
        if not w or not self.cid: return
        data = pick_image(self, MAIN_LONG_SIDE)
        if not data: return
        if self.period:
            w.set_period_image(self.period, data); self.app.changed(); self.show_photo(); self.periods_tab.fill(); return
        try: w.set_main_image(self.cid, data)
        except ValueError: QMessageBox.warning(self, '대표 이미지', '이 작품에 등록할 수 있는 이미지 수(400장)를 넘었습니다.'); return
        self.images_changed(); self.show_photo()

    def delete_photo(self):
        w = self.app.work
        if not w or not self.cid: return
        if self.period:
            if confirm(self, '시기 이미지 지우기', '이 시기의 이미지를 지우고 대표 이미지를 보여 줍니다.'): w.set_period_image(self.period, None); self.app.changed(); self.show_photo(); self.periods_tab.fill()
            return
        if not confirm(self, '대표 이미지 지우기', '대표 이미지를 지우고 기본 실루엣을 표시합니다. 원본 파일은 그대로 남습니다.'): return
        w.delete_main_image(self.cid, confirmed=True); self.images_changed(); self.show_photo()

    def images_changed(self):
        self.app.changed(); self.refresh()

    # ---------------------------------------------------------- list
    def refresh(self):
        w = self.app.work; self.list.blockSignals(True); self.list.clear()
        if w:
            if self.cid is None:
                self.cid = self.app.settings.get('char_last').get(w.id)        # 작업 위치 기억
            import charsearch
            q = self.search.text().strip(); view = self.view.currentData(); scope = self.scope.currentData(); exact = self.exact.isChecked()
            ids = {c['id'] for c in w.speaker_candidates(q, None, 10000, include_archived=True)} if q and scope == 'name' and not exact else None
            self._hits = {}; sort = self.sort.currentData(); need_app = sort in ('lines', 'scenes', 'first', 'last') or self.filters.get('lines') or self.filters.get('episode')
            appear = charsearch.appearance(w) if need_app else {}
            aliases = {}
            for cid, n in w.db.execute('SELECT cid,name FROM name_alias WHERE active=1'): aliases.setdefault(cid, []).append(n)
            trash = self.show_trash.isChecked()
            self.trash_btn.setText('선택 인물 복원' if trash else '휴지통으로'); self.view.setEnabled(not trash)
            from ui_charimages import char_pixmap, thumb_size, THUMB
            ratio = self.app.settings.get('char_image_ratio'); size = thumb_size(THUMB.get(self.app.settings.get('char_thumb_size'), 64), ratio)
            self.list.setIconSize(size); imgs = w.main_image_map(); flags = w.char_flags()
            usage = w.char_usage() if view == 'unused' else {}; related = w.related_ids() if view == 'norel' else set()
            recent = self.app.settings.get('char_recent').get(w.id, [])
            rows = []
            for c in w.characters(include_deleted=True):
                if c['deleted'] != trash: continue
                f = flags.get(c['id'], {}); p = w.profile(c['id'])
                if q:
                    hits = charsearch.match(p, aliases.get(c['id'], []), q, scope, exact)
                    if ids is not None and c['id'] in ids and not hits: hits = ['이름']
                    if not hits: continue
                    self._hits[c['id']] = hits
                if not trash and not charsearch.passes(c, p, f, flags, c['id'] in imgs, appear.get(c['id']), self.filters): continue
                if not trash:
                    if view == 'archived':
                        if not f.get('archived'): continue
                    elif f.get('archived'): continue
                    if view == 'favorite' and not f.get('favorite'): continue
                    if view == 'temporary' and not f.get('temporary'): continue
                    if view == 'unused' and c['id'] in usage: continue
                    if view == 'norel' and c['id'] in related: continue
                    if view == 'recent' and c['id'] not in recent: continue
                key = (recent.index(c['id']),) if view == 'recent' else (not f.get('pinned'), not f.get('favorite'), c['name'], c['id'])
                rows.append((key, c, f, charsearch.sort_key(sort, c, p, f, appear.get(c['id']))))
            if sort == 'default' or view == 'recent': rows.sort(key=lambda r: r[0])
            else: rows = charsearch.order([(r[3], (r[1]['name'], r[1]['id']), r) for r in rows], sort, self.desc.isChecked())
            rows = [r[:3] for r in rows]
            nf = len(charsearch.active_filters(self.filters)); self.filter_btn.setText(f'필터({nf})…' if nf else '필터…')
            self._fill_items(w, rows, flags, imgs, size, ratio, grouped=view != 'recent' and not trash)
        self.list.blockSignals(False)
        cur = self.list.currentItem()
        if cur is None and self.cid: self.cid = None
        self._sel_count(); self.select(cur, remember=False)

    # ---------------------------------------------------------- 3-5 검색·필터·정렬
    def _search_opts(self, *_):
        st = self.app.settings
        st.set('char_search_scope', self.scope.currentData()); st.set('char_search_exact', self.exact.isChecked())
        st.set('char_sort', self.sort.currentData()); st.set('char_sort_desc', self.desc.isChecked()); st.save(); self.refresh()

    def edit_filters(self):
        from ui_charsearch import CharFilterDialog
        import charsearch
        w = self.app.work
        if not w: return
        ps = [w.profile(c['id']) for c in w.characters()]
        genders = sorted({p['A:성별'] for p in ps if p.get('A:성별')})
        alive = list(charsearch.ALIVE_STATES) + sorted({p['J:생존 상태'] for p in ps if p.get('J:생존 상태')} - set(charsearch.ALIVE_STATES))
        d = CharFilterDialog(self, self.filters, genders, alive)
        if d.exec() == QDialog.Accepted: self.filters = d.values(); self.refresh()

    def saved_filters_dialog(self):
        from ui_charfilters import SavedFiltersDialog
        if self.app.work: SavedFiltersDialog(self).exec()

    def set_filters(self, **kw):
        import charsearch
        self.filters = dict(charsearch.EMPTY_FILTERS, **kw); self.refresh()

    # ---------------------------------------------------------- 3-4·12-8 보기 방식
    def _fill_items(self, w, rows, flags, imgs, size, ratio, grouped):
        from ui_charimages import char_pixmap
        from ui_charlist import role_color, with_role_bar, swatch as swatch_pm
        from PySide6.QtGui import QColor
        self._total = len(rows)
        from characters import ROLES
        mode = self.display.currentData(); card = mode == 'card'; st = self.app.settings
        self.list.setViewMode(QListWidget.IconMode if card else QListWidget.ListMode)
        self.list.setFlow(QListWidget.LeftToRight if card else QListWidget.TopToBottom); self.list.setWrapping(card)
        self.list.setResizeMode(QListWidget.Adjust); self.list.setMovement(QListWidget.Static); self.list.setWordWrap(card); self.list.setSpacing(4 if card else 0)
        profiles = {c['id']: w.profile(c['id']) for _k, c, _f in rows}
        def icon(cid, role):
            im = imgs.get(cid, (None, None)); return QIcon(with_role_bar(char_pixmap(im[1], size, ratio, im[0]), role_color(st, role)))
        def item(c, f):
            tags = [t for t, on in (('고정', f.get('pinned')), ('즐겨찾기', f.get('favorite')), ('임시', f.get('temporary')), ('보관함', f.get('archived'))) if on]
            p = profiles[c['id']]
            if card:
                extra = ' · '.join(x for x in (p.get('A:나이', ''), p.get('C:직업', '')) if x)
                text = '\n'.join(x for x in (c['name'], p.get('A:표시명', ''), c['role'] + (f' · {extra}' if extra else ''), ('[' + ' · '.join(tags) + ']') if tags else '') if x)
            else:
                text = f"{c['name']}   ·  {c['role']}" + (f"   [{' · '.join(tags)}]" if tags else '')
            hits = getattr(self, '_hits', {}).get(c['id'])
            if hits and hits != ['이름']: text += ('\n' if card else '   ') + '[일치: ' + ', '.join(hits[:3]) + ']'
            it = QListWidgetItem(icon(c['id'], c['role']), text); it.setData(Qt.UserRole, c['id'])
            if card:
                it.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop); fm = self.list.fontMetrics()
                it.setSizeHint(QSize(max(size.width() + 24, 132), size.height() + fm.height() * text.count('\n') + fm.height() + 18))
            return it
        groups = []
        if grouped and self.group.currentData() == 'role':
            by = {}
            for r in rows: by.setdefault('임시' if r[2].get('temporary') else r[1]['role'], []).append(r)
            groups = [(g, by[g]) for g in list(ROLES) + ['임시'] if g in by]          # 빈 묶음 숨김, 임시 분리
        else:
            groups = [(None, rows)]
        collapsed = set(st.get('char_group_collapsed'))
        for g, rs in groups:
            if g is not None:
                h = QListWidgetItem(f"{'▸' if g in collapsed else '▾'}  {g}  ({len(rs)})"); h.setFlags(Qt.ItemIsEnabled); h.setData(Qt.UserRole + 1, g)
                f = h.font(); f.setBold(True); h.setFont(f)
                if card:      # 카드형: 제목 줄은 한 줄 전체, 아이콘 없이 역할 색 글자
                    h.setForeground(role_color(st, g).darker(160) if g in ROLES else QColor('#5E5B50')); h.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                    h.setSizeHint(QSize(max(200, self.list.viewport().width() - 16), self.list.fontMetrics().height() + 10))
                else: h.setIcon(QIcon(swatch_pm(role_color(st, g) if g in ROLES else QColor('#8A8778'))))
                self.list.addItem(h)
                if g in collapsed: continue
            for _k, c, f in rs:
                it = item(c, f); self.list.addItem(it)
                if c['id'] == self.cid: self.list.setCurrentItem(it)
        self.list_stack.setCurrentWidget(self.table if mode == 'table' else self.list)
        if mode == 'table':
            usage = w.char_usage()
            self.table.fill([(c['id'], c['name'], c['role'], profiles[c['id']], f) for _k, c, f in rows], usage, lambda cid: self.app.char_icon(cid))
            if self.cid: self.table.select_ids({self.cid})

    def _display_changed(self, *_):
        s = self.app.settings; s.set('char_display', self.display.currentData()); s.set('char_group', self.group.currentData()); s.save(); self.refresh()

    def show_profile(self, on=True):
        """오른쪽 자세한 내용 칸 열기/닫기 (화면 표시만, 선택·자료는 그대로)."""
        on = bool(on and self.cid); self._profile_open = on; self.profile_box.setVisible(on)
        try:
            ic = __import__('ui_icons').icon('tool_close', self.palette().color(self.foregroundRole()).name(), 16)
            if ic is not None: self.profile_close.setIcon(ic); self.profile_close.setText('')
        except Exception: pass
        if not on: self.list.clearSelection()

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.Resize and obj is self.list.viewport() and self.list.viewMode() == QListWidget.IconMode:
            w = max(200, self.list.viewport().width() - 16); changed = False
            for i in range(self.list.count()):
                h = self.list.item(i)
                if h.data(Qt.UserRole + 1) is not None and h.sizeHint().width() != w:
                    h.setSizeHint(QSize(w, h.sizeHint().height())); changed = True
            if changed: self.list.doItemsLayout()
        return super().eventFilter(obj, e)

    def _header_clicked(self, it):
        g = it.data(Qt.UserRole + 1) if it else None
        if not g: return
        s = self.app.settings; col = list(s.get('char_group_collapsed'))
        col = [x for x in col if x != g] if g in col else col + [g]
        s.set('char_group_collapsed', col); s.save(); self.refresh()

    def _table_sel(self):
        ids = self.table.ids()
        if not ids: return
        r = self.table.currentRow(); cur = self.table.item(r, 0).data(Qt.UserRole) if r >= 0 and self.table.item(r, 0) else ids[0]
        if cur not in ids: cur = ids[0]
        items = {self.list.item(i).data(Qt.UserRole): self.list.item(i) for i in range(self.list.count()) if self.list.item(i).data(Qt.UserRole)}
        if cur in items: self.list.setCurrentItem(items[cur])
        self.list.blockSignals(True)
        for cid, it in items.items(): it.setSelected(cid in ids)
        self.list.blockSignals(False); self._sel_count()

    def edit_state_colors(self):
        from ui_statecolors import StateColorDialog
        d = StateColorDialog(self.app.settings, self)
        if d.exec() != QDialog.Accepted: return
        self.app.settings.set('work_state_colors', d.values()); self.app.settings.save(); self.refresh()

    def edit_role_colors(self):
        from ui_charlist import RoleColorDialog
        d = RoleColorDialog(self.app.settings, self)
        if d.exec() != QDialog.Accepted: return
        self.app.settings.set('role_colors', d.values()); self.app.settings.save(); self.refresh()

    def _fill_cols_menu(self):
        from ui_charlist import TABLE_COLS
        m = self.cols_menu; m.clear(); cur = self.table.columns()
        for k, n in TABLE_COLS:
            a = m.addAction(n); a.setCheckable(True); a.setChecked(k in cur); a.setEnabled(k != 'name')
            a.toggled.connect(lambda on, k=k: self.set_table_col(k, on))

    def set_table_col(self, k, on):
        from ui_charlist import TABLE_COLS
        cur = self.table.columns(); cur = [x for x in cur if x != k] + ([k] if on else [])
        order = [x for x, _ in TABLE_COLS]; cur = sorted(set(cur) | {'name'}, key=order.index)
        self.app.settings.set('char_table_cols', cur); self.app.settings.save(); self.refresh()

    def select(self, it, _prev=None, remember=True):
        w = self.app.work
        if it is not None and it.data(Qt.UserRole) is None and it.data(Qt.UserRole + 1): return      # 묶음 제목 줄
        if not it or not w:
            self.cid = None; self.name.clear(); self.period = None; self.refresh_periods(); self.profile_box.hide(); self._profile_open = False
            for e in self.fields.values(): e.clear()
            self.usage.setText(''); self.show_photo(); self.refs.fill(); self._fill_tabs(); return
        self.cid = it.data(Qt.UserRole); p = w.profile(self.cid)
        self.name.setText(p['A:이름']); self.role.setCurrentText(p['A:역할'])
        for k, e in self.fields.items(): e.setText(p.get(k, ''))
        f = w.char_flags().get(self.cid, {})
        for k, cb in (('favorite', self.fav_cb), ('pinned', self.pin_cb), ('temporary', self.temp_cb)):
            cb.blockSignals(True); cb.setChecked(bool(f.get(k))); cb.blockSignals(False)
        self._sync_star()
        n, scenes = w.impact(self.cid); rel = self.cid in w.related_ids()
        self.usage.setText(f"대사 {n}개 · 씬 {scenes}개 · 관계 {'있음' if rel else '미등록'}" + (' · 보관함' if f.get('archived') else ''))
        self.period = None; self.refresh_periods()
        self.show_photo(); self.refs.fill(); self._fill_tabs()
        if remember: self._remember(self.cid)

    def _fill_tabs(self):
        self.completion.fill(); self.fields_tab.fill(); self.memo.fill(); self.scenes.fill(); self.periods_tab.fill(); self.speech.fill(); self.lines.fill()

    # ---------------------------------------------------------- 시기별 프로필 (3-2, 12-8 '시기별 프로필 상단 선택')
    def refresh_periods(self, select=None):
        w = self.app.work; keep = select or self.period
        self.period_box.blockSignals(True); self.period_box.clear(); self.period_box.addItem('공통 (모든 시기)', None)
        if w and self.cid:
            for p in w.periods(self.cid): self.period_box.addItem(p['name'], p['id'])
        i = self.period_box.findData(keep) if keep else 0
        self.period_box.setCurrentIndex(max(0, i)); self.period_box.blockSignals(False)
        self.period_box.setEnabled(self.period_box.count() > 1)
        self._period_changed()

    def _period_changed(self, *_):
        self.period = self.period_box.currentData()
        from speech import PERIOD_KEYS
        w = self.app.work
        if not (w and self.cid): return
        p = w.profile_at(self.cid, self.period); own = {}
        if self.period:
            own = next((x['data'] for x in w.periods(self.cid) if x['id'] == self.period), {})
        for k, e in self.fields.items():
            e.setText(p.get(k, '')); on = (not self.period) or k in PERIOD_KEYS; e.setEnabled(on)
            e.setStyleSheet('font-weight: 700;' if k in own else '')
        self.name.setEnabled(not self.period); self.role.setEnabled(not self.period)
        self.refresh_char_views()
        self.period_note.setText(f'"{self.period_box.currentText()}" 시기 보기: 굵은 칸은 이 시기에 따로 적은 값, 나머지는 공통 정보입니다. 시기마다 다를 수 있는 칸만 고칠 수 있습니다.' if self.period else '')
        self.show_photo()

    def set_flag(self, k, v):
        w = self.app.work
        if not w or not self.cid: return
        w.set_char_flags([self.cid], **{k: bool(v)}); self.app.changed(); self.refresh()

    def context_menu(self, pos):
        """빠른 정보 수정·일괄 작업 (여러 명 선택 가능)."""
        from PySide6.QtWidgets import QMenu
        w = self.app.work; ids = self.selected_ids()
        if not w or not ids or self.show_trash.isChecked(): return
        f = w.char_flags(); n = len(ids); m = QMenu(self)
        m.addSection(f'{n}명 선택' if n > 1 else w.profile(ids[0])['A:이름'])
        all_on = lambda k: all(f.get(c, {}).get(k) for c in ids)
        m.addAction('즐겨찾기 해제' if all_on('favorite') else '즐겨찾기', lambda: self.batch(favorite=not all_on('favorite')))
        m.addAction('고정 해제' if all_on('pinned') else '목록 위에 고정', lambda: self.batch(pinned=not all_on('pinned')))
        m.addAction('보관함에서 꺼내기' if all_on('archived') else '보관함으로', lambda: self.batch(archived=not all_on('archived')))
        m.addAction('임시 표시 해제' if all_on('temporary') else '임시로 표시', lambda: self.batch(temporary=not all_on('temporary')))
        rm = m.addMenu('역할 바꾸기')
        for r in ROLES: rm.addAction(r, lambda r=r: self.batch_role(r))
        m.addSeparator()
        if n == 1: m.addAction('이름 바꾸기  F2', self.rename_focus); m.addAction('복제  Ctrl+D', self.dup)
        if 2 <= n <= 4: m.addAction('선택한 인물 비교…', self.compare)
        m.addAction('휴지통으로  Delete', self.trash)
        m.exec(self.list.mapToGlobal(pos))

    def batch(self, **flags):
        w = self.app.work; ids = self.selected_ids()
        if not w or not ids: return
        w.set_char_flags(ids, **flags); self.app.changed(); self.refresh()
        if 'archived' in flags: self.app.toast(f"{len(ids)}명을 보관함으로 옮겼습니다" if flags['archived'] else f"{len(ids)}명을 보관함에서 꺼냈습니다")

    def batch_role(self, role):
        w = self.app.work; ids = self.selected_ids()
        if not w or not ids: return
        w.set_roles(ids, role); self.app.changed(); self.refresh()

    # ---------------------------------------------------------- edit
    def apply(self):
        w = self.app.work
        if not w or not self.cid: return
        if self.period:
            from speech import PERIOD_KEYS
            common = w.profile(self.cid)
            data = {k: e.text() for k, e in self.fields.items() if k in PERIOD_KEYS and e.text().strip() and e.text() != common.get(k, '')}
            try: w.update_period(self.period, data=data)
            except ValueError: QMessageBox.warning(self, '적용 실패', '시기 정보를 저장하지 못했습니다.'); return
            self.app.changed(); self._period_changed(); self.periods_tab.fill(); return
        changes = {k: e.text() for k, e in self.fields.items()}; changes['A:이름'] = self.name.text(); changes['A:역할'] = self.role.currentText()
        try:
            w.update_profile(self.cid, changes)
        except Duplicate:
            if not confirm(self, '동명이인 확인', '같은 이름의 인물이 이미 있습니다. 별도 인물로 저장할까요? (기존 원고 본문은 바뀌지 않습니다)'): return
            w.update_profile(self.cid, changes, allow_duplicate=True)
        except ValueError:
            QMessageBox.warning(self, '적용 실패', '이름은 비워 둘 수 없습니다.'); return
        self.app.changed(); self.refresh()

    def _new(self, name, make):
        """3-3 이름 중복 확인을 거쳐 인물을 만든다. make(allow_duplicate, name) → cid.
        정확한 중복이면 작가가 고른다: 취소 / 이름 바꾸기 / 기존 인물 휴지통 검토 / 동명이인으로 등록. 비슷한 이름은 안내만."""
        import namecheck
        from ui_namecheck import DuplicateNameDialog
        w = self.app.work
        while True:
            hits = namecheck.check(w, name); exact = [h for h in hits if h['kind'] == 'exact']
            if not exact: break
            d = DuplicateNameDialog(self, w, name, exact)
            if d.exec() != QDialog.Accepted or d.choice == 'cancel': return None
            if d.choice == 'rename': name = d.new_name; continue
            if d.choice == 'trash':
                gone = d.trash_target
                if not self._trash_reviewed(gone): continue
                self.app.toast(f'기존 인물을 휴지통으로 옮겼습니다 (복원 가능)')
                continue
            break                                                     # 'allow': 동명이인(별도 ID)으로 등록
        try: cid = make(bool(exact), name)
        except Duplicate: cid = make(True, name)
        similar = [h for h in namecheck.check(w, name, exclude=cid) if h['kind'] == 'similar']
        if similar: self.app.toast('비슷한 이름이 있습니다: ' + ', '.join(h['value'] for h in similar[:3]) + (' 외' if len(similar) > 3 else ''))
        self.cid = cid
        if self.view.currentData() not in ('all',) and not self.show_trash.isChecked(): self.view.setCurrentIndex(0)
        self.app.changed(); self.refresh(); self.show_profile(True); return cid

    def add(self, temporary=False):
        w = self.app.work
        if not w: return
        name, ok = QInputDialog.getText(self, '임시 인물 등록' if temporary else '인물 추가', '이름')
        if not ok or not name.strip(): return
        self._new(name.strip(), lambda dup, n: w.add_character(n, allow_duplicate=dup, temporary=bool(temporary)))

    def bulk_add(self):
        from ui_charextras import BulkAddDialog
        w = self.app.work
        if not w: return
        d = BulkAddDialog(self)
        if d.exec() != QDialog.Accepted: return
        added, skipped = w.add_characters_bulk(d.names(), temporary=d.temp.isChecked())
        if added: self.cid = added[0]; self.app.changed()
        self.refresh()
        QMessageBox.information(self, '여러 명 등록', f'{len(added)}명을 등록했습니다.' + (f'\n이미 있어서 건너뜀: {", ".join(skipped[:20])}' if skipped else ''))

    def from_unregistered(self):
        from ui_charextras import UnregisteredDialog
        w = self.app.work
        if not w: return
        d = UnregisteredDialog(w, self)
        if d.exec() != QDialog.Accepted or not d.names(): return
        added, skipped = w.add_characters_bulk(d.names())
        if added: self.cid = added[0]; self.app.changed()
        self.refresh()
        self.app.toast(f'미등록 화자 {len(added)}명을 인물로 등록했습니다 (원고 글자는 그대로)')

    def add_from_template(self):
        w = self.app.work
        if not w: return
        ts = w.char_templates()
        if not ts: QMessageBox.information(self, '템플릿', '저장된 인물 템플릿이 없습니다. 인물을 고른 뒤 도구 > "선택 인물을 템플릿으로 저장"을 써 보세요.'); return
        t, ok = QInputDialog.getItem(self, '템플릿으로 등록', '템플릿', [x['name'] for x in ts], 0, False)
        if not ok: return
        tid = ts[[x['name'] for x in ts].index(t)]['id']
        name, ok = QInputDialog.getText(self, '템플릿으로 등록', '새 인물 이름')
        if not ok or not name.strip(): return
        self._new(name.strip(), lambda dup, n: w.add_from_template(tid, n, allow_duplicate=dup))

    def save_template(self):
        w = self.app.work
        if not w or not self.cid: return
        name, ok = QInputDialog.getText(self, '템플릿으로 저장', '템플릿 이름 (이름·별명은 넣지 않습니다)')
        if not ok or not name.strip(): return
        try: w.save_char_template(name.strip()[:60], self.cid)
        except ValueError: QMessageBox.warning(self, '템플릿', '템플릿 이름을 확인해 주세요.'); return
        self.app.changed(); self.app.toast('인물 템플릿 저장')

    def delete_template(self):
        w = self.app.work
        if not w: return
        ts = w.char_templates()
        if not ts: return
        t, ok = QInputDialog.getItem(self, '템플릿 지우기', '템플릿', [x['name'] for x in ts], 0, False)
        if not ok or not confirm(self, '템플릿 지우기', f'"{t}" 템플릿을 지웁니다. 이 템플릿으로 만든 인물은 그대로입니다.'): return
        w.delete_char_template(ts[[x['name'] for x in ts].index(t)]['id'], confirmed=True); self.app.changed()

    def compare(self):
        from ui_charextras import CompareDialog
        w = self.app.work
        if not w: return
        ids = [c for c in self.selected_ids()][:4]
        if len(ids) < 2:
            others = [c['id'] for c in w.characters() if c['id'] not in ids]
            ids = (ids + others)[:2]
        if len(ids) < 2: QMessageBox.information(self, '인물 비교', '비교하려면 인물이 두 명 이상 있어야 합니다.'); return
        keys = [k for k in (self.app.settings.get('char_required') or []) if k in self.fields or k == 'A:역할'] or ['A:역할', 'A:성별', 'A:나이', 'A:한 줄 소개', 'C:직업', 'D:성격', 'G:말투', 'H:목표']
        CompareDialog(w, ids, keys, self).exec()

    def export_profiles(self):
        """09: 인물 프로필 출력 (PDF·DOCX·TXT·XLSX·CSV). 비밀·메모·이미지 기본 제외."""
        from ui_dataexport import CharExportDialog
        if not self.app.work: return None
        self.app.editor_flush()
        listed = [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count()) if self.list.item(i).data(Qt.UserRole)]
        sel = [i for i in self.selected_ids() if i] if not self.show_trash.isChecked() else []
        d = CharExportDialog(self, self.app, sel, [] if self.show_trash.isChecked() else listed); d.exec(); return d

    def export_backup(self):
        from ui_charextras import BackupDialog
        from ui_storage import ask_save_path
        w = self.app.work
        if not w or not self.cid: return
        name = w.profile(self.cid)['A:이름']; d = BackupDialog(name, self)
        if d.exec() != QDialog.Accepted: return
        parts, groups = d.chosen()
        if not parts: return
        path = ask_save_path(self, f'인물_{self.cid[:8]}.dschar', '인물 개별 백업 (*.dschar)')
        if not path: return
        try:
            raw = w.export_character(self.cid, parts, groups); tmp = Path(str(path) + '.tmp'); tmp.write_bytes(raw); tmp.replace(path)
        except (OSError, ValueError):
            QMessageBox.warning(self, '개별 백업', '파일을 저장하지 못했습니다. 작품은 그대로입니다.'); return
        self.app.toast(f'인물 개별 백업 완료 · {Path(path).name}')

    def import_backup(self):
        from ui_charextras import RestoreDialog
        w = self.app.work
        if not w: return
        path, _ = QFileDialog.getOpenFileName(self, '개별 백업 불러오기', '', '인물 개별 백업 (*.dschar)')
        if not path: return
        try:
            raw = Path(path).read_bytes(); doc = w.read_character_backup(raw)
        except (OSError, ValueError):
            QMessageBox.warning(self, '개별 백업', '열 수 없는 파일입니다. 다른 데이터 폴더 비밀번호로 만들었거나 손상된 파일일 수 있습니다.'); return
        d = RestoreDialog(doc, self)
        if d.exec() != QDialog.Accepted: return
        mode = d.mode.currentData()
        if mode == 'new' and w.duplicate(doc.get('name', '')) and not confirm(self, '동명이인 확인', f'"{doc.get("name")}" 이름의 인물이 이미 있습니다. 새 인물(동명이인)로 추가할까요?'): return
        try: self.cid = w.restore_character_backup(raw, mode)
        except ValueError: QMessageBox.warning(self, '개별 백업', '불러오지 못했습니다(이미지 수 한도 등). 작품은 바뀌지 않았습니다.'); return
        self.app.changed(); self.refresh(); self.app.toast('인물 개별 백업 불러오기 완료')

    def dup(self):
        """03-9 복제: 새 ID·독립 데이터, 이름 기본 '원본명 - 복제본', 선택 항목, 이름 중복 검사."""
        w = self.app.work
        if not w or not self.cid: return
        from ui_charlife import DuplicateCharDialog
        src = self.cid; p = w.profile(src); d = DuplicateCharDialog(self, p['A:이름'])
        if d.exec() != QDialog.Accepted: return
        name, keep = d.values()
        if not name: return
        def make(dup, n):
            new = w.duplicate_character(src)
            changes = {k: p.get(k, '') for k in keep}
            if n != w.profile(new)['A:이름']: changes['A:이름'] = n
            if changes: w.update_profile(new, changes, allow_duplicate=True)
            return new
        self._new(name, make)

    def appearance_table(self):
        """3-8 출연 현황표: 인물 × 회차/씬, 등장 방식 직접 지정."""
        if not self.app.work: return
        from ui_appearance import AppearanceDialog
        d = AppearanceDialog(self, self.app); d.openScene.connect(self.app.open_scene); d.exec()

    def profile_history(self):
        if not self.app.work or not self.cid: return
        from ui_charlife import ProfileHistoryDialog
        d = ProfileHistoryDialog(self, self.app.work, self.cid); d.exec()
        if d.changed: self.app.changed(); self.refresh()

    def trash_manager(self):
        if not self.app.work: return
        from ui_charlife import CharTrashDialog
        d = CharTrashDialog(self, self.app); d.exec()
        if d.changed: self.refresh()

    def _trash_reviewed(self, cid):
        """3-3: 이름이 겹친 기존 인물 삭제는 영향을 보여 준 뒤 따로 승인받고 휴지통으로만 옮긴다(자동 삭제 없음)."""
        w = self.app.work; n, scenes = w.impact(cid); name = w.profile(cid)['A:이름']
        try: rels = w.db.execute('SELECT COUNT(*) FROM rel_edge WHERE deleted=0 AND (a=? OR b=?)', (cid, cid)).fetchone()[0]
        except Exception: rels = 0
        if not confirm(self, '기존 인물 휴지통 이동', f'기존 인물 "{name}"은(는) 대사 {n}개, 씬 {scenes}개, 관계선 {rels}개에 연결되어 있습니다.\n'
                       '휴지통으로 옮겨도 원고 본문은 바뀌지 않고, 언제든 복원할 수 있습니다. 옮길까요?'): return False
        w.trash_character(cid, confirmed=True); self.app.changed(); return True

    def name_scan(self):
        """3-3 이름 중복 일괄 검사 (이 작품 + 다른 작품 본명·표시명)."""
        if not self.app.work: return
        from ui_namecheck import NameScanDialog
        d = NameScanDialog(self, self.app.work, self.app.store, self.app.work.id)
        d.openChar.connect(self.focus_character); d.exec()

    def focus_character(self, cid):
        self.cid = cid
        if self.show_trash.isChecked(): self.show_trash.setChecked(False)
        self.view.setCurrentIndex(0); self.search.clear(); self.refresh()

    def trash(self):
        w = self.app.work
        if not w or not self.cid: return
        if self.show_trash.isChecked():
            try:
                w.restore_character(self.cid)
            except Duplicate:
                if not confirm(self, '동명이인 확인', '같은 이름의 인물이 이미 있습니다. 그래도 복원할까요? (두 인물은 서로 다른 인물로 유지됩니다)'): return
                w.restore_character(self.cid, allow_duplicate=True)
            self.app.changed(); self.refresh(); return
        ids = self.selected_ids()
        if len(ids) > 1:
            total = sum(w.impact(c)[0] for c in ids)
            if not confirm(self, '인물 휴지통 이동', f'{len(ids)}명을 휴지통으로 옮깁니다. 연결된 대사는 모두 {total}개입니다.\n원고 본문은 바뀌지 않으며 복원할 수 있습니다. 이동할까요?'): return
            for c in ids: w.trash_character(c, confirmed=True)
            self.cid = None; self.app.changed(); self.refresh(); return
        n, scenes = w.impact(self.cid)
        if not confirm(self, '인물 휴지통 이동', f'이 인물은 대사 {n}개, 씬 {scenes}개에 연결되어 있습니다.\n원고 본문은 바뀌지 않으며 복원할 수 있습니다. 이동할까요?'): return
        w.trash_character(self.cid, confirmed=True); self.cid = None; self.app.changed(); self.refresh()

# ======================================================================= backup
# ======================================================================= export
# ======================================================================= settings → ui_settings.py


# ======================================================================= name book (v1.43)
# 이름 모음집 화면은 v1.95부터 ui_names.py (보기 전환·필터·출력이 늘어 분리)
from ui_names import NamesPage  # noqa: E402,F401
