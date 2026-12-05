"""집필 기록·목표·통계 화면 (12-13: D 혼합형 기본 + A 전문 통계·B 다이어리·C 캘린더) 및 그래프 위젯.
모든 숫자는 작품 파일 안의 기록으로 로컬 계산한다. 축하 팝업·애니메이션 없음, 완료 도장만 (제공 에셋 stamp_*)."""
from ui_flow import FlowLayout
from datetime import date, timedelta
from PySide6.QtCore import Qt, QRectF, QPointF, Signal, QSize, QDate, QLocale
from PySide6.QtGui import QColor, QPen, QPainter, QFont, QPixmap, QPainterPath, QBrush
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QComboBox, QPushButton, QCheckBox, QStackedWidget, QScrollArea,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QSpinBox, QDateEdit, QDialog, QFormLayout, QLineEdit, QDialogButtonBox,
                               QMessageBox, QToolTip, QFrame, QAbstractItemView, QCalendarWidget)
from records import GOAL_KINDS, GOAL_STYLES, UNITS, today
from ui_theme import palette, asset_path, STATUS

KIND_NAMES = {'daily': '하루 분량', 'total': '누적 분량', 'episodes': '완료 회차 수', 'check': '체크리스트'}
STYLE_NAMES = {'ring': '원형', 'bar': '가로형', 'check': '체크리스트', 'grass': '잔디형'}
UNIT_NAMES = {'chars': '공백 포함', 'nonspace': '공백 제외'}
CARDS = (('today', '오늘 집필량'), ('goals', '집필 목표'), ('week', '이번 주 집필 기록'), ('total', '누적 분량'), ('episodes', '회차 진행률'),
         ('memo', '메모'), ('todo', '할 일'))
WEEKDAYS = '월화수목금토일'


def _pal(app): return palette(app.settings.get('theme'), app.settings.get('mode'))


def _mix(a, b, r):
    a, b = QColor(a), QColor(b)
    return QColor(round(a.red() * (1 - r) + b.red() * r), round(a.green() * (1 - r) + b.green() * r), round(a.blue() * (1 - r) + b.blue() * r))


def stamp_pixmap(kind='daily', size=40):
    p = asset_path(f'stamp_{kind}')
    pm = QPixmap(str(p)) if p else QPixmap()
    return pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation) if not pm.isNull() else pm


def card(title):
    f = QFrame(); f.setObjectName('Panel'); v = QVBoxLayout(f); v.setContentsMargins(14, 12, 14, 12)
    h = QLabel(title); h.setObjectName('Heading'); v.addWidget(h)
    return f, v


def amount_text(v):
    if v is None: return '기록 없음'
    return f'{v:+,}자' if v < 0 else f'{v:,}자'


