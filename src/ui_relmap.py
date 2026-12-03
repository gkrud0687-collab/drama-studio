"""관계도 화면 (12-9 A안: 모던 작업 환경, 폴라로이드 기본). Qt Graphics View.

Nodes and relationship lines are drawn by code (no fixed background image). Only
relationships the writer registers are shown; nothing is inferred.
"""
import math
from pathlib import Path
from PySide6.QtCore import Qt, QRectF, QPointF, Signal, QObject
from PySide6.QtGui import (QPainter, QPen, QBrush, QColor, QPainterPath, QPixmap, QFont, QFontMetrics, QImage,
                           QPolygonF, QIcon, QPainterPathStroker)
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGraphicsScene, QGraphicsView, QGraphicsItem,
                               QGraphicsObject, QComboBox, QPushButton, QDialog, QFormLayout, QLineEdit, QCheckBox,
                               QDialogButtonBox, QDoubleSpinBox, QMessageBox, QFileDialog, QInputDialog, QColorDialog, QLabel)
from relmap import (NODE_STYLES, NODE_STYLE_NAMES, LINE_STYLES, LINE_STYLE_NAMES, ICONS, ICON_NAMES, MAP_KINDS, SIZES)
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
        return QColor(self.d.get('color') or ROLE_COLORS.get(self.role, '#B8B8B8'))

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
            p.setFont(QFont(p.font().family(), max(6, f.pointSize() - 2))); p.drawText(QRectF(r.left() + h, r.top() + 32, w - h - 6, 20), Qt.AlignLeft, self.role)
        elif st == 'character_card':
            p.setPen(pen); p.setBrush(surface); p.drawRoundedRect(r, 8, 8)
            p.fillRect(QRectF(r.left(), r.top(), 6, h), accent)
            photo(QRectF(r.left() + 12, r.top() + 8, h - 16, h - 16), circle=True)
            p.setPen(text); p.drawText(QRectF(r.left() + h, r.top() + 10, w - h - 6, 22), Qt.AlignLeft, fm.elidedText(self.name, Qt.ElideRight, int(w - h - 8)))
            p.setFont(QFont(p.font().family(), max(6, f.pointSize() - 2))); p.drawText(QRectF(r.left() + h, r.top() + 36, w - h - 6, 20), Qt.AlignLeft, self.role)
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
            p.drawText(QRectF(r.left() + 74, r.top() + 42, w - 80, 20), Qt.AlignLeft, self.role)
            p.drawText(QRectF(r.left() + 10, r.top() + 80, w - 20, h - 86), Qt.AlignLeft | Qt.TextWordWrap, self.intro or '')

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for e in self.edges: e.rebuild()   # 노드 이동 시 연결된 선만 갱신 (13-4)
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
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
        pen = QPen(col, w, Qt.DotLine if self.d['line'] == 'dotted' else Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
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

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            self.scale(1.1 if e.angleDelta().y() > 0 else 1 / 1.1, 1.1 if e.angleDelta().y() > 0 else 1 / 1.1)
        else: super().wheelEvent(e)


class EdgeDialog(QDialog):
    def __init__(self, parent, data=None):
        super().__init__(parent); self.setWindowTitle('관계선 설정'); f = QFormLayout(self); d = data or {}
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
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); f.addRow(bb)

    def pick(self):
        c = QColorDialog.getColor(QColor(self.color.text()), self)
        if c.isValid(): self.color.setText(c.name().upper())

    def values(self):
        return {'line': self.line.currentData(), 'icon': self.icon.currentData(), 'label': self.label.text(), 'label_shape': self.shape.currentData(),
                'color': self.color.text().strip(), 'width': self.width.value(), 'curvature': self.curv.value(), 'reverse': self.reverse.isChecked(),
                'show_icon': self.show_icon.isChecked(), 'secret': self.secret.isChecked()}


class RelationsPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.map_id = None; self.nodes = {}; self.edge_items = {}
        lay = QVBoxLayout(self)
        t = QLabel('관계도'); t.setObjectName('Title'); lay.addWidget(t)
        bar = QHBoxLayout(); lay.addLayout(bar)
        self.maps = QComboBox(); self.maps.currentIndexChanged.connect(self.load_map); bar.addWidget(self.maps, 1)
        for text, fn in (('새 관계도', self.new_map), ('배경 전환', self.toggle_bg), ('관계도 복제', self.dup_map)):
            b = QPushButton(text); b.clicked.connect(fn); bar.addWidget(b)
        bar.addSpacing(12)
        self.add_char = QComboBox(); bar.addWidget(self.add_char, 1)
        b = QPushButton('인물 배치'); b.setObjectName('Primary'); b.clicked.connect(self.place); bar.addWidget(b)
        bar2 = QHBoxLayout(); lay.addLayout(bar2)
        self.node_style = QComboBox(); [self.node_style.addItem(NODE_STYLE_NAMES[k], k) for k in NODE_STYLES]; bar2.addWidget(QLabel('노드 모양')); bar2.addWidget(self.node_style)
        self.node_size = QComboBox(); [self.node_size.addItem(n, k) for k, n in (('small', '소'), ('medium', '중'), ('large', '대'))]; bar2.addWidget(self.node_size)
        b = QPushButton('선택 노드에 적용'); b.clicked.connect(self.apply_node_style); bar2.addWidget(b)
        for text, fn in (('관계선 추가 (노드 2개 선택)', self.add_edge), ('선택 관계선 편집', self.edit_edge), ('선택 항목 제거', self.remove_selected),
                         ('확대', lambda: self.view.scale(1.15, 1.15)), ('축소', lambda: self.view.scale(1 / 1.15, 1 / 1.15)), ('전체 보기', self.fit), ('이미지로 저장…', self.export)):
            b = QPushButton(text); b.clicked.connect(fn); bar2.addWidget(b)
        bar2.addStretch()
        self.scene = QGraphicsScene(self); self.view = MapView(self.scene); lay.addWidget(self.view, 1)
        self.hint = QLabel('관계는 직접 등록한 것만 표시됩니다. 노드를 관계도에서 제거해도 인물과 원고는 삭제되지 않습니다. Ctrl+휠: 확대/축소')
        self.hint.setObjectName('Muted'); lay.addWidget(self.hint)

    # ---------------------------------------------------------------- data
    def refresh(self):
        w = self.app.work; self.view.pal = palette(self.app.settings.get('theme'), self.app.settings.get('mode'))
        self.maps.blockSignals(True); self.maps.clear()
        if w:
            for m in w.rel_maps(): self.maps.addItem(f"{m['title']} · {m['kind']}", m['id'])
        self.maps.blockSignals(False)
        if self.map_id and w and any(m['id'] == self.map_id for m in w.rel_maps()):
            self.maps.setCurrentIndex(self.maps.findData(self.map_id))
        self.load_map()

    def load_map(self, *_):
        self.scene.clear(); self.nodes = {}; self.edge_items = {}
        w = self.app.work; self.map_id = self.maps.currentData() if w else None
        self.add_char.clear()
        if not w or not self.map_id: return
        m = next(x for x in w.rel_maps() if x['id'] == self.map_id)
        self.view.background = m['data'].get('background', 'dots'); self.view.viewport().update()
        chars = {c['id']: c for c in w.characters(include_deleted=True)}; imgs = w.main_image_map()
        for n in w.nodes(self.map_id):
            c = chars.get(n['cid']); pr = w.profile(n['cid'])
            item = NodeItem(n['cid'], c['name'] + (' (삭제됨)' if c['deleted'] else ''), c['role'], pr['A:한 줄 소개'], n, self.view.pal)
            if n['cid'] in imgs:
                from ui_charimages import source_pixmap
                item.photo = source_pixmap(imgs[n['cid']][1], imgs[n['cid']][0])
            item.setPos(n['x'], n['y']); item.moved.connect(self.node_moved); self.scene.addItem(item); self.nodes[n['cid']] = item
        for e in w.edges(self.map_id):
            if e['a'] in self.nodes and e['b'] in self.nodes:
                it = EdgeItem(e, self.nodes[e['a']], self.nodes[e['b']], self.view.pal); self.scene.addItem(it); self.edge_items[e['id']] = it
        for c in w.characters():
            if c['id'] not in self.nodes: self.add_char.addItem(f"{c['name']} · {c['role']}", c['id'])

    def node_moved(self, cid, x, y):
        self.app.work.move_node(self.map_id, cid, x, y); self.app.changed()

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
        cid = self.add_char.currentData()
        if not cid or not self.map_id: return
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
        d = EdgeDialog(self)
        if d.exec() != QDialog.Accepted: return
        try:
            self.app.work.add_edge(self.map_id, ns[0].cid, ns[1].cid, **d.values())
        except ValueError:
            QMessageBox.warning(self, '관계선 추가', '입력값을 확인해 주세요 (색상은 #RRGGBB 형식).'); return
        self.app.changed(); self.load_map()

    def edit_edge(self):
        es = self.selected(EdgeItem)
        if len(es) != 1: return
        d = EdgeDialog(self, es[0].d)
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

    def render_image(self, include_secret=False, scale=2.0):
        """전체 관계도를 이미지로. 비밀 관계·선택 표시는 기본 제외 (3-7)."""
        sel = self.scene.selectedItems()
        for i in sel: i.setSelected(False)
        hidden = [e for e in self.edge_items.values() if e.d['secret'] and not include_secret]
        for e in hidden: e.setVisible(False)
        try:
            r = self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
            w, h = int(r.width() * scale), int(r.height() * scale)
            if w * h > 64_000_000: raise ValueError('image too large')   # 메모리 사전 확인
            img = QImage(max(1, w), max(1, h), QImage.Format_ARGB32); img.fill(QColor(self.view.pal['bg']))
            p = QPainter(img); p.setRenderHint(QPainter.Antialiasing)
            if self.view.background == 'dots': self.view.drawBackground(p, QRectF(0, 0, w, h))
            self.scene.render(p, QRectF(0, 0, w, h), r); p.end()
            return img
        finally:
            for e in hidden: e.setVisible(True)
            for i in sel: i.setSelected(True)

    def export(self):
        if not self.map_id: return
        path, _ = QFileDialog.getSaveFileName(self, '관계도 이미지 저장', '관계도.png', 'PNG (*.png)')
        if not path: return
        try:
            img = self.render_image()
        except ValueError:
            QMessageBox.warning(self, '이미지 저장', '관계도가 너무 커서 저장할 수 없습니다. 노드를 모아서 다시 시도해 주세요.'); return
        if not img.save(path, 'PNG'):
            QMessageBox.warning(self, '이미지 저장', '선택한 위치에 저장하지 못했습니다.')
        else:
            self.app.toast('관계도 이미지 저장 완료')
