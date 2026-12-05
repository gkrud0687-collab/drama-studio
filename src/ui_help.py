"""오프라인 도움말 창 (2-9, v1.93). 글은 helpdoc 안에만 있고, 링크를 열거나 통신하지 않는다."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QTextBrowser, QDialogButtonBox
from ui_pages import label
import helpdoc


class HelpDialog(QDialog):
    def __init__(self, parent=None, key=None):
        super().__init__(parent); self.setWindowTitle('도움말 (오프라인)'); self.resize(900, 600)
        l = QVBoxLayout(self); row = QHBoxLayout(); l.addLayout(row, 1)
        left = QVBoxLayout(); row.addLayout(left, 1)
        self.q = QLineEdit(); self.q.setPlaceholderText('도움말 검색 (예: 동기화, 충돌, 백업)'); self.q.setClearButtonEnabled(True); self.q.textChanged.connect(self.fill); left.addWidget(self.q)
        self.list = QListWidget(); self.list.currentItemChanged.connect(self.show_topic); left.addWidget(self.list, 1)
        self.empty = label('', 'Muted'); left.addWidget(self.empty)
        self.view = QTextBrowser(); self.view.setOpenLinks(False); self.view.setOpenExternalLinks(False); row.addWidget(self.view, 3)
        l.addWidget(label('이 도움말은 프로그램 안에 들어 있으며 인터넷을 쓰지 않습니다.', 'Muted'))
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); l.addWidget(bb)
        self.fill(); self.select(key)

    def fill(self, *_):
        cur = self.list.currentItem().data(Qt.UserRole) if self.list.currentItem() else None
        self.list.blockSignals(True); self.list.clear()
        found = helpdoc.search(self.q.text())
        for k in found:
            it = QListWidgetItem(helpdoc.topic(k)[0]); it.setData(Qt.UserRole, k); self.list.addItem(it)
        self.list.blockSignals(False)
        self.empty.setText('' if found else '찾는 내용이 없습니다. 다른 낱말로 검색해 보세요.')
        if not found: self.view.clear(); return
        self.select(cur if cur in found else found[0])

    def select(self, key):
        for i in range(self.list.count()):
            if key is None or self.list.item(i).data(Qt.UserRole) == key:
                self.list.setCurrentRow(i); self.show_topic(self.list.item(i)); return

    def show_topic(self, it=None, _prev=None):
        if it is None: return
        self.view.setHtml(helpdoc.html(it.data(Qt.UserRole), self.q.text()))
