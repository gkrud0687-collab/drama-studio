"""관계도 화면 (12-9 A안: 모던 작업 환경, 폴라로이드 기본). Qt Graphics View.

Nodes and relationship lines are drawn by code (no fixed background image). Only
relationships the writer registers are shown; nothing is inferred.
"""
from ui_flow import FlowLayout
import math
import relmap
from pathlib import Path
from PySide6.QtCore import Qt, QRectF, QPointF, QLineF, Signal, QObject
from PySide6.QtGui import (QPainter, QPen, QBrush, QColor, QPainterPath, QPixmap, QFont, QFontMetrics, QImage,
                           QPolygonF, QIcon, QPainterPathStroker)
from PySide6.QtWidgets import (QFrame, QWidget, QVBoxLayout, QHBoxLayout, QGraphicsScene, QGraphicsView, QGraphicsItem,
                               QGraphicsObject, QComboBox, QPushButton, QDialog, QFormLayout, QLineEdit, QCheckBox,
                               QDialogButtonBox, QDoubleSpinBox, QMessageBox, QFileDialog, QInputDialog, QColorDialog, QLabel,
                               QTabWidget, QSpinBox, QPlainTextEdit, QListWidget, QListWidgetItem)
from relmap import (NODE_STYLES, NODE_STYLE_NAMES, LINE_STYLES, LINE_STYLE_NAMES, ICONS, ICON_NAMES, MAP_KINDS, SIZES,
                    REL_TYPES, TRUTH, STATES, LAYOUTS, filter_map, auto_layout, edge_summary, group_members)
from PySide6.QtCore import QTimer
from ui_theme import ROLE_COLORS, ASSETS, palette, icon_file

BASE = {'polaroid': (140, 172), 'production_file': (210, 110), 'character_card': (190, 84), 'circle': (110, 136),
        'name_label': (130, 40), 'expanded': (210, 130)}


def _placeholder():
    p = next(iter(sorted((ASSETS / 'character_placeholder').glob('*.png'))), None)
    return QPixmap(str(p)) if p else QPixmap()


class NodeItem(QGraphicsObject):
    moved = Signal(str, float, float)

    def __init__(self, cid, name, role, intro, data, pal):
        super().__init__()
        self.cid, self.name, self.role, self.intro, self.d, self.pal = cid, name, role, intro, data, pal
        self.sub = role                                   # 3-7 노드 표시 항목 (둘째 줄)
        self.photo = _placeholder()
        self.setFlags(QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemSendsGeometryChanges |
                      (QGraphicsItem.ItemIsMovable if not data.get('locked') else QGraphicsItem.GraphicsItemFlag(0)))
        self.edges = []
        self.setZValue(2)

    def size(self):
        w, h = BASE[self.d['style']]
        k = SIZES[self.d['size']] * self.d.get('scale', 1.0)
        return w * k, h * k

    def boundingRect(self):
        w, h = self.size(); return QRectF(-w / 2 - 4, -h / 2 - 4, w + 8, h + 8)

    def color(self):
        return QColor(self.d.get('color') or getattr(self, 'role_col', None) or ROLE_COLORS.get(self.role, '#B8B8B8'))

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.size(); r = QRectF(-w / 2, -h / 2, w, h); st = self.d['style']
        text = QColor(self.pal['text']); surface = QColor(self.pal['surface']); accent = self.color()
        pen = QPen(QColor(self.pal['primary']) if self.isSelected() else text.lighter(160) if self.pal['mode'] == 'light' else text.darker(160), 3 if self.isSelected() else 1.2)
        f = QFont(p.font()); f.setBold(True); f.setPointSizeF(max(7, 9 * SIZES[self.d['size']] * self.d.get('scale', 1)))
        p.setFont(f); fm = QFontMetrics(f)
        def photo(rect, circle=False):
            if circle:
                path = QPainterPath(); path.addEllipse(rect); p.save(); p.setClipPath(path)
            from ui_charimages import fitted
            rr = rect.toRect(); key = (rr.width(), rr.height(), self.photo.cacheKey())
            if getattr(self, '_fit_key', None) != key: self._fit_key, self._fit = key, fitted(self.photo, max(1, rr.width()), max(1, rr.height()))
            p.drawPixmap(rr, self._fit)   # 12-9: 사진 비율 유지·가운데 맞춤
            if circle: p.restore()
        if st == 'polaroid':
            p.setPen(pen); p.setBrush(QBrush(QColor('#FFFFFF') if self.pal['mode'] == 'light' else surface.lighter(130)))
            p.drawRect(r); m = w * 0.07
            pr = QRectF(r.left() + m, r.top() + m, w - 2 * m, h * 0.66); p.fillRect(pr, accent.lighter(130)); photo(pr)
            p.setPen(QColor('#3C3B30') if self.pal['mode'] == 'light' else text)
            p.drawText(QRectF(r.left(), pr.bottom() + 2, w, h - pr.height() - m - 2), Qt.AlignCenter, fm.elidedText(self.name, Qt.ElideRight, int(w - 8)))
        elif st == 'production_file':
            tab = QRectF(r.left(), r.top() - 12, w * 0.45, 16)
            p.setPen(pen); p.setBrush(accent); p.drawRoundedRect(tab, 4, 4); p.setBrush(surface); p.drawRoundedRect(r, 6, 6)
            photo(QRectF(r.left() + 8, r.top() + 8, h - 16, h - 16))
            p.setPen(text); p.drawText(QRectF(r.left() + h, r.top() + 8, w - h - 6, 22), Qt.AlignLeft, fm.elidedText(self.name, Qt.ElideRight, int(w - h - 8)))
            p.setFont(QFont(p.font().family(), max(6, f.pointSize() - 2))); p.drawText(QRectF(r.left() + h, r.top() + 32, w - h - 6, 20), Qt.AlignLeft, QFontMetrics(p.font()).elidedText(self.sub, Qt.ElideRight, int(w - h - 8)))
        elif st == 'character_card':
            p.setPen(pen); p.setBrush(surface); p.drawRoundedRect(r, 8, 8)
            p.fillRect(QRectF(r.left(), r.top(), 6, h), accent)
            photo(QRectF(r.left() + 12, r.top() + 8, h - 16, h - 16), circle=True)
            p.setPen(text); p.drawText(QRectF(r.left() + h, r.top() + 10, w - h - 6, 22), Qt.AlignLeft, fm.elidedText(self.name, Qt.ElideRight, int(w - h - 8)))
            p.setFont(QFont(p.font().family(), max(6, f.pointSize() - 2))); p.drawText(QRectF(r.left() + h, r.top() + 36, w - h - 6, 20), Qt.AlignLeft, QFontMetrics(p.font()).elidedText(self.sub, Qt.ElideRight, int(w - h - 8)))
        elif st == 'circle':
            c = QRectF(-w / 2, -h / 2, w, w); p.setPen(QPen(accent, 5)); p.setBrush(surface); p.drawEllipse(c); photo(c.adjusted(5, 5, -5, -5), circle=True)
            if self.isSelected(): p.setPen(pen); p.setBrush(Qt.NoBrush); p.drawEllipse(c)
            p.setPen(text); p.drawText(QRectF(r.left() - 20, c.bottom() + 2, w + 40, h - w), Qt.AlignHCenter | Qt.AlignTop, fm.elidedText(self.name, Qt.ElideRight, int(w + 36)))
        elif st == 'name_label':
            p.setPen(pen); p.setBrush(accent); p.drawRoundedRect(r, h / 2, h / 2)
            p.setPen(QColor('#3C3B30')); p.drawText(r, Qt.AlignCenter, fm.elidedText(self.name, Qt.ElideRight, int(w - 16)))
        else:  # expanded
            p.setPen(pen); p.setBrush(surface); p.drawRoundedRect(r, 8, 8); p.fillRect(QRectF(r.left(), r.top(), w, 8), accent)
            photo(QRectF(r.left() + 10, r.top() + 18, 56, 56))
            p.setPen(text); p.drawText(QRectF(r.left() + 74, r.top() + 18, w - 80, 22), Qt.AlignLeft, fm.elidedText(self.name, Qt.ElideRight, int(w - 82)))
            p.setFont(QFont(p.font().family(), max(6, f.pointSize() - 2)))
            p.drawText(QRectF(r.left() + 74, r.top() + 42, w - 80, 20), Qt.AlignLeft, QFontMetrics(p.font()).elidedText(self.sub, Qt.ElideRight, int(w - h - 8)))
            p.drawText(QRectF(r.left() + 10, r.top() + 80, w - 20, h - 86), Qt.AlignLeft | Qt.TextWordWrap, self.intro or '')

    GUIDE_NEAR = 6     # 작가 요청 2026-12-08: 끌 때 다른 인물 칸과 줄이 맞으면 점선 표시 + 그 줄에 붙임

    def mousePressEvent(self, e):
        self._drag = True; super().mousePressEvent(e)

    def _align(self, pos):
        sc = self.scene()
        if sc is None or len(sc.selectedItems()) > 1: return pos, []
        w, h = self.size(); x, y = pos.x(), pos.y(); n = self.GUIDE_NEAR
        mine_x = (x - w / 2, x, x + w / 2); mine_y = (y - h / 2, y, y + h / 2)
        best_x = best_y = None
        for it in sc.items():
            if it is self or not isinstance(it, NodeItem) or not it.isVisible(): continue
            ow, oh = it.size(); ox, oy = it.pos().x(), it.pos().y()
            for tx in (ox - ow / 2, ox, ox + ow / 2):
                for mx in mine_x:
                    d = tx - mx
                    if abs(d) <= n and (best_x is None or abs(d) < abs(best_x[0])): best_x = (d, tx, it)
            for ty in (oy - oh / 2, oy, oy + oh / 2):
                for my in mine_y:
                    d = ty - my
                    if abs(d) <= n and (best_y is None or abs(d) < abs(best_y[0])): best_y = (d, ty, it)
        lines = []
        if best_x: x += best_x[0]
        if best_y: y += best_y[0]
        if best_x:
            o = best_x[2]; oh = o.size()[1]; top = min(y - h / 2, o.pos().y() - oh / 2) - 12; bot = max(y + h / 2, o.pos().y() + oh / 2) + 12
            lines.append(QLineF(best_x[1], top, best_x[1], bot))
        if best_y:
            o = best_y[2]; ow = o.size()[0]; lf = min(x - w / 2, o.pos().x() - ow / 2) - 12; rt = max(x + w / 2, o.pos().x() + ow / 2) + 12
            lines.append(QLineF(lf, best_y[1], rt, best_y[1]))
        return QPointF(x, y), lines

    def _show_guides(self, lines):
        sc = self.scene()
        if sc is None: return
        old = getattr(sc, '_guides', [])
        for g in old: sc.removeItem(g)
        sc._guides = []
        pen = QPen(QColor(self.pal.get('accent') or '#899153'), 1, Qt.DashLine); pen.setCosmetic(True)
        for ln in lines:
            g = sc.addLine(ln, pen); g.setZValue(10); g.setData(0, 'guide'); sc._guides.append(g)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange and getattr(self, '_drag', False):
            pos, lines = self._align(value); self._show_guides(lines); return pos
        if change == QGraphicsItem.ItemPositionHasChanged:
            for e in self.edges: e.rebuild()   # 노드 이동 시 연결된 선만 갱신 (13-4)
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e); self._drag = False; self._show_guides([])
        g = getattr(self, 'snap_grid', 0)
        if g and not self.d.get('locked'): self.setPos(relmap.snap(self.pos().x(), g), relmap.snap(self.pos().y(), g))   # 3-7 스냅(격자 맞춤)
        self.moved.emit(self.cid, self.pos().x(), self.pos().y())   # 이동 종료 시 한 번 저장


