"""3-8 출연 현황표 창: 인물 × 회차(또는 한 회차의 씬). 칸을 고르고 등장 방식을 직접 지정한다. 추천·추론 없음."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
                               QAbstractItemView, QCheckBox, QLineEdit, QDialogButtonBox, QListWidget, QListWidgetItem)
import appearance as ap


class ModesDialog(QDialog):
    def __init__(self, parent, name, heading, modes, note):
        super().__init__(parent); self.setWindowTitle('등장 방식 지정'); v = QVBoxLayout(self)
        v.addWidget(QLabel(f'{name} · {heading}\n직접 대사는 원고에서 자동으로 세고, 예정은 씬 정보에서 정합니다.'))
        self.boxes = {}
        for k, n in ap.MANUAL:
            c = QCheckBox(n + (' (실제 등장으로 세지 않음)' if k in ap.NOT_ACTUAL else '')); c.setChecked(k in modes); v.addWidget(c); self.boxes[k] = c
        self.note = QLineEdit(note); self.note.setPlaceholderText('사용자 정의 방식 이름 (예: 꿈)'); self.note.setMaxLength(200); v.addWidget(self.note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); v.addWidget(bb)

    def values(self):
        return [k for k, c in self.boxes.items() if c.isChecked()], self.note.text().strip()


class AppearanceDialog(QDialog):
    openScene = Signal(str)

    def __init__(self, parent, app):
        super().__init__(parent); self.app = app; self.w = app.work; self.changed = False
        self.setWindowTitle('출연 현황표'); self.resize(980, 560); v = QVBoxLayout(self)
        row = QHBoxLayout(); v.addLayout(row)
        self.scope = QComboBox(); self.scope.addItem('전체 회차', '')
        for e in self.w.episodes(): self.scope.addItem(f"{e['title']}의 씬", e['id'])
        self.scope.currentIndexChanged.connect(self.fill); row.addWidget(QLabel('보기')); row.addWidget(self.scope)
        self.only_actual = QCheckBox('실제 등장 인물만'); self.only_actual.toggled.connect(self.fill); row.addWidget(self.only_actual)
        self.edit_btn = QPushButton('등장 방식 지정…'); self.edit_btn.clicked.connect(self.edit_cell); row.addWidget(self.edit_btn)
        b = QPushButton('예정했지만 미등장…'); b.clicked.connect(self.show_missing); row.addWidget(b); row.addStretch()
        self.table = QTableWidget(); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.cellDoubleClicked.connect(lambda r, c: self.edit_cell()); v.addWidget(self.table, 1)
        legend = ' · '.join(f'{ap.SHORT[k]}={n}' for k, n in ap.MODES)
        v.addWidget(QLabel(f'표시: {legend}. 대3 = 직접 대사 3개. 언급·예정은 실제 등장 수에 넣지 않습니다.'))
        self.missing = QListWidget(); self.missing.setMaximumHeight(110); self.missing.hide(); v.addWidget(self.missing)
        self.missing.itemDoubleClicked.connect(lambda it: it.data(Qt.UserRole) and (self.openScene.emit(it.data(Qt.UserRole)), self.accept()))
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.rejected.connect(self.reject); v.addWidget(bb)
        self.fill()

    def fill(self, *_):
        ep = self.scope.currentData() or None; t = ap.table(self.w, ep); self.data = t
        rows = [r for r in t['rows'] if r['actual_cols'] or not self.only_actual.isChecked()]; self.rows = rows
        self.table.setColumnCount(len(t['cols']) + 2); self.table.setRowCount(len(rows))
        self.table.setHorizontalHeaderLabels(['인물', '실제 등장'] + [n for _, n in t['cols']])
        for i, r in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(f"{r['name']} · {r['role']}"))
            self.table.setItem(i, 1, QTableWidgetItem(f"{r['actual_cols']}{'씬' if ep else '회'} · 대사 {r['lines']}"))
            for j, (cid_col, _n) in enumerate(t['cols']):
                cell = r['cells'].get(cid_col); it = QTableWidgetItem(ap.cell_text(cell))
                if cell: it.setToolTip(', '.join(ap.NAMES[m] for m, _ in ap.MODES if m in cell['modes']))
                if cell and not ap.actual(cell): it.setForeground(Qt.gray)
                it.setTextAlignment(Qt.AlignCenter); self.table.setItem(i, j + 2, it)
        self.table.resizeColumnsToContents(); self.edit_btn.setEnabled(bool(ep))
        self.edit_btn.setToolTip('' if ep else '위의 "보기"에서 회차를 골라 씬 단위로 지정하세요')

    def edit_cell(self):
        ep = self.scope.currentData()
        r, c = self.table.currentRow(), self.table.currentColumn()
        if not ep or r < 0 or c < 2: return
        cid = self.rows[r]['cid']; scene, heading = self.data['cols'][c - 2]
        cur = ap.scene_cells(self.w, scene).get(cid, {'modes': set(), 'note': ''})
        d = ModesDialog(self, self.rows[r]['name'], heading, cur['modes'], cur.get('note', ''))
        if d.exec() != QDialog.Accepted: return
        modes, note = d.values(); ap.set_modes(self.w, scene, cid, modes, note)
        self.changed = True; self.app.changed(); self.fill(); self.table.setCurrentCell(r, c)

    def show_missing(self):
        names = {c['id']: c['name'] for c in self.w.characters(include_deleted=True)}
        self.missing.clear()
        for ep, heading, sid, cid in ap.planned_missing(self.w):
            it = QListWidgetItem(f'{ep} · {heading} — {names.get(cid, "?")}'); it.setData(Qt.UserRole, sid); self.missing.addItem(it)
        if not self.missing.count(): self.missing.addItem('예정했지만 등장하지 않은 인물이 없습니다.')
        self.missing.show()
