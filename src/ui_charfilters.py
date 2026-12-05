"""3-5 저장 필터 대화상자. 저장·적용·이름 바꾸기·복제·삭제·순서·현재 필터로 갱신."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem, QPushButton, QLabel, QInputDialog, QMessageBox
from ui_flow import FlowLayout


class SavedFiltersDialog(QDialog):
    def __init__(self, page):
        super().__init__(page); self.page = page; self.w = page.app.work; self.setWindowTitle('저장 필터'); self.applied = None
        v = QVBoxLayout(self); v.addWidget(QLabel('자주 쓰는 필터 조합을 이 작품 안에 저장합니다. 인물은 바뀌지 않습니다.'))
        self.lst = QListWidget(); v.addWidget(self.lst, 1); row = FlowLayout(); v.addLayout(row)
        for n, f in (('현재 필터 저장…', self.add), ('적용', self.apply), ('이름 바꾸기…', self.rename), ('현재 필터로 갱신', self.update), ('복제', self.dup), ('삭제', self.delete), ('위로', lambda: self.move(-1)), ('아래로', lambda: self.move(1))):
            b = QPushButton(n); b.clicked.connect(lambda _=False, f=f: f()); row.addWidget(b)
        c = QPushButton('닫기'); c.clicked.connect(self.accept); v.addWidget(c); self.fill()

    def fill(self, keep=None):
        self.lst.clear()
        for f in self.w.saved_filters():
            it = QListWidgetItem(f['name']); it.setData(Qt.UserRole, f['id']); self.lst.addItem(it)
            if f['id'] == keep: self.lst.setCurrentItem(it)
        if self.lst.currentRow() < 0 and self.lst.count(): self.lst.setCurrentRow(0)

    def cur(self):
        it = self.lst.currentItem(); return it.data(Qt.UserRole) if it else None

    def _try(self, fn, *a):
        try: return fn(*a)
        except ValueError as e:
            msg = {'duplicate name': '같은 이름이 이미 있습니다.', 'too many': '저장 필터는 30개까지입니다.', 'invalid name': '이름은 한 줄 40자 이내로 적어 주세요.'}.get(str(e), '처리하지 못했습니다.')
            QMessageBox.warning(self, '저장 필터', msg)

    def add(self):
        n, ok = QInputDialog.getText(self, '저장 필터', '필터 이름')
        if ok:
            fid = self._try(self.w.save_filter, n, self.page.filters)
            if fid: self.fill(fid)

    def apply(self):
        fid = self.cur()
        for f in self.w.saved_filters():
            if f['id'] == fid: self.page.filters = dict(f['filters']); self.page.refresh(); self.applied = fid; return

    def rename(self):
        fid = self.cur()
        if not fid: return
        n, ok = QInputDialog.getText(self, '저장 필터', '새 이름')
        if ok and self._try(self.w.rename_filter, fid, n) is None: self.fill(fid)

    def update(self):
        fid = self.cur()
        if fid: self._try(self.w.update_filter, fid, self.page.filters)

    def dup(self):
        fid = self.cur()
        if fid:
            new = self._try(self.w.duplicate_filter, fid)
            if new: self.fill(new)

    def delete(self):
        fid = self.cur()
        if not fid: return
        if QMessageBox.question(self, '저장 필터', '이 저장 필터를 지울까요? (인물은 바뀌지 않습니다)') != QMessageBox.Yes: return
        self.w.delete_filter(fid); self.fill()

    def move(self, d):
        fid = self.cur()
        if fid: self.w.move_filter(fid, d); self.fill(fid)