class EdgeItem(QGraphicsItem):
    def __init__(self, data, a, b, pal):
        super().__init__(); self.d, self.a, self.b, self.pal = data, a, b, pal
        self.setFlag(QGraphicsItem.ItemIsSelectable); self.setZValue(1)
        self.path = QPainterPath(); self.heads = []; self.mid = QPointF()
        ic = ASSETS / 'icons' / (f"icon_{data['icon']}{'_dark' if pal['mode'] == 'dark' else ''}.png") if data.get('icon') else None
        self.icon = QPixmap(str(ic)) if ic and ic.exists() else None
        self.setZValue(3); a.edges.append(self); b.edges.append(self); self.rebuild()

    def rebuild(self):
        self.prepareGeometryChange()
        p1, p2 = self.a.pos(), self.b.pos()
        if self.d['reverse']: p1, p2 = p2, p1
        dx, dy = p2.x() - p1.x(), p2.y() - p1.y(); L = math.hypot(dx, dy) or 1
        ux, uy = dx / L, dy / L; nx, ny = -uy, ux
        # trim to node borders so lines and labels never hide under a card
        def reach(node, ux, uy, gap):
            w, h = node.size()
            if node.d['style'] == 'circle': return w / 2 + gap
            tx = (w / 2) / abs(ux) if abs(ux) > 1e-6 else 1e9; ty = (h / 2) / abs(uy) if abs(uy) > 1e-6 else 1e9
            return min(tx, ty) + gap
        na, nb = (self.b, self.a) if self.d['reverse'] else (self.a, self.b)
        ra = reach(na, ux, uy, 6); rb = reach(nb, ux, uy, 10)
        if ra + rb >= L: ra = rb = L / 2 - 1   # overlapping cards: keep a tiny line rather than a reversed one
        s = QPointF(p1.x() + ux * ra, p1.y() + uy * ra); e = QPointF(p2.x() - ux * rb, p2.y() - uy * rb)
        line = self.d['line']; path = QPainterPath(s)
        seg = math.hypot(e.x() - s.x(), e.y() - s.y())
        def wave(offset=0.0):
            pp = QPainterPath(QPointF(s.x() + nx * offset, s.y() + ny * offset)); n = max(24, int(seg / 2))
            for i in range(1, n + 1):
                t = i / n; amp = 7 * math.sin(t * seg / 14 * math.pi)
                pp.lineTo(s.x() + (e.x() - s.x()) * t + nx * (amp + offset), s.y() + (e.y() - s.y()) * t + ny * (amp + offset))
            return pp
        if line == 'curve' or (self.d['curvature'] and line in ('straight', 'arrow', 'double_arrow', 'dotted')):
            k = self.d['curvature'] or 0.3
            c = QPointF((s.x() + e.x()) / 2 + nx * seg * k, (s.y() + e.y()) / 2 + ny * seg * k)
            path.quadTo(c, e); self.mid = path.pointAtPercent(0.5)
        elif line == 'zigzag':
            n = max(4, int(seg / 18))
            for i in range(1, n):
                t = i / n; off = 8 if i % 2 else -8
                path.lineTo(s.x() + (e.x() - s.x()) * t + nx * off, s.y() + (e.y() - s.y()) * t + ny * off)
            path.lineTo(e); self.mid = QPointF((s.x() + e.x()) / 2, (s.y() + e.y()) / 2)
        elif line == 'wave_arrow':
            path = wave(); self.mid = QPointF((s.x() + e.x()) / 2, (s.y() + e.y()) / 2)
        elif line == 'double_wave_arrow':
            path = wave(-4); path.addPath(wave(4)); self.mid = QPointF((s.x() + e.x()) / 2, (s.y() + e.y()) / 2)
        else:
            path.lineTo(e); self.mid = QPointF((s.x() + e.x()) / 2, (s.y() + e.y()) / 2)
        self.path = path
        self.heads = []
        if line in ('arrow', 'double_arrow', 'wave_arrow', 'double_wave_arrow'):
            ang = math.atan2(e.y() - path.pointAtPercent(0.95).y(), e.x() - path.pointAtPercent(0.95).x()) if line not in ('wave_arrow', 'double_wave_arrow') else math.atan2(dy, dx)
            self.heads.append((e, ang))
        if line == 'double_arrow':
            ang = math.atan2(s.y() - path.pointAtPercent(0.05).y(), s.x() - path.pointAtPercent(0.05).x())
            self.heads.append((s, ang))
        self.update()

    def boundingRect(self):
        return self.path.boundingRect().adjusted(-40, -40, 40, 40)

    def shape(self):
        st = QPainterPathStroker(); st.setWidth(self.d['width'] + 10)   # click only near the line itself
        sp = st.createPath(self.path)
        sp.addEllipse(self.mid, 18, 18)
        return sp

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor(self.d['color']); w = self.d['width'] + (1.5 if self.isSelected() else 0)
        if self.d.get('state') == 'planned': col.setAlpha(110)          # 예정 관계는 흐리게
        style = Qt.DotLine if self.d['line'] == 'dotted' else Qt.DashLine if self.d.get('truth') == 'disguise' else Qt.SolidLine
        pen = QPen(col, w, style, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen); p.setBrush(Qt.NoBrush); p.drawPath(self.path)
        p.setBrush(col); p.setPen(QPen(col, 1))
        for pt, ang in self.heads:
            L = 10 + w * 2
            poly = QPolygonF([pt, QPointF(pt.x() - L * math.cos(ang - 0.45), pt.y() - L * math.sin(ang - 0.45)),
                              QPointF(pt.x() - L * math.cos(ang + 0.45), pt.y() - L * math.sin(ang + 0.45))])
            p.drawPolygon(poly)
        x = self.mid.x()
        if self.icon and self.d['show_icon']:
            r = QRectF(self.mid.x() - 14, self.mid.y() - 14, 28, 28)
            p.setPen(QPen(col, 1.5)); p.setBrush(QColor(self.pal['surface'])); p.drawEllipse(r.adjusted(-3, -3, 3, 3))
            p.drawPixmap(r.toRect(), self.icon); x = r.right() + 8
        if self.d['label']:
            f = QFont(p.font()); f.setPointSizeF(8.5); p.setFont(f); fm = QFontMetrics(f)
            tw = fm.horizontalAdvance(self.d['label']) + 16
            lr = QRectF(x if self.icon and self.d['show_icon'] else self.mid.x() - tw / 2, self.mid.y() - 11, tw, 22)
            shape = self.d['label_shape']
            if shape != 'text':
                p.setPen(QPen(col, 1.2)); p.setBrush(QColor(self.pal['surface']))
                p.drawRoundedRect(lr, 11 if shape == 'capsule' else 5, 11 if shape == 'capsule' else 5)
            p.setPen(QColor(self.pal['text'])); p.drawText(lr, Qt.AlignCenter, self.d['label'])


