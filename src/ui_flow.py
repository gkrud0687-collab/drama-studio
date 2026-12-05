"""12-16 (15)(17) 화면 크기 대응: 단추 줄이 창보다 넓으면 다음 줄로 넘기는 배치(FlowLayout).

QHBoxLayout 자리에 그대로 쓸 수 있게 addWidget(w, stretch)·addLayout·addStretch·addSpacing을 받는다.
stretch는 '그 줄 남은 너비를 나눠 갖기'로 처리하고, addStretch는 줄 안 빈칸(오른쪽 정렬 효과 없음)으로 무시한다."""
from PySide6.QtCore import Qt, QRect, QSize, QPoint
from PySide6.QtWidgets import QLayout, QWidgetItem, QWidget, QSizePolicy


class FlowLayout(QLayout):
    def __init__(self, parent=None, hspacing=6, vspacing=6):
        super().__init__(parent); self._items = []; self._stretch = {}; self._h = hspacing; self._v = vspacing
        self.setContentsMargins(0, 0, 0, 0)

    # ---- QHBoxLayout 호환
    def addWidget(self, w, stretch=0, alignment=Qt.Alignment()):
        super().addWidget(w)
        if stretch: self._stretch[id(self._items[-1])] = stretch

    def addLayout(self, lay, stretch=0):
        holder = QWidget(); holder.setLayout(lay); holder.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.addWidget(holder, stretch)

    def addStretch(self, *_a): pass
    def addSpacing(self, *_a): pass
    def setSpacing(self, s): self._h = self._v = s

    def insertWidget(self, i, w, stretch=0):
        self.addChildWidget(w); item = QWidgetItem(w); self._items.insert(max(0, min(i, len(self._items))), item)
        if stretch: self._stretch[id(item)] = stretch
        self.invalidate()

    # ---- QLayout
    def addItem(self, item): self._items.append(item)
    def count(self): return len(self._items)
    def itemAt(self, i): return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        if 0 <= i < len(self._items):
            it = self._items.pop(i); self._stretch.pop(id(it), None); return it
        return None

    def expandingDirections(self): return Qt.Orientations()
    def hasHeightForWidth(self): return True
    def heightForWidth(self, w): return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect); self._do(rect, False)

    def sizeHint(self):
        """한 줄로 늘어놓았을 때 너비 (넓은 창에서는 지금처럼 한 줄)."""
        vis = [i for i in self._items if not i.isEmpty()]
        m = self.contentsMargins()
        w = sum(i.sizeHint().width() for i in vis) + self._h * max(0, len(vis) - 1)
        h = max((i.sizeHint().height() for i in vis), default=0)
        return QSize(w + m.left() + m.right(), h + m.top() + m.bottom())

    def minimumSize(self):
        """가장 넓은 항목 하나만큼만 있으면 된다 (나머지는 다음 줄로)."""
        m = self.contentsMargins(); s = QSize()
        for i in self._items:
            if not i.isEmpty(): s = s.expandedTo(i.minimumSize())
        return s + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do(self, rect, test):
        m = self.contentsMargins(); r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        vis = [i for i in self._items if not i.isEmpty()]
        rows, row, x = [], [], 0
        for it in vis:
            w = min(it.sizeHint().width(), r.width()) if r.width() > 0 else it.sizeHint().width()
            if row and x + self._h + w > r.width(): rows.append(row); row, x = [], 0
            x = x + (self._h if row else 0) + w; row.append((it, w))
        if row: rows.append(row)
        y = r.y()
        for row in rows:
            used = sum(w for _, w in row) + self._h * (len(row) - 1); extra = max(0, r.width() - used)
            total = sum(self._stretch.get(id(it), 0) for it, _ in row); hh = max(it.sizeHint().height() for it, _ in row)
            xx = r.x()
            for it, w in row:
                s = self._stretch.get(id(it), 0)
                if total and s: w += extra * s // total
                if not test:
                    h = hh if it.widget() is None or it.widget().sizePolicy().verticalPolicy() != QSizePolicy.Fixed else it.sizeHint().height()
                    it.setGeometry(QRect(QPoint(xx, y + (hh - h) // 2), QSize(w, h)))
                xx += w + self._h
            y += hh + self._v
        return y - self._v - rect.y() + m.bottom() if rows else m.top() + m.bottom()
