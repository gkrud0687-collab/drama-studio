"""03-9 인물 정보 수정 이력·인물 휴지통 관리·복제 선택 창."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox, QDialogButtonBox, QPushButton,
                               QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QCheckBox, QMessageBox, QInputDialog)
from charlife import TRASH_DAYS


def _local(at):
    return (at or '')[:16].replace('T', ' ') or '기록 없음'


class ProfileHistoryDialog(QDialog):
    """날짜·항목·전후 값 검색, 항목 하나 또는 그 시점 전체로 되돌리기."""
    def __init__(self, parent, w, cid):
        super().__init__(parent); self.w, self.cid = w, cid; self.changed = False
        self.setWindowTitle(f"정보 수정 이력 · {w.profile(cid)['A:이름']}"); self.resize(720, 460); v = QVBoxLayout(self)
        self.q = QLineEdit(); self.q.setPlaceholderText('날짜·항목·값 검색'); self.q.textChanged.connect(self.fill); v.addWidget(self.q)
        self.table = QTableWidget(0, 4); self.table.setHorizontalHeaderLabels(['날짜', '항목', '이전 값', '새 값']); self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch); self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch); v.addWidget(self.table, 1)
        row = QHBoxLayout(); v.addLayout(row)
        b = QPushButton('이 항목만 이전 값으로'); b.clicked.connect(self.restore_field); row.addWidget(b)
        b = QPushButton('이 수정 전 상태로 전체 되돌리기'); b.clicked.connect(self.restore_all); row.addWidget(b); row.addStretch()
        c = QPushButton('닫기'); c.clicked.connect(self.accept); row.addWidget(c)
        v.addWidget(QLabel('되돌려도 인물 ID·이미지·원고 연결은 그대로이고, 되돌린 내용도 이력에 남습니다. 원고 본문은 바뀌지 않습니다.'))
        self.fill()

    def fill(self, *_):
        self.rows = self.w.profile_changes(self.cid, self.q.text()); self.table.setRowCount(len(self.rows))
        for i, e in enumerate(self.rows):
            for j, t in enumerate((_local(e['at']), e['field'], e['old'] or '(빈 값)', e['new'] or '(빈 값)')):
                it = QTableWidgetItem(t); it.setToolTip(t); self.table.setItem(i, j, it)
        self.table.resizeColumnToContents(0)

    def _cur(self):
        r = self.table.currentRow(); return self.rows[r] if 0 <= r < len(self.rows) else None

    def _do(self, fn):
        from characters import Duplicate
        try: fn(False)
        except Duplicate:
            if QMessageBox.question(self, '이름 중복', '되돌리면 다른 인물과 이름이 같아집니다. 그래도 되돌릴까요? (두 인물은 따로 유지됩니다)',
                                    QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
            fn(True)
        self.changed = True; self.fill()

    def restore_field(self):
        e = self._cur()
        if e: self._do(lambda dup: self.w.restore_profile_field(self.cid, e['id'], e['key'], allow_duplicate=dup))

    def restore_all(self):
        e = self._cur()
        if e: self._do(lambda dup: self.w.restore_profile_all(self.cid, e['id'], allow_duplicate=dup))


class CharTrashDialog(QDialog):
    """인물 휴지통: 검색·정렬(지운 날)·보관 기간·개별/일괄 복원·영구 삭제(이름 입력). 자동 영구 삭제 없음."""
    def __init__(self, parent, app):
        super().__init__(parent); self.app = app; self.w = app.work; self.changed = False
        self.setWindowTitle('인물 휴지통'); self.resize(720, 460); v = QVBoxLayout(self)
        row = QHBoxLayout(); v.addLayout(row)
        self.q = QLineEdit(); self.q.setPlaceholderText('이름 검색'); self.q.textChanged.connect(self.fill); row.addWidget(self.q, 1)
        row.addWidget(QLabel('보관 기간'))
        self.days = QComboBox(); [self.days.addItem(f'{d}일' if d else '무기한', d) for d in TRASH_DAYS]
        self.days.setCurrentIndex(max(0, self.days.findData(app.settings.get('char_trash_days')))); self.days.currentIndexChanged.connect(self._days); row.addWidget(self.days)
        self.table = QTableWidget(0, 4); self.table.setHorizontalHeaderLabels(['이름', '역할', '지운 날', '연결된 대사·씬']); self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch); v.addWidget(self.table, 1)
        self.notice = QLabel(); v.addWidget(self.notice)
        row = QHBoxLayout(); v.addLayout(row)
        b = QPushButton('선택 복원'); b.setObjectName('Primary'); b.clicked.connect(self.restore); row.addWidget(b)
        b = QPushButton('영구 삭제…'); b.setObjectName('Danger'); b.clicked.connect(self.purge); row.addWidget(b); row.addStretch()
        c = QPushButton('닫기'); c.clicked.connect(self.accept); row.addWidget(c)
        v.addWidget(QLabel('복원하면 같은 ID로 프로필·이미지·관계·원고 연결이 돌아옵니다. 영구 삭제해도 원고의 화자 글자와 대사는 남고, 인물 연결만 끊깁니다.'))
        self.fill()

    def _days(self, *_):
        st = self.app.settings; st.set('char_trash_days', self.days.currentData()); st.save(); self.fill()

    def fill(self, *_):
        q = self.q.text().strip()
        self.rows = [r for r in self.w.char_trash_rows(self.days.currentData()) if not q or q in r['name']]
        self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            for j, t in enumerate((r['name'] + (' (기간 지남)' if r['expired'] else ''), r['role'], _local(r['at']), f"대사 {r['lines']} · 씬 {r['scenes']}")):
                self.table.setItem(i, j, QTableWidgetItem(t))
        n = sum(r['expired'] for r in self.rows)
        self.notice.setText(f'보관 기간이 지난 인물 {n}명 · 자동으로 지우지 않으니 직접 정리하거나 그대로 두어도 됩니다.' if n else f'휴지통 인물 {len(self.rows)}명')

    def selected(self):
        return [self.rows[i] for i in sorted({ix.row() for ix in self.table.selectedIndexes()}) if i < len(self.rows)]

    def restore(self):
        from characters import Duplicate
        done = 0
        for r in self.selected():
            try: self.w.restore_character(r['cid'])
            except Duplicate:
                if QMessageBox.question(self, '이름 중복', f"'{r['name']}'과(와) 같은 이름의 인물이 있습니다. 따로 복원할까요?",
                                        QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: continue
                self.w.restore_character(r['cid'], allow_duplicate=True)
            done += 1
        if done: self.changed = True; self.app.changed(); self.fill(); self.app.toast(f'인물 {done}명 복원')

    def purge(self):
        sel = self.selected()
        if len(sel) != 1: QMessageBox.information(self, '영구 삭제', '영구 삭제는 한 명씩 합니다. 인물 하나를 고르세요.'); return
        r = sel[0]
        typed, ok = QInputDialog.getText(self, '영구 삭제', f"되돌릴 수 없습니다. 원고 화자 글자와 대사는 남습니다.\n삭제 전에 작품 백업을 따로 만듭니다.\n확인하려면 이름 '{r['name']}'을 그대로 입력하세요.")
        if not ok: return
        if typed != r['name']: QMessageBox.warning(self, '영구 삭제', '이름이 맞지 않아 삭제하지 않았습니다.'); return
        if not self.app.flush_all(ask=False): QMessageBox.warning(self, '영구 삭제', '먼저 저장하지 못해 삭제하지 않았습니다.'); return
        try:
            with self.app.store.write_guard(self.w.id): self.app.store.manual_backup(self.w.id)
        except Exception:
            QMessageBox.warning(self, '영구 삭제', '사전 백업을 만들지 못해 삭제하지 않았습니다.'); return
        n = self.w.purge_character(r['cid'], typed, confirmed=True)
        self.changed = True; self.app.changed(); self.fill(); self.app.toast(f"'{r['name']}' 영구 삭제 · 대사 {n}개는 미연결 화자로 남음")


class DuplicateCharDialog(QDialog):
    """03-9 복제 선택: 기본(프로필·이미지·시기·말투·역할 등)은 항상, 아래 항목은 선택. 관계·원고 연결·통계는 복제하지 않는다."""
    OPTIONS = (('G:대표 대사', '대표 대사'), ('G:상대별 호칭', '상대별 호칭(프로필 칸)'), ('J:작가 메모', '작가 메모'))

    def __init__(self, parent, name):
        super().__init__(parent); self.setWindowTitle('인물 복제'); v = QVBoxLayout(self)
        v.addWidget(QLabel('새 이름')); self.name = QLineEdit(f'{name} - 복제본'); v.addWidget(self.name)
        v.addWidget(QLabel('항상 포함: 기본·상세 프로필, 이미지, 시기별 프로필, 말투, 역할\n함께 복제할 항목:'))
        self.boxes = {}
        for k, t in self.OPTIONS:
            c = QCheckBox(t); v.addWidget(c); self.boxes[k] = c
        v.addWidget(QLabel('복제하지 않음: 고정·즐겨찾기, 관계, 예정 등장, 수정 이력, 실제 등장·원고 대사 연결·통계'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); v.addWidget(bb)

    def values(self):
        return self.name.text().strip(), [k for k, c in self.boxes.items() if c.isChecked()]
