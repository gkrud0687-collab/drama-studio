"""인물 편의 화면 (03-11): 비교 창, 여러 명 등록, 미등록 화자, 템플릿, 개별 백업, 작성 현황 항목, 메모·할 일 탭, 등장 씬 탭."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDialogButtonBox, QTableWidget, QTableWidgetItem, QHeaderView,
                               QAbstractItemView, QListWidget, QListWidgetItem, QPlainTextEdit, QCheckBox, QComboBox, QWidget, QLineEdit, QMessageBox,
                               QTreeWidget, QTreeWidgetItem, QGridLayout, QScrollArea, QProgressBar)
from PySide6.QtGui import QColor, QBrush
from characters import GROUPS, KEYS
from charextras import PART_NAMES, GROUP_NAMES, MAX_COMPARE

DEFAULT_REQUIRED = ['A:역할', 'A:성별', 'A:나이', 'A:한 줄 소개', 'C:직업', 'D:성격', 'G:말투', 'H:목표']
PRIORITY = {1: '높음', 0: '보통', 2: '낮음'}


def wl(text):
    l = QLabel(text); l.setWordWrap(True); return l


def key_label(k):
    g, n = k.split(':', 1)
    return f'{GROUP_NAMES[g]} · {n}'


def _bb(dlg, ok='확인', cancel='취소'):
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText(ok); bb.button(QDialogButtonBox.Cancel).setText(cancel)
    bb.accepted.connect(dlg.accept); bb.rejected.connect(dlg.reject); return bb


class KeyPicker(QWidget):
    """프로필 항목 고르기 (묶음별 체크)."""
    def __init__(self, selected=(), parent=None):
        super().__init__(parent); v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget(); self.tree.setHeaderHidden(True); v.addWidget(self.tree)
        sel = set(selected)
        for g, s in GROUPS.items():
            top = QTreeWidgetItem([GROUP_NAMES[g]]); top.setFlags(top.flags() | Qt.ItemIsAutoTristate | Qt.ItemIsUserCheckable); self.tree.addTopLevelItem(top)
            for n in s.split('|'):
                k = f'{g}:{n}'
                if k == 'A:이름': continue
                it = QTreeWidgetItem([n]); it.setData(0, Qt.UserRole, k); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(0, Qt.Checked if k in sel else Qt.Unchecked); top.addChild(it)
            top.setExpanded(any(f'{g}:{n}' in sel for n in s.split('|')))

    def keys(self):
        out = []
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            out += [top.child(j).data(0, Qt.UserRole) for j in range(top.childCount()) if top.child(j).checkState(0) == Qt.Checked]
        return out


class CompareDialog(QDialog):
    """인물 비교: 기본 2명, 최대 4명. 값과 '같음/다름/비어 있음'만 — 평가하지 않음."""
    def __init__(self, work, cids, keys, parent=None):
        super().__init__(parent); self.w = work; self.setWindowTitle('인물 비교'); self.resize(980, 640); v = QVBoxLayout(self)
        v.addWidget(QLabel('선택한 항목의 값을 나란히 보여 주고 같은지 다른지만 표시합니다. 인물의 의미·매력·비슷한 정도는 평가하지 않습니다.'))
        top = QHBoxLayout(); v.addLayout(top)
        self.pick = []
        names = [(c['id'], c['name']) for c in work.characters()]
        for i in range(MAX_COMPARE):
            cb = QComboBox(); cb.addItem('(비교 안 함)' if i >= 2 else '(선택)', None)
            for cid, n in names: cb.addItem(n, cid)
            if i < len(cids): cb.setCurrentIndex(max(0, cb.findData(cids[i])))
            cb.currentIndexChanged.connect(self.fill); top.addWidget(cb); self.pick.append(cb)
        self.only_diff = QCheckBox('다른 항목만'); self.only_diff.toggled.connect(self.fill); top.addWidget(self.only_diff)
        self.keys = list(keys)
        b = QPushButton('비교 항목…'); b.clicked.connect(self.choose_keys); top.addWidget(b)
        self.t = QTableWidget(); self.t.setEditTriggers(QAbstractItemView.NoEditTriggers); self.t.verticalHeader().hide(); v.addWidget(self.t, 1)
        self.msg = QLabel(''); v.addWidget(self.msg)
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); v.addWidget(bb)
        self.fill()

    def choose_keys(self):
        d = QDialog(self); d.setWindowTitle('비교 항목'); d.resize(360, 520); l = QVBoxLayout(d); kp = KeyPicker(self.keys); l.addWidget(kp); l.addWidget(_bb(d))
        if d.exec() == QDialog.Accepted and kp.keys(): self.keys = kp.keys(); self.fill()

    def selected(self):
        return list(dict.fromkeys(c.currentData() for c in self.pick if c.currentData()))

    def fill(self, *_):
        cids = self.selected(); self.t.clear(); self.t.setRowCount(0)
        if len(cids) < 2: self.msg.setText('두 명 이상 골라 주세요.'); self.t.setColumnCount(0); return
        rows = self.w.compare_characters(cids, self.keys)
        if self.only_diff.isChecked(): rows = [r for r in rows if r[2] == '다름']
        names = [self.w.profile(c)['A:이름'] for c in cids]
        self.t.setColumnCount(len(cids) + 2); self.t.setHorizontalHeaderLabels(['항목'] + names + ['비교'])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for k, vals, state in rows:
            i = self.t.rowCount(); self.t.insertRow(i)
            self.t.setItem(i, 0, QTableWidgetItem(key_label(k)))
            for j, val in enumerate(vals): self.t.setItem(i, j + 1, QTableWidgetItem(val or '—'))
            it = QTableWidgetItem(state)
            if state == '다름': it.setForeground(QBrush(QColor('#9A6B2E')))
            self.t.setItem(i, len(cids) + 1, it)
        same = sum(r[2] == '같음' for r in rows); diff = sum(r[2] == '다름' for r in rows)
        self.msg.setText(f'같음 {same}개 · 다름 {diff}개 · 비어 있음 {len(rows) - same - diff}개 (표시 {len(rows)}개 항목)')


class BulkAddDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent); self.setWindowTitle('여러 명 한 번에 등록'); self.resize(420, 420); v = QVBoxLayout(self)
        v.addWidget(QLabel('한 줄에 한 명씩 이름을 적어 주세요. 이미 있는 이름은 건너뜁니다\n(동명이인은 "인물 추가"에서 한 명씩 확인 후 등록).'))
        self.text = QPlainTextEdit(); v.addWidget(self.text, 1)
        self.temp = QCheckBox('임시 인물로 등록 (나중에 정리할 인물)'); v.addWidget(self.temp)
        v.addWidget(_bb(self, '등록'))

    def names(self): return [n for n in self.text.toPlainText().splitlines() if n.strip()][:200]


class UnregisteredDialog(QDialog):
    """원고에 이름만 적힌 화자(인물 미등록). 등록하면 인물만 새로 만들고 원고 본문은 바꾸지 않는다."""
    def __init__(self, work, parent=None):
        super().__init__(parent); self.w = work; self.setWindowTitle('미등록 화자'); self.resize(520, 420); v = QVBoxLayout(self)
        v.addWidget(QLabel('원고에서 인물로 등록되지 않은 채 이름만 적힌 화자입니다.\n등록해도 기존 원고 글자는 바뀌지 않습니다.'))
        self.list = QListWidget(); self.list.setSelectionMode(QAbstractItemView.ExtendedSelection); v.addWidget(self.list, 1)
        for name, n, scenes in work.unregistered_speakers():
            it = QListWidgetItem(f'{name}   ·  대사 {n}개 · 씬 {len(scenes)}개'); it.setData(Qt.UserRole, name); self.list.addItem(it)
        if not self.list.count(): self.list.addItem('미등록 화자가 없습니다.'); self.list.item(0).setFlags(Qt.NoItemFlags)
        v.addWidget(_bb(self, '선택한 이름을 인물로 등록'))

    def names(self): return [it.data(Qt.UserRole) for it in self.list.selectedItems() if it.data(Qt.UserRole)]


class BackupDialog(QDialog):
    """개별 백업 내보내기: 묶음 선택."""
    def __init__(self, name, parent=None):
        super().__init__(parent); self.setWindowTitle(f'개별 백업 — {name}'); self.resize(420, 460); v = QVBoxLayout(self)
        v.addWidget(QLabel('넣을 내용을 고르세요. 관계·원고는 다른 자료를 가리키는 참조라서 넣지 않습니다.\n파일은 지금 데이터 폴더 비밀번호로 암호화됩니다.'))
        self.parts = {}
        for k, n in PART_NAMES.items():
            cb = QCheckBox(n); cb.setChecked(True); v.addWidget(cb); self.parts[k] = cb
        v.addWidget(QLabel('프로필 묶음'))
        g = QGridLayout(); v.addLayout(g); self.groups = {}
        for i, (k, n) in enumerate(GROUP_NAMES.items()):
            cb = QCheckBox(n); cb.setChecked(True); g.addWidget(cb, i // 3, i % 3); self.groups[k] = cb
        self.parts['profile'].toggled.connect(lambda on: [c.setEnabled(on) for c in self.groups.values()])
        v.addWidget(wl('시기별 프로필의 회차 범위와 회차·씬·날짜 범위 호칭은 작품마다 달라서 넣지 않습니다(작품 전체 호칭만). 대사 보관은 원고를 가리키므로 넣지 않습니다.'))
        v.addStretch(); v.addWidget(_bb(self, '파일로 저장…'))

    def chosen(self):
        return [k for k, c in self.parts.items() if c.isChecked()], [k for k, c in self.groups.items() if c.isChecked()]


class RestoreDialog(QDialog):
    def __init__(self, doc, parent=None):
        super().__init__(parent); self.setWindowTitle('개별 백업 불러오기'); self.resize(440, 260); v = QVBoxLayout(self)
        inc = ', '.join(PART_NAMES[p] for p in doc.get('parts', []))
        v.addWidget(QLabel(f"인물: {doc.get('name', '')}\n만든 때: {doc.get('at', '')[:16].replace('T', ' ')}\n들어 있는 내용: {inc}\n이미지 {len(doc.get('images', []))}장"))
        self.mode = QComboBox()
        if doc['exists']: self.mode.addItem('이 작품의 같은 인물에 덮어쓰기 (이전 값은 수정 이력에 남음)', 'existing')
        self.mode.addItem('새 인물로 추가 (새 ID)', 'new'); v.addWidget(self.mode)
        v.addWidget(QLabel('원고·관계도는 바뀌지 않습니다. 다른 작품의 원고도 건드리지 않습니다.'))
        v.addWidget(_bb(self, '불러오기'))


class MemoTab(QWidget):
    """중요 메모·할 일 — 작품 공통 자료를 참조만 한다(따로 복사해 저장하지 않음)."""
    def __init__(self, page):
        super().__init__(); self.page = page; v = QVBoxLayout(self)
        v.addWidget(wl('이 인물에 연결된 작품 자료와 할 일입니다. 원본은 작품 기획·메모 화면에 있고, 출력에는 기본으로 넣지 않습니다.'))
        self.mats = QListWidget(); self.mats.setMaximumHeight(150); self.mats.itemDoubleClicked.connect(self.open_material); v.addWidget(self.mats)
        row = QHBoxLayout(); v.addLayout(row)
        self.todo_text = QLineEdit(); self.todo_text.setPlaceholderText('할 일'); row.addWidget(self.todo_text, 1)
        self.due = QLineEdit(); self.due.setPlaceholderText('마감 (예: 2026-12-10)'); self.due.setMaximumWidth(170); self.due.setMinimumWidth(80); row.addWidget(self.due)
        self.prio = QComboBox(); [self.prio.addItem(n, k) for k, n in PRIORITY.items()]; self.prio.setCurrentIndex(1); row.addWidget(self.prio)
        b = QPushButton('추가'); b.clicked.connect(self.add_todo); row.addWidget(b)
        self.todos = QTableWidget(0, 4); self.todos.setHorizontalHeaderLabels(['완료', '할 일', '마감', '우선순위']); self.todos.verticalHeader().hide()
        self.todos.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch); self.todos.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.todos.setSelectionBehavior(QAbstractItemView.SelectRows); self.todos.itemChanged.connect(self._done_changed); v.addWidget(self.todos, 1)
        row = QHBoxLayout(); v.addLayout(row)
        self.show_hidden = QCheckBox('숨긴 할 일 보기'); self.show_hidden.toggled.connect(self.fill); row.addWidget(self.show_hidden)
        b = QPushButton('숨기기/보이기'); b.clicked.connect(self.toggle_hidden); row.addWidget(b)
        b = QPushButton('우선순위 바꾸기'); b.clicked.connect(self.cycle_priority); row.addWidget(b); row.addStretch()

    def _w(self): return self.page.app.work

    def fill(self, *_):
        w = self._w(); cid = self.page.cid; self.mats.clear(); self.todos.blockSignals(True); self.todos.setRowCount(0)
        if w and cid:
            for m in w.backlinks('character', cid):
                it = QListWidgetItem(f"[{m['category']}] {m['title']}"); it.setData(Qt.UserRole, m['id']); self.mats.addItem(it)
            if not self.mats.count(): self.mats.addItem('연결된 자료가 없습니다. 작품 기획에서 자료에 이 인물을 연결하면 여기에 보입니다.')
            rows = [t for t in w.todos(include_hidden=self.show_hidden.isChecked()) if t['link'].get('kind') == 'character' and t['link'].get('id') == cid]
            rows.sort(key=lambda t: (t['done'], {1: 0, 0: 1, 2: 2}[t['priority']], t['due'] or '9999'))
            for t in rows:
                i = self.todos.rowCount(); self.todos.insertRow(i)
                c = QTableWidgetItem(); c.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable); c.setCheckState(Qt.Checked if t['done'] else Qt.Unchecked); c.setData(Qt.UserRole, t['id'])
                self.todos.setItem(i, 0, c)
                self.todos.setItem(i, 1, QTableWidgetItem(t['text'] + ('  (숨김)' if t['hidden'] else '')))
                self.todos.setItem(i, 2, QTableWidgetItem(t['due'])); self.todos.setItem(i, 3, QTableWidgetItem(PRIORITY[t['priority']]))
        self.todos.blockSignals(False)

    def _sel(self):
        r = self.todos.currentRow()
        return self.todos.item(r, 0).data(Qt.UserRole) if r >= 0 and self.todos.item(r, 0) else None

    def add_todo(self):
        w = self._w(); t = self.todo_text.text().strip()
        if not (w and self.page.cid and t): return
        try: w.add_todo(t, due=self.due.text().strip(), link={'kind': 'character', 'id': self.page.cid}, priority=self.prio.currentData())
        except ValueError: QMessageBox.warning(self, '할 일', '할 일을 추가하지 못했습니다. 글자 수를 확인해 주세요.'); return
        self.todo_text.clear(); self.due.clear(); self.page.app.changed(); self.fill()

    def _done_changed(self, it):
        if it.column() != 0: return
        self._w().set_todo(it.data(Qt.UserRole), done=it.checkState() == Qt.Checked); self.page.app.changed(); self.fill()

    def toggle_hidden(self):
        id = self._sel()
        if not id: return
        t = next(t for t in self._w().todos(include_hidden=True) if t['id'] == id)
        self._w().set_todo(id, hidden=not t['hidden']); self.page.app.changed(); self.fill()

    def cycle_priority(self):
        id = self._sel()
        if not id: return
        t = next(t for t in self._w().todos(include_hidden=True) if t['id'] == id)
        self._w().set_todo(id, priority={0: 1, 1: 2, 2: 0}[t['priority']]); self.page.app.changed(); self.fill()

    def open_material(self, it):
        if it.data(Qt.UserRole) and hasattr(self.page.app, 'planning'):
            self.page.app.go('planning')
            try: self.page.app.planning.navigate({'kind': 'material', 'id': it.data(Qt.UserRole)})
            except Exception: pass


class ScenesTab(QWidget):
    """원고 이동: 이 인물의 대사가 있는 씬 (두 번 누르면 그 씬을 엽니다)."""
    def __init__(self, page):
        super().__init__(); self.page = page; v = QVBoxLayout(self)
        self.info = wl(''); v.addWidget(self.info)
        self.list = QListWidget(); self.list.itemDoubleClicked.connect(self.go); v.addWidget(self.list, 1)
        b = QPushButton('선택한 씬 열기'); b.clicked.connect(lambda: self.go(self.list.currentItem())); v.addWidget(b, 0, Qt.AlignLeft)

    def fill(self):
        w = self.page.app.work; cid = self.page.cid; self.list.clear()
        if not (w and cid): self.info.setText(''); return
        rows = w.character_scenes(cid)
        for sid, ep, heading, n in rows:
            it = QListWidgetItem(f'{ep} · {heading}   (대사 {n}개)'); it.setData(Qt.UserRole, sid); self.list.addItem(it)
        self.info.setText(f'대사가 있는 씬 {len(rows)}개' if rows else '아직 이 인물의 대사가 없습니다.')

    def go(self, it):
        if it and it.data(Qt.UserRole): self.page.app.open_scene(it.data(Qt.UserRole)); self.page.app.go('write')


class CompletionTab(QWidget):
    """작성 현황: 작가가 고른 항목의 입력 여부만."""
    def __init__(self, page):
        super().__init__(); self.page = page; v = QVBoxLayout(self)
        self.bar = QProgressBar(); self.bar.setFormat('%v / %m 항목 입력'); v.addWidget(self.bar)
        self.list = QListWidget(); self.list.itemDoubleClicked.connect(self.jump); v.addWidget(self.list, 1)
        row = QHBoxLayout(); v.addLayout(row)
        b = QPushButton('확인할 항목 고르기…'); b.clicked.connect(self.choose); row.addWidget(b); row.addStretch()
        v.addWidget(wl('입력 여부만 셉니다. 내용의 좋고 나쁨은 판단하지 않습니다. 빈 항목을 두 번 누르면 그 칸으로 갑니다.'))

    def keys(self):
        k = self.page.app.settings.get('char_required')
        return [x for x in (k or DEFAULT_REQUIRED) if x in KEYS]

    def fill(self):
        w = self.page.app.work; cid = self.page.cid; self.list.clear()
        if not (w and cid): self.bar.setMaximum(1); self.bar.setValue(0); return
        done, total, missing = w.completion(cid, self.keys())
        self.bar.setMaximum(max(1, total)); self.bar.setValue(done)
        for k in missing:
            it = QListWidgetItem('비어 있음 · ' + key_label(k)); it.setData(Qt.UserRole, k); self.list.addItem(it)
        if not missing: self.list.addItem('고른 항목을 모두 입력했습니다.')

    def choose(self):
        d = QDialog(self); d.setWindowTitle('확인할 항목'); d.resize(360, 520); l = QVBoxLayout(d); kp = KeyPicker(self.keys()); l.addWidget(kp); l.addWidget(_bb(d))
        if d.exec() == QDialog.Accepted:
            s = self.page.app.settings; s.set('char_required', kp.keys()); s.save(); self.page.refresh(); self.fill()

    def jump(self, it):
        k = it.data(Qt.UserRole) if it else None
        if k: self.page.focus_field(k)
