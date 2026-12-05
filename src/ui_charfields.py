"""인물 '내 항목' 탭 (3-2 사용자 정의 항목): 작가가 이름을 정하는 칸을 30개까지. '적용'을 눌러야 저장된다."""
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, QLabel, QHeaderView, QMessageBox)
from ui_flow import FlowLayout


class CharFieldsTab(QWidget):
    def __init__(self, page):
        super().__init__(); self.page = page; v = QVBoxLayout(self)
        n = QLabel('작가가 이름을 정하는 칸입니다(예: 좌우명, 소지품). 인물 하나에 30개까지, 작품 안에만 저장되고 평가·추천은 없습니다. "적용"을 눌러야 저장됩니다.')
        n.setWordWrap(True); n.setObjectName('Muted'); v.addWidget(n)
        self.table = QTableWidget(0, 2); self.table.setHorizontalHeaderLabels(['항목 이름', '내용']); self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive); self.table.horizontalHeader().setStretchLastSection(True); self.table.setColumnWidth(0, 140)
        v.addWidget(self.table, 1)
        row = FlowLayout(); v.addLayout(row)
        self.apply_btn = QPushButton('적용'); self.apply_btn.setObjectName('Primary'); self.apply_btn.clicked.connect(self.apply); row.addWidget(self.apply_btn)
        for text, fn in (('항목 추가', self.add_row), ('항목 빼기', self.remove_row), ('다른 인물이 쓴 항목 불러오기', self.load_names)):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)

    def fill(self):
        w = self.page.app.work; cid = self.page.cid; self.table.setRowCount(0)
        self.setEnabled(bool(w and cid))
        if w and cid:
            for f in w.char_fields(cid): self.add_row(f['name'], f['value'])

    def add_row(self, name='', value=''):
        if self.table.rowCount() >= 30: QMessageBox.information(self, '내 항목', '인물 하나에 항목은 30개까지 넣을 수 있습니다.'); return
        r = self.table.rowCount(); self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(name if isinstance(name, str) else '')); self.table.setItem(r, 1, QTableWidgetItem(value))

    def remove_row(self):
        r = self.table.currentRow()
        if r >= 0: self.table.removeRow(r)

    def load_names(self):
        w = self.page.app.work
        if not (w and self.page.cid): return
        have = {self.table.item(r, 0).text().strip() for r in range(self.table.rowCount()) if self.table.item(r, 0)}
        new = [n for n in w.char_field_names() if n not in have]
        if not new: QMessageBox.information(self, '내 항목', '불러올 새 항목이 없습니다.'); return
        for n in new: self.add_row(n, '')

    def values(self):
        out = []
        for r in range(self.table.rowCount()):
            n = (self.table.item(r, 0).text() if self.table.item(r, 0) else '').strip(); v = self.table.item(r, 1).text() if self.table.item(r, 1) else ''
            if n: out.append({'name': n, 'value': v})
            elif v.strip(): raise ValueError('항목 이름이 빈 칸이 있습니다')
        return out

    def apply(self):
        w = self.page.app.work
        if not (w and self.page.cid): return
        try: w.set_char_fields(self.page.cid, self.values())
        except ValueError as e: QMessageBox.warning(self, '내 항목', f'저장하지 못했습니다. 이름은 40자 이내, 내용은 2000자 이내이고 이름이 비어 있으면 안 됩니다. ({e})'); return
        self.page.app.changed(); self.page.app.toast('내 항목 적용')
