"""3-4·12-8 인물 목록 보기: 카드형(기본)·목록형·표형, 대역할 묶기, 역할 색.

모든 보기는 같은 인물 ID와 원본 프로필을 참조한다(복사 없음). 보기 설정(보기 방식·묶기·접힌 묶음·역할 색·표 열)은
기기별로 저장하며, 값은 고정된 키와 색 코드뿐이라 작품 글자가 남지 않는다.
"""
import re
from PySide6.QtCore import Qt, QSize, QRect
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton, QColorDialog, QDialogButtonBox,
                               QTableWidget, QTableWidgetItem, QAbstractItemView, QHeaderView)
from characters import ROLES

DISPLAYS = (('card', '카드형'), ('list', '목록형'), ('table', '표형'))
GROUPINGS = (('role', '대역할'), ('none', '묶지 않음'))
# 12-8 기본 역할색 설계 예시를 6개 대역할에 맞춤. 특수·미정·기타는 원문이 "후속 검토"라 미분류 색을 씀 (사용자 변경 가능).
DEFAULT_COLORS = {'주연': '#9EADC5', '조연': '#B6BC9A', '악역': '#C58F82', '단역': '#C9C5BB', '특수': '#B5ACD0', '미정·기타': '#B8B8B8'}
TABLE_COLS = (('name', '이름'), ('A:표시명', '표시명'), ('role', '역할'), ('A:성별', '성별'), ('A:나이', '나이'), ('C:직업', '직업'),
              ('C:조직', '조직'), ('A:별명', '별명'), ('A:한 줄 소개', '한 줄 소개'), ('D:성격', '성격'),
              ('lines', '대사 수'), ('scenes', '씬 수'), ('favorite', '즐겨찾기'), ('temporary', '정식·임시'))
DEFAULT_TABLE_COLS = ['name', 'A:표시명', 'role', 'A:나이', 'C:직업', 'favorite', 'temporary']
NUMERIC = {'lines', 'scenes'}
_HEX = re.compile(r'^#[0-9A-Fa-f]{6}$')


def valid_colors(d):
    return {k: v for k, v in d.items() if k in ROLES and isinstance(v, str) and _HEX.match(v)}


def role_color(settings, role):
    return QColor(valid_colors(settings.get('role_colors')).get(role) or DEFAULT_COLORS.get(role, '#B8B8B8'))


def with_role_bar(pix, color):
    """대표 이미지 아래에 역할 색 띠(4px). 원본 이미지는 그대로."""
    out = QPixmap(pix.size()); out.fill(Qt.transparent)
    p = QPainter(out); p.drawPixmap(0, 0, pix); p.fillRect(QRect(0, pix.height() - 4, pix.width(), 4), color); p.end()
    return out


def swatch(color, size=12):
    pm = QPixmap(size, size); pm.fill(color); return pm


class RoleColorDialog(QDialog):
    """역할 색 바꾸기 (12-8: 기본 색 제공 + 사용자 변경). 역할 분류 자체는 바꾸지 않음."""
    def __init__(self, settings, parent=None):
        super().__init__(parent); self.setWindowTitle('역할 색'); self.colors = {r: role_color(settings, r).name() for r in ROLES}
        v = QVBoxLayout(self); v.addWidget(QLabel('목록·관계도 등에서 역할을 구분하는 색입니다. 역할 분류는 바뀌지 않습니다.'))
        g = QGridLayout(); v.addLayout(g); self.btns = {}
        for i, r in enumerate(ROLES):
            g.addWidget(QLabel(r), i, 0); b = QPushButton(); b.setFixedWidth(120); b.clicked.connect(lambda _=False, r=r: self.pick(r)); g.addWidget(b, i, 1); self.btns[r] = b
        d = QPushButton('기본 색으로'); d.clicked.connect(self.reset); v.addWidget(d)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.button(QDialogButtonBox.Ok).setText('적용'); bb.button(QDialogButtonBox.Cancel).setText('취소')
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); v.addWidget(bb); self._paint()

    def _paint(self):
        for r, b in self.btns.items():
            b.setText(self.colors[r]); b.setIcon(swatch(QColor(self.colors[r]), 14))

    def pick(self, r):
        c = QColorDialog.getColor(QColor(self.colors[r]), self, f'{r} 색')
        if c.isValid(): self.colors[r] = c.name().upper(); self._paint()

    def reset(self):
        self.colors = dict(DEFAULT_COLORS); self._paint()

    def values(self):
        return {r: c for r, c in self.colors.items() if c.upper() != DEFAULT_COLORS[r].upper()}


class CharTable(QTableWidget):
    """표형 보기. 정렬·열 선택. 선택은 페이지의 목록(정본 선택 상태)과 맞춘다."""
    def __init__(self, page):
        super().__init__(0, 0); self.page = page
        self.setSelectionBehavior(QAbstractItemView.SelectRows); self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers); self.verticalHeader().hide(); self.setSortingEnabled(True)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive); self.horizontalHeader().setStretchLastSection(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)

    def columns(self):
        keys = [k for k in self.page.app.settings.get('char_table_cols') if k in dict(TABLE_COLS)]
        return keys or list(DEFAULT_TABLE_COLS)

    def fill(self, rows, usage, icon_for):
        """rows: [(cid, 이름, 역할, 프로필, 플래그)] 목록에 보이는 순서."""
        w = self.page.app.work; cols = self.columns(); names = dict(TABLE_COLS)
        self.blockSignals(True); self.setSortingEnabled(False); self.clear()
        self.setColumnCount(len(cols)); self.setHorizontalHeaderLabels([names[k] for k in cols]); self.setRowCount(len(rows))
        self.setIconSize(QSize(20, 26))
        for i, (cid, name, role, p, f) in enumerate(rows):
            n, s = usage.get(cid, (0, 0))
            for c, k in enumerate(cols):
                val = {'name': name, 'role': role, 'lines': n, 'scenes': s, 'favorite': '★' if f.get('favorite') else '',
                       'temporary': '임시' if f.get('temporary') else '정식'}.get(k, p.get(k, '') if k in p else '')
                it = QTableWidgetItem()
                if k in NUMERIC: it.setData(Qt.DisplayRole, int(val))
                else: it.setText(str(val))
                if c == 0: it.setData(Qt.UserRole, cid); it.setIcon(icon_for(cid))
                if k == 'role': it.setIcon(swatch(role_color(self.page.app.settings, role)))
                self.setItem(i, c, it)
        self.setSortingEnabled(True); self.resizeColumnsToContents(); self.blockSignals(False)

    def ids(self, selected=True):
        rows = sorted({i.row() for i in self.selectedIndexes()}) if selected else range(self.rowCount())
        return [self.item(r, 0).data(Qt.UserRole) for r in rows if self.item(r, 0)]

    def select_ids(self, ids):
        self.blockSignals(True); self.clearSelection()
        for r in range(self.rowCount()):
            if self.item(r, 0) and self.item(r, 0).data(Qt.UserRole) in ids:
                for c in range(self.columnCount()): self.item(r, c).setSelected(True)
        self.blockSignals(False)
