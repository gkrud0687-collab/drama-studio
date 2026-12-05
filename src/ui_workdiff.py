"""작품 비교 창 (12-14 '충돌 시 양쪽 버전 보존, 문자 차이 비교', v1.91).
두 작품을 골라 씬별로 글자 차이를 나란히 보여 준다. 읽기 전용 — 어느 작품도 바꾸지 않고, 자동 병합·AI 분석 없음.
필요한 문장은 작가가 직접 골라 복사해 옮긴다."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QPushButton, QTreeWidget, QTreeWidgetItem, QHeaderView,
                               QPlainTextEdit, QSplitter, QWidget, QCheckBox, QDialogButtonBox, QMessageBox)
from ui_pages import label
from ui_theme import STATUS
import workdiff


def _fmt(kind):
    f = QTextCharFormat()
    if kind == 'del':
        c = QColor(STATUS['error']); c.setAlpha(80); f.setBackground(c); f.setFontStrikeOut(True)
    elif kind == 'ins':
        c = QColor(STATUS['success']); c.setAlpha(90); f.setBackground(c); f.setFontUnderline(True)
    return f


class WorkDiffDialog(QDialog):
    def __init__(self, app, parent=None, a=None, b=None):
        super().__init__(parent); self.app = app; self.rows = []; self.works = [None, None]
        self.setWindowTitle('작품 비교 (글자 차이)'); self.resize(1200, 720); l = QVBoxLayout(self)
        l.addWidget(label('두 작품을 씬별로 비교합니다. 읽기 전용이라 어느 작품도 바뀌지 않으며, 자동으로 합치지 않습니다. '
                          '필요한 문장은 직접 골라 복사해 옮기세요.', 'Muted'))
        row = QHBoxLayout(); l.addLayout(row)
        self.pick = [QComboBox(), QComboBox()]
        try: items, _ = app.store.listing(); trash, _ = app.store.listing(trash=True); arch, _ = app.store.listing(archived=True)
        except Exception: items, trash, arch = [], [], []
        self.items = items + arch + trash
        for i, c in enumerate(self.pick):
            row.addWidget(label('왼쪽' if i == 0 else '오른쪽', None))
            for it in self.items: c.addItem(it['title'], it['id'])
            row.addWidget(c, 1)
        if a: self._select(0, a)
        if b: self._select(1, b)
        elif len(self.items) > 1 and self.pick[1].currentIndex() == self.pick[0].currentIndex(): self.pick[1].setCurrentIndex(1)
        btn = QPushButton('비교하기'); btn.setObjectName('Primary'); btn.clicked.connect(self.run); row.addWidget(btn)
        self.only = QCheckBox('다른 씬만'); self.only.setChecked(True); self.only.toggled.connect(self.fill); row.addWidget(self.only)
        self.summary = label('', 'Muted'); l.addWidget(self.summary)
        sp = QSplitter(Qt.Vertical); l.addWidget(sp, 1)
        self.tree = QTreeWidget(); self.tree.setHeaderLabels(['회차', '씬', '상태']); self.tree.setRootIsDecorated(False)
        self.tree.header().setSectionResizeMode(1, QHeaderView.Stretch); self.tree.currentItemChanged.connect(self.show_scene); sp.addWidget(self.tree)
        pane = QWidget(); pl = QHBoxLayout(pane); pl.setContentsMargins(0, 0, 0, 0); self.text = []
        for i in range(2):
            col = QVBoxLayout(); pl.addLayout(col)
            t = label('', 'Heading'); col.addWidget(t)
            e = QPlainTextEdit(); e.setReadOnly(True); col.addWidget(e, 1); self.text.append((t, e))
        sp.addWidget(pane); sp.setSizes([220, 480])
        self.legend = label('왼쪽 취소선 = 왼쪽에만 있는 글자 · 오른쪽 밑줄 = 오른쪽에만 있는 글자', 'Muted'); l.addWidget(self.legend)
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); l.addWidget(bb)
        if a and b: self.run()

    def _select(self, i, id):
        j = self.pick[i].findData(id)
        if j >= 0: self.pick[i].setCurrentIndex(j)

    def _close_works(self):
        for w in self.works:
            if w is not None:
                try: w.close()
                except Exception: pass
        self.works = [None, None]

    def done(self, r):
        self._close_works(); super().done(r)

    def run(self):
        ids = [c.currentData() for c in self.pick]
        if not all(ids): self.summary.setText('비교할 작품을 두 개 골라 주세요.'); return False
        if ids[0] == ids[1]: self.summary.setText('서로 다른 두 작품을 골라 주세요.'); return False
        if self.app.work and self.app.work.id in ids and not self.app.flush_all(): self.summary.setText('열린 작품을 먼저 저장하지 못했습니다.'); return False
        self._close_works()
        try:
            self.works = [self.app.store.open(i) for i in ids]
            self.rows = workdiff.compare(*self.works); others = workdiff.other_tables(*self.works)
        except Exception:
            self._close_works(); QMessageBox.warning(self, '작품 비교', '작품을 열 수 없어 비교하지 못했습니다.'); return False
        c = workdiff.counts(self.rows)
        msg = f"바뀐 씬 {c['changed']}개 · 왼쪽에만 {c['only_a']}개 · 오른쪽에만 {c['only_b']}개 · 같은 씬 {c['same']}개"
        if others: msg += '\n원고 외 자료 차이(항목 수, 왼쪽/오른쪽): ' + ', '.join(f'{n} {x}/{y}' for n, x, y in others)
        else: msg += '\n원고 외 자료(인물·관계도·기획 등)는 같습니다.'
        self.summary.setText(msg); self.fill(); return True

    def fill(self, *_):
        self.tree.clear()
        for t, e in self.text: t.setText(''); e.clear()
        for r in self.rows:
            if self.only.isChecked() and r['state'] == 'same': continue
            it = QTreeWidgetItem([r['episode'], r['b_heading'] if r['state'] == 'only_b' else r['a_heading'], workdiff.STATES[r['state']]])
            it.setData(0, Qt.UserRole, r['scene']); self.tree.addTopLevelItem(it)
        if self.tree.topLevelItemCount(): self.tree.setCurrentItem(self.tree.topLevelItem(0))

    def show_scene(self, it, _prev=None):
        for t, e in self.text: t.setText(''); e.clear()
        if not it: return
        r = next((x for x in self.rows if x['scene'] == it.data(0, Qt.UserRole)), None)
        if not r: return
        (ta, ea), (tb, eb) = self.text
        ta.setText(r['a_heading'] or '(왼쪽 작품에 없음)'); tb.setText(r['b_heading'] or '(오른쪽 작품에 없음)')
        ca, cb = QTextCursor(ea.document()), QTextCursor(eb.document())
        for kind, text in workdiff.char_diff(r['a'], r['b']):
            if kind in ('same', 'del'): ca.insertText(text, _fmt(kind))
            if kind in ('same', 'ins'): cb.insertText(text, _fmt(kind))
        ea.moveCursor(QTextCursor.Start); eb.moveCursor(QTextCursor.Start)
