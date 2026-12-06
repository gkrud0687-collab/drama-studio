"""이름 모음집 화면 (3-10, 12-10). D안 이름 사전 + 상세 패널 기본, B안 카드·C안 표 보기 전환 (v1.95).

* 독립 이름 후보는 namebook.vault(암호화)에, 작품 인물은 실시간 참조(읽기 전용, 복사·병합 없음).
* 이름·뜻·한자는 직접 입력 또는 기존 인물 참조만. 자동 생성·추천·AI 없음.
* 보기·정렬·표 열·상태 색·빈 항목 숨김·상세 패널 접기는 이 PC 설정(device.json, 이름 글자는 저장하지 않음).
"""
from ui_flow import FlowLayout
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QBrush
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QComboBox, QCheckBox, QListWidget, QListWidgetItem, QStackedWidget,
                               QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QFormLayout, QLabel, QPlainTextEdit, QScrollArea,
                               QPushButton, QMessageBox, QInputDialog, QDialog, QDialogButtonBox, QColorDialog, QFileDialog, QFrame)
from characters import Duplicate, norm
from namebook import FIELDS, LABELS, STATES, STATE_COLORS
import nameview as nv
from ui_pages import label, confirm

PANEL_KEYS = ('name', 'status', 'work', 'role_major', 'gender', 'meaning')


def colors(settings):
    c = dict(STATE_COLORS); c.update(settings.get('names_colors') or {}); return c


class ColumnsDialog(QDialog):
    """표 열·출력 항목 고르기 + 순서 바꾸기(위·아래)."""
    def __init__(self, parent, title, chosen, choices, note=''):
        super().__init__(parent); self.setWindowTitle(title); v = QVBoxLayout(self)
        if note: v.addWidget(label(note, 'Muted'))
        self.list = QListWidget(); v.addWidget(self.list, 1)
        for k in list(chosen) + [k for k in choices if k not in chosen]:
            it = QListWidgetItem(LABELS[k]); it.setData(Qt.UserRole, k); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if k in chosen else Qt.Unchecked); self.list.addItem(it)
        row = QHBoxLayout(); v.addLayout(row)
        for t, d in (('위로', -1), ('아래로', 1)):
            b = QPushButton(t); b.clicked.connect(lambda _=False, d=d: self.move(d)); row.addWidget(b)
        row.addStretch()
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.button(QDialogButtonBox.Ok).setText('확인'); bb.button(QDialogButtonBox.Cancel).setText('취소')
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); v.addWidget(bb)

    def move(self, d):
        i = self.list.currentRow(); j = i + d
        if i < 0 or not 0 <= j < self.list.count(): return
        it = self.list.takeItem(i); self.list.insertItem(j, it); self.list.setCurrentRow(j)

    def values(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count()) if self.list.item(i).checkState() == Qt.Checked]


class NamesPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.book = None; self.cur = None; self.shown = []
        self.FIELDS, self.LABELS, self.STATES = FIELDS, LABELS, STATES
        s = app.settings
        lay = QVBoxLayout(self)
        from ui_header import PageTitle; lay.addWidget(PageTitle('names', '이름 모음집'))
        top = QHBoxLayout(); lay.addLayout(top)       # (17) 검색·필터 상단
        self.search = QLineEdit(); self.search.setPlaceholderText('이름·초성·별칭·뜻·한자·작품·역할·태그·메모 검색 (띄어 쓰면 모두 포함)'); self.search.textChanged.connect(self.fill); top.addWidget(self.search, 2)
        self.exact = QCheckBox('정확히'); self.exact.setToolTip('항목 전체가 검색어와 같은 것만 (공백·대소문자 무시)'); self.exact.toggled.connect(self.fill); top.addWidget(self.exact)
        self.state = QComboBox(); self.state.addItem('전체 상태', ''); [self.state.addItem(x, x) for x in STATES]; self.state.addItem('중복 이름만', 'dup'); self.state.currentIndexChanged.connect(self.fill); top.addWidget(self.state)
        self.period = QComboBox(); [self.period.addItem(n, d) for n, d in (('전체 기간', 0), ('최근 7일 수정', 7), ('최근 30일 수정', 30), ('최근 1년 수정', 365))]; self.period.currentIndexChanged.connect(self.fill); top.addWidget(self.period)
        self.show_trash = QCheckBox('휴지통 보기'); self.show_trash.toggled.connect(self.fill); top.addWidget(self.show_trash)
        frow = FlowLayout(); lay.addLayout(frow)       # 12-16: 좁으면 다음 줄로
        self.filters = {}
        for key, name in (('gender', '성별'), ('role', '역할'), ('work', '작품'), ('genre', '장르'), ('tag', '태그')):
            c = QComboBox(); c.addItem(f'{name} 전체', ''); c.setMinimumContentsLength(6); c.currentIndexChanged.connect(self.fill); frow.addWidget(c); self.filters[key] = c
        self.fav_only = QCheckBox('즐겨찾기만'); self.fav_only.toggled.connect(self.fill); frow.addWidget(self.fav_only)
        frow.addStretch()
        frow.addWidget(QLabel('정렬'))
        self.sort = QComboBox(); [self.sort.addItem(n, k) for k, n in nv.SORTS]; self.sort.setCurrentIndex(max(0, self.sort.findData(s.get('names_sort'))))
        self.sort.currentIndexChanged.connect(self._sort_changed); frow.addWidget(self.sort)
        self.desc = QCheckBox('내림차순'); self.desc.setChecked(bool(s.get('names_sort_desc'))); self.desc.toggled.connect(self._sort_changed); frow.addWidget(self.desc)
        vrow = QHBoxLayout(); lay.addLayout(vrow)
        self.counts = label('', 'Muted'); vrow.addWidget(self.counts, 1)      # (6) 상태별 개수
        vrow.addWidget(QLabel('보기'))
        self.view = QComboBox(); [self.view.addItem(n, k) for k, n in nv.VIEWS]; self.view.setCurrentIndex(max(0, self.view.findData(s.get('names_view'))))
        self.view.currentIndexChanged.connect(self._view_changed); vrow.addWidget(self.view)
        self.cols_btn = QPushButton('표 항목…'); self.cols_btn.clicked.connect(self.choose_cols); vrow.addWidget(self.cols_btn)
        b = QPushButton('상태 색…'); b.clicked.connect(self.choose_colors); vrow.addWidget(b)
        b = QPushButton('출력…'); b.clicked.connect(self.export); vrow.addWidget(b)
        self.fold = QPushButton(''); self.fold.clicked.connect(self.toggle_panel); vrow.addWidget(self.fold)
        body = QHBoxLayout(); lay.addLayout(body, 1)
        self.index = QListWidget(); self.index.setFixedWidth(70); self.index.currentRowChanged.connect(lambda _: self.fill()); body.addWidget(self.index)
        self.stack = QStackedWidget(); self.stack.setMinimumWidth(320); body.addWidget(self.stack, 3)   # 목록이 상세 패널에 눌리지 않게
        self.list = QListWidget(); self.list.currentItemChanged.connect(lambda it, _p=None: self.select(it.data(Qt.UserRole) if it else None))
        self.cards = QListWidget(); self.cards.setViewMode(QListWidget.IconMode); self.cards.setResizeMode(QListWidget.Adjust); self.cards.setMovement(QListWidget.Static)
        self.cards.setGridSize(QSize(180, 96)); self.cards.setWordWrap(True); self.cards.setSpacing(6)
        self.cards.currentItemChanged.connect(lambda it, _p=None: self.select(it.data(Qt.UserRole) if it else None))
        self.table = QTableWidget(); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.verticalHeader().hide(); self.table.setSortingEnabled(False)
        self.table.currentCellChanged.connect(lambda r, *_: self.select(self.table.item(r, 0).data(Qt.UserRole) if r >= 0 and self.table.item(r, 0) else None))
        for w in (self.list, self.cards, self.table): self.stack.addWidget(w)
        self.panel = QFrame(); self.panel.setMaximumWidth(520); right = QVBoxLayout(self.panel); right.setContentsMargins(0, 0, 0, 0); body.addWidget(self.panel, 2)
        hrow = QHBoxLayout(); right.addLayout(hrow)
        self.src = label('', 'Muted'); hrow.addWidget(self.src, 1)
        self.hide_empty = QCheckBox('빈 항목 숨김'); self.hide_empty.setToolTip('작품 인물 참조(읽기 전용)를 볼 때 값이 없는 항목을 숨깁니다. 이름 후보는 고칠 수 있게 모두 보입니다.')
        self.hide_empty.setChecked(bool(s.get('names_hide_empty'))); self.hide_empty.toggled.connect(self._hide_empty_changed); hrow.addWidget(self.hide_empty)
        form = QWidget(); self.form = f = QFormLayout(form); self.inputs = {}
        for k in FIELDS:
            if k in ('created', 'modified'): w = QLabel('')
            elif k == 'status': w = QComboBox(); w.addItems(STATES[:5])
            elif k == 'favorite': w = QCheckBox('즐겨찾기')
            elif k == 'memo':
                w = QPlainTextEdit(); w.setFixedHeight(70); w.setObjectName('PostIt')     # (16) 메모 포스트잇
                w.setStyleSheet('QPlainTextEdit#PostIt { background: #FFF4B8; color: #3A3524; border: 1px solid #E6D68A; }')
            else:
                w = QLineEdit()
                if k in ('former_names', 'tags'): w.setPlaceholderText('쉼표로 구분')
                if k == 'image': w.setPlaceholderText('이미지 등록 미구현'); w.setEnabled(False)
            self.inputs[k] = w; f.addRow(LABELS[k], w)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setWidget(form); right.addWidget(sc, 1)
        rows = (FlowLayout(), FlowLayout()); right.addLayout(rows[0]); right.addLayout(rows[1])      # 상세 패널이 좁아도 단추가 잘리지 않게 두 줄
        for i, (t, fn, name) in enumerate((('이름 추가', self.add, 'Primary'), ('줄 단위 일괄 추가', self.add_lines, None), ('CSV 가져오기…', self.import_csv, None), ('변경 적용', self.apply, 'Primary'),
                            ('독립 복제', self.copy_ref, None), ('현재 작품 인물로 배정', self.assign, None), ('휴지통으로/복원', self.trash, 'Danger'))):
            b = QPushButton(t); b.clicked.connect(fn); rows[i // 4].addWidget(b)
            if name: b.setObjectName(name)
        right.addWidget(label('이름·뜻·한자는 직접 입력하거나 기존 인물 정보를 참조합니다. 자동 생성·추천 기능은 없습니다. 작품 인물의 이름은 등장인물 화면에서 수정합니다.', 'Muted'))
        self._apply_view(); self._apply_panel()

    # ------------------------------------------------------------ 설정 (이 PC)
    def _set(self, k, v):
        self.app.settings.set(k, v); self.app.settings.save()

    def _sort_changed(self, *_):
        self._set('names_sort', self.sort.currentData()); self._set('names_sort_desc', self.desc.isChecked()); self.fill()

    def _view_changed(self, *_):
        self._set('names_view', self.view.currentData()); self._apply_view(); self.fill()     # (19) 마지막 보기 기억

    def _apply_view(self):
        v = self.view.currentData(); self.stack.setCurrentIndex({'dict': 0, 'card': 1, 'table': 2}[v]); self.cols_btn.setEnabled(v == 'table')

    def _hide_empty_changed(self, on):
        self._set('names_hide_empty', bool(on)); self.select(self.cur)

    def toggle_panel(self):
        self._set('names_panel', not self.app.settings.get('names_panel')); self._apply_panel()

    def _apply_panel(self):
        on = bool(self.app.settings.get('names_panel')); self.panel.setVisible(on); self.fold.setText('상세 접기' if on else '상세 펼치기')

    def cols(self):
        return nv.clean_cols(self.app.settings.get('names_cols'))

    def choose_cols(self):
        d = ColumnsDialog(self, '표 항목 고르기', self.cols(), nv.TABLE_CHOICES, '보일 항목에 표시하고 위·아래로 순서를 바꿉니다. 이름은 항상 보입니다.')
        if d.exec() != QDialog.Accepted: return False
        self._set('names_cols', nv.clean_cols(d.values())); self.fill(); return True

    def choose_colors(self):
        """(679)(688) 상태 색 바꾸기 — 상태를 고른 뒤 색을 고른다. '기본으로'는 승인 기본색으로 되돌림."""
        items = list(STATE_COLORS) + ['모두 기본 색으로']
        k, ok = QInputDialog.getItem(self, '상태 색', '바꿀 상태', items, 0, False)
        if not ok: return False
        cur = dict(self.app.settings.get('names_colors') or {})
        if k == '모두 기본 색으로': self._set('names_colors', {}); self.fill(); return True
        c = QColorDialog.getColor(QColor(colors(self.app.settings)[k]), self, f"'{k}' 색")
        if not c.isValid(): return False
        cur[k] = c.name().upper(); self._set('names_colors', cur); self.fill(); return True

    # ------------------------------------------------------------ 목록
    def refresh(self):
        from namebook import NameBook
        try:
            self.book = NameBook(self.app.store)
        except Exception:
            self.book = None; self.counts.setText('이름 모음집 파일을 열 수 없습니다. 원본은 변경하지 않았습니다.'); return
        self.fill()

    def _fill_filters(self, rows):
        keys = {'gender': 'gender', 'role': 'role_major', 'work': 'work', 'genre': 'genre', 'tag': 'tags'}
        for f, c in self.filters.items():
            cur = c.currentData(); c.blockSignals(True)
            while c.count() > 1: c.removeItem(1)
            vals = nv.options(rows, keys[f])
            if f == 'role': vals = sorted(set(vals) | set(nv.options(rows, 'role_minor')), key=norm)
            for v in vals: c.addItem(v, v)
            j = c.findData(cur); c.setCurrentIndex(j if j >= 0 else 0); c.blockSignals(False)

    def visible_rows(self):
        if not self.book: return []
        rows = self.book.rows(include_trash=self.show_trash.isChecked())
        return rows

    def fill(self, *_):
        if not self.book: return
        rows = self.visible_rows()
        c = {x: 0 for x in STATES}; dup = 0
        for r in rows:
            c[r['status']] = c.get(r['status'], 0) + 1; dup += r['duplicate']
        self.counts.setText('  ·  '.join(f'{k} {v}' for k, v in c.items()) + f'  ·  중복 {dup}')
        self._fill_filters(rows)
        keys = sorted({r['index'] for r in rows}, key=lambda k: (0 if k in 'ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ' else 1 if k != '기타' else 2, k))
        sel = self.index.currentItem().text() if self.index.currentItem() else '전체'
        self.index.blockSignals(True); self.index.clear(); self.index.addItem('전체')
        for k in keys: self.index.addItem(k)
        items = [self.index.item(i).text() for i in range(self.index.count())]
        self.index.setCurrentRow(items.index(sel) if sel in items else 0); self.index.blockSignals(False)
        sel = self.index.currentItem().text()
        rows = nv.search(rows, self.search.text(), self.exact.isChecked())
        st = self.state.currentData()
        rows = nv.filter_rows(rows, state=st if st != 'dup' else '', dup=st == 'dup', favorite=self.fav_only.isChecked(), days=self.period.currentData() or 0,
                              **{k: c.currentData() or '' for k, c in self.filters.items()})
        if sel != '전체': rows = [r for r in rows if r['index'] == sel]
        rows = nv.sort_rows(rows, self.sort.currentData(), self.desc.isChecked()); self.shown = rows
        self._fill_dict(rows); self._fill_cards(rows); self._fill_table(rows)

    def _brush(self, r):
        col = colors(self.app.settings); c = QColor(col['중복'] if r['duplicate'] else col.get(r['status'], '#C9C5BB')); c.setAlpha(110); return QBrush(c)

    def _line(self, r):
        extra = f" · {r['work']} · {r['role_major']}" if r['source'] == 'character' else ''        # (9) 작품 연결 이름의 작품명·역할
        return f"{'★ ' if r['favorite'] else ''}{r['name']}   [{r['status']}]{' [중복]' if r['duplicate'] else ''}{extra}"

    def _empty_item(self):
        it = QListWidgetItem('검색 결과가 없습니다.' if (self.search.text() or any(c.currentData() for c in self.filters.values())) else '등록된 이름이 없습니다.')
        it.setFlags(Qt.NoItemFlags); return it

    def _fill_dict(self, rows):
        self.list.blockSignals(True); self.list.clear()
        for r in rows:
            it = QListWidgetItem(self._line(r)); it.setData(Qt.UserRole, r); it.setBackground(self._brush(r))   # (12)(13) 상태·중복 색
            if r['duplicate']: f = it.font(); f.setBold(True); it.setFont(f)
            self.list.addItem(it)
        if not rows: self.list.addItem(self._empty_item())
        self.list.blockSignals(False)

    def _fill_cards(self, rows):
        self.cards.blockSignals(True); self.cards.clear()
        for r in rows:
            sub = r['work'] if r['source'] == 'character' else (r.get('meaning') or '')
            it = QListWidgetItem(f"{'★ ' if r['favorite'] else ''}{r['name']}\n{r['status']}{' · 중복' if r['duplicate'] else ''}\n{sub[:18]}")
            it.setData(Qt.UserRole, r); it.setBackground(self._brush(r)); it.setTextAlignment(Qt.AlignCenter); it.setSizeHint(QSize(170, 88))
            self.cards.addItem(it)
        if not rows: self.cards.addItem(self._empty_item())
        self.cards.blockSignals(False)

    def _fill_table(self, rows):
        cols = self.cols(); t = self.table
        t.blockSignals(True); t.clear(); t.setColumnCount(len(cols)); t.setHorizontalHeaderLabels([LABELS[c] for c in cols]); t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, k in enumerate(cols):
                txt = nv.cell(r, k)
                if k == 'name': txt = ('★ ' if r['favorite'] else '') + txt + (' [중복]' if r['duplicate'] else '')
                it = QTableWidgetItem(txt); it.setData(Qt.UserRole, r)
                if k in ('name', 'status'): it.setBackground(self._brush(r))
                t.setItem(i, j, it)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive); t.horizontalHeader().setStretchLastSection(True)
        t.blockSignals(False)

    # ------------------------------------------------------------ 상세 패널
    def select(self, r, _p=None):
        if isinstance(r, QListWidgetItem): r = r.data(Qt.UserRole)
        self.cur = r
        if not r: return
        editable = r['source'] == 'candidate'
        self.src.setText('독립 이름 후보' if editable else f"작품 인물 참조 · {r['work']} (읽기 전용)")
        hide = self.hide_empty.isChecked() and not editable
        for k, w in self.inputs.items():
            v = r.get(k, '')
            if isinstance(w, QComboBox):
                w.setCurrentText(v if v in self.STATES[:5] else '미사용'); w.setEnabled(editable)
            elif isinstance(w, QCheckBox): w.setChecked(bool(v)); w.setEnabled(editable)
            elif isinstance(w, QPlainTextEdit): w.setPlainText(v); w.setReadOnly(not editable)
            elif isinstance(w, QLabel): w.setText(v)
            else:
                w.setText(', '.join(v) if isinstance(v, list) else v)
                if k != 'image': w.setReadOnly(not editable)
            empty = not v and k not in ('name',)
            self.form.setRowVisible(w, not (hide and empty))                # (15) 빈 항목 숨김

    def _save(self):
        try:
            self.book.save(); return True
        except Exception:
            QMessageBox.warning(self, '저장 실패', '이름 모음집을 저장하지 못했습니다. 다른 곳에서 동시에 수정 중일 수 있습니다. 화면을 다시 열어 주세요.'); return False

    # ------------------------------------------------------------ 등록·수정
    def _same_names(self, name):
        n = norm(name)
        return [r for r in self.book.rows() if norm(r['name']) == n and r['status'] != '삭제된 인물']

    def check_duplicate(self, name):
        """3-10 '신규 변경/허용/기존 삭제 검토/취소': 같은 이름이 있으면 고르게 한다. 반환: 쓸 이름 또는 None(취소)."""
        while True:
            same = self._same_names(name)
            if not same: return name
            where = ', '.join(f"{r['work'] or '이름 후보'}({r['status']})" for r in same[:5])
            box = QMessageBox(self); box.setWindowTitle('같은 이름 확인'); box.setIcon(QMessageBox.Question)
            box.setText(f"'{name}'과(와) 같은 이름이 이미 있습니다: {where}\n중복은 목록에서 따로 표시됩니다.")
            b_ok = box.addButton('그대로 추가', QMessageBox.AcceptRole); b_ren = box.addButton('이름 바꾸기', QMessageBox.ActionRole)
            b_rev = box.addButton('기존 이름 보기', QMessageBox.ActionRole); box.addButton('취소', QMessageBox.RejectRole)
            box.setDefaultButton(b_ren); box.exec(); c = box.clickedButton()
            if c is b_ok: return name
            if c is b_rev:
                self.search.setText(name); self.exact.setChecked(True); return None      # 기존 이름 검토(삭제는 작가가 따로 결정)
            if c is not b_ren: return None
            name, ok = QInputDialog.getText(self, '이름 바꾸기', '새 이름', text=name)
            if not ok or not name.strip(): return None
            name = name.strip()

    def add(self):
        if not self.book: return
        name, ok = QInputDialog.getText(self, '이름 추가', '이름')
        if not ok or not name.strip(): return
        name = self.check_duplicate(name.strip())
        if not name: return
        self.book.add(name)
        if self._save(): self.fill()

    def add_lines(self):
        if not self.book: return
        text, ok = QInputDialog.getMultiLineText(self, '줄 단위 일괄 추가', '한 줄에 이름 하나씩 입력')
        if not ok or not text.strip(): return
        names = [l.strip() for l in text.splitlines() if l.strip()]
        dups = [n for n in names if self._same_names(n)] + [n for i, n in enumerate(names) if norm(n) in {norm(x) for x in names[:i]}]
        if dups and not confirm(self, '같은 이름 확인', f"이미 있거나 겹치는 이름 {len(set(dups))}개가 있습니다: {', '.join(list(dict.fromkeys(dups))[:8])}\n그대로 추가할까요? (중복은 목록에서 따로 표시됩니다)"): return
        self.book.add_lines(text)
        if self._save(): self.fill()

    def import_csv(self, path=None):
        """이름 모음집 CSV 가져오기: 이 프로그램이 내보낸 CSV 모양(첫 줄이 항목 이름). 고른 파일은 읽기만 한다."""
        if not self.book: return
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, 'CSV 파일 선택', '', 'CSV (*.csv)')
            if not path: return
        try:
            with open(path, 'rb') as fh: raw = fh.read(nv.MAX_IMPORT_BYTES + 1)
            entries, skipped = nv.parse_csv(raw)
        except OSError: QMessageBox.warning(self, 'CSV 가져오기', '파일을 읽을 수 없습니다. 원본은 그대로입니다.'); return
        except ValueError as e:
            msg = {'file too large': '파일이 너무 큽니다(1MB까지).', 'too many rows': '줄이 너무 많습니다(2000줄까지).', 'name column required': '첫 줄에 "이름" 항목이 있어야 합니다. 이 프로그램에서 내보낸 CSV를 쓰세요.',
                   'unreadable encoding': '글자 모양을 읽을 수 없습니다. UTF-8 또는 CP949로 저장해 주세요.'}.get(str(e), '읽을 수 없는 CSV입니다.')
            QMessageBox.warning(self, 'CSV 가져오기', msg); return
        if not entries: QMessageBox.information(self, 'CSV 가져오기', '가져올 이름이 없습니다.'); return
        dups = [e['name'] for e in entries if self._same_names(e['name'])]
        if not confirm(self, 'CSV 가져오기', f"이름 {len(entries)}개를 새 후보로 추가합니다." + (f" (이름이 비어 건너뛴 줄 {skipped}개)" if skipped else '') +
                       (f"\n이미 있는 이름 {len(set(dups))}개는 중복으로 표시됩니다: {', '.join(list(dict.fromkeys(dups))[:6])}" if dups else '') + "\n계속할까요?"): return
        for e in entries: self.book.add(e.pop('name'), **e)
        if self._save(): self.fill(); self.app.toast(f'이름 {len(entries)}개를 가져왔습니다')

    def apply(self):
        r = self.cur
        if not r or r['source'] != 'candidate': return
        ch = {}
        for k, w in self.inputs.items():
            if k in ('created', 'modified', 'image'): continue
            if isinstance(w, QComboBox): ch[k] = w.currentText()
            elif isinstance(w, QCheckBox): ch[k] = w.isChecked()
            elif isinstance(w, QPlainTextEdit): ch[k] = w.toPlainText()
            elif k in ('former_names', 'tags'): ch[k] = [x.strip() for x in w.text().split(',') if x.strip()]
            else: ch[k] = w.text()
        gone = [x for x in r.get('former_names') or [] if x not in ch['former_names']]
        if gone and not confirm(self, '이전 이름 삭제', f"이전 이름 {', '.join(gone)}을(를) 지웁니다. 진행할까요?"): return     # 3-10 이전 이름 삭제 확인
        if norm(ch['name']) != norm(r['name']):
            n = self.check_duplicate(ch['name'].strip())
            if not n: return
            ch['name'] = n
        try:
            self.book.update(r['id'], ch)
        except ValueError:
            QMessageBox.warning(self, '적용 실패', '이름은 비워 둘 수 없습니다.'); return
        if self._save(): self.fill()

    def copy_ref(self):
        r = self.cur
        if r and r['source'] == 'character':
            self.book.copy_reference({'name': r['name'], 'role': r['role_major']})
            if self._save(): self.fill()

    def assign(self):
        r = self.cur; w = self.app.work
        if not r or r['source'] != 'candidate' or not w: return
        if not confirm(self, '인물로 배정', f"'{r['name']}'을(를) 현재 작품의 새 인물로 등록합니다. 다른 작품과 자동으로 연결하지 않습니다."): return
        try:
            w.add_character(r['name'])
        except Duplicate:
            if not confirm(self, '동명이인 확인', '현재 작품에 같은 이름의 인물이 있습니다. 별도 인물로 등록할까요?'): return
            w.add_character(r['name'], allow_duplicate=True)
        self.app.changed(); self.app.flush_all()
        self.book.update(r['id'], {'status': '사용 중', 'work': w.info()['title']})
        if self._save(): self.fill()

    def trash(self):
        r = self.cur
        if not r or r['source'] != 'candidate': return
        restoring = self.show_trash.isChecked()
        if not confirm(self, '이름 복원' if restoring else '이름 휴지통', '선택한 이름 후보를 ' + ('복원합니다.' if restoring else '휴지통으로 옮깁니다. 작품 인물에는 영향이 없습니다.')): return
        self.book.trash(r['id'], not restoring)
        if self._save(): self.fill()

    # ------------------------------------------------------------ 출력 (3-10: 범위·항목 선택, 메모 기본 제외, 미리보기)
    def export(self, path=None, fields=None, fmt=None):
        rows = list(self.shown)
        if not rows: QMessageBox.information(self, '이름 목록 출력', '출력할 이름이 없습니다. 검색·필터를 확인해 주세요.'); return False
        if fields is None:
            d = ColumnsDialog(self, '출력 항목 고르기', nv.EXPORT_DEFAULT, nv.TABLE_CHOICES, f'지금 목록에 보이는 이름 {len(rows)}개를 출력합니다. 메모는 기본으로 빠져 있습니다.')
            if d.exec() != QDialog.Accepted: return False
            fields = d.values() or ['name']
        if path is None:
            from PySide6.QtCore import QStandardPaths
            start = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) + '/이름 모음집.xlsx'
            path, flt = QFileDialog.getSaveFileName(self, '이름 목록 저장', start, 'Excel (*.xlsx);;CSV (*.csv);;텍스트 (*.txt);;PDF (*.pdf);;Word (*.docx)')
            if not path: return False
        from pathlib import Path
        p = Path(path); fmt = fmt or {'.csv': 'csv', '.txt': 'txt', '.pdf': 'pdf', '.docx': 'docx'}.get(p.suffix.lower(), 'xlsx')
        if p.suffix.lower() != '.' + fmt: p = p.with_suffix('.' + fmt)
        from ui_export import unique_path, safe_write
        if p.exists(): p = unique_path(p)                            # 09: 충돌 시 새 이름 기본
        try: safe_write(p, nv.export_bytes(rows, fields, fmt))
        except Exception: QMessageBox.warning(self, '이름 목록 출력', '저장하지 못했습니다. 이름 모음집은 그대로입니다.'); return False
        self.app.toast(f'이름 {len(rows)}개를 {p.name}(으)로 저장했습니다'); return str(p)
