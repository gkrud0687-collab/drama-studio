"""드라마 집필실 v1.42 application entry point (Qt Widgets, offline).

Security notes:
* core.enable_strict(): only the final storage layer, writes only under the OS lock.
* No network modules are imported by the application (see test_v142_security).
* Files are read/written only inside the user-chosen data folder, the bundled assets
  folder, the per-device settings file, and export paths the user picks in a dialog.
"""
import dialogue_types
import workpos
import worktabs
import progress
import os, sys
from pathlib import Path
import core
core.enable_strict()
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QIcon, QFont, QKeySequence, QShortcut, QFontDatabase
from PySide6.QtWidgets import (QApplication, QSizePolicy, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QFrame, QToolButton,
                               QStackedWidget, QSplitter, QLabel, QStatusBar, QMessageBox, QFileDialog, QInputDialog,
                               QLineEdit, QTabWidget, QListWidget, QListWidgetItem, QTreeWidget, QTreeWidgetItem, QPlainTextEdit, QScrollArea, QTabBar, QPushButton, QDialog)
from app_store import StudioCatalog, FolderPassword, cloud_folder_warning
from autosave import Autosave
import openmark, privacy
from draft_recovery import DraftRecovery
from device_settings import DeviceSettings
from ui_theme import palette, stylesheet, MENUS, icon_file, asset_path, APP_VERSION, STATUS
from ui_pages import (HomePage, EditorPage, CharactersPage,
                      NotImplementedPage, NOT_IMPLEMENTED, NamesPage, label, panel)
from ui_relmap import RelationsPage
from ui_sections import EpisodesPage
from ui_planning import PlanningPage, TimelinePage, NotesPage
from ui_records import RecordsPage
from ui_export import ExportPage
from ui_storage import BackupPage, TrashDialog, VersionsDialog
from ui_settings import SettingsPage
from notify import Notifier
from ui_notify import ToastHost, BannerArea, NoticeLogDialog, QuickMemoDialog
import shortcuts as sc

UI_FONTS = ['Pretendard', 'Malgun Gothic', '맑은 고딕', 'Noto Sans CJK KR', 'Noto Sans KR', 'Apple SD Gothic Neo']


def glyph_icon(kind, color, size=20):
    """선 아이콘(그림 파일 없이 그린다): back/fwd(화살표), panel_l/panel_r(좌우 패널 접기), help(물음표 원)."""
    from PySide6.QtGui import QPixmap, QPainter, QPen, QColor, QPainterPath
    from PySide6.QtCore import QRectF, QPointF
    pm = QPixmap(size * 2, size * 2); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); s = size * 2
    pen = QPen(QColor(color)); pen.setWidthF(s * 0.09); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin); p.setPen(pen); p.setBrush(Qt.NoBrush)
    if kind in ('back', 'fwd'):
        d = -1 if kind == 'back' else 1; cx = s / 2
        p.drawLine(QPointF(cx - d * s * 0.28, s / 2), QPointF(cx + d * s * 0.28, s / 2))
        tip = QPointF(cx + d * s * 0.30, s / 2)
        p.drawLine(tip, QPointF(tip.x() - d * s * 0.2, s / 2 - s * 0.2)); p.drawLine(tip, QPointF(tip.x() - d * s * 0.2, s / 2 + s * 0.2))
    elif kind in ('panel_l', 'panel_r'):
        r = QRectF(s * 0.14, s * 0.22, s * 0.72, s * 0.56); p.drawRoundedRect(r, s * 0.08, s * 0.08)
        x = r.left() + r.width() * 0.36 if kind == 'panel_l' else r.right() - r.width() * 0.36
        p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
    elif kind == 'help':
        p.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        path = QPainterPath(); path.moveTo(s * 0.40, s * 0.40); path.cubicTo(s * 0.40, s * 0.22, s * 0.62, s * 0.22, s * 0.62, s * 0.40)
        path.cubicTo(s * 0.62, s * 0.50, s * 0.50, s * 0.50, s * 0.50, s * 0.60); p.drawPath(path)
        p.setBrush(QColor(color)); p.drawEllipse(QPointF(s * 0.50, s * 0.72), s * 0.035, s * 0.035)
    p.end(); pm.setDevicePixelRatio(2.0)
    return QIcon(pm)


class FitScroll(QScrollArea):
    """12-16 (15)(17): 화면을 '최소 크기'까지는 줄여서 창에 맞추고, 그보다 작을 때만 스크롤한다.
    (QScrollArea 기본 동작은 줄바꿈 글이 있으면 '알맞은 높이'로 늘려 작은 창에서 필요 없는 세로 스크롤이 생겼다.)"""
    def __init__(self, w):
        super().__init__(); self._busy = False; self.setFrameShape(QFrame.NoFrame); self.setWidgetResizable(False); self.setWidget(w); w.installEventFilter(self)

    def eventFilter(self, obj, e):
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.LayoutRequest and not self._busy and obj is self.widget(): QTimer.singleShot(0, self, self.fit)   # 이 영역이 지워지면 부르지 않음
        return super().eventFilter(obj, e)

    def resizeEvent(self, e):
        super().resizeEvent(e); self.fit()

    def _min_h(self, w, width):
        lay = w.layout()
        if lay is not None and lay.hasHeightForWidth(): return max(lay.totalMinimumHeightForWidth(width), w.minimumSizeHint().height())
        return w.minimumSizeHint().height()

    def fit(self):
        try: w = self.widget()
        except RuntimeError: return                    # 이미 닫힌 화면
        if w is None or self._busy: return
        self._busy = True
        try:
            avail = self.maximumViewportSize(); sb = self.style().pixelMetric(self.style().PixelMetric.PM_ScrollBarExtent)
            min_w = max(w.minimumSizeHint().width(), w.minimumWidth())
            W = max(avail.width(), min_w); H = max(avail.height(), self._min_h(w, W))
            if H > avail.height() and W == avail.width():          # 세로 스크롤 막대 자리만큼 좁힌다
                W = max(avail.width() - sb, min_w); H = max(avail.height() - (sb if W > avail.width() - sb else 0), self._min_h(w, W))
            elif W > avail.width():
                H = max(avail.height() - sb, self._min_h(w, W))
            if QWidget.width(w) != W or QWidget.height(w) != H: QWidget.resize(w, W, H)    # 화면 객체에 size 같은 속성이 있어도 안전하게
        finally: self._busy = False


class PageStack(QStackedWidget):
    """화면마다 스크롤 영역으로 감싸, 창의 최소 크기가 '가장 큰 화면'에 끌려가지 않게 한다.
    (작은 화면·배율 125%에서도 창이 화면보다 커지지 않고, 넘치는 화면만 스크롤.) 바깥에서는 원래 화면 객체로 다룬다."""
    def __init__(self):
        super().__init__(); self._wrap = {}

    def _wrapped(self, w):
        sa = FitScroll(w); self._wrap[w] = sa; return sa

    def addWidget(self, w): return super().addWidget(self._wrapped(w))
    def insertWidget(self, i, w): return super().insertWidget(i, self._wrapped(w))

    def removeWidget(self, w):
        sa = self._wrap.pop(w, None)
        if sa is None: return super().removeWidget(w)
        super().removeWidget(sa); sa.deleteLater()

    def _unwrap(self, sa):
        return sa.widget() if isinstance(sa, QScrollArea) and sa.widget() in self._wrap else sa

    def currentWidget(self): return self._unwrap(super().currentWidget())
    def widget(self, i): return self._unwrap(super().widget(i))
    def setCurrentWidget(self, w): super().setCurrentWidget(self._wrap.get(w, w))
    def indexOf(self, w): return super().indexOf(self._wrap.get(w, w))


class _MenuBtn(QToolButton):
    """사이드 메뉴 단추: 높이 44(v2.0). 창이 낮으면 최소 26까지 줄어 창 최소 높이를 늘리지 않는다."""
    def sizeHint(self):
        h = super().sizeHint(); return QSize(h.width(), 44)

    def minimumSizeHint(self):
        h = super().minimumSizeHint(); return QSize(h.width(), 26)