class GroupItem(QGraphicsObject):
    """그룹 영역 (12-9: 반투명 배경 + 점선 테두리). 인물 노드보다 뒤에 그린다."""
    moved = Signal(str, float, float)

    def __init__(self, d, pal):
        super().__init__(); self.d, self.pal = d, pal; self.count = 0; self.setZValue(-1)
        self.setFlags(QGraphicsItem.ItemIsSelectable | (QGraphicsItem.ItemIsMovable if not d['locked'] else QGraphicsItem.GraphicsItemFlag(0)))
        self.setPos(d['x'], d['y'])

    def boundingRect(self):
        return QRectF(-2, -34, self.d['w'] + 4, (40 if self.d['collapsed'] else self.d['h']) + 36)

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.Antialiasing); c = QColor(self.d['color'])
        h = 40 if self.d['collapsed'] else self.d['h']; r = QRectF(0, 0, self.d['w'], h)
        fill = QColor(c); fill.setAlpha(38); p.setBrush(fill)
        p.setPen(QPen(c.darker(115) if not self.isSelected() else QColor(self.pal['primary']), 2.2 if self.isSelected() else 1.6, Qt.DashLine)); p.drawRoundedRect(r, 14, 14)
        f = QFont(p.font()); f.setBold(True); f.setPointSizeF(9.5); p.setFont(f); fm = QFontMetrics(f)
        t = f"{self.d['name']} · {self.count}명" + (' (접힘)' if self.d['collapsed'] else '')
        tw = fm.horizontalAdvance(t) + 20; pill = QRectF(12, -30, tw, 24)                        # 이름표는 영역 위쪽: 노드에 가리지 않게
        p.setPen(Qt.NoPen); p.setBrush(QColor(self.pal['surface'])); p.drawRoundedRect(pill, 12, 12)
        p.setPen(QColor(self.pal['text'])); p.drawText(pill, Qt.AlignCenter, t)
        if self.d['locked']:
            p.setPen(QColor(self.pal['text'])); p.drawText(QRectF(r.right() - 60, -30, 50, 24), Qt.AlignRight | Qt.AlignVCenter, '잠금')

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e); self.moved.emit(self.d['id'], self.pos().x(), self.pos().y())


class MiniMap(QGraphicsView):
    """12-9 미니맵 (왼쪽 아래, 접기·펼치기; 넓은 화면에서 잘리지 않게). 누른 곳으로 본 화면을 옮긴다."""
    def __init__(self, main):
        super().__init__(main.scene(), main); self.main = main
        self.setFixedSize(220, 150); self.setInteractive(False); self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setRenderHint(QPainter.Antialiasing); self.setFrameShape(QFrame.NoFrame); self.setStyleSheet('QGraphicsView { border: none; background: transparent; }')

    def refit(self):
        r = self.scene().itemsBoundingRect()
        if not r.isNull(): self.fitInView(r.adjusted(-80, -80, 80, 80), Qt.KeepAspectRatio)
        self.viewport().update()

    def drawBackground(self, p, rect):
        p.fillRect(rect, QColor(self.main.pal['surface']))

    def drawForeground(self, p, rect):
        vr = self.main.mapToScene(self.main.viewport().rect()).boundingRect()
        p.setPen(QPen(QColor(self.main.pal['primary']), 0)); p.setBrush(Qt.NoBrush); p.drawRect(vr)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self.viewport()); f = p.font(); f.setPixelSize(11); p.setFont(f)
        bc = QColor(self.main.pal['text']); bc.setAlpha(90); p.setPen(QPen(bc, 1)); p.setBrush(Qt.NoBrush); p.drawRect(self.viewport().rect().adjusted(0, 0, -1, -1))     # 직각 1px 테두리(기본 프레임·둥근 테두리 겹침 제거)
        p.setPen(QColor(self.main.pal['text']))
        empty = not self.scene().items()
        p.drawText(self.viewport().rect().adjusted(8, 5, -8, -5), Qt.AlignTop | Qt.AlignLeft, '미니맵 (전체 보기)')
        if empty: p.drawText(self.viewport().rect().adjusted(8, 8, -8, -8), Qt.AlignCenter | Qt.TextWordWrap, '관계도에 인물을 배치하면\n여기에 작게 보입니다')
        p.end()

    def mousePressEvent(self, e):
        self.main.centerOn(self.mapToScene(e.position().toPoint())); self.viewport().update()


class MapView(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing); self.setDragMode(QGraphicsView.RubberBandDrag)
        self.background = 'dots'; self.pal = palette()

    def drawBackground(self, p, rect):
        p.fillRect(rect, QColor(self.pal['bg']))
        if self.background != 'dots': return   # 12-9: 점선(도트) 그리드 또는 무늬 없는 단색만, 격자 금지
        c = QColor(self.pal['text']); c.setAlpha(45); p.setPen(QPen(c, 2))
        step = 24; x0 = int(rect.left()) - int(rect.left()) % step; y0 = int(rect.top()) - int(rect.top()) % step
        pts = [QPointF(x, y) for x in range(x0, int(rect.right()) + step, step) for y in range(y0, int(rect.bottom()) + step, step)]
        if len(pts) < 60000: p.drawPoints(pts)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        mm = getattr(self, 'minimap', None)
        if mm: mm.move(8, self.viewport().height() - mm.height() - 8)

    def scrollContentsBy(self, dx, dy):
        super().scrollContentsBy(dx, dy)
        mm = getattr(self, 'minimap', None)
        if mm and mm.isVisible(): mm.viewport().update()

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            self.scale(1.1 if e.angleDelta().y() > 0 else 1 / 1.1, 1.1 if e.angleDelta().y() > 0 else 1 / 1.1)
        else: super().wheelEvent(e)


