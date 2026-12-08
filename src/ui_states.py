"""12-16 공통 상태(19)(20): 빈 자료·검색 결과 없음 안내를 목록 한가운데 흐린 글자로 보여 준다.

목록에 항목이 하나라도 있으면 아무것도 그리지 않는다. 항목을 추가하지 않으므로 선택·끌기·개수 세기에 영향이 없다.
text_fn()은 지금 보여 줄 안내 글을 돌려준다(빈 문자열이면 안 그림)."""
from PySide6.QtCore import QObject, QEvent, Qt, QRect
from PySide6.QtGui import QPainter, QPalette


_pm = {}


def _image(name, dark):
    """승인된 빈 화면 그림(480×320 원본, 표시는 240×160). 없으면 None."""
    from PySide6.QtGui import QPixmap
    from ui_theme import ASSETS
    key = (name, dark)
    if key not in _pm:
        pm = QPixmap(str(ASSETS / 'v2' / 'empty' / f"empty_{name}{'_dark' if dark else ''}.png"))
        _pm[key] = pm.scaled(240, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation) if not pm.isNull() else None
    return _pm[key]


class EmptyHint(QObject):
    def __init__(self, view, text_fn, image_fn=None):
        super().__init__(view); self.view = view; self.text_fn = text_fn; self.image_fn = image_fn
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
                p = QPainter(obj); p.setRenderHint(QPainter.SmoothPixmapTransform); c = obj.palette().color(QPalette.PlaceholderText)
                p.setPen(c); r = obj.rect().adjusted(16, 16, -16, -16)
                name = None
                try: name = self.image_fn() if self.image_fn else None
                except Exception: name = None
                pm = _image(name, obj.palette().color(QPalette.Window).lightness() < 128) if name else None
                if pm is not None and r.height() >= pm.height() + 70 and r.width() >= pm.width():      # 그림이 들어갈 만큼 클 때만(작은 목록은 글만)
                    block = pm.height() + 8 + 60; top = r.top() + (r.height() - block) // 2
                    p.drawPixmap(r.left() + (r.width() - pm.width()) // 2, top, pm)
                    p.drawText(QRect(r.left(), top + pm.height() + 8, r.width(), 60), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, t)
                else:
                    p.drawText(QRect(r), Qt.AlignCenter | Qt.TextWordWrap, t)
                p.end()
                return True
        return False


def attach(view, text_fn, image_fn=None):
    """view(QListWidget·QTreeWidget·QTableWidget 등)에 빈 상태 안내를 붙인다. image_fn()이 'works'·'episodes'·'characters'·'search'를 돌려주면 승인 그림도 함께."""
    h = EmptyHint(view, text_fn, image_fn); view._empty_hint = h; return h
