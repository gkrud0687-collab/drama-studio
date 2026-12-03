"""2-2 새 작품 만들기: 빠른 생성(작품명·대본 유형) / 상세 생성 4단계(기본 정보·장르 및 소개·집필 목표·추가 정보).
두 방식은 같은 생성 함수(newwork.create_work)를 쓰고, 상세 생성도 필수 항목만 채우면 나머지 단계를 건너뛰고 만들 수 있다."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QWidget, QLineEdit, QComboBox, QPlainTextEdit,
                               QSpinBox, QCheckBox, QLabel, QPushButton, QRadioButton, QStackedWidget, QMessageBox,
                               QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView)
from core import TYPES
from works import FIELDS, LISTS, NUMBERS
from ui_workinfo import WorkInfoDialog, GROUPS, LABELS, runtime_visibility
import newwork


def blank_info():
    info = {'title': '', 'type': TYPES[0]}
    for k in FIELDS[2:]: info[k] = [] if k in LISTS else None if k in NUMBERS or k == 'has_original' else ''
    return info


class CustomFieldsEditor(QWidget):
    """사용자 정의 항목: 이름·내용 표. 추가·수정·삭제·순서 변경, 내용 공란 허용."""
    def __init__(self, items=(), parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 2); self.table.setHorizontalHeaderLabels(['항목 이름', '내용'])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch); self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False); self.table.setMinimumHeight(140); v.addWidget(self.table)
        h = QHBoxLayout(); v.addLayout(h)
        for text, fn in (('항목 추가', self.add), ('삭제', self.remove), ('위로', lambda: self.move(-1)), ('아래로', lambda: self.move(1))):
            b = QPushButton(text); b.clicked.connect(fn); h.addWidget(b)
        h.addStretch()
        for n, val in items: self.add(n, val)

    def add(self, name='', value=''):
        if isinstance(name, bool): name = ''            # clicked(bool)
        r = self.table.rowCount(); self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(name)); self.table.setItem(r, 1, QTableWidgetItem(value))
        if not name: self.table.setCurrentCell(r, 0)

    def remove(self):
        r = self.table.currentRow()
        if r >= 0: self.table.removeRow(r)

    def move(self, d):
        r = self.table.currentRow(); t = r + d
        if r < 0 or not 0 <= t < self.table.rowCount(): return
        a = [self.table.item(r, c).text() if self.table.item(r, c) else '' for c in (0, 1)]
        b = [self.table.item(t, c).text() if self.table.item(t, c) else '' for c in (0, 1)]
        for c in (0, 1): self.table.item(r, c).setText(b[c]); self.table.item(t, c).setText(a[c])
        self.table.setCurrentCell(t, 0)

    def items(self):
        """이름이 빈 줄은 버린다(내용만 있는 줄도 함께)."""
        out = []
        for r in range(self.table.rowCount()):
            n = self.table.item(r, 0).text().strip() if self.table.item(r, 0) else ''
            val = self.table.item(r, 1).text() if self.table.item(r, 1) else ''
            if n: out.append((n, val))
        return out


class NewWorkDialog(WorkInfoDialog):
    """WorkInfoDialog의 입력 칸 규칙(유형별 회차·시간 표시, 전체 시간 자동 계산, 원작 칸)을 그대로 쓴다."""
    def __init__(self, parent, store):
        QDialog.__init__(self, parent); self.store = store; self.created = None; self.after = 'write'
        self.setWindowTitle('새 작품 만들기'); self.resize(720, 620)
        self.info = blank_info(); self.w = {}; self.forms = []
        lay = QVBoxLayout(self)
        top = QHBoxLayout(); lay.addLayout(top)
        self.quick = QRadioButton('빠른 생성'); self.detail = QRadioButton('상세 생성 (4단계)'); self.quick.setChecked(True)
        top.addWidget(self.quick); top.addWidget(self.detail); top.addStretch()
        self.step = QLabel(); top.addWidget(self.step)
        self.pages = QStackedWidget(); lay.addWidget(self.pages, 1)
        for i, (name, keys) in enumerate(GROUPS):
            page = QWidget(); f = QFormLayout(page); self.forms.append(f)
            for k in keys:
                self.w[k] = self._widget(k); f.addRow(LABELS[k] + (' *' if k in ('title', 'type') else ''), self.w[k])
                if k == 'title':
                    self.untitled = QCheckBox(f"작품명을 아직 정하지 않음 ('{newwork.UNTITLED}'로 만들고 나중에 바꿀 수 있음)"); f.addRow('', self.untitled)
            if i == 2:
                self.pre = QCheckBox(f'목표 회차만큼 빈 회차 미리 만들기 (최대 {newwork.MAX_PRECREATE}개)'); f.addRow('', self.pre)
            if i == 3:
                self.custom = CustomFieldsEditor(); f.addRow('사용자 정의 항목', self.custom)
            self.pages.addWidget(page)
        self.untitled.toggled.connect(lambda on: self.w['title'].setEnabled(not on))
        self.w['type'].currentTextChanged.connect(self._type_changed); self._type_changed(self.info['type'])
        for k in ('target_episodes', 'episode_runtime'): self.w[k].valueChanged.connect(self._auto_total)
        self.w['has_original'].toggled.connect(self._orig); self._orig(False)
        bottom = QHBoxLayout(); lay.addLayout(bottom)
        bottom.addWidget(QLabel('만든 뒤 열 화면')); self.after_box = QComboBox()
        for k, n in newwork.AFTER: self.after_box.addItem(n, k)
        bottom.addWidget(self.after_box); bottom.addStretch()
        self.prev_btn = QPushButton('이전'); self.next_btn = QPushButton('다음'); self.ok_btn = QPushButton('만들기'); self.ok_btn.setObjectName('Primary')
        cancel = QPushButton('취소')
        for b in (self.prev_btn, self.next_btn, self.ok_btn, cancel): bottom.addWidget(b)
        self.prev_btn.clicked.connect(lambda: self.go_step(self.pages.currentIndex() - 1))
        self.next_btn.clicked.connect(lambda: self.go_step(self.pages.currentIndex() + 1))
        self.ok_btn.clicked.connect(self.create); cancel.clicked.connect(self.reject)
        self.note = QLabel('작품명(또는 제목 미정)과 대본 유형만 필수입니다. 상세 생성도 필수 항목만 채우면 남은 단계를 건너뛰고 바로 만들 수 있습니다.')
        self.note.setWordWrap(True); lay.addWidget(self.note)
        self.quick.toggled.connect(self._mode); self._mode()
        self.w['title'].setFocus()

    # ------------------------------------------------------------ mode / steps
    def _mode(self, *_):
        q = self.quick.isChecked(); f = self.forms[0]
        for r in range(f.rowCount()):
            w = f.itemAt(r, QFormLayout.FieldRole).widget()
            f.setRowVisible(r, not q or w in (self.w['title'], self.untitled, self.w['type']))
        self.go_step(0)

    def go_step(self, i):
        q = self.quick.isChecked(); n = self.pages.count()
        i = 0 if q else max(0, min(n - 1, i)); self.pages.setCurrentIndex(i)
        self.prev_btn.setVisible(not q); self.next_btn.setVisible(not q)
        self.prev_btn.setEnabled(i > 0); self.next_btn.setEnabled(i < n - 1)
        self.step.setText('' if q else f'{i + 1}/{n} 단계 · {GROUPS[i][0]}')

    # ------------------------------------------------------------ result
    def title_text(self):
        return newwork.UNTITLED if self.untitled.isChecked() else self.w['title'].text().strip()

    def dirty(self):
        if self.untitled.isChecked() or self.custom.items(): return True
        v = WorkInfoDialog.values(self)
        return any(v[k] != self.info[k] for k in v if k != 'type') or v['type'] != TYPES[0]

    def create(self):
        title = self.title_text()
        if not title:
            QMessageBox.warning(self, '새 작품 만들기', "작품명을 입력하거나 '작품명을 아직 정하지 않음'을 선택해 주세요."); self.go_step(0); return
        if not self.untitled.isChecked():
            same = newwork.same_titles(self.store, title)
            if same:
                trash = sum(1 for _, t in same if t)
                extra = f' (휴지통 {trash}개 포함)' if trash else ''
                if QMessageBox.question(self, '같은 작품명', f"'{title}'과(와) 같은 이름의 작품이 {len(same)}개 있습니다{extra}.\n작품은 고유 번호로 따로 관리되므로 같은 이름도 만들 수 있습니다. 그래도 만들까요?") != QMessageBox.Yes: return
        kind = self.w['type'].currentText(); info = {}; custom = []; eps = 0
        if self.detail.isChecked():
            info = {k: v for k, v in WorkInfoDialog.values(self).items() if k not in ('title', 'type') and v != self.info[k]}
            custom = self.custom.items()
            te = info.get('target_episodes')
            if self.pre.isChecked() and runtime_visibility(kind) and te:
                if te > newwork.MAX_PRECREATE:
                    QMessageBox.information(self, '회차 미리 만들기', f'회차는 한 번에 {newwork.MAX_PRECREATE}개까지 미리 만들 수 있습니다. {newwork.MAX_PRECREATE}개만 만듭니다.')
                eps = min(te, newwork.MAX_PRECREATE)
        try:
            self.created = newwork.create_work(self.store, title, kind, info, custom, eps)
        except Exception as e:
            QMessageBox.warning(self, '새 작품 만들기', f'작품을 만들지 못했습니다. 만들다 만 파일은 남기지 않았습니다.\n입력값을 확인해 주세요. ({e})'); return
        self.after = self.after_box.currentData(); self.accept()

    def reject(self):
        """2-2 생성 취소 시 입력 내용 확인."""
        if self.created is None and self.dirty():
            if QMessageBox.question(self, '새 작품 만들기 취소', '입력한 내용이 있습니다. 저장하지 않고 닫을까요?') != QMessageBox.Yes: return
        QDialog.reject(self)
