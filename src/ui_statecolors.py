"""2-6 작품 진행 상태 색 (홈 목록 배경). 상태 이름 자체는 바꾸지 않는다. 기본은 색 없음."""
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QDialog, QVBoxLayout, QGridLayout, QLabel, QPushButton, QColorDialog, QDialogButtonBox
from works import STATES
from ui_charlist import swatch


class StateColorDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent); self.setWindowTitle('진행 상태 색')
        self.colors = dict(settings.get('work_state_colors') or {})
        v = QVBoxLayout(self); v.addWidget(QLabel('홈 작품 목록에서 진행 상태별로 칸 배경색을 입힙니다. 상태 이름은 바뀌지 않습니다.'))
        g = QGridLayout(); v.addLayout(g); self.btns = {}
        for i, st in enumerate(STATES):
            g.addWidget(QLabel(st), i, 0); b = QPushButton(); b.setFixedWidth(120); b.clicked.connect(lambda _=False, s=st: self.pick(s)); g.addWidget(b, i, 1); self.btns[st] = b
            c = QPushButton('색 없음'); c.clicked.connect(lambda _=False, s=st: self.clear(s)); g.addWidget(c, i, 2)
        d = QPushButton('모두 색 없음'); d.clicked.connect(self.reset); v.addWidget(d)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.button(QDialogButtonBox.Ok).setText('적용'); bb.button(QDialogButtonBox.Cancel).setText('취소')
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); v.addWidget(bb); self._paint()

    def _paint(self):
        for s, b in self.btns.items():
            c = self.colors.get(s)
            if c: b.setText(c); b.setIcon(swatch(QColor(c), 14))
            else: b.setText('(없음)'); b.setIcon(swatch(QColor('#FFFFFF'), 14))

    def pick(self, s):
        c = QColorDialog.getColor(QColor(self.colors.get(s) or '#EED583'), self, f'{s} 색')
        if c.isValid(): self.colors[s] = c.name().upper(); self._paint()

    def clear(self, s):
        self.colors.pop(s, None); self._paint()

    def reset(self):
        self.colors = {}; self._paint()

    def values(self):
        return dict(self.colors)
