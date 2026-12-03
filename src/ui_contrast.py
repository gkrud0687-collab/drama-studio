"""12-1 색 대비 점검 창 (읽기 전용). 색을 바꾸지 않고 계산 결과만 보여 준다."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QBrush
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QCheckBox, QTableWidget, QTableWidgetItem, QLabel, QDialogButtonBox, QHeaderView
import contrast
from ui_theme import THEME_NAMES


class ContrastDialog(QDialog):
    def __init__(self, parent, theme, mode, strong):
        super().__init__(parent); self.setWindowTitle('색 대비 점검'); self.resize(760, 520)
        v = QVBoxLayout(self); h = QHBoxLayout(); v.addLayout(h)
        self.theme = QComboBox(); [self.theme.addItem(n, k) for k, n in THEME_NAMES.items()]; self.theme.setCurrentIndex(max(0, self.theme.findData(theme)))
        self.mode = QComboBox(); self.mode.addItem('라이트', 'light'); self.mode.addItem('다크', 'dark'); self.mode.setCurrentIndex(0 if mode == 'light' else 1)
        self.strong = QCheckBox('글자 대비 높이기 적용 시'); self.strong.setChecked(strong)
        for w in (QLabel('테마'), self.theme, QLabel('모드'), self.mode, self.strong): h.addWidget(w)
        h.addStretch(1)
        self.summary = QLabel(); self.summary.setObjectName('Heading'); v.addWidget(self.summary)
        self.table = QTableWidget(0, 5); self.table.setHorizontalHeaderLabels(['조합', '글자/앞 색', '배경 색', '대비', '기준']); self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers); self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch); v.addWidget(self.table, 1)
        n = QLabel('기준: 일반 글자 4.5:1, 큰·굵은 글자와 테두리 같은 화면 요소 3:1 (WCAG 2 대비 계산식). 이 창은 계산만 하며 색을 바꾸지 않습니다. '
                   '승인된 기본 색 자체가 미달인 항목은 작가 승인 후에만 보완합니다.'); n.setWordWrap(True); n.setObjectName('Muted'); v.addWidget(n)
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.rejected.connect(self.reject); bb.accepted.connect(self.accept); v.addWidget(bb)
        for w in (self.theme, self.mode): w.currentIndexChanged.connect(self.refresh)
        self.strong.toggled.connect(self.refresh); self.refresh()

    def refresh(self, *_):
        self.rows = contrast.check(self.theme.currentData(), self.mode.currentData(), self.strong.isChecked())
        self.summary.setText(contrast.summary(self.rows)); self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            vals = [r['name'], r['fg'], r['bg'], f"{r['ratio']:.2f}:1", ('충족' if r['ok'] else '미달') + f" ({contrast.LEVEL_NAMES[r['level']]})"]
            for j, t in enumerate(vals):
                it = QTableWidgetItem(t)
                if j in (1, 2):
                    c = QColor(r['fg'] if j == 1 else r['bg']); it.setBackground(QBrush(c)); it.setForeground(QBrush(QColor('#000000' if contrast.luminance(c.name()) > 0.18 else '#FFFFFF')))
                self.table.setItem(i, j, it)
        self.table.resizeColumnsToContents(); self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