# ---------------------------------------------------------------------- charts
class Chart(QWidget):
    """bar(일별 막대) · line(누적 선) · hbar(작품별 가로 막대) · grass(잔디형). 마우스를 올리면 상세 정보 (12-13 (25))."""
    clicked = Signal(str)

    def __init__(self, kind, pal, height=180):
        super().__init__(); self.kind = kind; self.pal = pal; self.items = []; self.hits = []; self.empty_text = '표시할 기록이 없습니다.'
        self.setMinimumHeight(height); self.setMouseTracking(True)

    def set_items(self, items):
        """items: [(key, label, value|None, tip, flags)] flags: set of 'rest','future','stamp'."""
        self.items = items; self.update()

    def paintEvent(self, _e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); self.hits = []
        r = QRectF(self.rect()).adjusted(8, 8, -8, -22); prim = QColor(self.pal['primary']); text = QColor(self.pal['text'])
        muted = _mix(self.pal['surface'], self.pal['text'], .45); grid = _mix(self.pal['surface'], self.pal['text'], .12)
        f = QFont(p.font()); f.setPixelSize(11); p.setFont(f)
        if not self.items:
            p.setPen(muted); p.drawText(r, Qt.AlignCenter, self.empty_text); return
        vals = [i[2] for i in self.items if i[2] is not None]
        if self.kind == 'grass':
            n = len(self.items); cw = min(56.0, r.width() / max(n, 1) - 6); top = r.top()
            hi = max([v for v in vals if v > 0] + [1])
            for i, (key, lab, v, tip, fl) in enumerate(self.items):
                x = r.left() + i * (cw + 6); cell = QRectF(x, top + 18, cw, cw)
                p.setPen(text); p.drawText(QRectF(x, top, cw, 16), Qt.AlignCenter, lab)
                if 'future' in fl: p.setPen(QPen(grid, 1, Qt.DashLine)); p.setBrush(Qt.NoBrush)
                elif 'rest' in fl: p.setPen(QPen(muted, 1)); p.setBrush(_mix(self.pal['surface'], self.pal['secondary'], .5))
                elif v is None or v <= 0: p.setPen(QPen(grid, 1)); p.setBrush(_mix(self.pal['surface'], self.pal['text'], .06))
                else: p.setPen(Qt.NoPen); p.setBrush(_mix(self.pal['surface'], prim, .35 + .65 * min(1, v / hi)))
                p.drawRoundedRect(cell, 6, 6)
                if 'rest' in fl: p.setPen(text); p.drawText(cell, Qt.AlignCenter, '휴식')
                if 'stamp' in fl:
                    pm = stamp_pixmap('daily', int(cw * .7)); p.drawPixmap(int(cell.center().x() - pm.width() / 2), int(cell.center().y() - pm.height() / 2), pm)
                self.hits.append((cell, key, tip))
            return
        if self.kind == 'hbar':
            hi = max(vals + [1]); bh = min(26.0, (r.height() + 14) / max(len(self.items), 1) - 6); lw = min(160.0, r.width() * .35)
            for i, (key, lab, v, tip, fl) in enumerate(self.items):
                y = r.top() + i * (bh + 6); p.setPen(text)
                p.drawText(QRectF(r.left(), y, lw - 6, bh), Qt.AlignVCenter | Qt.AlignRight, p.fontMetrics().elidedText(lab, Qt.ElideRight, int(lw - 6)))
                bar = QRectF(r.left() + lw, y, (r.width() - lw - 70) * (v or 0) / hi, bh); p.setPen(Qt.NoPen); p.setBrush(prim); p.drawRoundedRect(bar, 4, 4)
                p.setPen(text); p.drawText(QRectF(bar.right() + 6, y, 70, bh), Qt.AlignVCenter, f'{v or 0:,}')
                self.hits.append((QRectF(r.left(), y, r.width(), bh), key, tip))
            return
        lo = min(vals + [0]); hi = max(vals + [1]); span = (hi - lo) or 1
        def Y(v): return r.bottom() - (v - lo) / span * r.height()
        p.setPen(QPen(grid, 1)); p.drawLine(QPointF(r.left(), Y(0)), QPointF(r.right(), Y(0)))
        p.setPen(muted); p.drawText(QRectF(r.left(), r.top() - 6, 120, 14), Qt.AlignLeft, f'{hi:,}')
        n = len(self.items); step = r.width() / n
        path = QPainterPath(); started = False
        for i, (key, lab, v, tip, fl) in enumerate(self.items):
            x = r.left() + i * step
            if self.kind == 'bar':
                if 'rest' in fl:
                    p.setPen(QPen(muted, 1, Qt.DotLine)); p.drawLine(QPointF(x + step / 2, r.top()), QPointF(x + step / 2, r.bottom()))
                if v is not None:
                    top, bot = sorted((Y(v), Y(0))); p.setPen(Qt.NoPen)
                    p.setBrush(prim if v >= 0 else _mix(self.pal['surface'], self.pal['text'], .3)); p.drawRect(QRectF(x + step * .15, top, max(1, step * .7), max(1, bot - top)))
            elif v is not None:
                pt = QPointF(x + step / 2, Y(v))
                if started: path.lineTo(pt)
                else: path.moveTo(pt); started = True
            every = max(1, int(-(-n * 44 // max(1, int(r.width())))))   # 글자 겹침 방지: 약 44px마다 한 개
            if i % every == 0:
                p.setPen(muted); p.drawText(QRectF(x - step * (every - 1) / 2, r.bottom() + 4, step * every, 16), Qt.AlignHCenter, lab)
            self.hits.append((QRectF(x, r.top(), step, r.height()), key, tip))
        if self.kind == 'line': p.setPen(QPen(prim, 2.5)); p.setBrush(Qt.NoBrush); p.drawPath(path)

    def mouseMoveEvent(self, e):
        for rect, key, tip in self.hits:
            if rect.contains(e.position()): QToolTip.showText(e.globalPosition().toPoint(), tip, self); return
        QToolTip.hideText()

    def mousePressEvent(self, e):
        for rect, key, tip in self.hits:
            if rect.contains(e.position()): self.clicked.emit(key); return


class GoalView(QWidget):
    """목표 디자인 4종 (원형·가로형·체크리스트·잔디형). 미달성은 중립적으로 '목표까지 N' (12-13 (22))."""
    def __init__(self, pal):
        super().__init__(); self.pal = pal; self.g = None; self.prog = (0, 1, 0.0, False); self.week = []; self.setMinimumHeight(64)

    def set_goal(self, g, prog, week=None, stamp=True):
        self.g, self.prog, self.week, self.stamp = g, prog, week or [], stamp; self.setFixedHeight(112 if g['style'] == 'ring' else 60); self.update()

    def paintEvent(self, _e):
        if not self.g: return
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); g = self.g; v, t, ratio, ok = self.prog
        prim = QColor(self.pal['primary']); text = QColor(self.pal['text']); track = _mix(self.pal['surface'], self.pal['text'], .1)
        unit = '회' if g['kind'] == 'episodes' else '자'
        status = '달성' if ok else (f'목표까지 {t - v:,}{unit}' if g['kind'] != 'check' else '진행 중')
        f = QFont(p.font()); f.setPixelSize(13); f.setBold(True); p.setFont(f); p.setPen(text)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        if g['style'] == 'ring':
            d = min(r.height(), 100.0); ring = QRectF(r.left() + 6, r.top() + 4, d - 8, d - 8)
            p.setPen(QPen(track, 10)); p.drawArc(ring, 0, 360 * 16)
            p.setPen(QPen(prim, 10, Qt.SolidLine, Qt.RoundCap)); p.drawArc(ring, 90 * 16, -int(360 * 16 * ratio))
            p.setPen(text); p.drawText(ring, Qt.AlignCenter, f'{int(ratio * 100)}%')
            tx = QRectF(ring.right() + 14, r.top(), r.width() - d - 14, r.height())
        else:
            tx = QRectF(r.left(), r.top(), r.width(), 22)
        p.drawText(tx, Qt.AlignLeft | Qt.AlignTop, g['title'])
        f.setBold(False); p.setFont(f)
        line = f"{v:,} / {t:,}{unit} · {status}" if g['kind'] != 'check' else status
        if g['style'] == 'ring': p.drawText(tx.adjusted(0, 24, 0, 0), Qt.AlignLeft | Qt.AlignTop, line + f"\n{KIND_NAMES[g['kind']]} · {UNIT_NAMES.get(g['unit'], '')}")
        elif g['style'] == 'bar':
            bar = QRectF(r.left(), r.top() + 26, r.width() * .7, 14); p.setPen(Qt.NoPen); p.setBrush(track); p.drawRoundedRect(bar, 7, 7)
            p.setBrush(prim); p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * ratio, bar.height()), 7, 7)
            p.setPen(text); p.drawText(QRectF(bar.right() + 10, bar.top() - 4, r.width() - bar.width() - 10, 22), Qt.AlignLeft, line)
        elif g['style'] == 'check':
            box = QRectF(r.left(), r.top() + 26, 18, 18); p.setPen(QPen(text, 1.5)); p.setBrush(prim if ok else Qt.NoBrush); p.drawRoundedRect(box, 3, 3)
            if ok: p.setPen(QPen(QColor('#3C3B30'), 2)); p.drawPolyline([QPointF(box.left() + 4, box.center().y()), QPointF(box.left() + 8, box.bottom() - 4), QPointF(box.right() - 3, box.top() + 4)])
            p.setPen(text); p.drawText(QRectF(box.right() + 8, box.top() - 2, r.width(), 22), Qt.AlignLeft, line)
        else:   # grass: 이번 주 하루 목표 달성 칸, 다른 종류는 진행 칸 10개
            cells = [(WEEKDAYS[i], (a or 0) >= t and not fu, re, fu) for i, (k, a, re, fu) in enumerate(self.week)] if g['kind'] == 'daily' and self.week else \
                    [('', i < round(ratio * 10), False, False) for i in range(10)]
            for i, (lab, on, re, fu) in enumerate(cells):
                c = QRectF(r.left() + i * 24, r.top() + 26, 20, 20)
                p.setPen(QPen(track, 1, Qt.DashLine) if fu else Qt.NoPen); p.setBrush(Qt.NoBrush if fu else (prim if on else (_mix(self.pal['surface'], self.pal['secondary'], .5) if re else track)))
                p.drawRoundedRect(c, 4, 4)
                if lab: p.setPen(text); f.setPixelSize(10); p.setFont(f); p.drawText(c, Qt.AlignCenter, lab); f.setPixelSize(13); p.setFont(f)
            p.setPen(text); p.drawText(QRectF(r.left() + len(cells) * 24 + 8, r.top() + 26, r.width(), 22), Qt.AlignLeft, line)
        if ok and self.stamp:
            pm = stamp_pixmap('daily' if g['kind'] == 'daily' else 'project', 44); p.drawPixmap(int(r.right() - pm.width()), int(r.top()), pm)