class MainWindow(QMainWindow):
    def __init__(self, store, settings):
        super().__init__()
        self.store, self.settings = store, settings
        self._nav = {'list': [], 'pos': -1}
        self.work = None; self.autosave = None; self.zoom = 100; self._char_cache = {}; self._img_cache = None
        self.setWindowTitle(f'드라마 집필실 {APP_VERSION} — 가상 데이터 전용 개발 버전')
        ic = asset_path('app_icon') or (Path(__file__).resolve().parent / 'assets' / 'app_icon' / 'app_icon_main.png')
        if ic and Path(ic).exists(): self.setWindowIcon(QIcon(str(ic)))
        self.resize(1600, 900); self._start_max = False; self._work_menu = None; self._skip_remember = False
        try:   # 2-8 창 크기/위치 (공통 창 설정) — 화면 안으로 배치
            from PySide6.QtGui import QGuiApplication
            screens = [(r.x(), r.y(), r.width(), r.height()) for r in (sc_.availableGeometry() for sc_ in QGuiApplication.screens())]
            g = workpos.place_geom(settings.get('window_geom'), screens)
            if g: self.setGeometry(*g[:4]); self._start_max = g[4]
        except Exception: pass
        QApplication.instance().setProperty('ui_mode', settings.get('mode'))
        from ui_stage import StageRoot
        root = StageRoot(); self.stage_root = root; self.setCentralWidget(root)       # 시작·작품 정보 화면 그림 배경
        h = QHBoxLayout(root); h.setContentsMargins(12, 12, 12, 0); h.setSpacing(10)
        # first sidebar: 13 common menus (12-6)
        self.menu_panel = QFrame(); self.menu_panel.setObjectName('Panel'); self.menu_panel.setProperty('side', True); mv = QVBoxLayout(self.menu_panel); mv.setContentsMargins(6, 10, 6, 10); mv.setSpacing(4); self.menu_panel.setFixedWidth(64 if settings.get('menu_collapsed') else 184)
        self.collapse_btn = QToolButton(); self.collapse_btn.setObjectName('Menu'); self.collapse_btn.setText('≡  접기'); self.collapse_btn.setToolTip('메뉴 접기'); self.collapse_btn.clicked.connect(self.toggle_collapse)
        toprow = QHBoxLayout(); toprow.setContentsMargins(0, 0, 0, 0); toprow.setSpacing(4); toprow.addWidget(self.collapse_btn, 1); mv.addLayout(toprow)
        self.btn_back = QToolButton(); self.btn_back.setObjectName('Mini'); self.btn_back.setToolTip('이전 화면 (Alt+←)'); self.btn_back.clicked.connect(lambda: self.nav_step(-1)); toprow.addWidget(self.btn_back)
        self.btn_fwd = QToolButton(); self.btn_fwd.setObjectName('Mini'); self.btn_fwd.setToolTip('다음 화면 (Alt+→)'); self.btn_fwd.clicked.connect(lambda: self.nav_step(1)); toprow.addWidget(self.btn_fwd)
        from PySide6.QtWidgets import QBoxLayout
        self.panel_row = QBoxLayout(QBoxLayout.LeftToRight); self.panel_row.setContentsMargins(0, 0, 0, 0); self.panel_row.setSpacing(4); mv.addLayout(self.panel_row)   # 작가 요청: 패널 단추를 메뉴 위쪽에
        self.start_btn = _MenuBtn(); self.start_btn.setObjectName('Menu'); self.start_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon); self.start_btn.setIconSize(QSize(24, 24))
        self.start_btn.setText('  시작 화면'); self.start_btn.setToolTip('시작 화면: 작품 고르기(책장)'); self.start_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.start_btn.clicked.connect(lambda: self.show_start()); mv.addWidget(self.start_btn)
        self._start_mode = False
        self.menu_buttons = {}
        for key, name, _ in MENUS:
            b = _MenuBtn(); b.setObjectName('Menu'); b.setCheckable(True); b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            b.setIconSize(QSize(24, 24)); b.setText('  ' + name); b.setToolTip(name); b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            b.clicked.connect(lambda _=False, k=key: self.go(k)); mv.addWidget(b); self.menu_buttons[key] = b
        from ui_header import SideDeco
        self.side_deco = SideDeco(settings.get('mode')); mv.addWidget(self.side_deco, 1)     # 빈 공간을 채우는 그림(공간이 작으면 숨김)
        # 도움말 단추는 작품 이름 줄 오른쪽에 둔다(메뉴 높이를 늘리지 않아 작은 화면에서도 창 최소 높이 그대로).
        brow = QHBoxLayout(); brow.setContentsMargins(0, 0, 0, 0); brow.setSpacing(4); mv.addLayout(brow)
        self.work_label = label('작품 없음', 'Muted'); brow.addWidget(self.work_label, 1)
        brow = self.panel_row
        self.btn_detail = QToolButton(); self.btn_detail.setObjectName('Mini'); self.btn_detail.setCheckable(True); self.btn_detail.setToolTip('왼쪽 회차·씬 패널 접기/펼치기'); self.btn_detail.clicked.connect(lambda: self.toggle_panel('detail')); brow.addWidget(self.btn_detail)
        self.btn_ref = QToolButton(); self.btn_ref.setObjectName('Mini'); self.btn_ref.setCheckable(True); self.btn_ref.setToolTip('오른쪽 참고 패널 접기/펼치기'); self.btn_ref.clicked.connect(lambda: self.toggle_panel('reference'))   # 작가 결정 2026-12-09: 오른쪽 패널 단추는 작품 탭 줄 오른쪽 끝
        self.help_btn = QToolButton(); self.help_btn.setObjectName('Mini'); self.help_btn.setToolTip('도움말 (오프라인) · F1')
        self.help_btn.clicked.connect(lambda: self.show_help()); brow.addWidget(self.help_btn); brow.addStretch(1)
        h.addWidget(self.menu_panel)
        # splitter: detail sidebar | centre | reference panel
        self.split = QSplitter(Qt.Horizontal); h.addWidget(self.split, 1)
        self.detail, dl = panel(); self.detail.setMinimumWidth(200)
        self.close_btns = []
        def _head_row(lay_, title, key):      # 작가 요청 2026-12-09: 패널 제목 오른쪽 × 닫기 단추
            r = QHBoxLayout(); r.setContentsMargins(0, 0, 0, 0); r.addWidget(label(title, 'Heading'), 1)
            b = QToolButton(); b.setObjectName('Mini'); b.setToolTip(f'{title} 패널 닫기 (메뉴 위 패널 단추로 다시 열기)'); b.setAccessibleName(f'{title} 닫기')
            b.setText('×'); b.clicked.connect(lambda: self.toggle_panel(key)); r.addWidget(b, 0, Qt.AlignTop | Qt.AlignRight); self.close_btns.append(b)
            lay_.addLayout(r)
        _head_row(dl, '회차 · 씬', 'detail')
        self.scene_tree = QTreeWidget(); self.scene_tree.setHeaderHidden(True); self.scene_tree.itemClicked.connect(self._tree_clicked); dl.addWidget(self.scene_tree, 1)
        self.split.addWidget(self.detail)
        self.notifier = Notifier(settings); self.banner = BannerArea(self.notifier)
        self.center_frame, cl = panel()
        # 2-8 작품 탭: 한 번에 실제로 열린 작품은 활성 탭 하나. 탭을 바꾸면 저장·위치 기억 후 전환.
        self.tabs = []; self._tab_used = []; self._tab_titles = {}; self._tab_sync = False; self._saved_tabs = []
        tr = QHBoxLayout(); tr.setContentsMargins(0, 0, 0, 0); tr.setSpacing(6)
        self.tabbar = QTabBar(); self.tabbar.setTabsClosable(True); self.tabbar.setMovable(True); self.tabbar.setExpanding(False); self.tabbar.setDocumentMode(True)
        self.tabbar.setElideMode(Qt.ElideRight); self.tabbar.setUsesScrollButtons(True); self.tabbar.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabbar.currentChanged.connect(self._tab_changed); self.tabbar.tabBarClicked.connect(self._tab_changed); self.tabbar.tabCloseRequested.connect(lambda i: self.close_tab(self.tabbar.tabData(i)))
        self.tabbar.tabMoved.connect(self._tab_moved); self.tabbar.customContextMenuRequested.connect(self._tab_menu)
        self.restore_tabs_btn = QPushButton('이전 탭 복원'); self.restore_tabs_btn.clicked.connect(self.restore_tabs); self.restore_tabs_btn.hide()
        tr.addWidget(self.tabbar, 1); tr.addStretch(0); tr.addWidget(self.restore_tabs_btn); tr.addWidget(self.btn_ref, 0, Qt.AlignVCenter); cl.addLayout(tr)
        saved = [t for t in worktabs.clean(settings.get('work_tabs'), settings.get('work_tabs_limit')) if self._exists(t[0])]
        if settings.get('work_tabs_restore') == 'always': self.tabs = saved
        elif settings.get('work_tabs_restore') == 'ask' and saved: self._saved_tabs = saved; self.restore_tabs_btn.show()
        settings.set('work_tabs', self.tabs); self.tabbar.setVisible(bool(self.tabs) and not self._start_mode)
        cl.addWidget(self.banner); self.stack = PageStack(); cl.addWidget(self.stack, 1)
        self.split.addWidget(self.center_frame)
        self.reference, rl = panel(); self.reference.setMinimumWidth(240)
        _head_row(rl, '참고 · 상세 정보', 'reference')
        from ui_fold import Accordion
        self.ref_tabs = Accordion('ref', settings, (0, 1)); rl.addWidget(self.ref_tabs, 1)     # 작가 요청: 탭 대신 제목 줄로 접고 펼치기(여러 칸 함께 펼침 가능)
        self.ref_chars = QListWidget(); self.ref_scene = QLabel(); self.ref_scene.setWordWrap(True); self.ref_scene.setAlignment(Qt.AlignTop)
        self.ref_lines = QListWidget()
        self.ref_tabs.addTab(self.ref_chars, '등장인물'); self.ref_tabs.addTab(self.ref_scene, '씬 정보')
        # 12-7 참고 탭: 작가가 등록한 자료와 구조화된 연결만 보여 준다 (추천·분석 없음)
        self.ref_settings = QListWidget(); self.ref_settings.setWordWrap(True); self.ref_tabs.addTab(self.ref_settings, '설정')
        self.ref_memo = QListWidget(); self.ref_memo.setWordWrap(True); self.ref_tabs.addTab(self.ref_memo, '메모')
        from PySide6.QtWidgets import QTextBrowser
        self.ref_address = QTextBrowser(); self.ref_tabs.addTab(self.ref_address, '호칭')
        self.ref_tabs.addTab(self.ref_lines, '대사 기록')
        self.split.addWidget(self.reference)
        self.split.setSizes([192, 1000, 224]); self.split.setCollapsible(1, False)
        # 패널 너비 기억: 가운데만 늘고 줄게(양쪽 패널은 작가가 끈 너비 그대로), 끌어 바꾸면 화면마다 기억
        self.split.setStretchFactor(0, 0); self.split.setStretchFactor(1, 1); self.split.setStretchFactor(2, 0)
        self._pw_apply = False; self._pw_timer = QTimer(self); self._pw_timer.setSingleShot(True); self._pw_timer.timeout.connect(self._panel_save)
        self.split.splitterMoved.connect(self._panel_moved)
        # pages
        self.home = HomePage(self); self.home.openWork.connect(self.open_work)
        self.editor = EditorPage(self); self.episodes = EpisodesPage(self); self.characters = CharactersPage(self)
        self.backup = BackupPage(self); self.export = ExportPage(self); self.settings_page = SettingsPage(self); self.names = NamesPage(self); self.relations = RelationsPage(self)
        self.planning = PlanningPage(self); self.timeline = TimelinePage(self); self.notes = NotesPage(self); self.records = RecordsPage(self)
        self.pages = {'home': self.home, 'write': self.editor, 'episodes': self.episodes, 'characters': self.characters,
                      'backup': self.backup, 'export': self.export, 'settings': self.settings_page, 'names': self.names, 'relations': self.relations,
                      'planning': self.planning, 'timeline': self.timeline, 'notes': self.notes, 'records': self.records}
        for key, name, _ in MENUS:
            if key not in self.pages:
                a, d = NOT_IMPLEMENTED[key]; self.pages[key] = NotImplementedPage(name, a, d, self.mode)
            self.stack.addWidget(self.pages[key])
        # status bar (12-7: 저장·동기화·글자 수·현재 씬·확대율)
        sb = QStatusBar(); self.setStatusBar(sb)
        self.st_save = QLabel('저장: -'); self.st_sync = QLabel(''); self.st_count = QLabel(''); self.st_scene = QLabel(''); self.st_zoom = QLabel('')
        for w in (self.st_save, self.st_sync, self.st_count, self.st_scene, self.st_zoom): w.setMinimumWidth(40); sb.addWidget(w)      # v2.0: 글자 13px로 커져도 창 최소 폭을 늘리지 않게(좁으면 잘림)
        self.refresh_sync_status()
        from PySide6.QtWidgets import QProgressBar
        self.st_prog = QProgressBar(); self.st_prog.setObjectName('StatusProg'); self.st_prog.setMaximumWidth(110); self.st_prog.setMinimumWidth(0); self.st_prog.setFixedHeight(16); self.st_prog.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); self.st_prog.setRange(0, 100); self.st_prog.setFormat('진행률 %p%'); self.st_prog.setToolTip('완료로 표시한 회차 ÷ 목표 회차(없으면 전체 회차)'); self.st_prog.hide()
        sb.addPermanentWidget(self.st_prog)
        self.toast_label = QLabel(''); sb.addPermanentWidget(self.toast_label)
        self.st_fold = QLabel(''); self.st_fold.setObjectName('Muted'); self.st_fold.setMinimumWidth(40)   # 상태줄 글이 창 최소 폭을 늘리지 않게(좁으면 잘림, 전체 글은 풍선 도움말)
        self.st_fold.setToolTip('창을 넓히면 다시 펼쳐집니다. 환경설정 → 화면 배치에서 자동 접기를 끌 수 있습니다.')
        self.st_fold.hide(); sb.addPermanentWidget(self.st_fold); self._panel_w = {}; self.folded = []
        # shortcuts (12-15 (24): 사용자가 바꿀 수 있음, 기본값은 후보)
        self._shortcuts = []; self.apply_shortcuts()
        self.toasts = ToastHost(self)
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(250)
        self.prog_timer = QTimer(self); self.prog_timer.timeout.connect(self.refresh_progress); self.prog_timer.start(3000)
        self.draft = None; self.draft_paused = False
        self.draft_timer = QTimer(self); self.draft_timer.setSingleShot(True); self.draft_timer.timeout.connect(self.write_draft)
        self.focus_mode = False
        self.apply_theme(); self.apply_menu(); self.apply_editor_settings()
        if settings.get('menu_collapsed'): self.toggle_collapse()
        self.detail.setVisible(settings.get('show_detail')); self.reference.setVisible(settings.get('show_reference'))
        if settings.get('trash_auto_delete') and settings.get('trash_days'):
            try:      # 사용자가 직접 켰을 때만 (기본 꺼짐). 보관 기간이 지난 휴지통 작품만.
                gone = store.purge_expired(settings.get('trash_days'), confirmed=True)
                if gone: self.toast(f'보관 기간이 지난 휴지통 작품 {len(gone)}개를 영구 삭제했습니다')
            except Exception: pass
        if cloud_folder_warning(str(store.root)):
            self.notify('warn', '데이터 폴더가 클라우드 동기화 폴더로 보입니다. 원고가 그 서비스로 전송될 수 있으니 로컬 폴더 사용을 권장합니다.', 'banner')
        last = settings.get('last_work') if settings.get('open_last_work') else ''
        if last and self._exists(last):
            try: self.open_work(last, go_editor=False)
            except Exception: pass
        self.show_start()          # 프로그램을 열면 시작 화면(책장)만 창 가득. 작품을 고르면 작품 정보·집필 공간으로

    # ---------------------------------------------------------------- theme / menu
    @property
    def mode(self): return self.settings.get('mode')

    def apply_theme(self):
        p = palette(self.settings.get('theme'), self.settings.get('mode'))
        import fontprefs     # 12-3: 설치된 글꼴만 (없으면 기본 후보)
        fams = fontprefs.families()
        QApplication.instance().setProperty('ui_mode', self.settings.get('mode'))
        QApplication.instance().setStyleSheet(stylesheet(p, self.settings.get('ui_font_px'), bool(self.settings.get('theme_strong')),
                                                         fontprefs.title_family(self.settings, fams), fontprefs.ui_family(self.settings, fams)))
        import ui_icons
        from ui_theme import menu_colors
        _svg_menu = {'home': 'menu_project_info', 'write': 'menu_writing', 'episodes': 'menu_episodes', 'characters': 'menu_characters', 'relations': 'menu_relations', 'names': 'menu_names',
                     'planning': 'menu_planning', 'backup': 'menu_backup', 'timeline': 'menu_timeline', 'notes': 'menu_memo_todo', 'records': 'menu_write_log', 'export': 'menu_export', 'settings': 'menu_settings'}
        import contrast; _msel, _msel_t = menu_colors(p, contrast.derived(p, bool(self.settings.get('theme_strong')))['sel_text'])
        for key, name, _ in MENUS:
            si = ui_icons.icon(_svg_menu[key], p['text'], 24, on_color=_msel_t)       # v2.0 선 아이콘(SVG). 그릴 수 없으면 기존 PNG 아이콘으로 대신
            if si is not None: self.menu_buttons[key].setIcon(si); continue
            f = icon_file({'home': 'home', 'write': 'write', 'episodes': 'episodes', 'characters': 'person', 'relations': 'network', 'names': 'book', 'planning': 'plan',
                           'timeline': 'timeline', 'notes': 'note', 'records': 'chart', 'export': 'export', 'backup': 'sync', 'settings': 'settings'}[key], self.mode)
            if f: self.menu_buttons[key].setIcon(QIcon(str(f)))
        from ui_header import PageTitle
        for pt in self.findChildren(PageTitle): pt.set_mode(self.mode)
        if hasattr(self, 'side_deco'): self.side_deco.set_mode(self.mode)
        tc = p['text']
        import ui_icons
        _svg_small = {'back': ('menu_back', False), 'fwd': ('menu_back', True), 'panel_l': ('panel_left', False), 'panel_r': ('panel_right', False), 'help': ('help', False)}
        for b, k in ((self.btn_back, 'back'), (self.btn_fwd, 'fwd'), (self.btn_detail, 'panel_l'), (self.btn_ref, 'panel_r'), (self.help_btn, 'help')):
            nm, mir = _svg_small[k]; si = ui_icons.icon(nm, tc, 20, mirror=mir)            # v2.0 선 아이콘 20px (그릴 수 없으면 기존 그림)
            b.setIcon(si if si is not None else glyph_icon(k, tc)); b.setIconSize(QSize(20, 20) if si is not None else QSize(18, 18))
        for b in getattr(self, 'close_btns', []):
            ci = ui_icons.icon('tool_close', tc, 18)
            if ci is not None: b.setIcon(ci); b.setIconSize(QSize(18, 18)); b.setText('')
        si = ui_icons.icon('chevron_left', tc, 24, on_color=_msel_t)
        if si is not None: self.start_btn.setIcon(si)
        self.refresh_nav_buttons()
        eb = getattr(getattr(self, 'editor', None), 'back_btn', None)
        if eb is not None:
            si = ui_icons.icon('menu_back', tc, 20); eb.setIcon(si if si is not None else glyph_icon('back', tc))
        from PySide6.QtGui import QColor
        self.editor.editor.muted = QColor(p['secondary']); self.editor.apply_icons(self.mode)
        if hasattr(self, 'home') and hasattr(self, 'stage_root'): self.update_stage()
        from PySide6.QtWidgets import QTableView
        for tv in self.findChildren(QTableView):               # v2.0 표: 행 44·머리 40 (따로 정한 표는 그대로)
            vh = tv.verticalHeader()
            if vh.defaultSectionSize() < 44 and not tv.property('keep_rows'): vh.setDefaultSectionSize(44)
            hh = tv.horizontalHeader()
            if hh.isVisible() or not hh.isHidden(): hh.setMinimumHeight(40)

    def apply_menu(self):
        from app_menu import menu_order
        hidden = set(self.settings.get('menu_hidden')) - {'home', 'settings'}
        mv = self.menu_panel.layout()
        for i, k in enumerate(menu_order(self.settings.get('menu_order'))): mv.insertWidget(3 + i, self.menu_buttons[k])   # 0: 접기 줄, 1: 패널 단추 줄, 2: 시작 화면   # 12-6 순서 변경
        for k, b in self.menu_buttons.items(): b.setVisible(k not in hidden)

    # ---------------------------------------------------------------- 시작 화면 (작가 요청 2026-12-08)
    def update_stage(self):
        """그림 배경: 시작 화면(책장 보기)·작품 정보 화면에서만, 기본 테마 라이트 모드일 때."""
        import ui_stage
        kind = None
        if ui_stage.allowed(self.settings) and self.stack.currentWidget() is self.home and not self.focus_mode:
            if self._start_mode and self.home._is_book(): kind = 'start'
            elif not self._start_mode and self.home.view_stack.currentIndex() == 1: kind = 'detail'
        self.stage_root.set_stage(kind)
        self.home.set_stage(kind)

    def _enter_start(self):
        self._start_mode = True
        for w in (self.menu_panel, self.detail, self.reference, self.tabbar, self.btn_ref): w.hide()       # '이전 탭 복원' 단추는 시작 화면에서도 보임
        self.setProperty('start_mode', True)

    def _leave_start(self):
        if not self._start_mode: return
        self._start_mode = False; self.setProperty('start_mode', False)
        if not self.focus_mode: self.menu_panel.show()
        self.tabbar.setVisible(bool(self.tabs))
        self.btn_ref.setVisible(not self.focus_mode)

    def show_start(self):
        """시작 화면: 왼쪽 메뉴·패널·탭 없이 책장만. 열린 작품은 닫지 않는다(다시 고르면 바로 정보 화면)."""
        if self.focus_mode: self.toggle_focus()
        self._enter_start(); self.go('home')

    def pick_work(self, id):
        """시작 화면에서 작품을 고르면: 작품을 열고 메뉴를 보이며 작품 정보(작품 관리) 화면으로."""
        if not (self.work and self.work.id == id):
            self.open_work(id, go_editor=False)
            if not (self.work and self.work.id == id): return       # 열기 취소·실패: 시작 화면 그대로
        self._leave_start(); self.go('home')

    def toggle_collapse(self):
        c = not getattr(self, '_collapsed', False); self._collapsed = c
        for key, name, _ in MENUS:
            b = self.menu_buttons[key]; b.setText('' if c else '  ' + name)
            b.setToolButtonStyle(Qt.ToolButtonIconOnly if c else Qt.ToolButtonTextBesideIcon)
        self.start_btn.setText('' if c else '  시작 화면'); self.start_btn.setToolButtonStyle(Qt.ToolButtonIconOnly if c else Qt.ToolButtonTextBesideIcon)
        from PySide6.QtWidgets import QBoxLayout; self.panel_row.setDirection(QBoxLayout.TopToBottom if c else QBoxLayout.LeftToRight)
        self.menu_panel.setFixedWidth(64 if c else 184)
        self.collapse_btn.setText('≡' if c else '≡  접기'); self.work_label.setVisible(not c); self.btn_back.setVisible(not c); self.btn_fwd.setVisible(not c)
        self.settings.set('menu_collapsed', c); self.settings.save()

    def refresh_progress(self):
        """상태줄 진행률: 작가가 '완료'로 표시한 회차 ÷ (목표 회차 또는 전체 회차). 새 계산이 아니라 기존 회차 진행 값이다."""
        try:
            if not self.work: self.st_prog.hide(); return
            p = self.work.episode_progress(); base = p['target'] or p['total']
            self.st_prog.setValue(min(100, round(100 * p['done'] / base)) if base else 0); self.st_prog.show()
        except Exception: self.st_prog.hide()

    def current_key(self):
        page = self.stack.currentWidget(); return next((k for k, v in self.pages.items() if v is page), '')

    def page_panels(self, key):
        """화면별 좌·우 보조 패널 열림 상태. 대본 집필은 기존 표시 설정, 다른 화면은 기본 접힘(시안), 작가가 연 상태는 화면마다 기억."""
        base = {'detail': self.settings.get('show_detail'), 'reference': self.settings.get('show_reference')}
        if not self.settings.get('panel_page_default') or key == 'write': return base
        return {k: self.settings.get('panel_by_page').get(key, {}).get(k, False) for k in base}

    def toggle_panel(self, which):
        w = self.detail if which == 'detail' else self.reference
        w.setVisible(not w.isVisible())
        self._fold_override = w.isVisible()          # 작가가 직접 펼치면 이 화면에서는 자동으로 접지 않음
        key = self.current_key()
        if self.settings.get('panel_page_default') and key != 'write':
            m = {k: dict(v) for k, v in self.settings.get('panel_by_page').items()}; m.setdefault(key, {})[which] = w.isVisible(); self.settings.set('panel_by_page', m)
        else: self.settings.set('show_detail' if which == 'detail' else 'show_reference', w.isVisible())
        self.settings.save(); self.fit_panels()
        self.refresh_panel_buttons()

    def pal_text(self):
        return palette(self.settings.get('theme'), self.settings.get('mode'))['text']

    def refresh_nav_buttons(self):
        h = self._nav; p = h['pos']
        def has(step):
            q = p + step
            while 0 <= q < len(h['list']) and h['list'][q] not in self.pages: q += step
            return 0 <= q < len(h['list'])
        self.btn_back.setEnabled(has(-1)); self.btn_fwd.setEnabled(has(1))

    def refresh_panel_buttons(self):
        for b, w in ((getattr(self, 'btn_detail', None), self.detail), (getattr(self, 'btn_ref', None), self.reference)):
            if b is not None: b.setChecked(w.isVisible())

    def toggle_focus(self):
        """12-7 집중 집필 모드: 좌우 패널 및 메뉴 숨김, 자동완성 유지."""
        self.focus_mode = not self.focus_mode
        for w in (self.menu_panel, self.detail, self.reference): w.setVisible(not self.focus_mode)
        if not self.focus_mode:
            self.detail.setVisible(self.settings.get('show_detail')); self.reference.setVisible(self.settings.get('show_reference'))
        self.editor.focus_btn.setText('집중 모드 종료' if self.focus_mode else '집중 모드')
        if self.focus_mode: self.go('write')

    def go(self, key, _nav=False):
        if key not in self.pages: return
        if not _nav:                                    # 2-9 이전/다음 화면: 메뉴 이동 기록(메뉴 키만, 이 실행 동안만)
            h = self._nav; cur = h['list'][h['pos']] if h['list'] else None
            if cur != key:
                h['list'] = h['list'][:h['pos'] + 1] + [key]; h['list'] = h['list'][-30:]; h['pos'] = len(h['list']) - 1
        if key != 'write': self.editor_flush()
        for k, b in self.menu_buttons.items(): b.setChecked(k == key)
        if key != 'home': self._leave_start()
        elif not self.work and not self._start_mode: self._enter_start()
        page = self.pages[key]; self.stack.setCurrentWidget(page)
        if hasattr(page, 'refresh'): page.refresh()
        if key == 'home':
            if self._start_mode: self.home.close_detail_view(); self.home.clear_selection()
            elif self.work: self.home.open_detail_view(self.work.id)      # 작품 관리 = 지금 연 작품의 정보
        self.refresh_progress(); self.refresh_nav_buttons()
        self._fold_override = False; self.fit_panels(); QTimer.singleShot(0, self, self.fit_panels)   # 화면 배치가 끝난 뒤 한 번 더
        if key not in ('home', 'settings', 'backup'): self._work_menu = key
        self.settings.set('last_menu', key); self.remember_pos(); self.settings.save()
        self.update_stage()

    # ---------------------------------------------------------------- work handling
    def _exists(self, id):
        try: return self.store.path(id).is_file()
        except Exception: return False

    def open_work(self, id, go_editor=True):
        limit = self.settings.get('work_tabs_limit')
        tabs, gone, state = worktabs.admit(self.tabs, id, limit, self._tab_used)
        if state == 'full':
            self.toast(f'작품 탭 {limit}개가 모두 고정되어 더 열 수 없습니다. 고정을 풀거나 환경설정에서 탭 개수를 늘려 주세요.'); self.refresh_tabs(); return
        if self.work and not self.close_work(): self.refresh_tabs(); return
        if not self._take_open_mark(id): self.refresh_tabs(); return
        try: self.work = self.store.open(id)
        except Exception: self._drop_open_mark(); raise
        self.autosave = Autosave(self.work); self.characters.cid = None
        self.draft = DraftRecovery(self.work); self.draft_paused = False
        try: self.work.note_amount()      # 12-13: 오늘 시작 분량 (문서의 현재 분량만)
        except Exception: pass
        self._char_cache = {}; self._img_cache = None
        self._tab_titles[id] = self.work.info()['title']; self.refresh_work_label()
        self.tabs = tabs; self._tab_used = worktabs.touch(self._tab_used, id); self.refresh_tabs()
        if gone: self.toast(f"작품 탭이 최대 {limit}개라 가장 오래 쓰지 않은 '{self._tab_title(gone)}' 탭을 닫았습니다 (작품은 저장되어 있습니다)")
        ro = {
k: v for k, v in self.settings.get('recent_opened').items() if k != id}; ro[id] = __import__('works').now()   # 2-1 최근 작품(연 시각, ID·시각만)
        self.settings.set('recent_opened', dict(list(ro.items())[-100:]))
        self.settings.set('last_work', id); self.settings.save()
        self.refresh_tree(); self.editor.load_scene(None); self._work_menu = None; self._skip_remember = False
        # 2-8 위치 기억: 작품별 마지막 씬·커서·스크롤·참고 탭. 지워진 씬이면 가까운 유효 항목으로.
        entry = self.settings.get('work_pos').get(id, {})
        order = [(e['id'], [s['id'] for s in self.work.scenes(e['id'])]) for e in self.work.episodes()]
        sid, notice = workpos.resolve_scene(order, entry)
        if sid:
            self.editor.load_scene(sid); self.refresh_tree()
            if sid == entry.get('scene'): self.restore_cursor(entry)
        if isinstance(entry.get('ref_tab'), int) and entry['ref_tab'] < self.ref_tabs.count(): self.ref_tabs.setCurrentIndex(entry['ref_tab'])
        if notice: self.toast(notice)
        self.set_save_state('저장됨'); self.check_progress()
        if go_editor:
            target = workpos.target_for(self.settings, id)
            if target == 'ask': target = self.ask_open_target()
            menu = entry.get('menu') if target == 'last' else target
            if menu not in self.pages or menu == 'home' and target == 'last': menu = 'write'
            if menu == 'write' and not sid: menu = 'episodes'
            self._leave_start(); self.go(menu)
            if target == 'last' and menu == 'write' and entry.get('focus') and not self.focus_mode: self.toggle_focus()
        self.check_recovery()

    # ---------------------------------------------------------------- 2-8 작품 탭
    def _tab_title(self, id):
        if self.work and self.work.id == id: return self.work.info()['title']
        if id not in self._tab_titles:
            try:
                w = self.store.open(id)
                try: self._tab_titles[id] = w.info()['title']
                finally: w.close()
            except Exception: return '(열 수 없는 작품)'
        return self._tab_titles[id]

    def refresh_tabs(self):
        self.tabs = [t for t in self.tabs if self._exists(t[0])]
        self._tab_sync = True
        try:
            while self.tabbar.count(): self.tabbar.removeTab(0)
            for i, (id, pinned) in enumerate(self.tabs):
                title = self._tab_title(id)
                if self.settings.get('hide_titles'): title = privacy.hidden_title(id)    # 2-1 숨김 모드: 탭에도 제목을 보이지 않음
                self.tabbar.addTab(('고정 · ' if pinned else '') + title); self.tabbar.setTabData(i, id)
                self.tabbar.setTabToolTip(i, title + (' (고정됨)' if pinned else ''))
                if pinned: self.tabbar.setTabButton(i, QTabBar.RightSide, None)
            ids = worktabs.ids(self.tabs)
            self.tabbar.setCurrentIndex(ids.index(self.work.id) if self.work and self.work.id in ids else -1)
        finally: self._tab_sync = False
        self.tabbar.setVisible(bool(self.tabs) and not self._start_mode)
        self.settings.set('work_tabs', self.tabs)

    def _tab_changed(self, i):
        if self._tab_sync or i < 0: return
        id = self.tabbar.tabData(i)
        if id and not (self.work and self.work.id == id): self.switch_tab(id)

    def switch_tab(self, id):
        entry = self.settings.get('work_pos').get(id, {})
        self.open_work(id, go_editor=False)
        if not (self.work and self.work.id == id): self.refresh_tabs(); return False
        menu = entry.get('menu') if entry.get('menu') in self.pages else 'write'
        if menu == 'write' and not self.editor.scene: menu = 'episodes'
        self.go(menu); return True

    def _after_close(self):
        self.work_label.setText('작품 없음'); self.refresh_tree(); self.editor.load_scene(None)

    def close_tab(self, id):
        if id not in worktabs.ids(self.tabs): return False
        if self.work and self.work.id == id:
            nb = worktabs.neighbour(self.tabs, id)
            if not self.close_work(): return False                 # 닫기 전 저장 확인 (취소하면 탭 유지)
            self.tabs = worktabs.close(self.tabs, id); self._after_close(); self.refresh_tabs()
            if nb: self.switch_tab(nb)
            else: self.go('home')
        else:
            self.tabs = worktabs.close(self.tabs, id); self.refresh_tabs()
        self.settings.save(); return True

    def close_other_tabs(self, id):
        if not (self.work and self.work.id == id) and not self.switch_tab(id): return False
        self.tabs = worktabs.close_others(self.tabs, id); self.refresh_tabs(); self.settings.save(); return True

    def close_all_tabs(self):
        keep = worktabs.close_all(self.tabs)
        if self.work and self.work.id not in worktabs.ids(keep):
            if not self.close_work(): return False
            self._after_close()
        self.tabs = keep; self.refresh_tabs()
        if keep and not self.work: self.switch_tab(keep[0][0])
        elif not keep: self.go('home')
        self.settings.save(); return True

    def pin_tab(self, id, pinned):
        self.tabs = worktabs.set_pinned(self.tabs, id, pinned); self.refresh_tabs(); self.settings.save()

    def _tab_moved(self, a, b):
        if self._tab_sync: return
        self.tabs = worktabs.move(self.tabs, a, b); QTimer.singleShot(0, self, self.refresh_tabs)

    def _tab_menu(self, pos):
        i = self.tabbar.tabAt(pos)
        if i < 0: return
        from PySide6.QtWidgets import QMenu
        id = self.tabbar.tabData(i); pinned = dict((a, b) for a, b in self.tabs).get(id, False); m = QMenu(self)
        m.addAction('고정 해제' if pinned else '탭 고정', lambda: self.pin_tab(id, not pinned))
        a = m.addAction('닫기', lambda: self.close_tab(id)); a.setEnabled(not pinned)
        m.addAction('다른 탭 닫기 (고정 탭 제외)', lambda: self.close_other_tabs(id))
        m.addAction('전체 탭 닫기 (고정 탭 제외)', self.close_all_tabs)
        self._tab_popup = m; m.popup(self.tabbar.mapToGlobal(pos))

    def restore_tabs(self):
        # 2-8 재실행 후 '이전 탭 복원': 작품을 바로 열지 않고 탭만 되살림 (탭을 누르면 그때 열림)
        limit = self.settings.get('work_tabs_limit'); have = worktabs.ids(self.tabs)
        extra = [t for t in self._saved_tabs if t[0] not in have and self._exists(t[0])]
        self.tabs = worktabs.order(self.tabs + extra)[:max(limit, len(self.tabs))]
        self._saved_tabs = []; self.restore_tabs_btn.hide(); self.refresh_tabs(); self.settings.save()

    def restore_cursor(self, entry):
        ed = self.editor.editor
        try:
            c = ed.textCursor(); c.setPosition(max(0, min(entry.get('pos', 0), ed.document().characterCount() - 1))); ed.setTextCursor(c)
            v = entry.get('scroll', 0); ed.verticalScrollBar().setValue(v)
            sb = ed.verticalScrollBar(); QTimer.singleShot(0, sb, lambda: sb.setValue(v))   # 창이 먼저 닫히면 자동 취소
        except Exception: pass   # 위치만 포기, 원고는 그대로

    def ask_open_target(self):
        """2-8 '매번 선택'. 취소하면 마지막 작업 위치."""
        from PySide6.QtWidgets import QInputDialog
        items = [n for k, n in workpos.TARGETS if k != 'ask']
        name, ok = QInputDialog.getItem(self, '작품 열기', '어디로 이동할까요?', items, 0, False)
        return next((k for k, n in workpos.TARGETS if n == name), 'last') if ok else 'last'

    def remember_pos(self):
        """2-8: 작품 전환·닫기·메뉴 이동 때 위치 저장 (ID·숫자·메뉴 키만)."""
        if not self.work or self._skip_remember: return
        try:
            ed = self.editor.editor; sid = self.editor.scene
            r = self.work.db.execute('SELECT episode_id FROM scene WHERE id=?', (sid,)).fetchone() if sid else None
            ep_no = next((i for i, e in enumerate(self.work.episodes(), 1) if r and e['id'] == r[0]), None)
            workpos.remember(self.settings, self.work.id, {'menu': self._work_menu, 'scene': sid, 'episode': r[0] if r else None, 'ep_no': ep_no,
                'pos': ed.textCursor().position() if sid else 0, 'scroll': ed.verticalScrollBar().value() if sid else 0,
                'ref_tab': self.ref_tabs.currentIndex(), 'focus': bool(self.focus_mode)})
        except Exception: pass

    def reopen_work(self):
        self.remember_pos(); self.settings.save()   # 2-8 복원 시 기존 위치 시도
        id = self.work.id; self.work.close(); self.work = None; self.autosave = None; self._drop_open_mark()
        self.open_work(id, go_editor=False); self.go(self.settings.get('last_menu'))

    def close_work(self):
        if not self.flush_all(ask=True): return False
        self.remember_pos(); self.settings.save()
        self.draft_timer.stop()
        if self.work: self.work.close()
        self._drop_open_mark()
        self.editor.scene = None   # 닫힌 작품의 씬을 다음 작품에 반영하려다 실패하던 문제 방지
        self.work = None; self.autosave = None; self.draft = None; self.draft_paused = False; return True

    # ---------------------------------------------------------------- 동시 수정 경고 (2-9, v1.90)
    def _take_open_mark(self, id):
        """다른 창에서 이미 연 작품이면 알리고 작가가 고르게 한다. 표시 파일을 못 만들면(폴더 문제) 경고 없이 연다."""
        self._drop_open_mark()
        mark = openmark.OpenMark(self.store, id)
        try: ok = mark.acquire()
        except Exception: return True
        if ok: self._open_mark = mark; return True
        if getattr(self, '_reopen_known', False): return True   # 방금 이 창에서 충돌을 처리하고 다시 여는 경우: 이미 알고 있으므로 다시 묻지 않음
        return QMessageBox.question(self, '다른 창에서 열려 있음',
            '이 작품은 다른 드라마 집필실 창에서 이미 열려 있습니다.\n두 곳에서 함께 고치면, 나중에 저장하는 쪽은 원래 작품에 덮어쓰지 않고 '
            '\'충돌 사본\'(새 작품)으로만 따로 저장할 수 있습니다.\n\n그래도 여기서 열까요?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes

    def _drop_open_mark(self):
        m = getattr(self, '_open_mark', None); self._open_mark = None
        if m: m.release()

    def handle_stale(self, closing=False):
        """다른 창·동기화가 먼저 저장해 이 창의 저장이 막혔을 때. 덮어쓰지 않고, 고르면 이 창 내용을 충돌 사본으로 따로 저장한다."""
        self.set_save_state('다른 곳에서 먼저 저장됨 · 이 창 내용은 아직 저장 안 됨', error=True)
        tail = '그 뒤 이 창을 닫습니다.' if closing else '그 뒤 원래 작품(먼저 저장된 내용)을 다시 불러옵니다.'
        r = QMessageBox.question(self, '다른 곳에서 먼저 저장됨',
            '이 작품이 다른 창이나 동기화로 먼저 저장되었습니다. 원래 작품에 덮어쓰지 않았습니다.\n\n'
            f'지금 이 창의 내용을 \'충돌 사본\'(새 작품)으로 따로 저장할까요? {tail}\n'
            '두 작품은 백업·동기화 → 작품 비교에서 글자 단위로 비교할 수 있습니다.',
            QMessageBox.Save | QMessageBox.Cancel, QMessageBox.Save)
        if r != QMessageBox.Save: return False
        try: new_id = openmark.save_conflict_copy(self.work)
        except Exception:
            QMessageBox.warning(self, '충돌 사본', '충돌 사본을 저장하지 못했습니다. 이 창의 내용은 화면에 그대로 있습니다.'); return False
        self._stale_copy = new_id
        if self.draft:
            try: self.draft.clear_own()
            except Exception: pass
        if closing: return True
        id = self.work.id; self.draft_timer.stop(); self.work.close(); self.editor.scene = None
        self.work = None; self.autosave = None; self.draft = None; self._drop_open_mark()
        self._reopen_known = True
        try: self.open_work(id, go_editor=False)
        finally: self._reopen_known = False
        self.home.refresh()
        self.toast('이 창의 내용을 충돌 사본(새 작품)으로 저장하고, 원래 작품을 다시 불러왔습니다.')
        return True

    # ---------------------------------------------------------------- 2-1·2-9 숨김 모드·탭 단축키·이전/다음 화면 (v1.94~95)
    def refresh_work_label(self):
        if not self.work: self.work_label.setText('작품 없음'); return
        self.work_label.setText(privacy.hidden_title(self.work.id) if self.settings.get('hide_titles') else self.work.info()['title'])

    def tab_step(self, step):
        """Ctrl+Tab / Ctrl+Shift+Tab: 작품 탭을 차례로 바꾼다(끝에서 처음으로 돌아감)."""
        ids = worktabs.ids(self.tabs)
        if len(ids) < 2: return False
        i = ids.index(self.work.id) if self.work and self.work.id in ids else -1
        self.switch_tab(ids[(i + step) % len(ids)]); return True

    def close_current_tab(self):
        """Ctrl+W: 지금 작품 탭 닫기(저장 확인은 탭 닫기와 같음). 고정된 탭은 닫지 않는다."""
        if not self.work: return False
        if dict(self.tabs).get(self.work.id): self.toast('고정된 탭은 고정을 푼 뒤 닫을 수 있습니다'); return False
        return self.close_tab(self.work.id)

    def nav_step(self, step):
        """Alt+←/Alt+→: 이전/다음 화면(메뉴)."""
        h = self._nav; p = h['pos'] + step
        while 0 <= p < len(h['list']) and h['list'][p] not in self.pages: p += step
        if not 0 <= p < len(h['list']): return False
        h['pos'] = p; self.go(h['list'][p], _nav=True); return True

    def cover_screen(self):
        """11 '편집 화면 즉시 숨기기': 창 전체를 바로 가린다. 누르거나 키를 누르면 다시 보인다(잠금·암호화 아님)."""
        if getattr(self, '_cover', None) is None:
            from PySide6.QtWidgets import QLabel as _L
            c = _L(self); c.setObjectName('ScreenCover'); c.setAlignment(Qt.AlignCenter)
            c.setText('화면을 가렸습니다\n\n누르거나 아무 키나 누르면 다시 보입니다\n(화면 가림은 잠금·암호화가 아닙니다)')
            c.setStyleSheet(f"background: {palette(self.settings.get('theme'), self.settings.get('mode'))['bg']}; font-size: 16pt;")
            c.setFocusPolicy(Qt.StrongFocus)
            c.mousePressEvent = lambda e: self.uncover_screen(); c.keyPressEvent = lambda e: self.uncover_screen()
            self._cover = c
        self.editor_flush()
        c = self._cover; c.setGeometry(self.rect()); self.toasts.hide(); c.show(); c.raise_(); c.setFocus(); return True   # 상태줄·알림까지 가림

    def uncover_screen(self):
        c = getattr(self, '_cover', None)
        if c is not None and c.isVisible(): c.hide(); return True
        return False

    def with_work(self, id, fn):
        if self.work and self.work.id == id: fn(self.work); return
        w = self.store.open(id)
        try: fn(w)
        finally: w.close()

    def char_icon(self, cid, size=None):
        """대표 이미지 아이콘 (자동완성·참고 패널). 미등록이면 기본 실루엣."""
        from ui_charimages import char_pixmap, thumb_size
        if self._img_cache is None: self._img_cache = self.work.main_image_map() if self.work else {}
        sha, png = self._img_cache.get(cid, (None, None))
        return QIcon(char_pixmap(png, size or thumb_size(28, '3:4'), '3:4', sha))

    def char_name(self, sid):
        if not self.work or not sid: return ''
        if sid not in self._char_cache:
            row = self.work.db.execute('SELECT name FROM character WHERE id=?', (sid,)).fetchone()
            self._char_cache[sid] = row[0] if row else '(삭제된 인물)'
        return self._char_cache[sid]

    def changed(self):
        self._char_cache = {}; self._img_cache = None
        if self.autosave: self.autosave.changed(); self.set_save_state('수정됨 · 자동 저장 대기')
        self.refresh_tree(); self.refresh_reference(); self.editor.editor.viewport().update()

    def editor_flush(self):
        return self.editor.flush() if self.work else True

    def flush_all(self, ask=False):
        if not self.work: return True
        if not self.editor_flush():
            if ask: QMessageBox.warning(self, '입력 반영 대기', '한글 입력이 아직 조합 중입니다. 입력을 마친 뒤 다시 시도해 주세요.')
            return False
        try:
            self.autosave.flush(); self.after_save(); self.set_save_state('저장됨'); return True
        except Exception as e:
            if openmark.is_stale(e): return self.handle_stale(closing=ask)
            self.set_save_state('저장 실패 · 수정 내용은 화면에 유지됨', error=True)
            if ask:
                return QMessageBox.question(self, '저장 실패', '저장하지 못했습니다. 저장하지 않고 닫을까요?\n(마지막 정상 저장본은 보존되어 있습니다)',
                                            QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Discard
            return False

    def manual_save(self):
        if self.flush_all(): self.toast('저장 완료')

    def open_versions(self):
        if self.work: VersionsDialog(self, self).exec()

    def open_trash(self):
        TrashDialog(self, self).exec(); self.home.refresh()

    def find_dispatch(self):
        """Ctrl+F: 인물 화면에서는 인물 검색창으로 (03-11 단축키 후보 — 편집기 찾기와 충돌 방지)."""
        if self.stack.currentWidget() is self.characters: self.characters.focus_search()
        elif self.stack.currentWidget() is self.home: self.home.sb.q.setFocus(); self.home.sb.q.selectAll()   # 2-9 목록 검색
        else: self.find_replace()

    def find_replace(self):
        if not self.work: return
        from ui_findreplace import FindReplaceDialog
        FindReplaceDialog(self).exec()

    # ---------------------------------------------------------------- crash recovery (11단계)
    def schedule_draft(self):
        if self.draft and not self.draft_paused: self.draft_timer.start(1500)

    def write_draft(self):
        """편집 중인 씬 버퍼를 암호화 복구본으로 기록. 조합 중 글자는 넣지 않는다. 실패해도 원고는 그대로."""
        ed = self.editor
        if not self.work or not self.draft or self.draft_paused or not ed.scene: return
        if ed.editor.composing: self.draft_timer.start(800); return
        if not (self.autosave and self.autosave.dirty): return   # 이미 저장된 내용이면 복구본 불필요
        try:
            heading = self.work.db.execute('SELECT heading FROM scene WHERE id=?', (ed.scene,)).fetchone()[0]
            self.draft.checkpoint_scene(ed.scene, ed.editor.rows(), heading)
        except Exception:
            self.set_save_state('복구본 기록 실패 · 원고는 화면과 작품 데이터에 유지됨', error=True)

    def after_save(self):
        if self.draft:
            try: self.draft.clear_own()
            except Exception: pass
        self.check_progress()

    def check_progress(self):
        """2-6: 진행률이 100%에 처음 닿으면 안내만 한다(상태는 바꾸지 않음)."""
        if not self.work: return
        try:
            p = progress.compute(self.work)['percent']
        except Exception: return
        last = getattr(self, '_prog_last', {}); prev = last.get(self.work.id)
        last[self.work.id] = p; self._prog_last = last
        if p is not None and p >= 100 and prev is not None and prev < 100:
            self.notify('info', '진행률이 100%에 도달했습니다. 진행 상태는 그대로이니 필요하면 직접 바꿔 주세요.', 'toast')

    def check_recovery(self):
        if not self.draft: return
        try:
            found = self.draft.inspect()
        except Exception:
            QMessageBox.warning(self, '복구본 확인', '복구본 파일을 읽을 수 없습니다 (손상 또는 다른 비밀번호). 파일은 그대로 두었습니다.')
            self.draft_paused = True; return
        if not found: return
        from ui_recovery import RecoveryDialog
        RecoveryDialog(self, found).exec()

    def tick(self):
        if not self.autosave: return
        try:
            if self.autosave.tick(): self.after_save(); self.set_save_state('자동 저장 완료')
        except Exception as e:
            if openmark.is_stale(e): self.handle_stale(); return
            self.set_save_state('자동 저장 실패 · Ctrl+S로 다시 시도하세요', error=True)

    # ---------------------------------------------------------------- tree / reference / status
    def refresh_tree(self):
        self.scene_tree.clear()
        if not self.work: return
        for e in self.work.episodes():
            ei = QTreeWidgetItem([e['title']]); ei.setData(0, Qt.UserRole, None); self.scene_tree.addTopLevelItem(ei)
            for s in self.work.scenes(e['id']):
                si = QTreeWidgetItem([s['heading']]); si.setData(0, Qt.UserRole, s['id']); ei.addChild(si)
                if s['id'] == self.editor.scene: self.scene_tree.setCurrentItem(si)
            ei.setExpanded(True)

    def _tree_clicked(self, it):
        sid = it.data(0, Qt.UserRole)
        if sid: self.open_scene(sid)

    def open_scene(self, sid):
        if self.editor.load_scene(sid): self.go('write'); self.refresh_tree()

    def refresh_reference(self):
        self.ref_chars.clear(); self.ref_lines.clear(); self.ref_settings.clear(); self.ref_memo.clear(); self.ref_address.clear()
        if not self.work: self.ref_scene.setText(''); return
        self.ref_chars.setIconSize(QSize(30, 40))
        for c in self.work.characters():
            it = QListWidgetItem(self.char_icon(c['id'], QSize(30, 40)), f"{c['name']} · {c['role']}"); self.ref_chars.addItem(it)
        sc = self.editor.scene
        if sc:
            m = self.work.scene_meta(sc)
            self.ref_scene.setText('\n'.join(f'{k}: {m.get(v) or "-"}' for k, v in (('장소', 'place'), ('시간대', 'time'), ('내·외부', 'io'), ('요약', 'summary'))))
            for b in self.work.blocks(sc):
                if b[1] == 'dialogue': self.ref_lines.addItem(f'{self.char_name(b[2]) if b[2] else b[3]}{dialogue_types.mark(b[5])}: {b[4][:40]}')
            try: self._fill_ref_extras(sc)
            except Exception: pass       # 참고 패널 오류가 집필을 막지 않게

    def _fill_ref_extras(self, sc):
        from html import escape
        w = self.work
        speakers = list(dict.fromkeys(b[2] for b in w.blocks(sc) if b[2]))
        for m in w.backlinks('scene', sc) + [m for c in speakers for m in w.backlinks('character', c)]:
            if not self.ref_settings.findItems(f"[{m['category']}] {m['title']}", Qt.MatchExactly): self.ref_settings.addItem(f"[{m['category']}] {m['title']}")
        if not self.ref_settings.count(): self.ref_settings.addItem('이 씬이나 등장인물에 연결된 자료가 없습니다.')
        for t in w.todos(include_done=False):
            l = t['link']
            if (l.get('kind') == 'scene' and l.get('id') == sc) or (l.get('kind') == 'character' and l.get('id') in speakers):
                self.ref_memo.addItem(('[높음] ' if t['priority'] == 1 else '') + t['text'] + (f"  (마감 {t['due']})" if t['due'] else ''))
        if not self.ref_memo.count(): self.ref_memo.addItem('이 씬이나 등장인물에 연결된 할 일이 없습니다.')
        html = []
        for c in speakers:
            p = w.period_for_scene(c, sc); age = w.age_at(c, sc)
            head = escape(self.char_name(c)) + (f' · {escape(next(x["name"] for x in w.periods(c) if x["id"] == p))}' if p else '') + (f' · {escape(age["age"])}' if age else '')
            html.append(f'<p><b>{head}</b></p>')
            for o in speakers:
                if o == c: continue
                x = w.address_at(c, o, sc)
                if x: html.append(f'<p>→ {escape(self.char_name(o))}: <b>{escape(x["term"])}</b> <span style="color:#7A776B">({escape(w.scope_text(x))})</span></p>')
            for t in w.tones(c): html.append(f'<p style="color:#5E5B50">말투{(" · " + escape(t["situation"])) if t["situation"] else ""}: {escape(t["text"])}</p>')
        self.ref_address.setHtml(''.join(html) or '<p>이 씬의 화자에 대해 적어 둔 호칭·말투가 없습니다.</p>')

    def set_save_state(self, text, error=False):
        """자동 저장·대기는 상태줄만 (12-15 (7)). 저장 실패는 해결되거나 확인할 때까지 상단에 유지 (14)."""
        self.st_save.setText(('⚠ ' if error else '') + '저장: ' + text)
        self.st_save.setStyleSheet(f"color: {STATUS['error']}; font-weight: 700;" if error else '')
        if error: self.notify('error', text, 'critical', 'error')
        elif text in ('저장됨', '자동 저장 완료'): self.banner.resolve_where(lambda n: n.kind == 'critical' and n.category == 'error' and '저장' in n.text)

    def save_status_text(self):
        return self.st_save.text() if self.work else '열린 작품 없음'

    def update_status(self):
        if not self.work or not self.editor.scene:
            self.st_count.setText(''); self.st_scene.setText(''); return
        text = self.editor.editor.toPlainText()
        self.st_count.setText(f'글자 수 {len(text.replace(chr(0x2029), "").replace(chr(0x2028), ""))} (공백 제외 {sum(not c.isspace() for c in text)})')
        self.st_scene.setText('현재 씬: ' + self.editor.title.text()); self.st_zoom.setText(f'확대 {self.zoom}%')

    def toast(self, text):
        """완료 알림 → 우측 하단 토스트 (12-15 (4))."""
        cat = 'backup' if '백업' in text else 'manual_save' if '저장' in text else None
        self.notify('success', text, 'toast', cat)

    def notify(self, level, text, kind='toast', category=None):
        n = self.notifier.post(level, text, kind, category, focus_mode=self.focus_mode)
        if n is None:
            self.banner.refresh_counts(); self.toasts.refresh_counts(); return None
        if kind == 'status': self.toast_label.setText(text); QTimer.singleShot(self.notifier.duration_ms(), lambda: self.toast_label.setText(''))
        elif kind == 'toast': self.toasts.show_notice(n, self.notifier.duration_ms())
        else: self.banner.show_notice(n)
        if self.notifier.sound_on(category or ('error' if kind == 'critical' else None)): QApplication.beep()
        return n

    def show_notices(self):
        NoticeLogDialog(self.notifier, self).exec()

    HELP_FOR = {'write': 'write', 'episodes': 'episodes', 'characters': 'characters', 'relations': 'characters', 'backup': 'save', 'settings': 'settings'}

    def show_help(self, key=None):
        """오프라인 도움말. 지금 보는 메뉴에 맞는 주제를 먼저 연다(글은 프로그램 안에만 있음)."""
        from ui_help import HelpDialog
        if key is None:
            cur = next((k for k, p in self.pages.items() if p is self.stack.currentWidget()), None); key = self.HELP_FOR.get(cur)
        HelpDialog(self, key).exec()

    def quick_memo(self):
        QuickMemoDialog(self, self).exec()

    def apply_shortcuts(self):
        for q in self._shortcuts: q.setEnabled(False); q.setParent(None); q.deleteLater()
        acts = {'save': self.manual_save, 'focus': self.toggle_focus, 'find': self.find_dispatch, 'replace': self.find_replace,
                'detail': lambda: self.toggle_panel('detail'), 'reference': lambda: self.toggle_panel('reference'),
                'memo': self.quick_memo, 'notices': self.show_notices, 'help': lambda: self.show_help(),
                'tab_next': lambda: self.tab_step(1), 'tab_prev': lambda: self.tab_step(-1), 'tab_close': self.close_current_tab,
                'nav_back': lambda: self.nav_step(-1), 'nav_fwd': lambda: self.nav_step(1), 'cover': self.cover_screen}
        eff = sc.effective(self.settings.get('shortcuts'))
        if sc.conflicts(eff): eff = dict(sc.DEFAULTS)      # 손상된 설정 파일: 기본값으로
        self._shortcuts = [QShortcut(QKeySequence(eff[k]), self, activated=fn) for k, fn in acts.items() if eff[k]]

    def refresh_sync_status(self):
        self.st_sync.setText('동기화: 켜짐 · 수동' if self.settings.get('sync_enabled') else '동기화: 꺼짐 · 통신 없음')

    def apply_editor_settings(self):
        ed = self.editor.editor; pt = max(6, round(self.settings.get('editor_font_pt') * self.zoom / 100))
        import fontprefs     # 12-3: 편집기 글꼴·자간은 이 PC 화면 표시만(출력 양식 글꼴과 별개)
        fam = fontprefs.editor_family(self.settings).replace('"', '').replace('\\', '')
        ed.setStyleSheet(f'font-size: {pt}pt;' + (f' font-family: "{fam}";' if fam else ''))
        f = ed.font(); f.setLetterSpacing(QFont.PercentageSpacing, fontprefs.spacing(self.settings)); ed.setFont(f); ed.document().setDefaultFont(f); ed.autocomplete = self.settings.get('autocomplete'); ed.auto_format = self.settings.get('editor_auto_format'); ed.colon_to_speaker = self.settings.get('editor_colon_speaker')
        self.editor.enter_hint.setText(("'이름 :' 치면 대사 · " if ed.colon_to_speaker else '') + 'Enter 다음 줄 · Shift+Enter 줄바꿈 · Ctrl+2 화자 · Ctrl+F 찾기' if ed.auto_format else
                                       '자동 서식 꺼짐 · 유형은 Ctrl+1~5')
        self.editor.enter_hint.setToolTip(self.editor.enter_hint.text())
        if not ed.autocomplete: ed.popup.hide()
        ed.apply_block_style(self.settings.get('editor_block_style'))

    def block_style_dialog(self):
        """04-2 블록별 서식 (이 PC 표시 전용). 적용하면 지금 씬을 다시 불러와 들여쓰기·간격까지 반영."""
        from ui_blockstyle import BlockStyleDialog
        dlg = BlockStyleDialog(self, self.settings.get('editor_block_style'))
        if dlg.exec() != QDialog.Accepted: return False
        self.settings.set('editor_block_style', dlg.values()); self.settings.save()
        self.apply_editor_settings()
        if self.editor.scene: self.editor.reload_scene()
        return True

    def reload_settings(self):
        """초기화 후 즉시 반영."""
        s = self.settings
        self.apply_theme(); self.apply_menu(); self.apply_shortcuts(); self.apply_editor_settings()
        if bool(getattr(self, '_collapsed', False)) != s.get('menu_collapsed'): self.toggle_collapse()
        if not self.focus_mode: self.detail.setVisible(s.get('show_detail')); self.reference.setVisible(s.get('show_reference')); self.fit_panels()
        for combo, key in ((self.characters.thumb, 'char_thumb_size'), (self.characters.ratio, 'char_image_ratio'), (self.records.unit, 'records_unit'),
                           (self.characters.display, 'char_display'), (self.characters.group, 'char_group')):
            combo.blockSignals(True); combo.setCurrentIndex(max(0, combo.findData(s.get(key)))); combo.blockSignals(False)
        self.records.stamp.blockSignals(True); self.records.stamp.setChecked(s.get('records_stamp')); self.records.stamp.blockSignals(False)
        for w, v in ((self.characters.arch_ac, s.get('char_archived_autocomplete')),):
            w.blockSignals(True); w.setChecked(v); w.blockSignals(False)
        self.characters.view.blockSignals(True); self.characters.view.setCurrentIndex(max(0, self.characters.view.findData(s.get('char_view')))); self.characters.view.blockSignals(False)
        old = self.settings_page; i = self.stack.indexOf(old)
        self.settings_page = SettingsPage(self); self.pages['settings'] = self.settings_page
        self.stack.insertWidget(i, self.settings_page)
        if self.stack.currentWidget() is old: self.stack.setCurrentWidget(self.settings_page)
        self.stack.removeWidget(old)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, 'toasts', None) and self.toasts.cards: self.toasts.relayout()
        c = getattr(self, '_cover', None)              # v1.98: 앞서 정의한 같은 이름 함수가 가려져 있던 것을 합침(창 크기 바뀌어도 가리기 유지)
        if c is not None and c.isVisible(): c.setGeometry(self.rect())
        if getattr(self, 'stack', None) is not None: QTimer.singleShot(0, self, self.fit_panels)

    # ---------------------------------------------------------------- 패널 너비 기억(화면마다)
    def _panel_moved(self, _pos=0, _idx=0):
        if not self._pw_apply and not self.focus_mode: self._pw_timer.start(300)

    def _panel_save(self):
        """작가가 끌어 바꾼 너비를 지금 화면에 기억한다(보이는 패널만, 숫자만 저장)."""
        key = self.current_key()
        if not key or self.focus_mode: return
        cur = {k: v for k, v in self.settings.get('panel_widths').items()}; row = dict(cur.get(key, {}))
        for k, w in (('detail', self.detail), ('reference', self.reference)):
            if w.isVisible() and w.width() >= max(120, w.minimumWidth()): row[k] = int(w.width())
        cur[key] = row; self.settings.set('panel_widths', cur); self.settings.save()

    def _apply_panel_widths(self, key):
        saved = self.settings.get('panel_widths').get(key, {})
        if self.focus_mode or not saved or not hasattr(self, 'split'): return
        total = self.split.width() - self.split.handleWidth() * 2
        d, r = self.detail.isVisible(), self.reference.isVisible()
        dw = max(self.detail.minimumWidth(), saved.get('detail', self.detail.width())) if d else 0
        rw = max(self.reference.minimumWidth(), saved.get('reference', self.reference.width())) if r else 0
        room = 360                                            # 가운데 영역이 이보다 좁아지지 않게 양쪽을 줄인다
        over = dw + rw + room - total
        if over > 0:
            cut = min(over, max(0, rw - self.reference.minimumWidth())) if r else 0; rw -= cut; over -= cut
            if over > 0 and d: dw = max(self.detail.minimumWidth(), dw - over)
        if total < 400: return                                  # 아직 창이 자리 잡기 전이면 건드리지 않는다
        self._pw_apply = True
        try: self.split.setSizes([dw, max(0, total - dw - rw), rw])
        finally: self._pw_apply = False
        for k, w in (('detail', dw), ('reference', rw)):
            if w: self._panel_w[k] = w

    # ---------------------------------------------------------------- 12-16 (14)(15) 좁은 창 패널 자동 접기
    def fit_panels(self):
        """지금 화면이 가운데 영역보다 넓으면 참고 패널 → 회차·씬 패널 순으로 잠시 접는다.
        큰 창(가로 1600 이상)은 넘칠 때만, 노트북 크기 창은 단추가 한 줄에 들어가는 너비를 기준으로 판단한다.
        작가가 정한 표시 설정(show_detail·show_reference)은 바꾸지 않는다. 집필 화면은 회차·씬 패널을 접지 않는다."""
        if self.focus_mode or not hasattr(self, 'split'): return
        page = self.stack.currentWidget(); key = next((k for k, v in self.pages.items() if v is page), '')
        want = self.page_panels(key)
        if self._start_mode: want = {'detail': False, 'reference': False}
        show = dict(want); folded = []
        if self.settings.get('panel_auto_fold') and page is not None and not getattr(self, '_fold_override', False):
            roomy = page.sizeHint().width() if self.width() < 1600 and key != 'write' else 0   # 노트북 크기 창: 단추가 한 줄에 들어갈 만큼 넉넉히(집필 화면 제외)
            need = max(page.minimumSizeHint().width(), roomy) + max(30, self.center_frame.width() - self.stack.width() + 6)   # 가운데 틀의 여백까지
            pw = {'detail': self.detail, 'reference': self.reference}      # 보이는 패널은 지금 너비, 접힌 패널은 마지막 너비로 어림
            mem = self.settings.get('panel_widths').get(key, {})
            widths = {k: max(p.minimumWidth(), p.width() if p.isVisible() else mem.get(k) or self._panel_w.get(k, 192 if k == 'detail' else 224)) for k, p in pw.items()}
            total = self.split.width() - self.split.handleWidth() * 2
            def center(): return total - sum(widths[k] for k in show if show[k])
            for k in ('reference', 'detail'):
                if center() >= need: break
                if show[k] and not (k == 'detail' and key == 'write'): show[k] = False; folded.append(k)
        for k, w in (('detail', self.detail), ('reference', self.reference)):
            if w.isVisible() and w.width() > 50: self._panel_w[k] = w.width()
            if w.isVisible() != show[k]: w.setVisible(show[k])
        self._apply_panel_widths(key)
        self.folded = folded; self.refresh_panel_buttons()
        names = {'detail': '회차·씬', 'reference': '참고'}
        self.st_fold.setText(('좁은 창이라 ' + '·'.join(names[k] for k in folded) + ' 패널을 잠시 접었습니다') if folded else '')
        self.st_fold.setToolTip(self.st_fold.text() + '\n창을 넓히면 다시 펼쳐집니다. 환경설정 → 화면 배치에서 자동 접기를 끌 수 있습니다.')
        self.st_fold.setVisible(bool(folded))

    def closeEvent(self, e):
        if self.close_work():
            self.timer.stop(); e.accept()
            m = self.isMaximized(); g = self.normalGeometry() if m else self.geometry()
            self.settings.set('window_geom', workpos.clean_geom([g.x(), g.y(), g.width(), g.height(), int(m)])); self.settings.save()
        else: e.ignore()


# ==================================================================== startup
def choose_folder(settings, parent=None):
    """Returns (folder, password) or None. Only the folder the user picks is used."""
    folder = settings.get('data_folder')
    while True:
        if not folder or not Path(folder).is_dir():
            QMessageBox.information(parent, '데이터 폴더 선택', '작품을 저장할 전용 폴더를 선택해 주세요.\n실제 창작 자료가 들어 있는 폴더가 아닌, 비어 있는 새 폴더를 권장합니다.')
            folder = QFileDialog.getExistingDirectory(parent, '데이터 폴더 선택')
            if not folder: return None
        if cloud_folder_warning(folder):
            if QMessageBox.warning(parent, '클라우드 동기화 폴더 경고', '선택한 폴더가 OneDrive/Dropbox 등 클라우드 동기화 폴더로 보입니다.\n이 경우 원고가 그 서비스로 전송될 수 있습니다. 로컬 폴더 사용을 권장합니다.\n그래도 이 폴더를 사용할까요?',
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                folder = ''; continue
        if FolderPassword.exists(folder):
            import pwremember
            saved = pwremember.load(folder)       # 이 PC에서 기억한 비밀번호(선택 기능, Windows 로그인 계정에 묶임)
            if saved is not None and FolderPassword.verify(folder, saved):
                settings.set('data_folder', folder); settings.save(); return folder, saved
            if saved is not None: pwremember.forget()      # 맞지 않으면 기억 삭제
            from ui_dialogs import PasswordDialog
            err = ''
            while True:
                dlg = PasswordDialog('enter', parent, remember_ok=pwremember.available() and not os.environ.get('DRAMA_STUDIO_SETTINGS_DIR'), error=err)
                if not dlg.exec(): return None
                pw, rem = dlg.values()
                if FolderPassword.verify(folder, pw):
                    settings.set('data_folder', folder); settings.save()
                    if rem: pwremember.save(folder, pw)
                    return folder, pw
                err = '비밀번호가 맞지 않습니다.'
        try:
            empty = not any(Path(folder).iterdir())
        except OSError:
            empty = False
        if not empty:
            QMessageBox.warning(parent, '폴더 선택', '이 폴더는 비어 있지 않습니다. 기존 파일 보호를 위해 비어 있는 새 폴더를 선택해 주세요.'); folder = ''; continue
        from ui_dialogs import PasswordDialog
        dlg = PasswordDialog('set', parent)
        if not dlg.exec(): return None
        pw, _rem = dlg.values()
        FolderPassword.initialise(folder, pw); settings.set('data_folder', folder); settings.save(); return folder, pw


def make_app(argv=None):
    existing = QApplication.instance()
    app = existing or QApplication(argv or sys.argv)
    if existing:
        # 같은 프로세스에서 다시 부를 때(자동 시험)만: 앞서 닫힌 창을 실제로 해제한다. 남은 창이 쌓이면 테마 적용
        # (앱 전체 스타일시트)이 창 수에 비례해 느려진다. 실제 실행에서는 한 번만 불리므로 영향 없음.
        from PySide6.QtCore import QCoreApplication, QEvent
        for w in app.topLevelWidgets():
            w.hide(); w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    if not getattr(app, '_fusion', False):     # Windows 11 기본 스타일은 앱 스타일시트와 섞이며 목록 글자 잘림·아이콘 겹침·포커스 상자를 만든다 → 모든 OS에서 같은 Fusion
        try: app.setStyle('Fusion'); app._fusion = True
        except Exception: pass
    from ui_dialogs import install_popups; install_popups()      # 알림·확인 창을 공통 팝업 모양으로
    if not getattr(app, '_ko_tr', None):   # 표준 단추(OK/Cancel/Yes/No)를 한국어로. 프로그램에 들어 있는 Qt 번역 파일만 읽는다.
        from PySide6.QtCore import QTranslator, QLibraryInfo
        tr = QTranslator(app)
        if tr.load('qtbase_ko', QLibraryInfo.path(QLibraryInfo.TranslationsPath)): app.installTranslator(tr); app._ko_tr = tr
    fams = set(QFontDatabase.families())
    for f in UI_FONTS:
        if f in fams:
            ft = QFont(f, 10); ft.setHintingPreference(QFont.PreferNoHinting); app.setFont(ft); break   # 작은 글자 힌팅 깨짐 완화
    return app


def main():
    if '--selfcheck' in sys.argv:
        import selfcheck
        i = sys.argv.index('--selfcheck')
        return selfcheck.run(sys.argv[i + 1] if len(sys.argv) > i + 1 else None)
    app = make_app()
    settings = DeviceSettings()
    try:       # 시작 비밀번호 창부터 앱과 같은 디자인(테마·글꼴)을 쓴다
        import fontprefs
        fams = fontprefs.families(); pal = palette(settings.get('theme'), settings.get('mode'))
        app.setProperty('ui_mode', settings.get('mode'))
        app.setStyleSheet(stylesheet(pal, settings.get('ui_font_px'), bool(settings.get('theme_strong')), fontprefs.title_family(settings, fams), fontprefs.ui_family(settings, fams)))
    except Exception: pass
    picked = choose_folder(settings)
    if not picked: return 0
    folder, pw = picked
    w = MainWindow(StudioCatalog(folder, pw), settings); w.showMaximized() if w._start_max else w.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
