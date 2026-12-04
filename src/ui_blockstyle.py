"""04-2/12-7 블록별 서식 설정 창 — 블록 종류별 들여쓰기·정렬·위 간격·글자 크기·굵게·기울임 (이 PC 화면 표시 전용)."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QSpinBox, QComboBox, QCheckBox,
                               QPushButton, QLabel, QDialogButtonBox, QHeaderView, QTableWidgetItem)
from PySide6.QtCore import Qt
import block_style

COLS = ('블록', '들여쓰기(px)', '정렬', '위 간격(px)', '글자 크기(±pt)', '굵게', '기울임')


class BlockStyleDialog(QDialog):
    def __init__(self, parent, style):
        super().__init__(parent); self.setWindowTitle('블록별 서식'); self.resize(780, 380)
        lay = QVBoxLayout(self)
        n = QLabel('블록 종류마다 화면에 보이는 들여쓰기·정렬·간격·글자 모양을 정합니다. 이 PC 화면에만 적용되며 원고 글자와 출력 양식(PDF·DOCX)은 바뀌지 않습니다.')
        n.setWordWrap(True); n.setObjectName('Muted'); lay.addWidget(n)
        self.table = QTableWidget(len(block_style.KINDS), len(COLS)); self.table.setHorizontalHeaderLabels(COLS)
        self.table.verticalHeader().hide(); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.w = {}
        for i, (k, name) in enumerate(block_style.KINDS):
            it = QTableWidgetItem(name); it.setFlags(Qt.ItemIsEnabled); self.table.setItem(i, 0, it)
            e = {}
            for col, f in ((1, 'indent'), (3, 'space'), (4, 'size')):
                sp = QSpinBox(); lo, hi = block_style.LIMITS[f]; sp.setRange(lo, hi)
                self.table.setCellWidget(i, col, sp); e[f] = sp
            cb = QComboBox(); [cb.addItem(t, a) for a, t in block_style.ALIGNS]; self.table.setCellWidget(i, 2, cb); e['align'] = cb
            for col, f in ((5, 'bold'), (6, 'italic')):
                c = QCheckBox(); self.table.setCellWidget(i, col, c); e[f] = c
            self.w[k] = e
        lay.addWidget(self.table, 1)
        r = QHBoxLayout(); b = QPushButton('기본값으로'); b.clicked.connect(lambda: self.load({})); r.addWidget(b); r.addStretch(); lay.addLayout(r)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText('적용'); bb.button(QDialogButtonBox.Cancel).setText('취소')
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); lay.addWidget(bb)
        self.load(style)

    def load(self, style):
        s = block_style.clean(style)
        for k, e in self.w.items():
            v = s[k]
            for f in ('indent', 'space', 'size'): e[f].setValue(v[f])
            e['align'].setCurrentIndex(max(0, e['align'].findData(v['align'])))
            for f in ('bold', 'italic'): e[f].setChecked(v[f])

    def values(self):
        raw = {k: {'indent': e['indent'].value(), 'space': e['space'].value(), 'size': e['size'].value(), 'align': e['align'].currentData(),
                   'bold': e['bold'].isChecked(), 'italic': e['italic'].isChecked()} for k, e in self.w.items()}
        return block_style.changed(raw)
