"""3-5 인물 필터 창. 영역 사이 AND, 같은 영역 안 OR, 초기화."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox, QCheckBox, QComboBox, QSpinBox, QLabel,
                               QDialogButtonBox, QPushButton)
from characters import ROLES
import charsearch


class CharFilterDialog(QDialog):
    def __init__(self, parent, filters, genders, alive):
        super().__init__(parent); self.setWindowTitle('인물 필터'); self.resize(560, 520)
        f = dict(charsearch.EMPTY_FILTERS, **(filters or {})); lay = QVBoxLayout(self); self.boxes = {}
        def group(title, key, options):
            g = QGroupBox(title); grid = QGridLayout(g); lay.addWidget(g); self.boxes[key] = {}
            for i, (k, n) in enumerate(options):
                c = QCheckBox(n); c.setChecked(k in f[key]); grid.addWidget(c, i // 4, i % 4); self.boxes[key][k] = c
        group('역할', 'roles', [(r, r) for r in ROLES])
        group('성별', 'genders', [(x, x) for x in genders] + [('미입력', '미입력')])
        group('생존 상태', 'alive', [(x, x) for x in alive] + [('미입력', '미입력')])
        group('구분', 'flags', list(charsearch.FLAG_FILTERS))
        row = QHBoxLayout(); lay.addLayout(row)
        self.image = QComboBox(); self.lines = QComboBox()
        for box, cur in ((self.image, f['image']), (self.lines, f['lines'])):
            box.addItem('상관없음', ''); [box.addItem(n, k) for k, n in charsearch.YESNO]; box.setCurrentIndex(max(0, box.findData(cur)))
        row.addWidget(QLabel('대표 이미지')); row.addWidget(self.image); row.addWidget(QLabel('대사')); row.addWidget(self.lines); row.addStretch()
        row = QHBoxLayout(); lay.addLayout(row)
        def spin(v, hi, special):
            s = QSpinBox(); s.setRange(-1, hi); s.setSpecialValueText(special); s.setValue(-1 if v is None or v == '' else int(v)); return s
        self.age_min = spin(f['age_min'], 300, '제한 없음'); self.age_max = spin(f['age_max'], 300, '제한 없음'); self.episode = spin(f['episode'] or None, 10000, '제한 없음')
        row.addWidget(QLabel('나이')); row.addWidget(self.age_min); row.addWidget(QLabel('~')); row.addWidget(self.age_max)
        row.addWidget(QLabel('특정 회차에 등장')); row.addWidget(self.episode); row.addStretch()
        lay.addWidget(QLabel('다른 영역끼리는 모두 만족(그리고), 같은 영역 안에서는 하나라도 만족(또는)하면 보입니다.\n나이는 숫자로 적힌 경우만 비교하고, 비어 있으면 나이 필터에서 빠집니다.'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); r = QPushButton('초기화'); bb.addButton(r, QDialogButtonBox.ResetRole)
        r.clicked.connect(self.reset); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); lay.addWidget(bb)

    def reset(self):
        for d in self.boxes.values():
            for c in d.values(): c.setChecked(False)
        for b in (self.image, self.lines): b.setCurrentIndex(0)
        for s in (self.age_min, self.age_max, self.episode): s.setValue(-1)

    def values(self):
        out = {k: [x for x, c in d.items() if c.isChecked()] for k, d in self.boxes.items()}
        out['image'] = self.image.currentData(); out['lines'] = self.lines.currentData()
        n = lambda s: None if s.value() < 0 else s.value()
        out['age_min'] = n(self.age_min); out['age_max'] = n(self.age_max); out['episode'] = '' if self.episode.value() < 1 else str(self.episode.value())
        return out