class MonthGrid(QWidget):
    """캘린더 (12-13 C안): 날짜별 분량·도장·휴식일. 미래 날짜와 휴식일은 미집필과 구분 (23)."""
    picked = Signal(str)

    def __init__(self, pal):
        super().__init__(); self.pal = pal; self.month = today().replace(day=1); self.days = {}; self.stamps = set(); self.diary = set(); self.cells = []
        self.setMinimumHeight(420); self.setMouseTracking(True)

    def set_data(self, month, days, stamps, diary, show_stamp=True):
        self.month, self.days, self.stamps, self.diary, self.show_stamp = month, days, stamps, diary, show_stamp; self.update()

    def paintEvent(self, _e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); self.cells = []
        r = QRectF(self.rect()).adjusted(4, 4, -4, -4); text = QColor(self.pal['text']); muted = _mix(self.pal['surface'], self.pal['text'], .45)
        grid = _mix(self.pal['surface'], self.pal['text'], .12); prim = QColor(self.pal['primary'])
        cw = r.width() / 7; head = 24; ch = (r.height() - head) / 6
        f = QFont(p.font()); f.setPixelSize(12); p.setFont(f)
        for i, d in enumerate(WEEKDAYS): p.setPen(muted); p.drawText(QRectF(r.left() + i * cw, r.top(), cw, head), Qt.AlignCenter, d)
        first = self.month - timedelta(days=self.month.weekday())
        for i in range(42):
            d = first + timedelta(days=i); k = d.isoformat(); amt, rest, fut = self.days.get(k, (None, False, False))
            c = QRectF(r.left() + (i % 7) * cw + 2, r.top() + head + (i // 7) * ch + 2, cw - 4, ch - 4)
            inmonth = d.month == self.month.month
            p.setPen(QPen(grid, 1, Qt.DashLine if fut else Qt.SolidLine))
            p.setBrush(_mix(self.pal['surface'], self.pal['secondary'], .45) if rest else (_mix(self.pal['surface'], prim, .35) if (amt or 0) > 0 and not fut else QColor(self.pal['surface'])))
            p.drawRoundedRect(c, 6, 6)
            p.setPen(text if inmonth else muted); p.drawText(c.adjusted(6, 4, -6, -4), Qt.AlignLeft | Qt.AlignTop, str(d.day) + (' ·일지' if k in self.diary else ''))
            sub = '휴식' if rest else ('' if fut or amt is None else amount_text(amt))
            p.setPen(text if inmonth else muted); p.drawText(c.adjusted(6, 4, -6, -4), Qt.AlignLeft | Qt.AlignBottom, sub)
            if k in self.stamps and self.show_stamp:
                pm = stamp_pixmap('daily', int(min(c.width(), c.height()) * .5)); p.drawPixmap(int(c.right() - pm.width() - 4), int(c.top() + 4), pm)
            self.cells.append((c, k))

    def mousePressEvent(self, e):
        for c, k in self.cells:
            if c.contains(e.position()): self.picked.emit(k); return


# ---------------------------------------------------------------------- dialogs
class GoalDialog(QDialog):
    def __init__(self, parent, g=None):
        super().__init__(parent); self.setWindowTitle('집필 목표' + (' 수정' if g else ' 추가')); f = QFormLayout(self)
        self.kind = QComboBox(); [self.kind.addItem(KIND_NAMES[k], k) for k in GOAL_KINDS]; f.addRow('종류', self.kind)
        self.title = QLineEdit(); f.addRow('이름', self.title)
        self.target = QSpinBox(); self.target.setRange(1, 100_000_000); self.target.setValue(1000); f.addRow('목표 값 (자 또는 회)', self.target)
        self.unit = QComboBox(); [self.unit.addItem(UNIT_NAMES[u], u) for u in UNITS]; f.addRow('글자 수 기준', self.unit)
        self.style = QComboBox(); [self.style.addItem(STYLE_NAMES[s], s) for s in GOAL_STYLES]; f.addRow('표시 모양', self.style)
        self.end = QLineEdit(); self.end.setPlaceholderText('마감일 (선택, 예: 2027-01-31)'); f.addRow('마감일', self.end)
        f.addRow(QLabel('달성 여부는 작품 파일 안의 분량·회차 상태로만 계산합니다. 집필 시간은 재지 않습니다.'))
        if g:
            self.kind.setCurrentIndex(self.kind.findData(g['kind'])); self.kind.setEnabled(False); self.unit.setCurrentIndex(self.unit.findData(g['unit'])); self.unit.setEnabled(False)
            self.title.setText(g['title']); self.target.setValue(max(1, g['target'])); self.style.setCurrentIndex(self.style.findData(g['style'])); self.end.setText(g['end'])
        self.kind.currentIndexChanged.connect(self._kind); self._kind()
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); f.addRow(bb)

    def _kind(self, *_):
        k = self.kind.currentData(); self.target.setEnabled(k != 'check'); self.unit.setEnabled(k in ('daily', 'total') and self.kind.isEnabled())


# ---------------------------------------------------------------------- page
class RecordsPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.day = today().isoformat(); self.month = today().replace(day=1)
        lay = QVBoxLayout(self)
        top = FlowLayout(); lay.addLayout(top)        # 12-16: 좁은 창에서는 다음 줄로
        t = QLabel('집필 기록'); t.setObjectName('Title'); top.addWidget(t)
        self.view = QComboBox(); [self.view.addItem(n, k) for k, n in (('mixed', '한눈에 보기 (기본)'), ('stats', '전문 통계'), ('diary', '다이어리'), ('calendar', '캘린더'))]
        self.view.setCurrentIndex(max(0, self.view.findData(app.settings.get('records_view')))); self.view.currentIndexChanged.connect(self.view_changed); top.addWidget(self.view)
        self.unit = QComboBox(); [self.unit.addItem(UNIT_NAMES[u], u) for u in UNITS]
        self.unit.setCurrentIndex(max(0, self.unit.findData(app.settings.get('records_unit')))); self.unit.currentIndexChanged.connect(self.unit_changed); top.addWidget(self.unit)
        self.stamp = QCheckBox('완료 도장 표시'); self.stamp.setChecked(app.settings.get('records_stamp')); self.stamp.toggled.connect(self.stamp_changed); top.addWidget(self.stamp)
        b = QPushButton('카드 설정…'); b.clicked.connect(self.card_settings); top.addWidget(b)
        b = QPushButton('집필 보조…'); b.setToolTip('인물별 대사·장소 사용·미등록 인물/장소·예상 러닝타임·북마크'); b.clicked.connect(self.write_aid); top.addWidget(b)
        top.addStretch()
        lay.addWidget(self._muted('집필량은 저장된 원고 분량의 하루 차이로만 계산합니다. 타자 기록·작업 시간 측정·활동 수집은 하지 않습니다.'))
        self.stack = QStackedWidget(); lay.addWidget(self.stack, 1)
        pal = _pal(app)
        # D mixed
        sc = QScrollArea(); sc.setWidgetResizable(True); self.mixed = QWidget(); self.mgrid = QGridLayout(self.mixed); self.mgrid.setSpacing(12); sc.setWidget(self.mixed); self.stack.addWidget(sc)
        self.cards = {}
        f, v = card('오늘 집필량'); self.today_lbl = QLabel(''); self.today_lbl.setObjectName('Title'); self.today_lbl.setStyleSheet('font-size: 40px;'); v.addWidget(self.today_lbl)
        self.today_sub = self._muted(''); v.addWidget(self.today_sub); self.cards['today'] = f
        f, v = card('집필 목표'); self.goal_box = QVBoxLayout(); v.addLayout(self.goal_box)
        r = QHBoxLayout(); v.addLayout(r)
        for text, fn in (('목표 추가', self.add_goal), ('목표 수정', self.edit_goal), ('목표 지우기', self.trash_goal)):
            b = QPushButton(text); b.clicked.connect(fn); r.addWidget(b)
        self.goal_pick = QComboBox(); r.addWidget(self.goal_pick, 1); self.cards['goals'] = f
        f, v = card('이번 주 집필 기록'); self.week_chart = Chart('grass', pal, 90); v.addWidget(self.week_chart); self.week_chart.clicked.connect(self.open_day); self.cards['week'] = f
        f, v = card('누적 분량'); self.total_lbl = QLabel(''); self.total_lbl.setObjectName('Heading'); v.addWidget(self.total_lbl)
        self.total_chart = Chart('line', pal, 120); v.addWidget(self.total_chart); self.cards['total'] = f
        f, v = card('회차 진행률'); self.ep_view = GoalView(pal); v.addWidget(self.ep_view); v.addWidget(self._muted('완료 회차는 회차·씬 화면에서 작가가 "완료"로 지정한 회차입니다.')); self.cards['episodes'] = f
        f, v = card('메모'); self.memo = QLabel(''); self.memo.setWordWrap(True); self.memo.setTextFormat(Qt.PlainText)
        self.memo.setStyleSheet('background: #FBF3CF; color: #3C3B30; border-radius: 6px; padding: 10px;'); v.addWidget(self.memo)
        b = QPushButton('메모·할 일 화면으로'); b.clicked.connect(lambda: self.app.go('notes')); v.addWidget(b); self.cards['memo'] = f
        f, v = card('할 일'); self.todo = QListWidget(); self.todo.setMaximumHeight(180); self.todo.itemChanged.connect(self.todo_toggled); v.addWidget(self.todo); self.cards['todo'] = f
        # A stats
        stw = QWidget(); sv = QVBoxLayout(stw); self.stack.addWidget(stw)
        r = QHBoxLayout(); sv.addLayout(r)
        self.range = QComboBox(); [self.range.addItem(n, d) for n, d in (('최근 7일', 7), ('최근 30일', 30), ('최근 90일', 90), ('최근 1년', 365), ('직접 지정', 0))]
        self.range.setCurrentIndex(max(0, self.range.findData(app.settings.get('records_range')))); self.range.currentIndexChanged.connect(self.range_changed); r.addWidget(self.range)
        self.d1 = QDateEdit(); self.d2 = QDateEdit()
        for d in (self.d1, self.d2): d.setCalendarPopup(True); d.setDisplayFormat('yyyy-MM-dd'); d.dateChanged.connect(self.refresh_stats); r.addWidget(d)
        self.scope = QComboBox(); self.scope.addItem('이 작품', 'work'); self.scope.addItem('전체 작품', 'all'); self.scope.currentIndexChanged.connect(self.refresh_stats); r.addWidget(self.scope); r.addStretch()
        self.sum_lbl = QLabel(''); sv.addWidget(self.sum_lbl)
        sv.addWidget(QLabel('일별 집필량')); self.bar = Chart('bar', pal, 200); sv.addWidget(self.bar)
        sv.addWidget(QLabel('기간별 누적 분량')); self.line = Chart('line', pal, 160); sv.addWidget(self.line)
        sv.addWidget(QLabel('작품별 현재 분량')); self.hbar = Chart('hbar', pal, 140); sv.addWidget(self.hbar)
        # B diary
        dw = QWidget(); dv = QHBoxLayout(dw); self.stack.addWidget(dw)
        self.cal = QCalendarWidget(); self.cal.setGridVisible(True); self.cal.setFirstDayOfWeek(Qt.Monday); self.cal.setLocale(QLocale(QLocale.Korean, QLocale.SouthKorea)); self.cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader); self.cal.clicked.connect(lambda qd: self.open_day(qd.toString('yyyy-MM-dd'))); dv.addWidget(self.cal, 2)
        right = QVBoxLayout(); dv.addLayout(right, 3)
        hr = QHBoxLayout(); right.addLayout(hr)
        self.day_lbl = QLabel(''); self.day_lbl.setObjectName('Heading'); hr.addWidget(self.day_lbl, 1)
        self.day_stamp = QLabel(); hr.addWidget(self.day_stamp)
        self.day_amt = QLabel(''); right.addWidget(self.day_amt)
        self.rest = QCheckBox('휴식일로 표시 (미집필과 구분)'); self.rest.toggled.connect(self.rest_toggled); right.addWidget(self.rest)
        right.addWidget(QLabel('집필 일지 (직접 입력)'))
        self.diary = QPlainTextEdit(); self.diary.setPlaceholderText('오늘 쓴 내용, 막힌 점, 다음에 할 일 등을 직접 적습니다.'); right.addWidget(self.diary, 1)
        mr = QHBoxLayout(); right.addLayout(mr)
        self.minutes = QSpinBox(); self.minutes.setRange(-1, 1440); self.minutes.setSpecialValueText('적지 않음'); self.minutes.setSuffix(' 분'); mr.addWidget(QLabel('작업 시간 (직접 입력, 프로그램이 재지 않음)')); mr.addWidget(self.minutes)
        b = QPushButton('일지 적용'); b.setObjectName('Primary'); b.clicked.connect(self.save_diary); mr.addWidget(b)
        right.addWidget(QLabel('목표·할 일 체크리스트'))
        self.checklist = QListWidget(); self.checklist.setMaximumHeight(160); self.checklist.itemChanged.connect(self.check_toggled); right.addWidget(self.checklist)
        # C calendar
        cw = QWidget(); cv = QVBoxLayout(cw); self.stack.addWidget(cw)
        r = QHBoxLayout(); cv.addLayout(r)
        b = QPushButton('◀ 이전 달'); b.clicked.connect(lambda: self.shift_month(-1)); r.addWidget(b)
        self.month_lbl = QLabel(''); self.month_lbl.setObjectName('Heading'); r.addWidget(self.month_lbl, 1, Qt.AlignCenter)
        b = QPushButton('다음 달 ▶'); b.clicked.connect(lambda: self.shift_month(1)); r.addWidget(b)
        self.grid = MonthGrid(pal); self.grid.picked.connect(self.open_day); cv.addWidget(self.grid, 1)
        cv.addWidget(self._muted('칸을 누르면 그날 일지로 이동합니다. 점선 칸은 아직 오지 않은 날, 색 칸은 휴식일입니다.'))
        self.stack.setCurrentIndex(self.view.currentIndex()); self.range_changed()
        self.layout_cards()

    def _muted(self, t):
        l = QLabel(t); l.setObjectName('Muted'); l.setWordWrap(True); return l

    # -------------------------------------------------------- device settings (27, 28)
    def view_changed(self, *_):
        self.app.settings.set('records_view', self.view.currentData()); self.app.settings.save(); self.stack.setCurrentIndex(self.view.currentIndex()); self.refresh()

    def unit_changed(self, *_):
        self.app.settings.set('records_unit', self.unit.currentData()); self.app.settings.save(); self.refresh()

    def stamp_changed(self, v):
        self.app.settings.set('records_stamp', bool(v)); self.app.settings.save(); self.refresh()

    def range_changed(self, *_):
        n = self.range.currentData(); self.app.settings.set('records_range', n); self.app.settings.save()
        custom = n == 0; self.d1.setEnabled(custom); self.d2.setEnabled(custom)
        if not custom:
            for d in (self.d1, self.d2): d.blockSignals(True)
            t = QDate.currentDate(); self.d2.setDate(t); self.d1.setDate(t.addDays(-(n - 1)))
            for d in (self.d1, self.d2): d.blockSignals(False)
        self.refresh_stats()

    def layout_cards(self):
        """(24) 통계 카드 이동·숨김: 순서와 숨김은 기기 설정에 저장. 숨김은 자료 삭제가 아니다."""
        order = [k for k in self.app.settings.get('records_order') if k in self.cards] + [k for k, _ in CARDS if k not in self.app.settings.get('records_order')]
        hidden = set(self.app.settings.get('records_hidden'))
        for k in self.cards: self.mgrid.removeWidget(self.cards[k]); self.cards[k].setParent(None)
        i = 0
        for k in order:
            if k in hidden: continue
            self.mgrid.addWidget(self.cards[k], i // 2, i % 2); self.cards[k].setParent(self.mixed); self.cards[k].show(); i += 1
        self.mgrid.setRowStretch(i // 2 + 1, 1)

    def write_aid(self, tab=0):
        if not self.app.work: QMessageBox.information(self, '집필 보조', '먼저 작품을 열어 주세요.'); return
        from ui_writeaid import WriteAidDialog
        self.app.editor_flush(); self._aid = WriteAidDialog(self.app, self, tab); self._aid.exec()

    def card_settings(self):
        d = QDialog(self); d.setWindowTitle('한눈에 보기 카드 설정'); l = QVBoxLayout(d)
        lst = QListWidget(); lst.setDragDropMode(QAbstractItemView.InternalMove); l.addWidget(lst)
        names = dict(CARDS); order = [k for k in self.app.settings.get('records_order') if k in names] + [k for k, _ in CARDS if k not in self.app.settings.get('records_order')]
        hidden = set(self.app.settings.get('records_hidden'))
        for k in order:
            it = QListWidgetItem(names[k]); it.setData(Qt.UserRole, k); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Unchecked if k in hidden else Qt.Checked); lst.addItem(it)
        l.addWidget(self._muted('체크를 끄면 카드를 숨깁니다(자료는 지워지지 않음). 끌어서 순서를 바꿉니다.'))
        r = QHBoxLayout(); l.addLayout(r); b = QPushButton('기본 배치로'); r.addWidget(b)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); r.addWidget(bb)
        reset = []
        b.clicked.connect(lambda: (reset.append(1), d.accept()))
        if d.exec() != QDialog.Accepted: return
        if reset: self.app.settings.set('records_order', []); self.app.settings.set('records_hidden', [])
        else:
            items = [lst.item(i) for i in range(lst.count())]
            self.app.settings.set('records_order', [it.data(Qt.UserRole) for it in items])
            self.app.settings.set('records_hidden', [it.data(Qt.UserRole) for it in items if it.checkState() != Qt.Checked])
        self.app.settings.save(); self.layout_cards(); self.refresh()

    # -------------------------------------------------------- refresh
    def refresh(self):
        k = self.view.currentData()
        if k == 'mixed': self.refresh_mixed()
        elif k == 'stats': self.refresh_stats()
        elif k == 'diary': self.open_day(self.day)
        else: self.refresh_calendar()

    def _week_items(self, w, unit):
        st = w.stamps(*[x[0] for x in (w.week()[0], w.week()[-1])]) if self.stamp.isChecked() else set()
        out = []
        for i, (k, a, rest, fut) in enumerate(w.week(unit=unit)):
            fl = {x for x, on in (('rest', rest), ('future', fut), ('stamp', k in st)) if on}
            tip = f"{k} ({WEEKDAYS[i]}) · " + ('휴식일' if rest else '아직 오지 않은 날' if fut else amount_text(a))
            out.append((k, WEEKDAYS[i], a, tip, fl))
        return out

    def refresh_mixed(self):
        w = self.app.work; unit = self.unit.currentData()
        while self.goal_box.count():
            it = self.goal_box.takeAt(0); wd = it.widget()
            if wd: wd.hide(); wd.setParent(None); wd.deleteLater()
        self.goal_pick.clear(); self.todo.blockSignals(True); self.todo.clear()
        if not w:
            self.today_lbl.setText('-'); self.today_sub.setText('작품을 열면 기록이 보입니다.'); self.week_chart.set_items([]); self.total_chart.set_items([])
            self.total_lbl.setText(''); self.memo.setText(''); self.todo.blockSignals(False); return
        pal = _pal(self.app); t = today()
        a = w.today_amount(unit); self.today_lbl.setText(amount_text(a))
        self.today_sub.setText(f"{t.isoformat()} ({WEEKDAYS[t.weekday()]}) · {UNIT_NAMES[unit]} · 마지막 저장 기준")
        week = w.week(unit=unit)
        for g in w.goals():
            gv = GoalView(pal); gv.set_goal(g, w.goal_progress(g), week, self.stamp.isChecked()); self.goal_box.addWidget(gv)
            self.goal_pick.addItem(g['title'], g['id'])
        if not w.goals(): self.goal_box.addWidget(self._muted('아직 목표가 없습니다. "목표 추가"로 직접 정해 보세요.'))
        self.week_chart.set_items(self._week_items(w, unit))
        c = w.work_amount()[0 if unit == 'chars' else 1]; self.total_lbl.setText(f'{c:,}자')
        cum = w.cumulative(t - timedelta(days=29), t, unit)
        self.total_chart.set_items([(k, k[5:], v, f'{k} · 누적 {v:,}자' if v is not None else f'{k} · 기록 없음', set()) for k, v in cum])
        ep = w.episode_progress(); target = ep['target'] or ep['total'] or 1
        self.ep_view.set_goal({'title': f"완료 {ep['done']}회 / {'목표 ' + str(ep['target']) if ep['target'] else '현재 ' + str(ep['total'])}회", 'kind': 'episodes', 'style': 'bar', 'unit': ''},
                              (ep['done'], target, min(1, ep['done'] / target), ep['done'] >= target and target > 0), stamp=False)
        memos = w.materials('자유 메모'); self.memo.setText((memos[0]['title'] + '\n' + memos[0]['body'][:240]) if memos else '메모가 없습니다.')
        for td in w.todos(include_done=False)[:8]:
            it = QListWidgetItem(td['text'] + (f"  · 기한 {td['due']}" if td['due'] else '')); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Unchecked)
            it.setData(Qt.UserRole, td['id']); self.todo.addItem(it)
        if not self.todo.count(): it = QListWidgetItem('남은 할 일이 없습니다.'); it.setFlags(Qt.NoItemFlags); self.todo.addItem(it)
        self.todo.blockSignals(False)

    def refresh_stats(self, *_):
        w = self.app.work; unit = self.unit.currentData()
        a, b = self.d1.date().toPython(), self.d2.date().toPython()
        if b < a: a, b = b, a
        if (b - a).days > 3660: a = b - timedelta(days=3660)
        if self.scope.currentData() == 'all':
            rows, _ = self.app.store.listing(); per = {}
            for r in rows:
                rec = r.get('records') or {}
                for k, v in rec.get('days', {}).items(): per[k] = per.get(k, 0) + v
            days = []; d = a
            while d <= b: k = d.isoformat(); days.append((k, per.get(k), False, d > today())); d += timedelta(days=1)
            cum = []; self.line.empty_text = '전체 작품 누적 분량은 아래 작품별 막대로 봅니다.'; hb = [(r['id'], r['title'], (r.get('records') or {}).get('chars', 0), f"{r['title']} · {(r.get('records') or {}).get('chars', 0):,}자 (공백 포함)", set()) for r in rows]
            note = '전체 작품 (공백 포함 기준, 저장된 작품만)'
        elif w:
            days = w.daily_amounts(a, b, unit); cum = w.cumulative(a, b, unit); self.line.empty_text = '표시할 기록이 없습니다.'; note = f'이 작품 · {UNIT_NAMES[unit]}'
            rows, _ = self.app.store.listing()
            hb = [(r['id'], r['title'], (r.get('records') or {}).get('chars', 0), f"{r['title']} · {(r.get('records') or {}).get('chars', 0):,}자 (공백 포함)", set()) for r in rows]
        else:
            self.bar.set_items([]); self.line.set_items([]); self.hbar.set_items([]); self.sum_lbl.setText('작품을 열거나 "전체 작품"을 고르세요.'); return
        rec = [x[1] for x in days if x[1] is not None]
        self.sum_lbl.setText(f"{a.isoformat()} ~ {b.isoformat()} · {note} · 기록한 날 {len(rec)}일 · 합계 {sum(rec):,}자 · 하루 평균 {round(sum(rec) / len(rec)) if rec else 0:,}자")
        lab = (lambda k: k[8:]) if len(days) <= 31 else (lambda k: k[5:])
        self.bar.set_items([(k, lab(k), v, f"{k} · " + ('휴식일' if re else '아직 오지 않은 날' if fu else amount_text(v)), {x for x, on in (('rest', re), ('future', fu)) if on}) for k, v, re, fu in days])
        self.line.set_items([(k, lab(k), v, f'{k} · 누적 {v:,}자' if v is not None else f'{k} · 기록 없음', set()) for k, v in cum])
        self.hbar.set_items(hb[:12])

    def refresh_calendar(self):
        w = self.app.work; m = self.month; self.month_lbl.setText(f'{m.year}년 {m.month}월')
        if not w: self.grid.set_data(m, {}, set(), set()); return
        first = m - timedelta(days=m.weekday()); last = first + timedelta(days=41)
        days = {k: (a, re, fu) for k, a, re, fu in w.daily_amounts(first, last, self.unit.currentData())}
        self.grid.set_data(m, days, w.stamps(first, last), set(w.diary_days()), self.stamp.isChecked())

    def shift_month(self, d):
        m = self.month.month - 1 + d; self.month = date(self.month.year + m // 12, m % 12 + 1, 1); self.refresh_calendar()

    def open_day(self, key):
        w = self.app.work; self.day = key
        if self.view.currentData() != 'diary': self.view.setCurrentIndex(2); return
        d = date.fromisoformat(key); self.cal.blockSignals(True); self.cal.setSelectedDate(QDate(d.year, d.month, d.day)); self.cal.blockSignals(False)
        self.day_lbl.setText(f'{key} ({WEEKDAYS[d.weekday()]})')
        self.checklist.blockSignals(True); self.checklist.clear()
        if not w: self.day_amt.setText('작품을 열면 일지를 쓸 수 있습니다.'); self.diary.clear(); self.checklist.blockSignals(False); return
        k, a, rest, fut = w.daily_amounts(key, key, self.unit.currentData())[0]
        self.day_amt.setText('아직 오지 않은 날입니다.' if fut else f'이날 집필량: {amount_text(a)}')
        self.rest.blockSignals(True); self.rest.setChecked(rest); self.rest.blockSignals(False)
        st = key in w.stamps(key, key) and self.stamp.isChecked(); self.day_stamp.setPixmap(stamp_pixmap('daily', 56) if st else QPixmap())
        dy = w.diary(key); self.diary.setPlainText(dy['body']); self.minutes.setValue(dy['minutes'] if dy['minutes'] is not None else -1)
        for g in w.goals():
            if g['kind'] != 'check': continue
            it = QListWidgetItem('목표 · ' + g['title']); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Checked if g['done'] else Qt.Unchecked); it.setData(Qt.UserRole, ('goal', g['id'])); self.checklist.addItem(it)
        for td in w.todos():
            it = QListWidgetItem('할 일 · ' + td['text']); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Checked if td['done'] else Qt.Unchecked); it.setData(Qt.UserRole, ('todo', td['id'])); self.checklist.addItem(it)
        self.checklist.blockSignals(False)

    # -------------------------------------------------------- actions
    def save_diary(self):
        w = self.app.work
        if not w: return
        m = self.minutes.value()
        try: w.set_diary(self.day, self.diary.toPlainText(), None if m < 0 else m)
        except ValueError: QMessageBox.warning(self, '집필 일지', '입력값을 확인해 주세요.'); return
        self.app.changed(); self.app.toast('일지 적용')

    def rest_toggled(self, v):
        w = self.app.work
        if w: w.set_rest_day(self.day, v); self.app.changed(); self.open_day(self.day)

    def check_toggled(self, it):
        kind, id = it.data(Qt.UserRole); on = it.checkState() == Qt.Checked
        if kind == 'goal': self.app.work.update_goal(id, done=on)
        else: self.app.work.set_todo(id, done=on)
        self.app.changed()

    def todo_toggled(self, it):
        id = it.data(Qt.UserRole)
        if id: self.app.work.set_todo(id, done=it.checkState() == Qt.Checked); self.app.changed(); self.refresh_mixed()

    def add_goal(self):
        w = self.app.work
        if not w: return
        d = GoalDialog(self)
        if d.exec() != QDialog.Accepted: return
        try: w.add_goal(d.kind.currentData(), d.title.text() or KIND_NAMES[d.kind.currentData()], 0 if d.kind.currentData() == 'check' else d.target.value(),
                        unit=d.unit.currentData(), style=d.style.currentData(), end=d.end.text().strip())
        except ValueError: QMessageBox.warning(self, '집필 목표', '입력값을 확인해 주세요. 마감일은 2027-01-31 형식입니다.'); return
        self.app.changed(); self.refresh()

    def _picked_goal(self):
        id = self.goal_pick.currentData(); return next((g for g in self.app.work.goals() if g['id'] == id), None) if self.app.work and id else None

    def edit_goal(self):
        g = self._picked_goal()
        if not g: return
        d = GoalDialog(self, g)
        if d.exec() != QDialog.Accepted: return
        try: self.app.work.update_goal(g['id'], title=d.title.text() or g['title'], target=0 if g['kind'] == 'check' else d.target.value(), style=d.style.currentData(), end=d.end.text().strip())
        except ValueError: QMessageBox.warning(self, '집필 목표', '입력값을 확인해 주세요.'); return
        self.app.changed(); self.refresh()

    def trash_goal(self):
        g = self._picked_goal()
        if not g: return
        if QMessageBox.question(self, '목표 지우기', f"'{g['title']}' 목표를 지웁니다. 원고와 기록은 바뀌지 않습니다.", QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
        self.app.work.trash_goal(g['id'], confirmed=True); self.app.changed(); self.refresh()