class EdgeDialog(QDialog):
    """관계선 설정: '관계 정보'(유형·방향·상태·감정·친밀도 등, 모두 직접 입력)와 '선 모양' 두 탭."""
    def __init__(self, parent, data=None, episodes=(), scenes=()):
        super().__init__(parent); self.setWindowTitle('관계선 설정'); d = data or {}
        outer = QVBoxLayout(self); tabs = QTabWidget(); outer.addWidget(tabs); self.tabs = tabs
        info = QWidget(); g = QFormLayout(info); tabs.addTab(info, '관계 정보')
        self.rtype = QComboBox(); self.rtype.addItem('(선택 안 함)', ''); [self.rtype.addItem(k, k) for k, _ in REL_TYPES]
        self.rsub = QComboBox(); self.rsub.setEditable(True); self.rsub.lineEdit().setPlaceholderText('소분류 (목록에 없으면 직접 입력)')
        self.rtype.currentIndexChanged.connect(self._subs)
        self.rtype.setCurrentIndex(max(0, self.rtype.findData(d.get('rtype', '')))); self._subs(); self.rsub.setEditText(d.get('rsub', ''))
        self.mutual = QCheckBox('상호 관계 (A↔B 같은 관계)'); self.mutual.setChecked(d.get('mutual', False))
        self.state = QComboBox(); [self.state.addItem(n, k) for k, n in STATES]; self.state.setCurrentIndex(self.state.findData(d.get('state', 'confirmed')))
        self.truth = QComboBox(); [self.truth.addItem(n, k) for k, n in TRUTH]; self.truth.setCurrentIndex(self.truth.findData(d.get('truth', 'public')))
        self.desc = QPlainTextEdit(d.get('desc', '')); self.desc.setFixedHeight(60)
        self.emotion = QLineEdit(d.get('emotion', '')); self.emotion.setPlaceholderText('예: 애틋함 (직접 입력)')
        def scale(v):
            sp = QSpinBox(); sp.setRange(-1, 10); sp.setSpecialValueText('미입력'); sp.setValue(-1 if v is None else v); return sp
        self.intimacy = scale(d.get('intimacy')); self.trust = scale(d.get('trust'))
        self.start = QLineEdit(d.get('start', '')); self.end = QLineEdit(d.get('end', '')); self.start.setPlaceholderText('예: 1회 / 10년 전'); self.end.setPlaceholderText('비우면 지속')
        self.event = QLineEdit(d.get('event', '')); self.reveal = QLineEdit(d.get('reveal', '')); self.reveal.setPlaceholderText('예: 8회에서 공개')
        self.eps = QListWidget(); self.eps.setFixedHeight(84)
        for eid, title in episodes:
            it = QListWidgetItem(title); it.setData(Qt.UserRole, eid); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if eid in (d.get('episodes') or []) else Qt.Unchecked); self.eps.addItem(it)
        self.scs = QListWidget(); self.scs.setFixedHeight(84)                       # 3-7 관련 씬 (작가가 직접 고름)
        for sid, title in scenes:
            it = QListWidgetItem(title); it.setData(Qt.UserRole, sid); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if sid in (d.get('scenes') or []) else Qt.Unchecked); self.scs.addItem(it)
        self.memo = QPlainTextEdit(d.get('memo', '')); self.memo.setFixedHeight(50)
        for t, w in (('관계 유형', self.rtype), ('소분류', self.rsub), ('', self.mutual), ('상태', self.state), ('공개 여부', self.truth),
                     ('설명', self.desc), ('감정', self.emotion), ('친밀도 (0~10)', self.intimacy), ('신뢰 (0~10)', self.trust),
                     ('시작', self.start), ('종료', self.end), ('관련 사건', self.event), ('공개 시점', self.reveal), ('관련 회차', self.eps), ('관련 씬', self.scs), ('메모', self.memo)):
            g.addRow(t, w)
        look = QWidget(); f = QFormLayout(look); tabs.addTab(look, '선 모양')
        self.line = QComboBox(); [self.line.addItem(LINE_STYLE_NAMES[k], k) for k in LINE_STYLES]; self.line.setCurrentIndex(LINE_STYLES.index(d.get('line', 'straight')))
        self.icon = QComboBox(); self.icon.addItem('없음', '')
        for k in ICONS:
            ic = ASSETS / 'icons' / f'icon_{k}.png'; self.icon.addItem(QIcon(str(ic)), ICON_NAMES[k], k)
        self.icon.setCurrentIndex(([''] + list(ICONS)).index(d.get('icon', '')))
        self.label = QLineEdit(d.get('label', '')); self.label.setPlaceholderText('직접 입력 (자동 추론 없음)')
        self.shape = QComboBox(); [self.shape.addItem(n, k) for k, n in (('rounded', '둥근 직사각형'), ('capsule', '캡슐형'), ('text', '텍스트형'))]
        self.shape.setCurrentIndex(['rounded', 'capsule', 'text'].index(d.get('label_shape', 'rounded')))
        self.color = QLineEdit(d.get('color', '#A1A77B')); pick = QPushButton('색 선택'); pick.clicked.connect(self.pick)
        row = QHBoxLayout(); row.addWidget(self.color); row.addWidget(pick)
        self.width = QDoubleSpinBox(); self.width.setRange(0.5, 12); self.width.setValue(d.get('width', 2.5))
        self.curv = QDoubleSpinBox(); self.curv.setRange(-1, 1); self.curv.setSingleStep(0.1); self.curv.setValue(d.get('curvature', 0.0))
        self.reverse = QCheckBox('방향 반대로'); self.reverse.setChecked(d.get('reverse', False))
        self.show_icon = QCheckBox('아이콘 표시'); self.show_icon.setChecked(d.get('show_icon', True))
        self.secret = QCheckBox('비밀 관계 (출력 기본 제외)'); self.secret.setChecked(d.get('secret', False))
        for t, w in (('선 종류', self.line), ('관계 아이콘', self.icon), ('라벨', self.label), ('라벨 모양', self.shape), ('색상', row), ('굵기', self.width), ('곡률', self.curv)):
            f.addRow(t, w)
        f.addRow(self.reverse); f.addRow(self.show_icon); f.addRow(self.secret)
        outer.addWidget(QLabel('관계·감정·수치는 직접 입력한 값만 저장합니다 (자동 추론 없음).'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); outer.addWidget(bb)

    def _subs(self, *_):
        cur = self.rsub.currentText(); self.rsub.clear(); self.rsub.addItem('')
        for k, subs in REL_TYPES:
            if k == self.rtype.currentData(): self.rsub.addItems(list(subs))
        self.rsub.setEditText(cur if self.rsub.findText(cur) >= 0 else '')

    def pick(self):
        c = QColorDialog.getColor(QColor(self.color.text()), self)
        if c.isValid(): self.color.setText(c.name().upper())

    def values(self):
        return {'line': self.line.currentData(), 'icon': self.icon.currentData(), 'label': self.label.text(), 'label_shape': self.shape.currentData(),
                'color': self.color.text().strip(), 'width': self.width.value(), 'curvature': self.curv.value(), 'reverse': self.reverse.isChecked(),
                'show_icon': self.show_icon.isChecked(), 'secret': self.secret.isChecked(),
                'rtype': self.rtype.currentData(), 'rsub': self.rsub.currentText().strip(), 'mutual': self.mutual.isChecked(),
                'state': self.state.currentData(), 'truth': self.truth.currentData(), 'desc': self.desc.toPlainText(), 'emotion': self.emotion.text().strip(),
                'intimacy': None if self.intimacy.value() < 0 else self.intimacy.value(), 'trust': None if self.trust.value() < 0 else self.trust.value(),
                'start': self.start.text().strip(), 'end': self.end.text().strip(), 'event': self.event.text().strip(), 'reveal': self.reveal.text().strip(),
                'episodes': [self.eps.item(i).data(Qt.UserRole) for i in range(self.eps.count()) if self.eps.item(i).checkState() == Qt.Checked],
                'scenes': [self.scs.item(i).data(Qt.UserRole) for i in range(self.scs.count()) if self.scs.item(i).checkState() == Qt.Checked],
                'memo': self.memo.toPlainText()}


class GroupDialog(QDialog):
    def __init__(self, parent, d):
        super().__init__(parent); self.setWindowTitle('그룹 영역 편집'); f = QFormLayout(self)
        self.name = QLineEdit(d['name']); self.name.setMaxLength(60); self.color = QLineEdit(d['color'])
        pick = QPushButton('색 선택'); pick.clicked.connect(lambda: (lambda c: c.isValid() and self.color.setText(c.name().upper()))(QColorDialog.getColor(QColor(self.color.text()), self)))
        row = QHBoxLayout(); row.addWidget(self.color); row.addWidget(pick)
        self.w = QSpinBox(); self.w.setRange(80, 6000); self.w.setValue(int(d['w'])); self.h = QSpinBox(); self.h.setRange(60, 6000); self.h.setValue(int(d['h']))
        self.locked = QCheckBox('잠금 (끌어도 움직이지 않음)'); self.locked.setChecked(d['locked'])
        for t, wd in (('이름', self.name), ('색', row), ('너비', self.w), ('높이', self.h)): f.addRow(t, wd)
        f.addRow(self.locked); f.addRow(QLabel('인원수는 영역 안에 놓인 인물 노드로 셉니다. 한 인물이 여러 그룹에 걸쳐도 됩니다.'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); f.addRow(bb)

    def values(self):
        return {'name': self.name.text(), 'color': self.color.text().strip(), 'w': float(self.w.value()), 'h': float(self.h.value()), 'locked': self.locked.isChecked()}


class EdgeHistoryDialog(QDialog):
    """관계 수정 이력·복원 (3-7)."""
    def __init__(self, parent, work, edge_id):
        super().__init__(parent); self.setWindowTitle('관계 이력'); self.work, self.edge_id = work, edge_id; self.resize(560, 360)
        v = QVBoxLayout(self); self.list = QListWidget(); v.addWidget(self.list, 1)
        row = QHBoxLayout(); v.addLayout(row)
        b = QPushButton('이 시점으로 되돌리기'); b.clicked.connect(self.restore); row.addWidget(b); row.addStretch()
        c = QPushButton('닫기'); c.clicked.connect(self.accept); row.addWidget(c); self.fill()

    def fill(self):
        self.list.clear()
        for h in self.work.edge_history(self.edge_id):
            it = QListWidgetItem(f"{h['at'].replace('T', ' ')}  ·  {edge_summary(h['data'])}"); it.setData(Qt.UserRole, h['n']); self.list.addItem(it)
        if not self.list.count(): self.list.addItem('수정 이력이 없습니다.')

    def restore(self):
        it = self.list.currentItem()
        if not it or it.data(Qt.UserRole) is None: return
        self.work.restore_edge(self.edge_id, it.data(Qt.UserRole)); self.restored = True; self.fill()


class RelationsPage(QWidget):
    HINT = '관계는 직접 등록한 것만 표시됩니다. 노드를 관계도에서 제거해도 인물과 원고는 삭제되지 않습니다. Ctrl+휠: 확대/축소'

    def __init__(self, app):
        super().__init__(); self.app = app; self.map_id = None; self.nodes = {}; self.edge_items = {}
        lay = QVBoxLayout(self)
        from ui_header import PageTitle; lay.addWidget(PageTitle('relations', '관계도'))
        # 작가 요청 2026-12-08: 도구 줄 4줄 → 자주 쓰는 한 줄만, 나머지는 '도구 더 보기'로 접기(기능은 그대로)
        bar = FlowLayout(); lay.addLayout(bar)        # 12-16: 좁은 창에서는 다음 줄로
        self.maps = QComboBox(); self.maps.setPlaceholderText('관계도 없음 · 먼저 새 관계도를 만드세요'); self.maps.currentIndexChanged.connect(self.load_map); bar.addWidget(self.maps, 1)
        b = QPushButton('새 관계도'); b.clicked.connect(self.new_map); bar.addWidget(b); self.new_btn = b     # 2026-12-09: 처음 쓸 때 꼭 필요해 위 줄로
        self.add_char = QComboBox(); self.add_char.setPlaceholderText('배치할 인물 고르기'); bar.addWidget(self.add_char, 1)
        b = QPushButton('인물 배치'); b.setObjectName('Primary'); b.clicked.connect(self.place); bar.addWidget(b)
        for text, fn in (('관계선 추가', self.add_edge), ('선택 항목 제거', self.remove_selected), ('전체 보기', self.fit)):
            b = QPushButton(text); b.clicked.connect(fn); bar.addWidget(b)
            if fn == self.add_edge: b.setToolTip('노드 2개를 고른 뒤 누르세요 (Ctrl+누르기로 여러 개 선택)')
        from PySide6.QtWidgets import QToolButton, QMenu
        st = app.settings
        fs = dict(st.get('fold_state') or {})
        if not fs.get('reltoolsm'):        # 한 번만: 기존 기기도 새 기본(도구 접힘)으로
            fs['reltoolsm'] = True; st.set('fold_state', fs); st.set('relmap_toolbar', False); st.save()
        self.more_btn = QToolButton(); self.more_btn.setText('도구 더 보기'); self.more_btn.setCheckable(True); self.more_btn.setObjectName('FoldMore')
        self.more_btn.setChecked(st.get('relmap_toolbar')); self.more_btn.toggled.connect(lambda on: self.tools_act.setChecked(on)); bar.addWidget(self.more_btn)
        self.tools = QWidget(); tv = QVBoxLayout(self.tools); tv.setContentsMargins(0, 0, 0, 0)   # 12-9 도구 모음 숨김
        bar0 = FlowLayout(); tv.addLayout(bar0)
        bar0.addWidget(QLabel('관계도'))
        for text, fn in (('배경 전환', self.toggle_bg), ('관계도 복제', self.dup_map)):
            b = QPushButton(text); b.clicked.connect(fn); bar0.addWidget(b)
        mb = QToolButton(); mb.setText('그룹·디자인'); mb.setPopupMode(QToolButton.InstantPopup); dm = QMenu(mb); mb.setMenu(dm); bar0.addWidget(mb); self.design_btn = mb
        gm = dm.addMenu('그룹 영역')
        gm.addAction('그룹 영역 추가', self.add_group); gm.addAction('선택 그룹 편집…', self.edit_group)
        gm.addAction('선택 그룹 접기/펼치기', self.toggle_group); gm.addAction('선택 그룹 삭제 (인물 유지)', self.delete_group)
        pm = dm.addMenu('관계선 디자인 프리셋'); pm.aboutToShow.connect(lambda: self._fill_presets(pm)); self.preset_menu = pm
        bm = dm.addMenu('배경 밝기'); self.bg_actions = {}
        for k, n in (('theme', '전체 테마 따라가기'), ('light', '항상 밝게'), ('dark', '항상 어둡게')):
            a = bm.addAction(n); a.setCheckable(True); a.setChecked(st.get('relmap_bg_mode') == k); a.triggered.connect(lambda _=False, k=k: self.set_bg_mode(k)); self.bg_actions[k] = a
        dm.addSeparator()
        self.mini_act = dm.addAction('미니맵 보기'); self.mini_act.setCheckable(True); self.mini_act.setChecked(st.get('relmap_minimap')); self.mini_act.toggled.connect(self.set_minimap)
        self.tools_act = dm.addAction('도구 모음 보기'); self.tools_act.setCheckable(True); self.tools_act.setChecked(st.get('relmap_toolbar')); self.tools_act.toggled.connect(self.set_toolbar)
        bar0.addStretch(); lay.addWidget(self.tools)
        bar2 = FlowLayout(); tv.addLayout(bar2)
        self.node_style = QComboBox(); [self.node_style.addItem(NODE_STYLE_NAMES[k], k) for k in NODE_STYLES]; bar2.addWidget(QLabel('노드 모양')); bar2.addWidget(self.node_style)
        self.node_size = QComboBox(); [self.node_size.addItem(n, k) for k, n in (('small', '소'), ('medium', '중'), ('large', '대'))]; bar2.addWidget(self.node_size)
        b = QPushButton('선택 노드에 적용'); b.clicked.connect(self.apply_node_style); bar2.addWidget(b)
        for text, fn in (('선택 관계선 편집', self.edit_edge),
                         ('확대', lambda: self.view.scale(1.15, 1.15)), ('축소', lambda: self.view.scale(1 / 1.15, 1 / 1.15)), ('내보내기…', self.export)):
            b = QPushButton(text); b.clicked.connect(fn); bar2.addWidget(b)
        bar2.addStretch()
        bar3 = FlowLayout(); tv.addLayout(bar3)
        bar3.addWidget(QLabel('보기 필터'))
        self.f_text = QLineEdit(); self.f_text.setPlaceholderText('인물 이름'); self.f_text.setMaximumWidth(110); self.f_text.textChanged.connect(self.apply_filter); bar3.addWidget(self.f_text)
        self.f_role = QComboBox(); self.f_role.addItem('모든 역할', '')
        for r in ROLE_COLORS: self.f_role.addItem(r, r)
        self.f_role.currentIndexChanged.connect(self.apply_filter); bar3.addWidget(self.f_role)
        self.f_type = QComboBox(); self.f_type.addItem('모든 관계', ''); [self.f_type.addItem(k, k) for k, _ in REL_TYPES]
        self.f_type.currentIndexChanged.connect(self.apply_filter); bar3.addWidget(self.f_type)
        self.f_ep = QComboBox(); self.f_ep.addItem('모든 회차', ''); self.f_ep.currentIndexChanged.connect(self.apply_filter); bar3.addWidget(self.f_ep)
        self.f_secret = QCheckBox('비밀·위장'); self.f_secret.setChecked(True); self.f_secret.setToolTip('비밀 관계·실제(숨김) 관계·위장 관계 선 표시'); self.f_secret.toggled.connect(self.apply_filter); bar3.addWidget(self.f_secret)
        self.f_planned = QCheckBox('예정'); self.f_planned.setChecked(True); self.f_planned.toggled.connect(self.apply_filter); bar3.addWidget(self.f_planned)
        self.f_unlinked = QCheckBox('미연결 인물만'); self.f_unlinked.toggled.connect(self.apply_filter); bar3.addWidget(self.f_unlinked)
        b = QPushButton('초기화'); b.clicked.connect(self.reset_filter); bar3.addWidget(b)
        bar3.addStretch()
        bar4 = FlowLayout(); tv.addLayout(bar4)
        bar4.addWidget(QLabel('자동 배치'))
        self.layout_mode = QComboBox(); [self.layout_mode.addItem(n, k) for k, n in LAYOUTS]; bar4.addWidget(self.layout_mode)
        self.preview_btn = QPushButton('미리보기'); self.preview_btn.clicked.connect(self.preview_layout); bar4.addWidget(self.preview_btn)
        self.apply_btn = QPushButton('확정'); self.apply_btn.setObjectName('Primary'); self.apply_btn.clicked.connect(self.commit_layout); bar4.addWidget(self.apply_btn)
        self.cancel_btn = QPushButton('취소'); self.cancel_btn.clicked.connect(self.cancel_layout); bar4.addWidget(self.cancel_btn)
        self.undo_layout_btn = QPushButton('되돌리기'); self.undo_layout_btn.setToolTip('마지막으로 확정한 자동 배치 이전 위치로'); self.undo_layout_btn.clicked.connect(self.undo_layout); bar4.addWidget(self.undo_layout_btn)
        bar4.addSpacing(12)
        b = QPushButton('노드 잠금'); b.setToolTip('잠긴 노드는 끌거나 자동 배치해도 움직이지 않습니다'); b.clicked.connect(self.toggle_lock); bar4.addWidget(b)
        ab = QToolButton(); ab.setText('정렬·간격'); ab.setPopupMode(QToolButton.InstantPopup); am = QMenu(ab); ab.setMenu(am); bar4.addWidget(ab); self.align_btn = ab
        for k, n in relmap.ALIGNS: am.addAction('선택 노드 ' + n, lambda k=k: self.align_nodes(k))
        am.addSeparator(); am.addAction('선택 노드 가로 간격 고르게', lambda: self.distribute_nodes('h')); am.addAction('선택 노드 세로 간격 고르게', lambda: self.distribute_nodes('v'))
        am.addSeparator()
        self.snap_act = am.addAction('격자에 맞추기 (스냅)'); self.snap_act.setCheckable(True); self.snap_act.setChecked(st.get('relmap_snap')); self.snap_act.toggled.connect(self.set_snap)
        gm2 = am.addMenu('격자 간격'); self.grid_actions = {}
        for g in relmap.GRIDS:
            a = gm2.addAction(f'{g}px'); a.setCheckable(True); a.setChecked(st.get('relmap_grid') == g); a.triggered.connect(lambda _=False, g=g: self.set_grid(g)); self.grid_actions[g] = a
        b = QPushButton('관계 이력…'); b.clicked.connect(self.edge_history); bar4.addWidget(b)
        bar4.addStretch()
        self._preview = None; self._last_layout = None; self._layout_buttons()
        self.scene = QGraphicsScene(self); self.view = MapView(self.scene); lay.addWidget(self.view, 1)
        self.view.minimap = MiniMap(self.view); self.view.minimap.setVisible(app.settings.get('relmap_minimap'))
        self.tools.setVisible(app.settings.get('relmap_toolbar')); self.group_items = {}
        self.scene.changed.connect(lambda *_: self.view.minimap.isVisible() and self.view.minimap.viewport().update())
        self.hint = QLabel(self.HINT)
        self.hint.setObjectName('Muted'); self.hint.setWordWrap(True); lay.addWidget(self.hint)

    # ---------------------------------------------------------------- data
    def _pal(self):
        st = self.app.settings; mode = st.get('relmap_bg_mode')
        return palette(st.get('theme'), st.get('mode') if mode == 'theme' else mode)

    def refresh(self):
        w = self.app.work; self.view.pal = self._pal()
        self.maps.blockSignals(True); self.maps.clear()
        if w:
            for m in w.rel_maps(): self.maps.addItem(f"{m['title']} · {m['kind']}", m['id'])
        self.maps.blockSignals(False)
        if self.map_id and w and any(m['id'] == self.map_id for m in w.rel_maps()):
            self.maps.setCurrentIndex(self.maps.findData(self.map_id))
        elif self.maps.currentIndex() < 0 and self.maps.count(): self.maps.setCurrentIndex(0)      # 안내 글(placeholder)이 있으면 Qt가 자동 선택을 안 함
        self.load_map()

    def load_map(self, *_):
        self.remember_view()
        self.scene.clear(); self.nodes = {}; self.edge_items = {}; self.group_items = {}
        w = self.app.work; self.map_id = self.maps.currentData() if w else None
        self.add_char.clear()
        if not w or not self.map_id: return
        m = next(x for x in w.rel_maps() if x['id'] == self.map_id)
        self.view.background = m['data'].get('background', 'dots'); self.view.viewport().update()
        chars = {c['id']: c for c in w.characters(include_deleted=True)}; imgs = w.main_image_map()
        for n in w.nodes(self.map_id):
            c = chars.get(n['cid']); pr = w.profile(n['cid'])
            fields = relmap.clean_node_fields(self.app.settings.get('relmap_node_fields')); sub, intro = relmap.node_sub(pr, n, fields)
            item = NodeItem(n['cid'], relmap.node_name(c['name'], pr, self.app.settings.get('relmap_node_name')) + (' (삭제됨)' if c['deleted'] else ''), c['role'], intro, n, self.view.pal)
            item.sub = sub
            from ui_charlist import role_color
            item.role_col = role_color(self.app.settings, c['role']).name()           # 12-8 역할 색을 인물 목록과 똑같이
            if n['cid'] in imgs:
                from ui_charimages import source_pixmap
                item.photo = source_pixmap(imgs[n['cid']][1], imgs[n['cid']][0])
            item.setPos(n['x'], n['y']); item.moved.connect(self.node_moved); item.snap_grid = self._snap_grid(); self.scene.addItem(item); self.nodes[n['cid']] = item
        for e in w.edges(self.map_id):
            if e['a'] in self.nodes and e['b'] in self.nodes:
                it = EdgeItem(e, self.nodes[e['a']], self.nodes[e['b']], self.view.pal); self.scene.addItem(it); self.edge_items[e['id']] = it
        for c in w.characters():
            if c['id'] not in self.nodes: self.add_char.addItem(f"{c['name']} · {c['role']}", c['id'])
        if self.add_char.currentIndex() < 0 and self.add_char.count(): self.add_char.setCurrentIndex(0)
        cur = self.f_ep.currentData(); self.f_ep.blockSignals(True); self.f_ep.clear(); self.f_ep.addItem('모든 회차', '')
        for e in w.episodes(): self.f_ep.addItem(e['title'], e['id'])
        self.f_ep.setCurrentIndex(max(0, self.f_ep.findData(cur))); self.f_ep.blockSignals(False)
        self._chars = {cid: {'name': chars[cid]['name'], 'role': chars[cid]['role']} for cid in self.nodes}
        for g in w.groups(self.map_id):
            gi = GroupItem(g, self.view.pal); gi.moved.connect(self.group_moved); self.scene.addItem(gi); self.group_items[g['id']] = gi
        self._update_groups()
        self._preview = None; self._layout_buttons(); self.apply_filter(); self.restore_view()

    # ---------------------------------------------------------------- 12-9 그룹·미니맵·도구 모음·배경·위치 기억·프리셋
    def _update_groups(self):
        nodes = [{'cid': c, 'x': it.pos().x(), 'y': it.pos().y()} for c, it in self.nodes.items()]
        hidden = set()
        for gi in self.group_items.values():
            mem = group_members(gi.d, nodes); gi.count = len(mem); gi.update()
            if gi.d['collapsed']: hidden |= set(mem)
        self._collapsed_hidden = hidden
        if self.view.minimap.isVisible(): QTimer.singleShot(0, self.view.minimap, self.view.minimap.refit)

    def group_moved(self, gid, x, y):
        self.app.work.update_group(gid, x=x, y=y); self.group_items[gid].d.update(x=x, y=y); self.app.changed(); self._update_groups(); self.apply_filter()

    def add_group(self):
        if not self.map_id: return
        name, ok = QInputDialog.getText(self, '그룹 영역', '그룹 이름 (예: 가족, 회사)')
        if not ok: return
        c = self.view.mapToScene(self.view.viewport().rect().center())
        try: self.app.work.add_group(self.map_id, name=name, x=c.x() - 210, y=c.y() - 150)
        except ValueError: QMessageBox.warning(self, '그룹 영역', '그룹 영역은 관계도마다 50개까지 만들 수 있습니다.'); return
        self.app.changed(); self.load_map()

    def _sel_group(self):
        gs = self.selected(GroupItem)
        if len(gs) != 1: QMessageBox.information(self, '그룹 영역', '그룹 영역 하나를 선택해 주세요 (테두리를 누르면 선택됩니다).'); return None
        return gs[0]

    def edit_group(self):
        g = self._sel_group()
        if not g: return
        d = GroupDialog(self, g.d)
        if d.exec() != QDialog.Accepted: return
        try: self.app.work.update_group(g.d['id'], **d.values())
        except ValueError: QMessageBox.warning(self, '그룹 영역', '입력값을 확인해 주세요.'); return
        self.app.changed(); self.load_map()

    def toggle_group(self):
        g = self._sel_group()
        if g: self.app.work.update_group(g.d['id'], collapsed=not g.d['collapsed']); self.app.changed(); self.load_map()

    def delete_group(self):
        g = self._sel_group()
        if not g: return
        if QMessageBox.question(self, '그룹 영역 삭제', '그룹 영역만 지웁니다. 안에 있던 인물과 관계는 그대로 남습니다. 지울까요?',
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
        self.app.work.delete_group(g.d['id'], confirmed=True); self.app.changed(); self.load_map()

    def set_minimap(self, on):
        st = self.app.settings; st.set('relmap_minimap', bool(on)); st.save(); self.view.minimap.setVisible(bool(on))
        if on: self.view.minimap.move(self.view.viewport().width() - 228, self.view.viewport().height() - 158); self.view.minimap.refit()

    def set_toolbar(self, on):
        st = self.app.settings; st.set('relmap_toolbar', bool(on)); st.save(); self.tools.setVisible(bool(on))
        if self.more_btn.isChecked() != bool(on): self.more_btn.setChecked(bool(on))

    def set_bg_mode(self, mode):
        st = self.app.settings; st.set('relmap_bg_mode', mode); st.save()
        for k, a in self.bg_actions.items(): a.setChecked(k == mode)
        self.view.pal = self._pal(); self.load_map(); self.view.viewport().update()

    def remember_view(self):
        """관계도마다 마지막 확대율·화면 중심을 이 기기에 기억 (작품 내용은 저장하지 않음)."""
        if not self.map_id or not self.nodes: return
        st = self.app.settings; v = dict(st.get('relmap_view')); c = self.view.mapToScene(self.view.viewport().rect().center())
        v[self.map_id] = [round(c.x(), 1), round(c.y(), 1), round(self.view.transform().m11(), 4)]
        if len(v) > 100: v = dict(list(v.items())[-100:])
        st.set('relmap_view', v)

    def restore_view(self):
        v = self.app.settings.get('relmap_view').get(self.map_id) if self.map_id else None
        if not v: return
        self.view.resetTransform(); self.view.scale(v[2], v[2]); self.view.centerOn(v[0], v[1])

    def hideEvent(self, e):
        self.remember_view(); self.app.settings.save(); super().hideEvent(e)

    def _fill_presets(self, menu):
        menu.clear(); w = self.app.work
        menu.addAction('노드 표시 항목…', self.node_fields)
        menu.addAction('선택 관계선의 관련 씬 열기', self.open_related_scene)
        menu.addAction('선택 관계선 디자인을 프리셋으로 저장…', self.save_preset)
        if not w: return
        ps = w.rel_presets()
        if ps: menu.addSection('선택 관계선에 적용')
        for p in ps: menu.addAction(p['name'], lambda pid=p['id']: self.apply_preset(pid))
        if ps:
            dm = menu.addMenu('프리셋 지우기')
            for p in ps: dm.addAction(p['name'], lambda pid=p['id']: (w.delete_rel_preset(pid), self.app.changed()))

    def save_preset(self):
        es = self.selected(EdgeItem)
        if len(es) != 1: QMessageBox.information(self, '디자인 프리셋', '디자인을 저장할 관계선 하나를 선택해 주세요.'); return
        name, ok = QInputDialog.getText(self, '디자인 프리셋', '프리셋 이름 (선 모양·색·굵기·아이콘·라벨 모양만 저장)')
        if not ok: return
        try: self.app.work.save_rel_preset(name, es[0].d)
        except ValueError: QMessageBox.warning(self, '디자인 프리셋', '이름은 1~40자, 프리셋은 50개까지입니다.'); return
        self.app.changed(); self.app.toast('관계선 디자인 프리셋 저장')

    def apply_preset(self, pid):
        es = self.selected(EdgeItem)
        if not es: QMessageBox.information(self, '디자인 프리셋', '적용할 관계선을 선택해 주세요.'); return
        self.app.work.apply_rel_preset(pid, [e.d['id'] for e in es]); self.app.changed(); self.load_map()

    # ---------------------------------------------------------------- 3-7 필터·자동 배치·잠금·이력
    def filters(self):
        return {'text': self.f_text.text(), 'roles': [self.f_role.currentData()] if self.f_role.currentData() else [],
                'types': [self.f_type.currentData()] if self.f_type.currentData() else [], 'episode': self.f_ep.currentData() or '',
                'show_secret': self.f_secret.isChecked(), 'show_planned': self.f_planned.isChecked(), 'only_unlinked': self.f_unlinked.isChecked()}

    def apply_filter(self, *_):
        """걸러진 인물은 흐리게, 걸러진 관계선은 숨김 (데이터는 그대로)."""
        if not self.nodes: return
        vn, ve = filter_map(list(self.nodes), [e.d for e in self.edge_items.values()], getattr(self, '_chars', {}), self.filters())
        hid = getattr(self, '_collapsed_hidden', set())
        for cid, it in self.nodes.items(): it.setOpacity(1.0 if cid in vn else 0.18); it.setVisible(cid not in hid)   # 접힌 그룹 안 인물은 숨김
        for eid, it in self.edge_items.items(): it.setVisible(eid in ve and it.d['a'] not in hid and it.d['b'] not in hid)
        self.visible_nodes, self.visible_edges = vn, ve

    def reset_filter(self):
        for wdg in (self.f_text, self.f_role, self.f_type, self.f_ep, self.f_secret, self.f_planned, self.f_unlinked): wdg.blockSignals(True)
        self.f_text.clear(); self.f_role.setCurrentIndex(0); self.f_type.setCurrentIndex(0); self.f_ep.setCurrentIndex(0)
        self.f_secret.setChecked(True); self.f_planned.setChecked(True); self.f_unlinked.setChecked(False)
        for wdg in (self.f_text, self.f_role, self.f_type, self.f_ep, self.f_secret, self.f_planned, self.f_unlinked): wdg.blockSignals(False)
        self.apply_filter()

    def _layout_buttons(self):
        on = self._preview is not None
        self.apply_btn.setEnabled(on); self.cancel_btn.setEnabled(on); self.preview_btn.setEnabled(not on)
        self.undo_layout_btn.setEnabled(bool(self._last_layout))

    def preview_layout(self):
        """화면 위치만 바꿔 보여 준다. '배치 확정' 전에는 저장하지 않는다."""
        if not self.map_id or not self.nodes: return
        nodes = [{'cid': c, 'x': it.pos().x(), 'y': it.pos().y(), 'locked': it.d.get('locked')} for c, it in self.nodes.items()]
        sel = self.selected(NodeItem); center = sel[0].cid if len(sel) == 1 else None
        pos = auto_layout(nodes, [e.d for e in self.edge_items.values()], self.layout_mode.currentData(), center)
        self._preview = ({c: (it.pos().x(), it.pos().y()) for c, it in self.nodes.items()}, pos)
        for c, (x, y) in pos.items(): self.nodes[c].setPos(x, y)
        self._layout_buttons(); self.hint.setText('배치 미리보기 중입니다. [확정]을 눌러야 저장되고, [취소]를 누르면 원래 자리로 돌아갑니다.')

    def cancel_layout(self):
        if self._preview is None: return
        for c, (x, y) in self._preview[0].items(): self.nodes[c].setPos(x, y)
        self._preview = None; self._layout_buttons(); self.hint.setText(self.HINT)

    def commit_layout(self):
        if self._preview is None: return
        self._last_layout = self.app.work.move_nodes(self.map_id, self._preview[1]); self._preview = None
        self.app.changed(); self.hint.setText(self.HINT); self._layout_buttons()

    def undo_layout(self):
        if not self._last_layout: return
        self.app.work.move_nodes(self.map_id, self._last_layout); self._last_layout = None; self.app.changed(); self.load_map()

    def _snap_grid(self):
        st = self.app.settings; return st.get('relmap_grid') if st.get('relmap_snap') else 0

    def set_snap(self, on):
        self.app.settings.set('relmap_snap', bool(on)); self.app.settings.save()
        for it in self.nodes.values(): it.snap_grid = self._snap_grid()

    def set_grid(self, g):
        self.app.settings.set('relmap_grid', g); self.app.settings.save()
        for k, a in self.grid_actions.items(): a.setChecked(k == g)
        for it in self.nodes.values(): it.snap_grid = self._snap_grid()

    def _move_selected(self, pos, what, ns=()):
        """정렬·간격 결과 저장. 스냅이 켜져 있으면 고른 노드 모두 격자에 맞춘다. 되돌리기는 자동 배치와 같은 '되돌리기' 단추로 한 번."""
        g = self._snap_grid()
        if g:
            pos = dict(pos)
            for n in ns:
                if not n.get('locked'): pos.setdefault(n['cid'], (n['x'], n['y']))
            pos = {c: (relmap.snap(x, g), relmap.snap(y, g)) for c, (x, y) in pos.items()}
            pos = {c: p for c, p in pos.items() if p != (self.nodes[c].pos().x(), self.nodes[c].pos().y())}
        if not pos: self.app.toast('움직일 노드가 없습니다 (잠긴 노드는 그대로)'); return False
        self._last_layout = self.app.work.move_nodes(self.map_id, pos); self.app.changed()
        for c, (x, y) in pos.items(): self.nodes[c].setPos(x, y)
        self._update_groups(); self._layout_buttons(); self.app.toast(f'노드 {len(pos)}개 {what}'); return True

    def _sel_nodes(self, n):
        ns = self.selected(NodeItem)
        if len(ns) < n: self.app.toast(f'노드를 {n}개 이상 고르세요'); return None
        return [{'cid': it.cid, 'x': it.pos().x(), 'y': it.pos().y(), 'locked': it.d.get('locked')} for it in ns]

    def align_nodes(self, mode):
        ns = self._sel_nodes(2)
        return self._move_selected(relmap.align(ns, mode), '정렬', ns) if ns else False

    def distribute_nodes(self, axis):
        ns = self._sel_nodes(3)
        return self._move_selected(relmap.distribute(ns, axis), '간격 고르게', ns) if ns else False

    def toggle_lock(self):
        ns = self.selected(NodeItem)
        if not ns: return
        lock = not all(n.d.get('locked') for n in ns)
        for n in ns: self.app.work.style_node(self.map_id, n.cid, locked=lock)
        self.app.changed(); self.load_map(); self.app.toast(f"노드 {len(ns)}개 {'잠금' if lock else '잠금 해제'}")

    def edge_history(self):
        es = self.selected(EdgeItem)
        if len(es) != 1:
            QMessageBox.information(self, '관계 이력', '이력을 볼 관계선을 하나 선택해 주세요.'); return
        d = EdgeHistoryDialog(self, self.app.work, es[0].d['id']); d.exec()
        if getattr(d, 'restored', False): self.app.changed(); self.load_map()

    def _episodes(self):
        return [(e['id'], e['title']) for e in self.app.work.episodes()] if self.app.work else []

    def _scenes(self):
        w = self.app.work
        return [(s['id'], f"{e['title']} · {s['heading']}") for e in w.episodes() for s in w.scenes(e['id'])] if w else []

    def open_related_scene(self):
        """선택한 관계선의 관련 씬 열기 (여러 개면 고름)."""
        es = self.selected(EdgeItem)
        if len(es) != 1: QMessageBox.information(self, '관련 씬', '관계선 하나를 선택해 주세요.'); return
        names = dict(self._scenes()); ids = [x for x in es[0].d.get('scenes') or [] if x in names]
        if not ids: QMessageBox.information(self, '관련 씬', '이 관계선에 연결한 씬이 없습니다. 관계선 편집에서 관련 씬을 고르세요.'); return
        if len(ids) > 1:
            t, ok = QInputDialog.getItem(self, '관련 씬', '열 씬', [names[x] for x in ids], 0, False)
            if not ok: return
            ids = [x for x in ids if names[x] == t]
        self.app.open_scene(ids[0])

    def node_fields(self):
        d = NodeFieldsDialog(self, self.app.settings.get('relmap_node_fields'), self.app.settings.get('relmap_node_name'))
        if d.exec() != QDialog.Accepted: return
        self.app.settings.set('relmap_node_fields', d.fields()); self.app.settings.set('relmap_node_name', d.basis.currentData()); self.app.settings.save()
        self.load_map()

    def node_moved(self, cid, x, y):
        self.app.work.move_node(self.map_id, cid, x, y); self.app.changed(); self._update_groups()

    def new_map(self):
        w = self.app.work
        if not w: return
        title, ok = QInputDialog.getText(self, '새 관계도', '관계도 이름')
        if not ok or not title.strip(): return
        kind, ok = QInputDialog.getItem(self, '새 관계도', '종류', list(MAP_KINDS), 0, False)
        if not ok: return
        self.map_id = w.add_rel_map(title.strip(), kind); self.app.changed(); self.refresh()

    def dup_map(self):
        if self.map_id:
            self.map_id = self.app.work.duplicate_rel_map(self.map_id); self.app.changed(); self.refresh()

    def toggle_bg(self):
        if not self.map_id: return
        new = 'plain' if self.view.background == 'dots' else 'dots'
        self.app.work.update_rel_map(self.map_id, background=new); self.app.changed(); self.load_map()

    def place(self):
        if not self.map_id and self.app.work:          # 관계도가 없으면 먼저 만들기
            self.new_map()
            if not self.map_id: return
        cid = self.add_char.currentData()
        if not cid:
            QMessageBox.information(self, '인물 배치', '배치할 인물을 먼저 고르세요. 이미 모두 배치했으면 목록이 비어 있습니다.' if self.add_char.count() == 0 else '배치할 인물을 고르세요.'); return
        c = self.view.mapToScene(self.view.viewport().rect().center())
        off = 40 * (len(self.nodes) % 5)
        self.app.work.add_node(self.map_id, cid, c.x() + off, c.y() + off, style=self.node_style.currentData(), size=self.node_size.currentData())
        self.app.changed(); self.load_map()

    def selected(self, cls):
        return [i for i in self.scene.selectedItems() if isinstance(i, cls)]

    def apply_node_style(self):
        for n in self.selected(NodeItem):
            self.app.work.style_node(self.map_id, n.cid, style=self.node_style.currentData(), size=self.node_size.currentData())
        self.app.changed(); self.load_map()

    def add_edge(self):
        ns = self.selected(NodeItem)
        if len(ns) != 2:
            QMessageBox.information(self, '관계선 추가', '관계를 맺을 인물 노드 2개를 선택해 주세요 (Ctrl+클릭 또는 드래그 영역 선택).'); return
        d = EdgeDialog(self, None, self._episodes(), self._scenes())
        if d.exec() != QDialog.Accepted: return
        try:
            self.app.work.add_edge(self.map_id, ns[0].cid, ns[1].cid, **d.values())
        except ValueError:
            QMessageBox.warning(self, '관계선 추가', '입력값을 확인해 주세요 (색상은 #RRGGBB 형식).'); return
        self.app.changed(); self.load_map()

    def edit_edge(self):
        es = self.selected(EdgeItem)
        if len(es) != 1: return
        d = EdgeDialog(self, es[0].d, self._episodes(), self._scenes())
        if d.exec() != QDialog.Accepted: return
        try:
            self.app.work.update_edge(es[0].d['id'], **d.values())
        except ValueError:
            QMessageBox.warning(self, '관계선 편집', '입력값을 확인해 주세요.'); return
        self.app.changed(); self.load_map()

    def remove_selected(self):
        ns, es = self.selected(NodeItem), self.selected(EdgeItem)
        if not ns and not es: return
        msg = f'노드 {len(ns)}개를 이 관계도에서 빼고, 관계선 {len(es)}개와 빠지는 노드에 연결된 관계선을 휴지통으로 옮깁니다.\n인물과 원고는 삭제되지 않습니다.'
        if QMessageBox.question(self, '관계도에서 제거', msg, QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
        for e in es: self.app.work.trash_edge(e.d['id'], confirmed=True)
        for n in ns: self.app.work.remove_node(self.map_id, n.cid, confirmed=True)
        self.app.changed(); self.load_map()

    def fit(self):
        r = self.scene.itemsBoundingRect()
        if not r.isNull(): self.view.fitInView(r.adjusted(-60, -60, 60, 60), Qt.KeepAspectRatio)

    def _hide_for_output(self, include_secret):
        """출력 전 선택 표시와 비밀 관계를 숨긴다. 반환한 함수를 부르면 원래 상태로 돌아간다 (보기 필터 상태 유지)."""
        import relmap_export
        sel = self.scene.selectedItems()
        for i in sel: i.setSelected(False)
        hidden = [e for e in self.edge_items.values() if e.isVisible() and relmap_export.is_secret(e.d) and not include_secret]
        for e in hidden: e.setVisible(False)
        def undo():
            for e in hidden: e.setVisible(True)
            for i in sel: i.setSelected(True)
        return undo

    def _out_rect(self):
        r = QRectF()
        for it in self.scene.items():
            if it.isVisible() and it.parentItem() is None: r = r.united(it.sceneBoundingRect())
        return (r if not r.isNull() else self.scene.itemsBoundingRect()).adjusted(-40, -40, 40, 40)

    def render_image(self, include_secret=False, scale=2.0):
        """전체 관계도를 이미지로. 비밀 관계·선택 표시는 기본 제외 (3-7)."""
        undo = self._hide_for_output(include_secret)
        try:
            r = self._out_rect()
            w, h = int(r.width() * scale), int(r.height() * scale)
            if w * h > 64_000_000: raise ValueError('image too large')   # 메모리 사전 확인
            img = QImage(max(1, w), max(1, h), QImage.Format_ARGB32); img.fill(QColor(self.view.pal['bg']))
            p = QPainter(img); p.setRenderHint(QPainter.Antialiasing)
            if self.view.background == 'dots': self.view.drawBackground(p, QRectF(0, 0, w, h))
            self.scene.render(p, QRectF(0, 0, w, h), r); p.end()
            return img
        finally: undo()

    def render_svg(self, path, include_secret=False):
        """벡터(SVG). 인물 사진은 그림으로 들어간다."""
        from PySide6.QtSvg import QSvgGenerator
        from PySide6.QtCore import QSize
        undo = self._hide_for_output(include_secret)
        try:
            r = self._out_rect(); g = QSvgGenerator(); g.setFileName(str(path)); g.setSize(QSize(int(r.width()), int(r.height())))
            g.setViewBox(QRectF(0, 0, r.width(), r.height())); g.setTitle(''); g.setDescription('')
            p = QPainter(g); p.setRenderHint(QPainter.Antialiasing); p.fillRect(QRectF(0, 0, r.width(), r.height()), QColor(self.view.pal['bg']))
            self.scene.render(p, QRectF(0, 0, r.width(), r.height()), r); ok = p.end()
            return ok
        finally: undo()

    def render_pdf(self, path, include_secret=False, table_html=None):
        """PDF: 1쪽 관계도(가로 A4에 맞춤), 이어서 관계 목록 표(선택)."""
        from PySide6.QtCore import QMarginsF, QSizeF
        from PySide6.QtGui import QPdfWriter, QPageSize, QPageLayout, QTextDocument, QFont
        from typeset import resolve_font
        undo = self._hide_for_output(include_secret)
        try:
            w = QPdfWriter(str(path)); w.setResolution(150); w.setCreator(''); w.setTitle('')
            w.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Landscape, QMarginsF(12, 12, 12, 12), QPageLayout.Millimeter))
            p = QPainter(w); p.setRenderHint(QPainter.Antialiasing)
            r = self._out_rect(); page = QRectF(0, 0, w.width(), w.height())
            k = min(page.width() / r.width(), page.height() / r.height()); tw, th = r.width() * k, r.height() * k
            self.scene.render(p, QRectF((page.width() - tw) / 2, (page.height() - th) / 2, tw, th), r)
            if table_html:
                doc = QTextDocument(); doc.setDefaultFont(QFont(resolve_font('맑은 고딕')[0], 8)); doc.setHtml(table_html)
                sc = w.resolution() / 96.0; doc.setPageSize(QSizeF(w.width() / sc, w.height() / sc)); hh = doc.pageSize().height()
                for i in range(doc.pageCount()):
                    w.newPage(); p.save(); p.scale(sc, sc); p.translate(0, -i * hh); doc.drawContents(p, QRectF(0, i * hh, doc.pageSize().width(), hh)); p.restore()
            return p.end()
        finally: undo()

    def table_rows(self, include_secret=False, filtered=True):
        import relmap_export
        w = self.app.work
        names = {c['id']: c['name'] for c in w.characters(include_deleted=True)}
        eps = {e['id']: e['title'] for e in w.episodes()}
        only = {i for i, it in self.edge_items.items() if it.isVisible()} if filtered else None
        return relmap_export.rows(relmap_export.pick(w.edges(self.map_id), include_secret, only), names, eps, dict(self._scenes()))

    def export(self):
        """3-7 출력: PNG·SVG·PDF·XLSX. 저장 위치는 작가가 고른다."""
        if not self.map_id: return
        d = MapExportDialog(self)
        if d.exec() != QDialog.Accepted: return
        self.export_to(d.fmt(), d.secret.isChecked(), d.filtered.isChecked(), d.table.isChecked())

    def export_to(self, fmt, include_secret=False, filtered=True, with_table=True, path=None):
        import relmap_export
        from ui_storage import ask_save_path
        title = self.maps.currentText().split(' · ')[0] or '관계도'
        name = {'png': '관계도.png', 'svg': '관계도.svg', 'pdf': '관계도.pdf', 'xlsx': '관계 목록.xlsx'}[fmt]
        path = path or ask_save_path(self, name, {'png': 'PNG (*.png)', 'svg': 'SVG (*.svg)', 'pdf': 'PDF (*.pdf)', 'xlsx': 'Excel 통합 문서 (*.xlsx)'}[fmt])
        if not path: return None
        try:
            if fmt == 'png':
                ok = self.render_image(include_secret).save(str(path), 'PNG')
            elif fmt == 'svg': ok = self.render_svg(path, include_secret)
            elif fmt == 'pdf':
                rows = self.table_rows(include_secret, filtered) if with_table else None
                ok = self.render_pdf(path, include_secret, relmap_export.html(rows, title) if rows else None)
            else:
                from pathlib import Path as _P
                _P(path).write_bytes(relmap_export.xlsx_bytes(self.table_rows(include_secret, filtered), title)); ok = True
        except ValueError:
            QMessageBox.warning(self, '관계도 내보내기', '관계도가 너무 커서 저장할 수 없습니다. 노드를 모아서 다시 시도해 주세요.'); return None
        except OSError: ok = False
        if not ok: QMessageBox.warning(self, '관계도 내보내기', '선택한 위치에 저장하지 못했습니다.'); return None
        self.app.toast(f'관계도 {fmt.upper()} 저장 완료' + (' (비밀 관계 포함)' if include_secret else '')); return path


class MapExportDialog(QDialog):
    """3-7 관계도 내보내기 형식 선택. 비밀 관계는 기본 제외."""
    FORMATS = (('png', 'PNG 그림 (화면 그대로)'), ('svg', 'SVG 벡터 그림 (크게 인쇄해도 선명)'), ('pdf', 'PDF (관계도 + 관계 목록 표)'), ('xlsx', 'XLSX 관계 목록 (표 계산)'))

    def __init__(self, parent):
        super().__init__(parent); self.setWindowTitle('관계도 내보내기'); v = QVBoxLayout(self)
        from PySide6.QtWidgets import QRadioButton, QCheckBox, QDialogButtonBox, QButtonGroup
        self.group = QButtonGroup(self); self.radios = {}
        for k, n in self.FORMATS:
            b = QRadioButton(n); self.group.addButton(b); v.addWidget(b); self.radios[k] = b
        self.radios['png'].setChecked(True)
        self.filtered = QCheckBox('지금 보기 필터에 보이는 관계만'); self.filtered.setChecked(True); v.addWidget(self.filtered)
        self.table = QCheckBox('PDF에 관계 목록 표 함께 넣기'); self.table.setChecked(True); v.addWidget(self.table)
        self.secret = QCheckBox('비밀·실제·위장 관계도 포함 (기본은 제외)'); v.addWidget(self.secret)
        n = QLabel('파일은 직접 고른 위치에만 저장됩니다. 그림 출력은 화면에 보이는 관계도를 그대로 담습니다.'); n.setWordWrap(True); n.setObjectName('Muted'); v.addWidget(n)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.button(QDialogButtonBox.Ok).setText('저장 위치 고르기…')
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); v.addWidget(bb)
        for b in self.radios.values(): b.toggled.connect(self._sync)
        self._sync()

    def _sync(self, *_):
        self.table.setEnabled(self.fmt() == 'pdf'); self.filtered.setEnabled(self.fmt() in ('pdf', 'xlsx'))

    def fmt(self):
        return next(k for k, b in self.radios.items() if b.isChecked())


class NodeFieldsDialog(QDialog):
    """3-7 노드 표시 항목 선택 (이 기기 설정, 모든 관계도 공통). 사진은 노드 모양으로 정한다."""
    def __init__(self, parent, fields, basis):
        super().__init__(parent); self.setWindowTitle('노드 표시 항목'); v = QVBoxLayout(self)
        f = QFormLayout(); v.addLayout(f)
        self.basis = QComboBox(); [self.basis.addItem(n, k) for k, n in relmap.NODE_NAMES]; self.basis.setCurrentIndex(max(0, self.basis.findData(basis)))
        f.addRow('이름 기준', self.basis)
        v.addWidget(QLabel('둘째 줄에 보일 항목 (빈 값은 건너뜀)'))
        self.boxes = {}
        for k, n, _ in relmap.NODE_FIELDS:
            b = QCheckBox(n); b.setChecked(k in (fields or [])); v.addWidget(b); self.boxes[k] = b
        n = QLabel("'한 줄 소개'는 펼친 카드 모양에서만 보입니다. 폴라로이드·원·이름표 모양은 이름만 보입니다."); n.setObjectName('Muted'); n.setWordWrap(True); v.addWidget(n)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); v.addWidget(bb)

    def fields(self):
        return [k for k, b in self.boxes.items() if b.isChecked()]
