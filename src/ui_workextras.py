"""2-9 작품 편의 화면: 가상 폴더 관리, 작품 비교, 여러 작품 일괄 작업 결과 안내."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap, QIcon, QBrush
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTreeWidget, QTreeWidgetItem, QPushButton, QLabel, QInputDialog, QMessageBox,
                               QDialogButtonBox, QTableWidget, QTableWidgetItem, QHeaderView, QCheckBox, QAbstractItemView, QComboBox)
from workfolders import COLORS
from workcompare import ITEMS, differs

COLOR_NAMES = dict(zip(COLORS, ('색 없음', '파랑', '올리브', '노랑', '모래', '적갈', '보라', '회색')))


def swatch(c):
    pm = QPixmap(12, 12); pm.fill(QColor(c) if c else Qt.transparent); return QIcon(pm)


class FolderDialog(QDialog):
    """폴더 만들기·이름·하위 폴더·색·순서·삭제·구조만 복제. 작품 저장 위치는 바뀌지 않는다."""
    def __init__(self, folders, counts, parent=None):
        super().__init__(parent); self.f = folders; self.counts = counts; self.setWindowTitle('작품 폴더 관리'); self.resize(520, 460)
        v = QVBoxLayout(self)
        v.addWidget(QLabel('폴더는 작품을 묶어 보는 분류입니다. 폴더를 지워도 작품은 지워지지 않고, 실제 저장 위치도 바뀌지 않습니다.'))
        self.tree = QTreeWidget(); self.tree.setHeaderLabels(['폴더', '작품 수']); self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch); v.addWidget(self.tree, 1)
        self.tree.itemExpanded.connect(lambda it: self._exp(it, True)); self.tree.itemCollapsed.connect(lambda it: self._exp(it, False))
        r = QHBoxLayout(); v.addLayout(r)
        for t, fn in (('새 폴더', lambda: self.add(False)), ('하위 폴더', lambda: self.add(True)), ('이름 바꾸기', self.rename), ('색…', self.color),
                      ('▲', lambda: self.move(-1)), ('▼', lambda: self.move(1)), ('구조만 복제', self.copy), ('삭제', self.delete)):
            b = QPushButton(t); b.clicked.connect(fn); r.addWidget(b)
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); v.addWidget(bb)
        self.fill()

    def fill(self, select=None):
        self.tree.blockSignals(True); self.tree.clear(); items = {}
        for f, _d in self.f.folders():
            it = QTreeWidgetItem([f['name'], str(self.counts.get(f['id'], 0))]); it.setData(0, Qt.UserRole, f['id']); it.setIcon(0, swatch(f['color']))
            (items[f['parent']].addChild(it) if f['parent'] in items else self.tree.addTopLevelItem(it)); items[f['id']] = it
        for fid, it in items.items():
            it.setExpanded(fid in self.f.data['expanded'])
            if fid == select: self.tree.setCurrentItem(it)
        self.tree.blockSignals(False)

    def _exp(self, it, on): self.f.set_expanded(it.data(0, Qt.UserRole), on); self._save()

    def _cur(self):
        it = self.tree.currentItem(); return it.data(0, Qt.UserRole) if it else None

    def _save(self):
        try: self.f.save(); return True
        except (OSError, ValueError): QMessageBox.warning(self, '폴더', '폴더 정보를 저장하지 못했습니다. 작품은 그대로입니다.'); return False

    def add(self, sub):
        parent = self._cur() if sub else ''
        if sub and not parent: return
        name, ok = QInputDialog.getText(self, '하위 폴더' if sub else '새 폴더', '폴더 이름')
        if not ok or not name.strip(): return
        try: fid = self.f.add_folder(name, parent)
        except ValueError: QMessageBox.warning(self, '폴더', '이름은 60자까지, 폴더는 200개까지 만들 수 있습니다.'); return
        if parent: self.f.set_expanded(parent, True)
        self._save(); self.fill(fid)

    def rename(self):
        fid = self._cur()
        if not fid: return
        name, ok = QInputDialog.getText(self, '이름 바꾸기', '폴더 이름', text=self.f._get(fid)['name'])
        if ok and name.strip():
            try: self.f.rename_folder(fid, name)
            except ValueError: return
            self._save(); self.fill(fid)

    def color(self):
        fid = self._cur()
        if not fid: return
        names = [COLOR_NAMES[c] for c in COLORS]
        cur = COLOR_NAMES[self.f._get(fid)['color']]
        name, ok = QInputDialog.getItem(self, '폴더 색', '색', names, names.index(cur), False)
        if ok: self.f.set_color(fid, COLORS[names.index(name)]); self._save(); self.fill(fid)

    def move(self, step):
        fid = self._cur()
        if fid: self.f.move_folder(fid, step); self._save(); self.fill(fid)

    def copy(self):
        fid = self._cur()
        if fid: n = self.f.copy_structure(fid); self._save(); self.fill(n)

    def delete(self):
        fid = self._cur()
        if not fid: return
        if QMessageBox.question(self, '폴더 삭제', '폴더만 지웁니다. 안의 작품은 지워지지 않고 "미분류"나 다른 폴더에 그대로 남습니다. 하위 폴더는 한 단계 위로 올라갑니다.',
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
        self.f.delete_folder(fid, confirmed=True); self._save(); self.fill()


class WorkCompareDialog(QDialog):
    """작품 2~4개 비교. 진행률은 기준을 함께 표시."""
    def __init__(self, rows, parent=None):
        super().__init__(parent); self.rows = rows; self.setWindowTitle('작품 비교'); self.resize(860, 560)
        v = QVBoxLayout(self)
        v.addWidget(QLabel('작가가 정한 값과 원고 글자 수만 나란히 보여 줍니다. 진행률은 작품마다 "계산 기준" 줄을 함께 확인하세요.'))
        self.only = QCheckBox('다른 항목만 보기'); self.only.toggled.connect(self.fill); v.addWidget(self.only)
        self.table = QTableWidget(0, len(rows)); self.table.setHorizontalHeaderLabels([r['제목'] for r in rows]); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); v.addWidget(self.table, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); v.addWidget(bb)
        self.fill()

    def shown_items(self):
        return [i for i in ITEMS if not self.only.isChecked() or differs(self.rows, i)]

    def fill(self, *_):
        items = self.shown_items(); self.table.setRowCount(len(items)); self.table.setVerticalHeaderLabels(items)
        for r, i in enumerate(items):
            diff = differs(self.rows, i)
            for c, row in enumerate(self.rows):
                it = QTableWidgetItem(row[i])
                if diff: it.setBackground(QBrush(QColor('#F3E7C2'))); it.setForeground(QBrush(QColor('#3C3B30')))
                self.table.setItem(r, c, it)


def batch_report(parent, title, done, failed, cancelled=0):
    """일괄 작업 결과: 대상 수·변경 수·실패·취소 구분 (2-9)."""
    msg = f'{done + len(failed) + cancelled}개 중 {done}개를 바꿨습니다.'
    if cancelled: msg += f'\n취소해서 {cancelled}개는 손대지 않았습니다(이미 바꾼 것은 그대로).'
    if failed: msg += '\n\n바꾸지 못한 작품 (원고는 그대로):\n' + '\n'.join(f'· {t}: {why}' for t, why in failed[:20])
    QMessageBox.information(parent, title, msg)
