"""12-16 공통 상태(19)(20): 빈 자료·검색 결과 없음 안내를 목록 한가운데 흐린 글자로 보여 준다.

목록에 항목이 하나라도 있으면 아무것도 그리지 않는다. 항목을 추가하지 않으므로 선택·끌기·개수 세기에 영향이 없다.
text_fn()은 지금 보여 줄 안내 글을 돌려준다(빈 문자열이면 안 그림)."""
from PySide6.QtCore import QObject, QEvent, Qt, QRect
from PySide6.QtGui import QPainter, QPalette


class EmptyHint(QObject):
    def __init__(self, view, text_fn):
        super().__init__(view); self.view = view; self.text_fn = text_fn
        view.viewport().installEventFilter(self)
        m = view.model()
        for sig in (m.rowsInserted, m.rowsRemoved, m.modelReset, m.layoutChanged):
            sig.connect(self._repaint)          # 이 객체의 함수로 이어서, 목록이 지워지면 연결도 함께 끊긴다

    def _repaint(self, *_):
        try: self.view.viewport().update()
        except RuntimeError: pass

    def text(self):
        try:
            if self.view.model().rowCount() > 0: return ''
            return self.text_fn() or ''
        except RuntimeError:
            return ''

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Paint:
            t = self.text()
            if t:
                self.view.viewportEvent(e)                 # 목록 배경을 먼저 그리고 그 위에 안내 글
                p = QPainter(obj); c = obj.palette().color(QPalette.PlaceholderText)
                p.setPen(c); r = obj.rect().adjusted(16, 16, -16, -16)
                p.drawText(QRect(r), Qt.AlignCenter | Qt.TextWordWrap, t); p.end()
                return True
        return False


def attach(view, text_fn):
    """view(QListWidget·QTreeWidget·QTableWidget 등)에 빈 상태 안내를 붙인다."""
    h = EmptyHint(view, text_fn); view._empty_hint = h; return h
