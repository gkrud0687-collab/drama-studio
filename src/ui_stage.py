"""시작 화면·작품 정보 화면의 그림 배경(작가 결정 2026-12-08: 참고 그림의 질감, 이 두 화면에서만 그림자·반투명 허용).

* 그림은 작가가 받아 온 승인 PNG(assets/v2/bg)를 그대로 쓴다(수정·재생성 없음). 창 크기에 맞춰 잘라 채운다(비율 유지).
* 지금은 기본 테마(버터 올리브)의 라이트 모드에서만 쓴다. 다크용 그림은 아직 없다. 그림을 못 읽으면 예전 평면 화면 그대로.
* 'start': 책장만 보이는 시작 화면 — 모든 틀을 투명하게, 그림 위에 진열대·표지를 그림.
* 'detail': 작품 정보 화면 — 큰 틀은 투명, 왼쪽 메뉴·탭 내용·집필 현황 카드는 반투명 흰 판."""
from PySide6.QtCore import Qt, QRect, QRectF
from PySide6.QtGui import QPainter, QPixmap, QColor
from PySide6.QtWidgets import QWidget

from ui_theme import ASSETS

BG = ASSETS / 'v2' / 'bg'
FILES = {'start': 'bg_start_room.png', 'detail': 'bg_detail_room.png', 'rack': 'shelf_rack.png', 'wall_shelf': 'wall_shelf.png'}
# 진열대 그림(1600×1000) 실측: 위 칸 판 140~478, 아래 칸 판 518~836, 받침 앞면 윗선 478·836, 받침 안쪽 가로 190~1410
RACK_SIZE = (1600, 1000)
RACK_LEDGES = (478, 836)
RACK_TIER_H = (338, 318)
RACK_INNER_X = (190, 1410)
# 벽 선반 그림(900×260) 실측: 판 윗면 y 160, 왼쪽 책 x 90~200, 표지를 세울 자리 x 230부터
WALL_SIZE = (900, 260)
WALL_TOP = 160
WALL_COVER_X = 232

_pix = {}

_GLASS = 'rgba(255, 252, 245, 214)'
_GLASS_LINE = 'rgba(215, 208, 191, 190)'
_CLEAR = """
QFrame#Panel { background: transparent; border: none; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget#qt_scrollarea_viewport { background: transparent; }
QScrollArea > QWidget#qt_scrollarea_viewport > QWidget { background: transparent; }
QStackedWidget { background: transparent; }
QSplitter { background: transparent; }
QToolButton#StageMenu { background: rgba(255, 252, 245, 225); border: 1px solid rgba(215, 208, 191, 210); border-radius: 18px; padding: 6px 16px; min-height: 24px; font-size: 15px; }
QToolButton#StageMenu:hover { border-color: #899153; }
QLabel#DevNote { background: rgba(255, 252, 245, 225); border-radius: 8px; padding: 2px 10px; }
QTabBar::tab { background: rgba(255, 252, 245, 200); border-top-left-radius: 8px; border-top-right-radius: 8px; }
"""
QSS = {
    'start': _CLEAR,
    'detail': _CLEAR + f"""
QFrame#Panel[side="true"] {{ background: {_GLASS}; border: 1px solid {_GLASS_LINE}; border-radius: 16px; }}
QFrame#Panel[side="true"] QToolButton#Menu:!checked:!hover {{ background: transparent; }}
QFrame#Panel[card="true"] {{ background: {_GLASS}; border: 1px solid {_GLASS_LINE}; border-radius: 14px; }}
QTabWidget#DetailTabs::pane {{ background: {_GLASS}; border: 1px solid {_GLASS_LINE}; border-radius: 14px; }}
""",
}


def pix(key):
    if key not in _pix:
        pm = QPixmap(str(BG / FILES[key])); _pix[key] = pm if not pm.isNull() else None
    return _pix[key]


def available():
    return all(pix(k) is not None for k in FILES)


def allowed(settings):
    """그림 배경을 쓸 조건: 기본 테마 라이트 모드 + 그림 파일 모두 있음."""
    try: return settings.get('mode') == 'light' and settings.get('theme') in ('butter_olive', None, '') and available()
    except Exception: return False


def cover_fit(src, w, h):
    """비율을 지키며 w×h를 가득 채우도록 키운 뒤 가운데를 자른다(그림 왼쪽 창·오른쪽 책장이 함께 보이게)."""
    s = max(w / src.width(), h / src.height()); sw, sh = src.width() * s, src.height() * s
    return QRectF((w - sw) / 2, (h - sh) / 2, sw, sh)


def soft_shadow(p, rect, radius=6, spread=14, alpha=70, dx=6, dy=8):
    """부드러운 그림자(흐림 효과 없이 옅은 사각형을 여러 겹 겹침). 시작·상세 화면에서만 쓴다."""
    p.save(); p.setPen(Qt.NoPen)
    for i in range(spread, 0, -2):
        c = QColor(60, 40, 20, max(1, int(alpha * (1 - i / spread) ** 2 / 3)))
        p.setBrush(c); p.drawRoundedRect(QRectF(rect).translated(dx, dy).adjusted(-i, -i, i, i), radius + i, radius + i)
    p.restore()


class StageRoot(QWidget):
    """창 가운데 전체(메뉴·화면) 뒤에 배경 그림을 그리는 바탕 위젯."""
    def __init__(self):
        super().__init__(); self.stage = None; self._cache = None

    def set_stage(self, kind):
        if kind == self.stage: return
        self.stage = kind; self._cache = None
        self.setStyleSheet(QSS.get(kind, '') if kind else ''); self.update()

    def paintEvent(self, e):
        if not self.stage: return
        src = pix(self.stage)
        if src is None: return
        key = (self.stage, self.width(), self.height())
        if not self._cache or self._cache[0] != key:
            r = cover_fit(src, self.width(), self.height())
            pm = src.scaled(int(r.width()) + 1, int(r.height()) + 1, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self._cache = (key, pm, int(r.x()), int(r.y()))
        _, pm, x, y = self._cache
        p = QPainter(self); p.drawPixmap(x, y, pm); p.end()


def wall_shelf_pixmap(cover_w, cover_h, dpr=1.0):
    """작품 정보 화면: 표지를 세울 벽 선반 + 표지 그림자. 표지 왼쪽 아래 모서리 기준 (left, top) 위치와 함께 돌려줌."""
    src = pix('wall_shelf')
    if src is None: return None, 0, 0
    k = (cover_w * 2.55) / WALL_SIZE[0]; W = int(WALL_SIZE[0] * k); left = int(WALL_COVER_X * k)
    plank = int(WALL_TOP * k); below = int((WALL_SIZE[1] - WALL_TOP) * k)
    H = cover_h + below + 4
    pm = QPixmap(int(W * dpr), int(H * dpr)); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(QRect(0, cover_h - plank - 2, W, int(WALL_SIZE[1] * k)), src)
    soft_shadow(p, QRect(left, 0, cover_w, cover_h).adjusted(int(cover_w * 0.06), int(cover_h * 0.07), -int(cover_w * 0.06), -int(cover_h * 0.06)), radius=4, spread=14, alpha=36, dx=10, dy=4)
    p.end()
    return pm, left, 0
