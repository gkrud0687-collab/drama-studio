"""2-6 진행 보드·상태 이력 창. 상태는 작가가 고르거나 끌어 놓을 때만 바뀐다(임의 변경 없음)."""
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QCheckBox, QLineEdit, QListWidget,
                               QListWidgetItem, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QScrollArea, QWidget,
                               QMessageBox, QInputDialog, QMenu, QFrame)
from works import STATES
import progress

SORTS = (('worked', '최근 작업'), ('title', '제목'), ('progress', '진행률'))


class StateColumn(QListWidget):
    """상태 한 칸. 다른 칸으로 끌어 놓으면 dropped(작품 ID, 새 상태)."""
    dropped = Signal(str, str)

    def __init__(self, state):
        super().__init__(); self.state = state
        self.setDragDropMode(QAbstractItemView.DragDrop); self.setDefaultDropAction(Qt.MoveAction); self.setWordWrap(True)
        self.setSpacing(3); self.setMinimumWidth(170)

    def dropEvent(self, e):
        src = e.source()
        if isinstance(src, StateColumn) and src is not self and src.currentItem():
            self.dropped.emit(src.currentItem().data(Qt.UserRole), self.state)
        e.ignore()          # 목록은 상태 저장 뒤 다시 채운다


class ProgressBoard(QDialog):
    """2-6 별도 진행 보드: 상태별 칸·수량, 끌어서 상태 변경, 빈 칸 숨김, 표시 상태 선택, 진행률 표시 선택, 정렬, 더블클릭 열기.
    기존 목록 보기는 그대로 둔다."""
    def __init__(self, home):
        super().__init__(home); self.home = home; self.app = home.app; s = self.app.settings
        self.setWindowTitle('진행 보드'); self.resize(1200, 640)
        lay = QVBoxLayout(self); top = QHBoxLayout(); lay.addLayout(top)
        self.hide_empty = QCheckBox('빈 상태 숨기기'); self.hide_empty.setChecked(s.get('board_hide_empty')); top.addWidget(self.hide_empty)
        self.show_prog = QCheckBox('진행률 표시'); self.show_prog.setChecked(s.get('board_show_progress')); top.addWidget(self.show_prog)
        top.addWidget(QLabel('정렬')); self.sort = QComboBox()
        for k, n in SORTS: self.sort.addItem(n, k)
        self.sort.setCurrentIndex(max(0, self.sort.findData(s.get('board_sort')))); top.addWidget(self.sort)
        self.states_btn = QPushButton('표시할 상태…'); self.states_btn.clicked.connect(self.choose_states); top.addWidget(self.states_btn)
        top.addStretch(); self.total = QLabel(); top.addWidget(self.total)
        for w in (self.hide_empty, self.show_prog): w.toggled.connect(self._save_and_fill)
        self.sort.currentIndexChanged.connect(self._save_and_fill)
        area = QScrollArea(); area.setWidgetResizable(True); lay.addWidget(area, 1)
        inner = QWidget(); self.row = QHBoxLayout(inner); self.row.setAlignment(Qt.AlignLeft); area.setWidget(inner)
        self.cols = {}; self.heads = {}; self.boxes = {}
        for st in STATES:
            box = QFrame(); box.setFixedWidth(240); v = QVBoxLayout(box); v.setContentsMargins(4, 4, 4, 4)
            h = QLabel(); h.setObjectName('Heading'); v.addWidget(h); c = StateColumn(st); v.addWidget(c, 1)
            c.dropped.connect(self.move_work); c.itemDoubleClicked.connect(lambda it: self.open_work(it.data(Qt.UserRole)))
            self.row.addWidget(box); self.cols[st] = c; self.heads[st] = h; self.boxes[st] = box
        lay.addWidget(QLabel('카드를 다른 상태 칸으로 끌어 놓으면 상태가 바뀝니다. 더블클릭하면 작품을 엽니다. 진행률은 상태를 바꾸지 않습니다.'))
        self.fill()

    def _save_and_fill(self, *_):
        s = self.app.settings
        s.set('board_hide_empty', self.hide_empty.isChecked()); s.set('board_show_progress', self.show_prog.isChecked()); s.set('board_sort', self.sort.currentData())
        s.save(); self.fill()

    def rows(self):
        return [r for r in self.home._rows.values()]

    def fill(self):
        rows = self.rows(); hidden = set(self.app.settings.get('board_hidden_states')); key = self.sort.currentData()
        if key == 'title': rows.sort(key=lambda r: r['title'])
        elif key == 'progress': rows.sort(key=lambda r: -1 if r.get('prog', {}).get('percent') is None else r['prog']['percent'], reverse=True)
        else: rows.sort(key=lambda r: r.get('worked') or r.get('modified') or '', reverse=True)
        shown = 0
        for st in STATES:
            c = self.cols[st]; c.clear(); mine = [r for r in rows if r['status'] == st]
            for r in mine:
                text = r['title']
                if self.show_prog.isChecked(): text += f"\n진행률 {progress.fmt_percent(r.get('prog', {}).get('percent'))}"
                it = QListWidgetItem(text); it.setData(Qt.UserRole, r['id']); it.setToolTip(r.get('prog', {}).get('basis', '')); c.addItem(it)
            self.heads[st].setText(f'{st} ({len(mine)})')
            vis = st not in hidden and not (self.hide_empty.isChecked() and not mine)
            self.boxes[st].setVisible(vis); shown += len(mine) if vis else 0
        self.total.setText(f'작품 {len(rows)}개')

    def visible_states(self):
        return [st for st in STATES if not self.boxes[st].isHidden()]

    def choose_states(self):
        m = QMenu(self); hidden = set(self.app.settings.get('board_hidden_states'))
        for st in STATES:
            a = m.addAction(st); a.setCheckable(True); a.setChecked(st not in hidden)
            a.toggled.connect(lambda on, st=st: self.set_state_visible(st, on))
        m.exec(self.states_btn.mapToGlobal(self.states_btn.rect().bottomLeft()))

    def set_state_visible(self, st, on):
        h = [x for x in self.app.settings.get('board_hidden_states') if x != st] + ([] if on else [st])
        self.app.settings.set('board_hidden_states', h); self.app.settings.save(); self.fill()

    def move_work(self, id, state):
        """끌어 놓기 → 상태 변경(자동 저장). 실패하면 원래 상태 유지."""
        r = self.home._rows.get(id)
        if not r or r['status'] == state: return
        try:
            if self.app.work and self.app.work.id == id:
                self.app.work.set_status(state); self.app.changed()
            else: self.app.with_work(id, lambda w: (w.set_status(state), w.save()))
        except Exception:
            QMessageBox.warning(self, '진행 보드', '상태를 바꾸지 못했습니다. 원래 상태를 유지합니다.'); return
        self.home.refresh(); self.fill()

    def open_work(self, id):
        self.accept(); self.home.openWork.emit(id)


