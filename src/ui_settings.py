"""환경설정 (12-15 C안: 분류 목록 + 상세 혼합형, 13종 분류, 설정 검색, 가능한 경우 즉시 반영).
설정은 이 기기의 device.json에만 저장한다. 초기화는 화면 설정만 되돌리고 작품·원고·인물·설정 자료·백업은 지우지 않는다.
외부 오류 보고·자동 업데이트·로그인 없음."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem, QStackedWidget, QLineEdit, QLabel, QComboBox, QSpinBox, QCheckBox,
                               QPushButton, QFormLayout, QPlainTextEdit, QTableWidget, QTableWidgetItem, QHeaderView, QKeySequenceEdit, QScrollArea,
                               QMessageBox)
from ui_pages import label, confirm
from ui_theme import THEME_NAMES, MENUS, APP_VERSION, ASSETS
import shortcuts as sc
from notify import SOUND_CATEGORIES, SOUND_DEFAULTS, DURATIONS

CATS = ('일반 설정', '화면 및 테마', '화면 배치', '대본 편집기', '단축키', '인물 및 관계도', '집필 목표 및 통계', '알림', '저장 및 백업',
        '기기 및 동기화', '보안 및 개인정보', '내보내기', '프로그램 정보')
KEYS = {  # 분류별 초기화 대상 (기기 화면 설정만)
    '일반 설정': ('open_last_work', 'last_menu', 'open_target', 'work_open_target', 'window_geom', 'work_tabs_limit', 'work_tabs_restore'), '화면 및 테마': ('theme', 'mode', 'ui_font_px', 'theme_strong', 'ui_font_family', 'title_font_family'),
    '화면 배치': ('menu_hidden', 'menu_order', 'menu_collapsed', 'show_detail', 'show_reference', 'panel_widths', 'panel_by_page', 'panel_auto_fold', 'home_hidden', 'board_hide_empty', 'board_show_progress', 'board_sort', 'board_hidden_states', 'home_view', 'home_size', 'home_fields', 'home_field_order', 'shelf_fields', 'home_recent_count', 'deadline_alert_days', 'home_recent_hidden', 'recent_opened'),
    '대본 편집기': ('editor_font_pt', 'editor_font_family', 'editor_letter_spacing', 'editor_zoom', 'autocomplete', 'editor_auto_format', 'editor_colon_speaker', 'editor_block_style', 'editor_view', 'editor_scope', 'editor_kind_tint', 'editor_line_highlight', 'editor_line_numbers', 'editor_line_spacing', 'editor_toolbar', 'editor_revmarks'), '단축키': ('shortcuts',), '인물 및 관계도': ('char_thumb_size', 'char_image_ratio', 'char_archived_autocomplete', 'char_required', 'char_view', 'char_tab', 'char_recent', 'char_last', 'char_display', 'char_group', 'char_search_scope', 'char_search_exact', 'char_sort', 'char_sort_desc', 'char_group_collapsed', 'role_colors', 'char_table_cols', 'relmap_snap', 'relmap_grid', 'names_view', 'names_cols', 'names_sort', 'names_sort_desc', 'names_colors', 'names_hide_empty', 'names_panel', 'work_state_colors'),
    '집필 목표 및 통계': ('records_unit', 'records_stamp', 'records_range', 'records_hidden', 'records_order', 'records_view'),
    '알림': ('toast_seconds', 'sound_mute', 'sound_categories', 'focus_hide_notices'), '저장 및 백업': ('trash_days', 'trash_auto_delete', 'backup_view'),
    '보안 및 개인정보': ('search_recent_on', 'search_remember', 'hide_titles'), '내보내기': (), '기기 및 동기화': ('sync_enabled', 'sync_port', 'sync_label_kind', 'sync_last'), '프로그램 정보': ()}
COMPONENTS = (('Python', None, 'PSF'), ('PySide6', 'PySide6', 'LGPLv3'), ('cryptography', 'cryptography', 'Apache-2.0 / BSD'),
              ('python-docx', 'python-docx', 'MIT'), ('lxml', 'lxml', 'BSD'))


class SettingsPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.s = app.settings; self.words = {}
        lay = QVBoxLayout(self)
        from ui_header import PageTitle
        lay.addWidget(PageTitle('settings', '환경설정'))
        top = QHBoxLayout(); lay.addLayout(top)       # UI 개정: 분류를 위쪽 탭 줄로(설정 내용·검색은 그대로)
        self.search = QLineEdit(); self.search.setPlaceholderText('설정 검색'); self.search.setClearButtonEnabled(True); self.search.textChanged.connect(self.filter); self.search.setMaximumWidth(280); top.addWidget(self.search)
        self.result = label('', 'Muted'); top.addWidget(self.result, 1)
        from PySide6.QtWidgets import QListView
        from PySide6.QtCore import QSize
        self.cats = QListWidget(); self.cats.setObjectName('CatTabs'); self.cats.setFlow(QListView.LeftToRight); self.cats.setWrapping(True); self.cats.setResizeMode(QListView.Adjust)
        self.cats.setSpacing(4); self.cats.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.cats.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded); self.cats.setMovement(QListView.Static)
        self.cats.setFixedHeight(100); lay.addWidget(self.cats)
        self.stack = QStackedWidget(); lay.addWidget(self.stack, 1)
        fm = self.cats.fontMetrics()
        for c in CATS:
            self.cats.addItem(c); self.cats.item(self.cats.count() - 1).setSizeHint(QSize(fm.horizontalAdvance(c) + 60, 38)); self.stack.addWidget(self.page(c))
        self.cats.currentRowChanged.connect(self._cat_changed)
        last = self.s.get('settings_last'); self.cats.setCurrentRow(last if 0 <= last < len(CATS) else 1)

    def _cat_changed(self, i):
        if i < 0: return
        self.stack.setCurrentIndex(i); self.s.set('settings_last', i); self.save()

    def forget_pw(self):
        import pwremember
        pwremember.forget(); self.pwr.setEnabled(False); self.app.notify('info', '이 PC의 비밀번호 기억을 삭제했습니다. 다음 시작부터 비밀번호를 묻습니다.', 'toast')

    def save(self):
        """(30) 저장 실패 시 정상 설정 보호: 기존 파일은 그대로 두고 이번 실행에만 적용됨을 알린다."""
        if not self.s.save():
            self.app.notify('warn', '설정 파일을 저장하지 못했습니다. 바꾼 설정은 이번 실행 동안만 적용되고, 기존 설정 파일은 그대로 있습니다.', 'banner')

    # ------------------------------------------------------------ search (22)
    def filter(self, q):
        q = q.strip().casefold(); first = None; hits = 0
        for i, c in enumerate(CATS):
            ok = not q or q in c.casefold() or any(q in w.casefold() for w in self.words.get(c, ()))
            self.cats.item(i).setHidden(not ok)
            if ok: hits += 1; first = i if first is None else first
        self.result.setText('' if not q else (f'{hits}개 분류에서 찾음' if hits else '검색 결과가 없습니다.'))
        if q and first is not None and self.cats.item(self.cats.currentRow()).isHidden(): self.cats.setCurrentRow(first)

    # ------------------------------------------------------------ pages
    def page(self, c):
        outer = QScrollArea(); outer.setWidgetResizable(True); w = QWidget(); outer.setWidget(w)
        l = QVBoxLayout(w); l.addWidget(label(c, 'Title')); f = QFormLayout(); l.addLayout(f); words = []
        def row(name, widget, tip=''):
            f.addRow(name, widget); words.append(name)
            if tip: words.append(tip); widget.setToolTip(tip)
            return widget
        def note(text):
            l.addWidget(label(text, 'Muted')); words.append(text)
        s = self.s
        if c == '일반 설정':
            cb = row('시작할 때', QCheckBox('마지막으로 연 작품을 자동으로 열기')); cb.setChecked(s.get('open_last_work')); cb.toggled.connect(lambda v: self.set('open_last_work', v))
            words.append('마지막 작품')
            import workpos
            self.open_target = row('작품을 열 때', QComboBox(), '이동 위치 마지막 작업 위치 매번 선택')
            [self.open_target.addItem(n, k) for k, n in workpos.TARGETS]; self.open_target.setCurrentIndex(max(0, self.open_target.findData(s.get('open_target'))))
            self.open_target.currentIndexChanged.connect(lambda i: self.set('open_target', self.open_target.itemData(i)))
            note('작품별로 다르게 하려면 홈의 작품 목록에서 오른쪽 클릭 → \'열 때 이동할 곳\'을 고르세요.')
            import worktabs
            self.tab_limit = row('작품 탭 최대 개수', QComboBox(), '작품 탭 개수 탭 한도')
            [self.tab_limit.addItem(f'{n}개' + (' (기본)' if n == worktabs.DEFAULT_LIMIT else ''), n) for n in worktabs.LIMITS]
            self.tab_limit.setCurrentIndex(max(0, self.tab_limit.findData(s.get('work_tabs_limit'))))
            self.tab_limit.currentIndexChanged.connect(lambda i: self.set('work_tabs_limit', self.tab_limit.itemData(i)))
            self.tab_restore = row('다시 실행할 때 작품 탭', QComboBox(), '이전 탭 복원')
            [self.tab_restore.addItem(n, k) for k, n in worktabs.RESTORE]; self.tab_restore.setCurrentIndex(max(0, self.tab_restore.findData(s.get('work_tabs_restore'))))
            self.tab_restore.currentIndexChanged.connect(lambda i: self.set('work_tabs_restore', self.tab_restore.itemData(i)))
            note('탭 개수를 줄여도 이미 열린 탭은 닫지 않고, 새 작품을 열 때부터 적용합니다. 고정 탭은 일괄 닫기에서 제외됩니다.')
            b = QPushButton('모든 작품의 위치 기록 지우기…'); b.clicked.connect(self.forget_positions); l.addWidget(b); words.append('위치 기록')
            b = QPushButton('모든 화면 설정 초기화…'); b.setObjectName('Danger'); b.clicked.connect(self.reset_all); l.addWidget(b); words.append('전체 초기화')
            note('초기화는 이 기기의 화면 설정만 기본값으로 되돌립니다. 작품·원고·인물·설정 자료·백업은 지우지 않으며, 데이터 폴더 위치도 그대로입니다.')
        elif c == '화면 및 테마':
            self.theme = QComboBox(); [self.theme.addItem(v, k) for k, v in THEME_NAMES.items()]; self.theme.setCurrentIndex(max(0, self.theme.findData(s.get('theme'))))
            self.mode = QComboBox(); self.mode.addItem('라이트', 'light'); self.mode.addItem('다크', 'dark'); self.mode.setCurrentIndex(0 if s.get('mode') == 'light' else 1)
            self.font = QSpinBox(); self.font.setRange(12, 20); self.font.setValue(s.get('ui_font_px')); self.font.setSuffix(' px')
            row('색상 테마', self.theme); row('화면 모드', self.mode, '라이트 다크'); row('UI 글자 크기', self.font, '글꼴 크기')
            for wdg in (self.theme, self.mode): wdg.currentIndexChanged.connect(self.apply_theme)
            self.font.valueChanged.connect(self.apply_theme)
            import fontprefs        # 12-3 글꼴 B안: 설치된 글꼴만 고를 수 있음
            kf = fontprefs.korean_families()
            self.ui_family = self._font_combo(kf, s.get('ui_font_family'), f"기본 ({fontprefs.ui_family({'ui_font_family': ''}) or '시스템'})")
            row('화면 글꼴', self.ui_family, '글꼴 Pretendard 메뉴 단추 목록')
            self.title_family = self._font_combo(kf, s.get('title_font_family'), f"기본 ({fontprefs.title_family({'title_font_family': ''}) or '화면 글꼴과 같음'})")
            row('제목 글꼴', self.title_family, '마루부리 큰 제목 작품 제목')
            for wdg in (self.ui_family, self.title_family): wdg.currentIndexChanged.connect(self.apply_theme)
            self.strong = row('글자 대비', QCheckBox('글자 대비 높이기'), '고대비 명도 대비 가독성')
            self.strong.setChecked(bool(s.get('theme_strong'))); self.strong.toggled.connect(self.apply_theme)
            b = QPushButton('색 대비 점검…'); b.clicked.connect(self.contrast_report); l.addWidget(b); words += ['색 대비 점검', '명도 대비']
            note('바꾸면 바로 반영됩니다. 테마는 이 기기에만 저장되며 작품 데이터는 바뀌지 않습니다.')
            note('글자 대비 높이기(기본 켜짐): 작은 안내 글자·삭제 단추·테두리·태그 글자만 진하게 합니다.')
            note('승인된 기본 색 5가지(배경·패널·메인·서브·글자)는 바뀌지 않습니다.')
            note('글꼴은 이 PC에 설치된 것만 고를 수 있습니다. 기본은 화면 글꼴 Pretendard·제목 글꼴 마루부리이며, 설치되어 있지 않으면 맑은 고딕 등으로 보입니다. 프로그램이 글꼴을 내려받지 않습니다.')
        elif c == '화면 배치':
            l.addWidget(label('메뉴 표시와 순서 (숨김은 데이터 삭제가 아닙니다)', 'Heading')); words += ['메뉴 표시 숨김', '메뉴 순서']
            from app_menu import menu_order
            names = {k: n for k, n, _ in MENUS}
            self.menu_list = QListWidget(); self.menu_list.setMinimumHeight(37 * len(MENUS) + 12)
            for key in menu_order(s.get('menu_order')):
                it = QListWidgetItem(names[key]); it.setData(Qt.UserRole, key)
                flags = Qt.ItemIsEnabled | Qt.ItemIsSelectable | (Qt.ItemIsUserCheckable if key not in ('home', 'settings') else Qt.NoItemFlags)
                it.setFlags(flags); it.setCheckState(Qt.Unchecked if key in s.get('menu_hidden') else Qt.Checked); self.menu_list.addItem(it)
            self.menu_list.itemChanged.connect(self.apply_menu); l.addWidget(self.menu_list)
            r = QHBoxLayout(); l.addLayout(r)
            for text, d in (('위로', -1), ('아래로', 1)):
                b = QPushButton(text); b.clicked.connect(lambda _=False, d=d: self.move_menu(d)); r.addWidget(b)
            b = QPushButton('기본 순서'); b.clicked.connect(self.default_menu_order); r.addWidget(b); r.addStretch()
            for key, text in (('show_detail', '왼쪽 회차·씬 패널 표시'), ('show_reference', '오른쪽 참고 패널 표시')):
                cb = QCheckBox(text); cb.setChecked(s.get(key)); cb.toggled.connect(lambda v, k=key: self.set_panel(k, v)); l.addWidget(cb); words.append(text)
            text = '창이 좁으면 참고·회차 패널 잠시 접기'
            cb = QCheckBox(text); cb.setChecked(s.get('panel_auto_fold')); cb.toggled.connect(lambda v: (self.set('panel_auto_fold', v), self.app.fit_panels())); l.addWidget(cb); words.append(text)
            cb.setToolTip('집필 화면의 회차·씬 패널은 접지 않습니다. 작가가 정한 패널 표시 설정은 바뀌지 않습니다.'); self.auto_fold_cb = cb
            note('홈과 환경설정은 숨길 수 없습니다. 순서와 숨김은 이 기기에만 저장됩니다.')
        elif c == '대본 편집기':
            self.ed_font = row('원고 글자 크기', QSpinBox(), '편집기 글꼴'); self.ed_font.setRange(9, 28); self.ed_font.setSuffix(' pt'); self.ed_font.setValue(s.get('editor_font_pt'))
            self.ed_font.valueChanged.connect(lambda v: (self.set('editor_font_pt', v), self.app.apply_editor_settings()))
            import fontprefs        # 12-3: 대본 편집기 글꼴·자간 (화면 표시만, 출력 양식과 별개)
            self.ed_family = row('편집기 글꼴', self._font_combo(fontprefs.korean_families(), s.get('editor_font_family'), '기본 (화면 글꼴과 같음)'), '편집기 글꼴 대본 글꼴')
            self.ed_family.currentIndexChanged.connect(lambda _i: (self.set('editor_font_family', self.ed_family.currentData() or ''), self.app.apply_editor_settings()))
            self.ed_spacing = row('편집기 자간', QComboBox(), '자간 글자 간격')
            for v in fontprefs.LETTER_SPACING: self.ed_spacing.addItem(f'{v}%' + (' (기본)' if v == 100 else ''), v)
            self.ed_spacing.setCurrentIndex(max(0, self.ed_spacing.findData(fontprefs.spacing(s))))
            self.ed_spacing.currentIndexChanged.connect(lambda _i: (self.set('editor_letter_spacing', self.ed_spacing.currentData()), self.app.apply_editor_settings()))
            self.auto = row('화자 자동완성', QCheckBox('화자 줄에서 등록 인물 후보 보이기')); self.auto.setChecked(s.get('autocomplete'))
            self.auto.toggled.connect(lambda v: (self.set('autocomplete', v), self.app.apply_editor_settings()))
            self.autofmt = row('자동 서식', QCheckBox('대사 다음 Enter에서 화자 줄로 자동 전환'), '자동 서식 끄기 블록 서식'); self.autofmt.setChecked(s.get('editor_auto_format'))
            self.autofmt.toggled.connect(lambda v: (self.set('editor_auto_format', v), self.app.apply_editor_settings()))
            self.colon = row('이름 : 대사', QCheckBox("지문 줄 맨 앞에 '등록 인물 이름 :'을 치면 대사 줄로 바꾸기"), '콜론 쌍점 화자 대사 자동'); self.colon.setChecked(s.get('editor_colon_speaker'))
            self.colon.toggled.connect(lambda v: (self.set('editor_colon_speaker', v), self.app.apply_editor_settings()))
            bs = row('블록별 서식', QPushButton('블록별 서식…'), '블록별 들여쓰기 글꼴 정렬'); bs.clicked.connect(self.app.block_style_dialog)
            note('자동 서식을 끄면 Enter는 항상 지문 줄을 만들고, 블록 유형은 Ctrl+1~5나 유형 상자로 직접 고릅니다. 이미 쓴 원고는 바뀌지 않습니다.')
            note('편집기 글자 크기·글꼴·자간·줄 간격은 이 PC 화면에서만 바뀌며, 원고와 출력 양식(대본 양식)의 글꼴과는 별개입니다.')
        elif c == '단축키':
            self.keys = QTableWidget(len(sc.ACTIONS), 2); self.keys.setHorizontalHeaderLabels(['기능', '단축키']); self.keys.verticalHeader().hide()
            self.keys.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch); self.keys.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch); self.key_edits = {}
            eff = sc.effective(s.get('shortcuts'))
            for i, (k, n, _d) in enumerate(sc.ACTIONS):
                it = QTableWidgetItem(n); it.setFlags(Qt.ItemIsEnabled); self.keys.setItem(i, 0, it); words.append(n)
                e = QKeySequenceEdit(QKeySequence(eff[k])); e.editingFinished.connect(self.apply_keys); self.keys.setCellWidget(i, 1, e); self.key_edits[k] = e
            self.keys.setMinimumHeight(40 + 34 * len(sc.ACTIONS)); l.addWidget(self.keys)
            r = QHBoxLayout(); l.addLayout(r)
            b = QPushButton('기본 단축키 복원'); b.clicked.connect(self.reset_keys); r.addWidget(b); words.append('기본 단축키 복원')
            b = QPushButton('선택 단축키 지우기'); b.clicked.connect(self.clear_key); r.addWidget(b); r.addStretch()
            self.key_msg = label('', None); l.addWidget(self.key_msg)
            note('기본값은 후보이며 최종 배정이 아닙니다(12-15 원문). 겹치는 단축키나 편집 기본 키(복사·붙여넣기·실행 취소 등)는 저장하지 않습니다.')
        elif c == '인물 및 관계도':
            from ui_charimages import RATIO_NAMES, THUMB_NAMES
            self.c_size = row('목록 이미지 크기', QComboBox()); [self.c_size.addItem(n, k) for k, n in THUMB_NAMES.items()]; self.c_size.setCurrentIndex(max(0, self.c_size.findData(s.get('char_thumb_size'))))
            self.c_ratio = row('이미지 비율', QComboBox()); [self.c_ratio.addItem(n, k) for k, n in RATIO_NAMES.items()]; self.c_ratio.setCurrentIndex(max(0, self.c_ratio.findData(s.get('char_image_ratio'))))
            self.c_size.currentIndexChanged.connect(lambda _: self.set_char('char_thumb_size', self.c_size.currentData()))
            self.c_ratio.currentIndexChanged.connect(lambda _: self.set_char('char_image_ratio', self.c_ratio.currentData()))
            self.c_arch = row('보관함 인물', QCheckBox('보관함 인물도 화자 자동완성에 포함 (기본: 제외)')); self.c_arch.setChecked(s.get('char_archived_autocomplete'))
            self.c_arch.toggled.connect(self.set_arch)
            b = QPushButton('최근 열람 인물 기록 지우기'); b.clicked.connect(lambda: (self.s.set('char_recent', {}), self.save())); l.addWidget(b, 0, Qt.AlignLeft); words += ['최근 열람', '작성 현황', '자동완성']
            note('관계도 노드 모양·크기는 관계도 화면에서 노드마다 정합니다. 최근 열람·마지막 위치는 인물 ID만 이 기기에 저장하며 이름은 저장하지 않습니다.')
        elif c == '집필 목표 및 통계':
            from records import UNITS
            from ui_records import UNIT_NAMES
            self.r_unit = row('분량 단위', QComboBox()); [self.r_unit.addItem(UNIT_NAMES[u], u) for u in UNITS]; self.r_unit.setCurrentIndex(max(0, self.r_unit.findData(s.get('records_unit'))))
            self.r_stamp = row('완료 도장', QCheckBox('목표를 달성하면 도장 표시')); self.r_stamp.setChecked(s.get('records_stamp'))
            self.r_unit.currentIndexChanged.connect(lambda _: self.set_records('records_unit', self.r_unit.currentData()))
            self.r_stamp.toggled.connect(lambda v: self.set_records('records_stamp', v))
            note('목표 달성 시각 효과는 도장만 씁니다(12-13·12-15). 목표 자체는 집필 기록 화면에서 정합니다.')
        elif c == '알림':
            self.t_sec = row('일반 알림 표시 시간', QComboBox()); [self.t_sec.addItem(f'{d}초', d) for d in DURATIONS]; self.t_sec.setCurrentIndex(max(0, self.t_sec.findData(s.get('toast_seconds'))))
            self.t_sec.currentIndexChanged.connect(lambda _: self.set('toast_seconds', self.t_sec.currentData()))
            self.focus_hide = row('집중 모드', QCheckBox('집중 모드에서는 일반 알림 숨기기 (중요 오류는 표시)')); self.focus_hide.setChecked(s.get('focus_hide_notices'))
            self.focus_hide.toggled.connect(lambda v: self.set('focus_hide_notices', v))
            self.mute = row('소리', QCheckBox('모든 알림 소리 끄기')); self.mute.setChecked(s.get('sound_mute')); self.mute.toggled.connect(lambda v: self.set('sound_mute', v))
            self.sound = {}
            cur = dict(SOUND_DEFAULTS, **s.get('sound_categories'))
            for k, n, d in SOUND_CATEGORIES:
                cb = QCheckBox(n + (' (기본 켜짐)' if d else '')); cb.setChecked(cur[k]); cb.toggled.connect(self.apply_sound); self.sound[k] = cb; row('', cb); words.append(n)
            b = QPushButton('알림 기록 보기'); b.clicked.connect(self.app.show_notices); l.addWidget(b); words.append('알림 기록')
            note('자동 저장은 상태줄에만, 수동 저장·백업·내보내기 완료는 우측 하단 알림, 확인이 필요한 일은 상단 배너, 저장 실패는 해결하거나 확인할 때까지 계속 표시합니다. 소리는 운영체제 기본 알림음입니다. 알림 기록은 이번 실행 동안만 메모리에 두며 파일로 남기지 않습니다.')
        elif c == '저장 및 백업':
            l.addWidget(label(f"데이터 폴더: {self.app.store.root}")); words += ['데이터 폴더', '자동 저장', '백업', '휴지통 보관 기간']
            from storage import TRASH_CHOICES
            self.t_days = row('휴지통 보관 기간', QComboBox()); [self.t_days.addItem(f'{d}일' if d else '기간 제한 없음', d) for d in TRASH_CHOICES]; self.t_days.setCurrentIndex(max(0, self.t_days.findData(s.get('trash_days'))))
            self.t_days.currentIndexChanged.connect(lambda _: self.set('trash_days', self.t_days.currentData()))
            b = QPushButton('저장·백업 화면 열기'); b.clicked.connect(lambda: self.app.go('backup')); l.addWidget(b)
            note('자동 저장: 변경 후 3초 · 자동 백업: 변경 있는 날 하루 1회 · 수동 백업은 자동 삭제 안 함 · 자동 영구 삭제는 휴지통 관리 창에서 따로 켭니다(기본 꺼짐).')
        elif c == '기기 및 동기화':
            self.sync_on = row('기기 직접 동기화', QCheckBox('같은 공유기 안 수동 동기화 사용 (기본 꺼짐)'), '동기화 기기 등록 네트워크'); self.sync_on.setChecked(s.get('sync_enabled'))
            self.sync_on.toggled.connect(self.set_sync)
            self.sync_kind = row('이 PC', QComboBox(), '데스크톱 노트북'); [self.sync_kind.addItem(t, k) for k, t in (('desktop', '데스크톱 (메인)'), ('laptop', '노트북 (보조)'))]
            self.sync_kind.setCurrentIndex(max(0, self.sync_kind.findData(s.get('sync_label_kind')))); self.sync_kind.currentIndexChanged.connect(lambda _: self.set('sync_label_kind', self.sync_kind.currentData()))
            self.sync_port = row('포트', QSpinBox(), '포트'); self.sync_port.setRange(1024, 65535); self.sync_port.setValue(s.get('sync_port')); self.sync_port.valueChanged.connect(lambda v: self.set('sync_port', v))
            b = QPushButton('기기 연결 화면 열기'); b.clicked.connect(lambda: self.app.go('backup')); l.addWidget(b)
            r2 = QHBoxLayout(); l.addLayout(r2)
            for t, fn in (('화면 설정 내보내기…', self.export_settings), ('화면 설정 가져오기…', self.import_settings)):
                b = QPushButton(t); b.clicked.connect(lambda _=False, f=fn: f()); r2.addWidget(b); words.append(t)
            r2.addStretch()
            note('다른 PC로 화면 설정(테마·글자 크기·편집기 보기·단축키·표시 항목 등)을 옮깁니다. 작품·원고는 들어가지 않고, 작품 ID·창 위치·데이터 폴더·동기화 정보도 옮기지 않습니다. 가져오기 전 지금 설정은 device.before-import.json으로 남깁니다. 대본 양식은 작품 파일 안에 있어 작품 백업·동기화로 함께 옮겨집니다.')
            note('꺼져 있으면 이 프로그램은 네트워크 통신을 전혀 하지 않습니다. 켜도 "연결 대기"나 "지금 동기화"를 누른 동안에만 통신합니다. '
                 '같은 공유기 안의 등록된 두 기기끼리만, TLS 1.3 암호화로 직접 연결하며 외부 서버·중계·클라우드는 쓰지 않습니다. '
                 '시험 기능: 실제 Windows 두 대에서 보안 검증을 마치기 전에는 실제 원고에 쓰지 마세요. 화면 설정은 기기마다 따로 저장됩니다.')
        elif c == '보안 및 개인정보':
            l.addWidget(label('이 프로그램에는 AI 기능, 외부 서버, 자동 업데이트, 원격·외부 오류 보고, 텔레메트리, 광고, 로그인이 없습니다.\n저장 암호화는 검증 전 후보 기능입니다. 비밀번호를 잃으면 복구할 수 없습니다.')); words += ['오류 보고', '개인정보', '암호화']
            self.recent = row('최근 검색어', QCheckBox('작품 검색어를 데이터 폴더에 암호화해 저장')); self.recent.setChecked(s.get('search_recent_on')); self.recent.toggled.connect(lambda v: self.set('search_recent_on', v))
            b = QPushButton('최근 검색어 모두 지우기'); b.clicked.connect(self.clear_recent); l.addWidget(b)
            import pwremember
            if pwremember.available():
                l.addWidget(label('비밀번호 기억: 켜면 이 PC의 이 Windows 계정에서는 시작 때 비밀번호를 묻지 않습니다(다른 PC·다른 계정에서는 열리지 않음). 시작할 때 비밀번호를 입력한 뒤 묻는 창에서 켤 수 있고, 아래 단추로 끌 수 있습니다.'))
                self.pwr = QPushButton('이 PC의 비밀번호 기억 끄기(삭제)'); self.pwr.setEnabled(pwremember.exists()); self.pwr.clicked.connect(self.forget_pw); l.addWidget(self.pwr, 0, Qt.AlignLeft); words += ['비밀번호 기억']
            t = QPlainTextEdit(); t.setReadOnly(True); t.setMinimumHeight(260); words.append('보안 정책')
            try: t.setPlainText((ASSETS / 'security_policy.md').read_text(encoding='utf-8'))
            except OSError: t.setPlainText('정책 파일을 찾을 수 없습니다.')
            l.addWidget(t, 1)
        elif c == '내보내기':
            note('대본 출력 형식(PDF·DOCX·TXT)·양식·저장 위치는 내보내기 화면에서 매번 고릅니다. 같은 이름의 파일이 있으면 기본은 새 이름으로 저장합니다.')
            b = QPushButton('내보내기 화면 열기'); b.clicked.connect(lambda: self.app.go('export')); l.addWidget(b)
        elif c == '프로그램 정보':
            l.addWidget(label(f'드라마 집필실 {APP_VERSION} (개발 버전 · 배포 금지)', 'Heading')); words += ['버전', '라이선스']
            t = QTableWidget(len(COMPONENTS), 3); t.setHorizontalHeaderLabels(['구성 요소', '버전', '라이선스']); t.verticalHeader().hide(); t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            for i, (n, dist, lic) in enumerate(COMPONENTS):
                for j, v in enumerate((n, self._version(dist), lic)): t.setItem(i, j, QTableWidgetItem(v))
            t.setMinimumHeight(40 + 32 * len(COMPONENTS)); l.addWidget(t)
            note('버전은 이 컴퓨터에 설치된 구성 요소에서 읽습니다(인터넷 확인 없음). 업데이트는 자동으로 하지 않습니다.')
        if KEYS.get(c):
            b = QPushButton(f'"{c}" 초기화'); b.clicked.connect(lambda _=False, c=c: self.reset_cat(c)); l.addWidget(b, 0, Qt.AlignLeft)
        l.addStretch(); self.words[c] = words; return outer

    @staticmethod
    def _version(dist):
        import sys
        if dist is None: return sys.version.split()[0]
        try:
            from importlib.metadata import version
            return version(dist)
        except Exception: pass
        try:      # 묶음 실행 파일에서는 설치 정보가 없을 수 있어 모듈의 버전 값을 읽는다
            import importlib
            mod = importlib.import_module({'python-docx': 'docx'}.get(dist, dist))
            v = getattr(mod, '__version__', None) or getattr(getattr(mod, 'etree', None), '__version__', None)
            return str(v) if v else '확인 불가'
        except Exception: return '확인 불가'

    # ------------------------------------------------------------ apply (29: 즉시 반영)
    def forget_positions(self):
        import workpos
        if not confirm(self, '위치 기록 지우기', '모든 작품의 마지막 작업 위치(메뉴·씬·커서) 기록을 지울까요?\n원고와 작품 자료는 지우지 않습니다.'): return
        if self.app.work: self.app._skip_remember = True
        workpos.forget(self.s); self.save(); self.app.toast('위치 기록을 지웠습니다. 원고는 그대로입니다.')

    def set(self, k, v):
        self.s.set(k, v); self.save()

    def _font_combo(self, fams, cur, default_text):
        cb = QComboBox(); cb.addItem(default_text, '')
        for f in fams: cb.addItem(f, f)
        if cur and cb.findData(cur) < 0: cb.addItem(f'{cur} (이 PC에 없음 · 기본으로 보임)', cur)
        cb.setCurrentIndex(max(0, cb.findData(cur))); cb.setMaxVisibleItems(20); return cb

    def apply_theme(self, *_):
        self.s.set('theme', self.theme.currentData()); self.s.set('mode', self.mode.currentData()); self.s.set('ui_font_px', self.font.value())
        if hasattr(self, 'ui_family'): self.s.set('ui_font_family', self.ui_family.currentData() or ''); self.s.set('title_font_family', self.title_family.currentData() or '')
        if hasattr(self, 'strong'): self.s.set('theme_strong', self.strong.isChecked())
        self.save(); self.app.apply_theme()

    def contrast_report(self):
        from ui_contrast import ContrastDialog
        self._contrast = ContrastDialog(self, self.s.get('theme'), self.s.get('mode'), bool(self.s.get('theme_strong'))); self._contrast.exec()

    def _menu_keys(self):
        return [self.menu_list.item(i).data(Qt.UserRole) for i in range(self.menu_list.count())]

    def apply_menu(self, *_):
        items = [self.menu_list.item(i) for i in range(self.menu_list.count())]
        self.s.set('menu_hidden', [it.data(Qt.UserRole) for it in items if it.checkState() != Qt.Checked and it.data(Qt.UserRole) not in ('home', 'settings')])
        self.s.set('menu_order', self._menu_keys()); self.save(); self.app.apply_menu()

    def move_menu(self, d):
        r = self.menu_list.currentRow(); t = r + d
        if r < 0 or not 0 <= t < self.menu_list.count(): return
        self.menu_list.blockSignals(True); it = self.menu_list.takeItem(r); self.menu_list.insertItem(t, it); self.menu_list.setCurrentRow(t); self.menu_list.blockSignals(False)
        self.apply_menu()

    def default_menu_order(self):
        names = {k: n for k, n, _ in MENUS}; hidden = set(self.s.get('menu_hidden'))
        self.menu_list.blockSignals(True); items = {self.menu_list.item(i).data(Qt.UserRole): i for i in range(self.menu_list.count())}
        taken = {k: self.menu_list.takeItem(self.menu_list.row(self.menu_list.findItems(names[k], Qt.MatchExactly)[0])) for k in items}
        for k, _n, _ in MENUS: self.menu_list.addItem(taken[k])
        self.menu_list.blockSignals(False); self.apply_menu()

    def set_panel(self, k, v):
        self.set(k, v); (self.app.detail if k == 'show_detail' else self.app.reference).setVisible(v); self.app.fit_panels()

    def set_char(self, k, v):
        self.set(k, v); pg = self.app.characters
        combo = pg.thumb if k == 'char_thumb_size' else pg.ratio
        combo.blockSignals(True); combo.setCurrentIndex(max(0, combo.findData(v))); combo.blockSignals(False)

    def set_arch(self, v):
        self.set('char_archived_autocomplete', bool(v)); a = self.app.characters.arch_ac
        a.blockSignals(True); a.setChecked(bool(v)); a.blockSignals(False)

    def set_records(self, k, v):
        self.set(k, v); pg = self.app.records
        if k == 'records_unit': pg.unit.blockSignals(True); pg.unit.setCurrentIndex(max(0, pg.unit.findData(v))); pg.unit.blockSignals(False)
        else: pg.stamp.blockSignals(True); pg.stamp.setChecked(v); pg.stamp.blockSignals(False)

    def apply_sound(self, *_):
        self.set('sound_categories', {k: cb.isChecked() for k, cb in self.sound.items()})

    def export_settings(self, path=None):
        """2-8 화면 설정 내보내기 (작가가 고른 위치에만 저장)."""
        if path is None:
            from PySide6.QtWidgets import QFileDialog
            path, _ = QFileDialog.getSaveFileName(self, '화면 설정 내보내기', '드라마집필실_화면설정.json', '설정 파일 (*.json)')
        if not path: return False
        from pathlib import Path
        try: Path(path).write_bytes(self.s.export_portable())
        except OSError: self.app.notify('warn', '설정 파일을 저장하지 못했습니다.', 'banner'); return False
        self.app.toast('화면 설정을 내보냈습니다'); return True

    def import_settings(self, path=None):
        """2-8 화면 설정 가져오기: 검사 → 바뀌는 항목 수 확인 → 반영(이전 설정은 따로 남김)."""
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        if path is None: path, _ = QFileDialog.getOpenFileName(self, '화면 설정 가져오기', '', '설정 파일 (*.json)')
        if not path: return False
        from pathlib import Path
        try:
            p = Path(path)
            if p.is_symlink() or not p.is_file(): raise ValueError('파일을 찾을 수 없습니다.')
            vals, changed = self.s.inspect_portable(p.read_bytes())
        except (ValueError, OSError) as e: QMessageBox.warning(self, '화면 설정 가져오기', str(e)); return False
        if not changed: QMessageBox.information(self, '화면 설정 가져오기', '바뀌는 설정이 없습니다.'); return False
        if QMessageBox.question(self, '화면 설정 가져오기', f'설정 {len(changed)}개가 바뀝니다. 작품·원고는 바뀌지 않습니다. 가져올까요?') != QMessageBox.Yes: return False
        self.s.apply_portable(vals); self.app.reload_settings(); self.app.toast(f'화면 설정 {len(changed)}개를 가져왔습니다'); return True

    def set_sync(self, on):
        self.set('sync_enabled', bool(on))
        if hasattr(self.app, 'refresh_sync_status'): self.app.refresh_sync_status()

    def clear_recent(self):
        if not confirm(self, '최근 검색어', '저장된 최근 검색어를 모두 지웁니다. 작품은 바뀌지 않습니다.'): return
        try: self.app.home.sb.prefs().clear_recent()
        except Exception: pass

    # ------------------------------------------------------------ shortcuts (24)(25)(26)
    def apply_keys(self):
        new = {k: e.keySequence().toString(QKeySequence.PortableText) for k, e in self.key_edits.items()}
        bad = sc.conflicts(new)
        if bad:
            self.key_msg.setText('겹치는 단축키라 저장하지 않았습니다: ' + ', '.join(f'{sc.NAMES[k]} ↔ {other}' for k, other in bad)); self.key_msg.setStyleSheet('color: #B86E62;')
            return False
        self.s.set('shortcuts', {k: v for k, v in new.items() if v != sc.DEFAULTS[k]}); self.save(); self.app.apply_shortcuts()
        self.key_msg.setText('단축키를 저장했습니다.'); self.key_msg.setStyleSheet('color: #819367;'); return True

    def clear_key(self):
        r = self.keys.currentRow()
        if r >= 0: self.key_edits[sc.ACTIONS[r][0]].clear(); self.apply_keys()

    def reset_keys(self):
        if not confirm(self, '기본 단축키 복원', '모든 단축키를 기본값으로 되돌립니다.'): return
        for k, e in self.key_edits.items(): e.setKeySequence(QKeySequence(sc.DEFAULTS[k]))
        self.apply_keys()

    # ------------------------------------------------------------ reset (27)(28)
    def reset_cat(self, c):
        if not confirm(self, f'{c} 초기화', f'"{c}" 화면 설정만 기본값으로 되돌립니다.\n작품·원고·인물·설정 자료·백업은 지우지 않습니다.'): return
        self.s.reset_keys(KEYS[c]); self.save(); self.app.reload_settings()

    def reset_all(self):
        if not confirm(self, '모든 화면 설정 초기화', '이 기기의 모든 화면 설정을 기본값으로 되돌립니다.\n작품·원고·인물·설정 자료·백업과 데이터 폴더 위치는 그대로입니다.'): return
        self.s.reset_display(); self.save(); self.app.reload_settings()
