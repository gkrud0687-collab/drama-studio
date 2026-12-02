"""찾기·바꾸기 창 (04-2). 미리보기 → 항목별 승인 → 사전 백업 → 적용 → 한 번에 되돌리기."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit, QCheckBox, QComboBox, QPushButton, QLabel,
                               QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QMessageBox)


class FindReplaceDialog(QDialog):
    def __init__(self, app):
        super().__init__(app); self.app = app; self.matches = []; self.last_undo = None
        self.setWindowTitle('찾기·바꾸기'); self.resize(900, 600)
        lay = QVBoxLayout(self); f = QFormLayout(); lay.addLayout(f)
        self.q = QLineEdit(); self.q.returnPressed.connect(self.find); f.addRow('찾을 내용', self.q)
        self.r = QLineEdit(); f.addRow('바꿀 내용', self.r)
        opt = QHBoxLayout()
        self.whole = QCheckBox('정확 일치 (단어 단위)'); self.case = QCheckBox('영문 대소문자 구분')
        self.scope = QComboBox(); [self.scope.addItem(n, k) for k, n in (('scene', '현재 씬'), ('episode', '현재 회차'), ('work', '작품 전체'))]
        self.scope.setCurrentIndex(2 if not app.editor.scene else 0)
        for wd in (self.whole, self.case, QLabel('범위'), self.scope): opt.addWidget(wd)
        opt.addStretch(); f.addRow(opt)
        b = QPushButton('찾기 (미리보기)'); b.setObjectName('Primary'); b.clicked.connect(self.find); f.addRow(b)
        self.info = QLabel('원고 본문만 찾습니다. 인물 이름·씬 제목은 바꾸지 않습니다.'); self.info.setWordWrap(True); lay.addWidget(self.info)
        self.table = QTableWidget(0, 4); self.table.setHorizontalHeaderLabels(['바꾸기', '씬', '앞', '일치 → 뒤'])
        hh = self.table.horizontalHeader(); hh.setSectionResizeMode(QHeaderView.ResizeToContents); hh.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.cellDoubleClicked.connect(self.goto); lay.addWidget(self.table, 1)
        row = QHBoxLayout(); lay.addLayout(row)
        for text, fn in (('모두 선택', lambda: self.check_all(True)), ('모두 해제', lambda: self.check_all(False))):
            x = QPushButton(text); x.clicked.connect(fn); row.addWidget(x)
        row.addStretch()
        self.apply_btn = QPushButton('선택 항목 바꾸기'); self.apply_btn.setObjectName('Primary'); self.apply_btn.clicked.connect(self.apply); row.addWidget(self.apply_btn)
        self.undo_btn = QPushButton('방금 바꾸기 되돌리기'); self.undo_btn.setEnabled(False); self.undo_btn.clicked.connect(self.undo); row.addWidget(self.undo_btn)
        close = QPushButton('닫기'); close.clicked.connect(self.accept); row.addWidget(close)

    def _ctx(self):
        w = self.app.work; sc = self.app.editor.scene; ep = None
        if sc: ep = w.db.execute('SELECT episode_id FROM scene WHERE id=?', (sc,)).fetchone()[0]
        return {'scene': sc, 'episode': ep}

    def find(self):
        w = self.app.work
        if not w or not self.q.text(): return
        if not self.app.editor_flush():
            QMessageBox.warning(self, '찾기', '한글 입력이 아직 조합 중입니다. 입력을 마친 뒤 다시 시도해 주세요.'); return
        scope = self.scope.currentData(); ctx = self._ctx()
        if scope != 'work' and not ctx['scene']:
            QMessageBox.information(self, '찾기', '현재 씬이 없습니다. 범위를 작품 전체로 바꿔 주세요.'); return
        try:
            self.matches = w.find_text(self.q.text(), scope, whole_word=self.whole.isChecked(), case=self.case.isChecked(), **ctx)
        except ValueError:
            QMessageBox.warning(self, '찾기', '찾을 내용을 확인해 주세요 (500자 이하).'); return
        self.table.setRowCount(0)
        for m in self.matches:
            r = self.table.rowCount(); self.table.insertRow(r)
            c = QTableWidgetItem(); c.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled); c.setCheckState(Qt.Checked); self.table.setItem(r, 0, c)
            for i, t in enumerate((m['heading'], '…' + m['before'].replace('\n', ' '), f"[{m['match']}] → [{self.r.text()}] " + m['after'].replace('\n', ' ') + '…'), 1):
                self.table.setItem(r, i, QTableWidgetItem(t))
        self.info.setText(f"{len(self.matches)}곳 찾음{' (최대 5,000곳까지만 표시)' if len(self.matches) >= 5000 else ''}. 바꿀 항목만 체크하세요. 더블 클릭하면 그 씬으로 이동합니다.")

    def check_all(self, on):
        for r in range(self.table.rowCount()): self.table.item(r, 0).setCheckState(Qt.Checked if on else Qt.Unchecked)

    def chosen(self):
        return [self.matches[r] for r in range(self.table.rowCount()) if self.table.item(r, 0).checkState() == Qt.Checked]

    def goto(self, r, _c):
        self.app.open_scene(self.matches[r]['scene'])

    def apply(self):
        w = self.app.work; ms = self.chosen()
        if not w or not ms: return
        if QMessageBox.question(self, '바꾸기 확인', f"선택한 {len(ms)}곳을 '{self.r.text()}'(으)로 바꿉니다.\n바꾸기 전에 지금 상태를 저장하고 수동 백업을 만듭니다.",
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
        if not self.app.flush_all():
            QMessageBox.warning(self, '바꾸기', '저장하지 못해 바꾸기를 하지 않았습니다. 원고는 그대로입니다.'); return
        try:
            with self.app.store.write_guard(w.id): backup = self.app.store.manual_backup(w.id)   # 사전 백업
        except Exception:
            QMessageBox.warning(self, '바꾸기', '사전 백업을 만들지 못해 바꾸기를 하지 않았습니다. 원고는 그대로입니다.'); return
        try:
            self.last_undo = w.replace_matches(ms, self.r.text())
        except ValueError:
            QMessageBox.warning(self, '바꾸기', '미리보기 뒤에 원고가 달라져 바꾸지 않았습니다. 다시 찾아 주세요.'); return
        self.after_change(); self.undo_btn.setEnabled(True)
        self.info.setText(f"{len(ms)}곳을 바꿨습니다 (블록 {len(self.last_undo)}개). 사전 백업: 백업·동기화 화면의 수동 백업 목록에 있습니다.")
        self.table.setRowCount(0); self.matches = []

    def undo(self):
        if not self.last_undo: return
        try:
            self.app.work.undo_replace(self.last_undo)
        except ValueError:
            QMessageBox.warning(self, '되돌리기', '바꾼 뒤 다시 편집된 부분이 있어 자동으로 되돌리지 않았습니다. 사전 백업에서 복원할 수 있습니다.'); return
        self.last_undo = None; self.undo_btn.setEnabled(False); self.after_change(); self.info.setText('방금 바꾸기를 되돌렸습니다.')

    def after_change(self):
        ed = self.app.editor; sc = ed.scene
        ed.scene = None; ed.load_scene(sc)   # 편집기 버퍼를 DB 정본으로 다시 읽음 (덮어쓰기 방지)
        self.app.changed()
