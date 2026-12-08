"""v2.0 선 아이콘(SVG 50종) 불러오기: 테마 색으로 칠해 QIcon으로 돌려준다.

* 승인된 SVG 원본(assets/v2/icons)은 고치지 않는다. 읽을 때 선 색(#000000)만 바꿔 그린다.
* QtSvg가 없는 환경(EXE에 빠진 경우 등)에서는 None을 돌려주고, 부르는 쪽이 기존 아이콘으로 대신한다.
* 같은 (이름·색·크기·배율) 조합은 한 번만 그린다."""
from pathlib import Path
from ui_theme import ASSETS

ICON_DIR = ASSETS / 'v2' / 'icons'
_cache = {}


def available():
    try:
        import PySide6.QtSvg  # noqa: F401
        return True
    except Exception:
        return False


def pixmap(name, color, size=24, dpr=1.0):
    """SVG 한 개를 color(#RRGGBB)로 칠해 size×size 논리 픽셀 QPixmap으로. 실패하면 None."""
    key = (name, color, size, round(dpr, 2))
    if key in _cache: return _cache[key]
    pm = None
    try:
        from PySide6.QtSvg import QSvgRenderer
        from PySide6.QtCore import QByteArray, Qt
        from PySide6.QtGui import QPixmap, QPainter
        f = ICON_DIR / f'{name}.svg'
        if f.is_file() and len(color) == 7 and color[0] == '#':
            svg = f.read_text(encoding='utf-8').replace('#000000', color)
            r = QSvgRenderer(QByteArray(svg.encode('utf-8')))
            if r.isValid():
                px = max(1, round(size * dpr)); pm = QPixmap(px, px); pm.fill(Qt.transparent)
                p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); r.render(p); p.end(); pm.setDevicePixelRatio(dpr)
    except Exception:
        pm = None
    _cache[key] = pm
    return pm


def mirrored(pm):
    """좌우로 뒤집은 그림(되돌아가기 화살표를 '앞으로'로 쓸 때). 원본 SVG는 그대로."""
    from PySide6.QtGui import QPixmap
    out = pm.transformed(__import__('PySide6.QtGui', fromlist=['QTransform']).QTransform().scale(-1, 1)); out.setDevicePixelRatio(pm.devicePixelRatio()); return out


def icon(name, color, size=24, on_color=None, mirror=False):
    """QIcon. on_color를 주면 단추가 눌린(checked) 상태에서 그 색을 쓴다. 그릴 수 없으면 None."""
    from PySide6.QtGui import QIcon
    try:
        from PySide6.QtGui import QGuiApplication
        dpr = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0
    except Exception:
        dpr = 1.0
    a = pixmap(name, color, size, dpr)
    if a is None: return None
    b = pixmap(name, on_color or color, size, dpr) or a
    if mirror: a, b = mirrored(a), mirrored(b)
    ic = QIcon(); ic.addPixmap(a, QIcon.Normal, QIcon.Off); ic.addPixmap(b, QIcon.Normal, QIcon.On)
    return ic


def names():
    return sorted(p.stem for p in ICON_DIR.glob('*.svg'))