class StatusHistoryDialog(QDialog):
    """2-6 상태 이력: 전후 상태·시각·사유·유지 기간, 검색, 이 변경 이전으로 복원, 확인 후 삭제."""
    def __init__(self, parent, work):
        super().__init__(parent); self.work = work; self.changed = False
        self.setWindowTitle('상태 이력'); self.resize(760, 420)
        lay = QVBoxLayout(self)
        self.search = QLineEdit(); self.search.setPlaceholderText('상태·사유 검색'); self.search.textChanged.connect(self.fill); lay.addWidget(self.search)
        self.table = QTableWidget(0, 5); self.table.setHorizontalHeaderLabels(['시각(UTC)', '이전 상태', '바뀐 상태', '유지 기간', '사유'])
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.verticalHeader().setVisible(False); lay.addWidget(self.table, 1)
        h = QHBoxLayout(); lay.addLayout(h)
        for text, fn in (('사유 적기…', self.edit_reason), ('이 변경 이전 상태로 복원', self.restore), ('이력 삭제…', self.delete)):
            b = QPushButton(text); b.clicked.connect(fn); h.addWidget(b)
        h.addStretch(); b = QPushButton('닫기'); b.clicked.connect(self.accept); h.addWidget(b)
        self.fill()

    def fill(self, *_):
        self.rows = progress.status_history(self.work, self.search.text())
        self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            for j, v in enumerate((r['at'][:16].replace('T', ' '), r['before'], r['after'], f"{r['kept']}일", r['reason'])):
                self.table.setItem(i, j, QTableWidgetItem(v))

    def current(self):
        i = self.table.currentRow(); return self.rows[i] if 0 <= i < len(self.rows) else None

    def edit_reason(self):
        r = self.current()
        if not r: return
        text, ok = QInputDialog.getText(self, '사유 적기', f"{r['before']} → {r['after']} 사유 (선택, 비우면 지움)", text=r['reason'])
        if not ok: return
        try: progress.set_reason(self.work, r['id'], text)
        except ValueError: QMessageBox.warning(self, '상태 이력', '사유는 500자까지 적을 수 있습니다.'); return
        self.changed = True; self.fill()

    def restore(self):
        r = self.current()
        if not r: return
        progress.restore_status(self.work, r['id']); self.changed = True; self.fill()

    def delete(self):
        r = self.current()
        if not r: return
        if QMessageBox.question(self, '이력 삭제', f"{r['at'][:16].replace('T', ' ')} {r['before']} → {r['after']} 이력을 삭제할까요?\n현재 상태와 다른 정보는 바뀌지 않습니다.") != QMessageBox.Yes: return
        progress.delete_history(self.work, r['id'], confirmed=True); self.changed = True; self.fill()
