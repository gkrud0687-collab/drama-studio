"""v1.42 screens. Every screen reads the same canonical IDs from StudioProject.
Screens not implemented yet say so plainly (no fake data, no fake security status)."""
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QTimer, QSize
from PySide6.QtGui import QIcon, QPixmap, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton, QListWidget, QListWidgetItem,
    QTreeWidget, QTreeWidgetItem, QLineEdit, QComboBox, QTabWidget, QFormLayout, QScrollArea, QFrame,
    QMessageBox, QInputDialog, QFileDialog, QPlainTextEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QCheckBox, QSpinBox, QDialog, QDialogButtonBox, QAbstractItemView, QListView)
from core import TYPES
from characters import GROUPS, ROLES, Duplicate
from works import STATES
from ui_theme import asset_path, icon_file, THEME_NAMES, MENUS, ROLE_COLORS, APP_VERSION, ASSETS
from ui_editor import ScriptEditor, KIND_NAMES


def panel(layout_cls=QVBoxLayout):
    w = QFrame(); w.setObjectName('Panel'); lay = layout_cls(w); lay.setContentsMargins(16, 16, 16, 16); lay.setSpacing(8)
    return w, lay


def label(text, name=None, wrap=True):
    l = QLabel(text); l.setWordWrap(wrap)
    if name: l.setObjectName(name)
    return l


def confirm(parent, title, text):
    """12-15: 삭제·영구 삭제·복원은 중앙 확인창."""
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes


class EmptyState(QWidget):
    def __init__(self, asset_id, title, text, mode='light'):
        super().__init__()
        lay = QVBoxLayout(self); lay.addStretch()
        p = asset_path(asset_id, mode)
        if p:
            img = QLabel(); img.setPixmap(QPixmap(str(p)).scaled(220, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation)); img.setAlignment(Qt.AlignCenter); lay.addWidget(img)
        t = label(title, 'Heading'); t.setAlignment(Qt.AlignCenter); lay.addWidget(t)
        m = label(text, 'Muted'); m.setAlignment(Qt.AlignCenter); lay.addWidget(m)
        lay.addStretch()


class NotImplementedPage(QWidget):
    def __init__(self, title, asset_id, detail, mode):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(label(title, 'Title'))
        lay.addWidget(EmptyState(asset_id, '아직 구현되지 않은 화면입니다', detail, mode), 1)


NOT_IMPLEMENTED = {
}


# ======================================================================= home
class HomePage(QWidget):
    openWork = Signal(str)

    def __init__(self, app):
        super().__init__(); self.app = app
        lay = QVBoxLayout(self); lay.setSpacing(12)
        lay.addWidget(label('드라마 집필실', 'Title'))
        lay.addWidget(label('가상 데이터 전용 개발 버전 · 실제 원고 입력 금지 (최종 보안 검증 전)', 'Muted'))
        grid = QGridLayout(); grid.setSpacing(12); lay.addLayout(grid, 1)
        # recent / works list
        w, l = panel(); grid.addWidget(w, 0, 0, 2, 1)
        l.addWidget(label('작품 목록', 'Heading'))
        from ui_worksearch import SearchBar
        self.sb = SearchBar(app, self); self.sb.changed.connect(self.fill); l.addWidget(self.sb)
        self.sb.up.clicked.connect(lambda: self.move_selected(-1)); self.sb.down.clicked.connect(lambda: self.move_selected(1))
        self._index = ([], [])
        self.works = QListWidget(); self.works.model().rowsMoved.connect(lambda *_: self._save_drag_order()); self.works.itemDoubleClicked.connect(lambda it: it.data(Qt.UserRole) and self.openWork.emit(it.data(Qt.UserRole)))
        self.works.currentItemChanged.connect(lambda *_: self.show_detail())
        l.addWidget(self.works, 1)
        row = QHBoxLayout(); l.addLayout(row)
        b = QPushButton('새 작품 만들기'); b.setObjectName('Primary'); b.clicked.connect(self.new_work); row.addWidget(b)
        b = QPushButton('선택 작품 열기'); b.clicked.connect(self.open_selected); row.addWidget(b)
        self.trash_btn = QPushButton('휴지통으로 이동'); self.trash_btn.setObjectName('Danger'); self.trash_btn.clicked.connect(self.trash_selected); row.addWidget(self.trash_btn)
        self.show_trash = QCheckBox('휴지통 보기'); self.show_trash.toggled.connect(self.refresh); row.addWidget(self.show_trash)
        tb = QPushButton('휴지통 관리…'); tb.clicked.connect(lambda: app.open_trash()); row.addWidget(tb)
        self.view_mode = QComboBox(); self.view_mode.addItem('갤러리 보기', 'gallery'); self.view_mode.addItem('목록 보기', 'list')
        self.view_mode.setCurrentIndex(1 if app.settings.get('home_view') == 'list' else 0)
        self.view_mode.currentIndexChanged.connect(self._view_changed); row.addWidget(self.view_mode)
        # status cards
        w, l = panel(); grid.addWidget(w, 0, 1)
        l.addWidget(label('저장 상태', 'Heading'))
        self.save_info = label(''); l.addWidget(self.save_info)
        l.addWidget(label('기기 동기화', 'Heading'))
        l.addWidget(label('꺼짐 · 이 프로그램은 네트워크 통신을 하지 않습니다.\n직접 동기화 기능은 아직 구현되지 않았습니다.'))
        # 12-5 D안 상세 패널 (접기·펼치기)
        w, l = panel(); grid.addWidget(w, 1, 1); self.detail_panel = w
        head = QHBoxLayout(); l.addLayout(head)
        head.addWidget(label('선택 작품 상세', 'Heading'), 1)
        self.fold = QPushButton('접기'); self.fold.clicked.connect(self._toggle_fold); head.addWidget(self.fold)
        self.detail_body = QWidget(); db = QHBoxLayout(self.detail_body); db.setContentsMargins(0, 0, 0, 0); l.addWidget(self.detail_body, 1)
        self.cover_lbl = QLabel(); self.cover_lbl.setFixedSize(120, 180); db.addWidget(self.cover_lbl, 0, Qt.AlignTop)
        col = QVBoxLayout(); db.addLayout(col, 1)
        self.detail_text = label('작품을 선택하세요.'); self.detail_text.setTextFormat(Qt.PlainText); col.addWidget(self.detail_text)
        brow = QHBoxLayout(); col.addLayout(brow)
        self.info_btn = QPushButton('상세 정보·표지 수정'); self.info_btn.clicked.connect(self.edit_info); brow.addWidget(self.info_btn)
        self.fav_btn = QPushButton('즐겨찾기'); self.fav_btn.clicked.connect(self.toggle_favorite); brow.addWidget(self.fav_btn)
        self.status = QComboBox(); self.status.addItems(STATES); self.status.activated.connect(self.change_status); col.addWidget(self.status)
        col.addStretch()
        self.status_panel = grid.itemAtPosition(0, 1).widget()
        # 12-4 A안 + C안 메모·할 일: 오늘의 집필량·목표, 오늘의 메모, 할 일, 이어서 집필
        today = QHBoxLayout(); today.setSpacing(12); lay.addLayout(today)
        self.home_cards = {}
        w, l = panel(); self.home_cards['today'] = w; today.addWidget(w, 1)
        l.addWidget(label('오늘의 집필량 및 목표', 'Heading')); self.today_text = label(''); self.today_text.setTextFormat(Qt.PlainText); l.addWidget(self.today_text)
        r = QHBoxLayout(); l.addLayout(r)
        self.continue_btn = QPushButton('이어서 집필'); self.continue_btn.setObjectName('Primary'); self.continue_btn.clicked.connect(self.continue_writing); r.addWidget(self.continue_btn)
        b = QPushButton('집필 기록'); b.clicked.connect(lambda: self.app.go('records')); r.addWidget(b)
        w, l = panel(); self.home_cards['memo'] = w; today.addWidget(w, 1)
        l.addWidget(label('오늘의 메모', 'Heading'))
        self.memo_text = label(''); self.memo_text.setTextFormat(Qt.PlainText); self.memo_text.setStyleSheet('background: #FBF3CF; color: #3C3B30; border-radius: 6px; padding: 8px;'); l.addWidget(self.memo_text)
        w, l = panel(); self.home_cards['todo'] = w; today.addWidget(w, 1)
        l.addWidget(label('할 일 목록', 'Heading')); self.todo_list = QListWidget(); self.todo_list.setMaximumHeight(120); self.todo_list.itemChanged.connect(self._todo_toggled); l.addWidget(self.todo_list)
        self.home_cards['status'] = self.status_panel; self.home_cards['detail'] = self.detail_panel
        b = QPushButton('시작 화면 카드 표시…'); b.clicked.connect(self.card_settings); lay.addWidget(b, 0, Qt.AlignRight)
        grid.setColumnStretch(0, 3); grid.setColumnStretch(1, 2)
        self._rows = {}; self.apply_hidden(); self._view_changed()

    HOME_CARDS = (('status', '저장 상태·기기 동기화'), ('detail', '선택 작품 상세'), ('today', '오늘의 집필량 및 목표'), ('memo', '오늘의 메모'), ('todo', '할 일 목록'))

    def apply_hidden(self):
        hidden = set(self.app.settings.get('home_hidden'))
        for k, w in self.home_cards.items(): w.setVisible(k not in hidden)

    def card_settings(self):
        """12-4: 카드 개별 표시·숨김 (기기별 저장). 숨김은 자료 삭제가 아니다."""
        from PySide6.QtWidgets import QDialog, QDialogButtonBox
        d = QDialog(self); d.setWindowTitle('시작 화면 카드 표시'); v = QVBoxLayout(d); boxes = {}
        hidden = set(self.app.settings.get('home_hidden'))
        for k, n in self.HOME_CARDS:
            c = QCheckBox(n); c.setChecked(k not in hidden); v.addWidget(c); boxes[k] = c
        v.addWidget(label('숨겨도 자료는 지워지지 않습니다. 저장 오류 안내는 숨김과 상관없이 상태 표시줄에 나옵니다.', 'Muted'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); v.addWidget(bb)
        if d.exec() != QDialog.Accepted: return
        self.app.settings.set('home_hidden', [k for k, c in boxes.items() if not c.isChecked()]); self.app.settings.save(); self.apply_hidden()

    def refresh_today(self):
        w = self.app.work
        self.todo_list.blockSignals(True); self.todo_list.clear()
        if not w:
            self.today_text.setText('작품을 열면 오늘의 집필량과 목표가 보입니다.'); self.memo_text.setText('작품을 열면 메모가 보입니다.')
            self.continue_btn.setEnabled(False); self.todo_list.blockSignals(False); return
        self.continue_btn.setEnabled(True)
        lines = [f"{w.info()['title']} · 오늘 {w.today_amount():,}자 (마지막 저장 기준)"]
        for g in w.goals()[:3]:
            v, t, ratio, ok = w.goal_progress(g)
            lines.append(f"{g['title']}: " + ('달성' if ok else (f'{int(ratio * 100)}% · 목표까지 {t - v:,}' if g['kind'] != 'check' else '진행 중')))
        if len(lines) == 1: lines.append('목표 없음 · 집필 기록 화면에서 정할 수 있습니다.')
        self.today_text.setText('\n'.join(lines))
        memos = w.materials('자유 메모'); self.memo_text.setText((memos[0]['title'] + '\n' + memos[0]['body'][:160]) if memos else '메모가 없습니다.')
        for td in w.todos(include_done=False)[:5]:
            it = QListWidgetItem(td['text']); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Unchecked); it.setData(Qt.UserRole, td['id']); self.todo_list.addItem(it)
        if not self.todo_list.count(): it = QListWidgetItem('남은 할 일이 없습니다.'); it.setFlags(Qt.NoItemFlags); self.todo_list.addItem(it)
        self.todo_list.blockSignals(False)

    def _todo_toggled(self, it):
        id = it.data(Qt.UserRole)
        if id and self.app.work: self.app.work.set_todo(id, done=it.checkState() == Qt.Checked); self.app.changed(); self.refresh_today()

    def continue_writing(self):
        """이어서 집필: 마지막으로 연 씬, 없으면 첫 씬."""
        w = self.app.work
        if not w: return
        sid = self.app.editor.scene or next((s['id'] for e in w.episodes() for s in w.scenes(e['id'])), None)
        if sid: self.app.open_scene(sid)
        else: self.app.go('episodes')

    def _view_changed(self, *_):
        gallery = self.view_mode.currentData() == 'gallery'
        self.works.setViewMode(QListView.IconMode if gallery else QListView.ListMode)
        self.works.setIconSize(QSize(120, 180) if gallery else QSize(32, 48))
        self.works.setResizeMode(QListView.Adjust); self.works.setMovement(QListView.Static); self.works.setWordWrap(True)
        self.works.setGridSize(QSize(150, 240) if gallery else QSize())
        if self.app.settings.get('home_view') != self.view_mode.currentData():
            self.app.settings.set('home_view', self.view_mode.currentData()); self.app.settings.save()
        self.refresh()

    def _toggle_fold(self):
        v = not self.detail_body.isVisible(); self.detail_body.setVisible(v); self.fold.setText('접기' if v else '펼치기')

    def refresh(self):
        trash = self.show_trash.isChecked()
        self.trash_btn.setText('선택 작품 복원' if trash else '휴지통으로 이동'); self.trash_btn.setObjectName('Primary' if trash else 'Danger'); self.trash_btn.setStyle(self.trash_btn.style())
        self._index = self.app.store.search_index(trash=trash)     # 2-4: 휴지통은 따로 검색
        self.sb.index_rows = self._index[0]
        if not trash:
            from worksearch import merge_order
            order = merge_order(self.app.settings.get('work_order'), [r['id'] for r in self._index[0]])
            if order != self.app.settings.get('work_order'): self.app.settings.set('work_order', order); self.app.settings.save()
        self.fill()
        self.save_info.setText(self.app.save_status_text())
        self.refresh_today()

    def fill(self):
        """색인을 다시 열지 않고 검색·필터·정렬만 다시 적용한다 (실시간 검색)."""
        from ui_workinfo import render_cover
        import worksearch as ws
        cur = self.selected()
        self.works.blockSignals(True); self.works.clear(); self._rows = {}
        trash = self.show_trash.isChecked(); gallery = self.view_mode.currentData() == 'gallery'
        rows, errors = self._index
        st = self.sb.state(); res = ws.apply(rows, order=self.app.settings.get('work_order'), **st)
        for r, hit in res:
            self._rows[r['id']] = r
            text = f"{'★ ' if r['favorite'] else ''}{r['title']}" + ('' if gallery else f"   ·  {r['type']}  ·  {r.get('genre') or '장르 미정'}  ·  {r['status']}")
            if hit and hit != ['현재 제목']: text += ('\n' if gallery else '   ') + '[일치: ' + ', '.join(hit) + ']'
            it = QListWidgetItem(QIcon(render_cover({'title': r['title'], 'author': r.get('author', ''), 'cover': r.get('cover')}, r.get('cover_png'), QSize(120, 180))), text)
            it.setData(Qt.UserRole, r['id']); it.setToolTip(f"{r['title']} · {r['type']} · {r['status']}" + (' · 일치: ' + ', '.join(hit) if hit else '')); self.works.addItem(it)
            if r['id'] == cur: self.works.setCurrentItem(it)
        if not rows and trash:
            it = QListWidgetItem('휴지통이 비어 있습니다.'); it.setFlags(Qt.NoItemFlags); self.works.addItem(it)
        elif not rows:
            it = QListWidgetItem('작품이 없습니다. "새 작품 만들기"를 눌러 가상 작품을 만들어 보세요.'); it.setFlags(Qt.NoItemFlags); self.works.addItem(it)
        elif not res:
            it = QListWidgetItem('검색 결과가 없습니다. 검색어를 지우거나 필터를 초기화해 보세요.'); it.setFlags(Qt.NoItemFlags); self.works.addItem(it)
        self.sb.show_result(len(res), len([r for r in rows if not r['archived']]) if not trash else len(rows))
        free = st['sort'] == 'free' and not self.sb.filtering() and not trash and not gallery and bool(res)
        self.works.setDragDropMode(QAbstractItemView.InternalMove if free else QAbstractItemView.NoDragDrop)
        self.works.setSelectionMode(QAbstractItemView.ExtendedSelection if free else QAbstractItemView.SingleSelection)
        self.works.blockSignals(False)
        if errors:
            it = QListWidgetItem(f'열 수 없는 작품 파일 {len(errors)}개 (비밀번호 불일치 또는 손상). 원본은 변경하지 않았습니다.'); it.setFlags(Qt.NoItemFlags); self.works.addItem(it)
        self.show_detail()

    def _visible_ids(self):
        return [self.works.item(i).data(Qt.UserRole) for i in range(self.works.count()) if self.works.item(i).data(Qt.UserRole)]

    def _save_order(self, ids):
        """자유 정렬 자동 저장 (작품 ID만, 기기 설정). 보이지 않는 작품의 자리는 그대로 둔다."""
        order = self.app.settings.get('work_order'); shown = set(ids)
        slots = [i for i, x in enumerate(order) if x in shown]; new = list(order)
        for pos, id in zip(slots, ids): new[pos] = id
        self.app.settings.set('work_order', new); self.app.settings.save()

    def _save_drag_order(self):
        if self.works.dragDropMode() == QAbstractItemView.InternalMove: self._save_order(self._visible_ids())

    def move_selected(self, step):
        """갤러리·목록 공통: 선택 작품을 한 칸 위·아래로 (자유 정렬, 검색·필터 중에는 막힘)."""
        if self.sb.sort.currentData() != 'free' or self.sb.filtering(): return
        ids = self._visible_ids(); sel = [it.data(Qt.UserRole) for it in self.works.selectedItems() if it.data(Qt.UserRole)] or ([self.selected()] if self.selected() else [])
        if not sel: return
        idx = sorted(ids.index(x) for x in sel)
        if (step < 0 and idx[0] == 0) or (step > 0 and idx[-1] == len(ids) - 1): return
        for i in (idx if step < 0 else reversed(idx)): ids[i], ids[i + step] = ids[i + step], ids[i]
        self._save_order(ids); self.fill()
        for i in range(self.works.count()):
            if self.works.item(i).data(Qt.UserRole) in sel: self.works.item(i).setSelected(True)

    def show_detail(self):
        """12-5 표시 항목: 제목·장르·진행 상태·전체 및 현재 회차·최근 수정일·즐겨찾기·작품 소개·등장인물 수. 원고 본문은 보이지 않는다."""
        from ui_workinfo import render_cover
        r = self._rows.get(self.selected())
        for b in (self.info_btn, self.fav_btn, self.status): b.setEnabled(bool(r) and not self.show_trash.isChecked())
        if not r:
            self.detail_text.setText('작품을 선택하세요.'); self.cover_lbl.clear(); return
        self.cover_lbl.setPixmap(render_cover({'title': r['title'], 'author': r.get('author', ''), 'cover': r.get('cover')}, r.get('cover_png'), QSize(120, 180)))
        mod = (r.get('modified') or '')[:16].replace('T', ' ')
        target = r.get('target_episodes'); eps = r.get('episodes', 0)
        self.detail_text.setText('\n'.join([
            r['title'], f"{r['type']} · {r.get('genre') or '장르 미정'}", f"진행 상태: {r['status']}",
            f"회차: 현재 {eps}개 / 전체 목표 {target if target is not None else '미정'}", f"최근 수정(UTC): {mod or '-'}",
            f"즐겨찾기: {'예' if r['favorite'] else '아니요'} · 등장인물 {r.get('characters', 0)}명", '',
            (r.get('introduction') or '작품 소개 없음')[:300]]))
        self.fav_btn.setText('즐겨찾기 해제' if r['favorite'] else '즐겨찾기')
        self.status.setCurrentText(r['status'])

    def _apply(self, fn):
        id = self.selected()
        if not id: return
        if self.app.work and self.app.work.id == id:
            fn(self.app.work); self.app.changed(); self.app.work_label.setText(self.app.work.info()['title'])
        else:
            self.app.with_work(id, lambda w: (fn(w), w.save()))
        self.refresh()

    def toggle_favorite(self):
        r = self._rows.get(self.selected())
        if r: self._apply(lambda w: w.set_favorite(not r['favorite']))

    def change_status(self, *_):
        v = self.status.currentText(); r = self._rows.get(self.selected())
        if r and r['status'] != v: self._apply(lambda w: w.set_status(v))

    def edit_info(self):
        from ui_workinfo import WorkInfoDialog
        id = self.selected()
        if not id: return
        holder = {}
        def run(w):
            d = WorkInfoDialog(self, w); holder['ok'] = d.exec() == QDialog.Accepted
        if self.app.work and self.app.work.id == id:
            run(self.app.work)
            if holder['ok']: self.app.changed(); self.app.work_label.setText(self.app.work.info()['title'])
        else:
            def other(w):
                run(w)
                if holder['ok']: w.save()
            self.app.with_work(id, other)
        self.refresh()

    def selected(self):
        it = self.works.currentItem(); return it.data(Qt.UserRole) if it else None

    def open_selected(self):
        if self.selected(): self.openWork.emit(self.selected())

    def new_work(self):
        d = QDialog(self); d.setWindowTitle('새 작품 만들기'); f = QFormLayout(d)
        title = QLineEdit(); kind = QComboBox(); kind.addItems(TYPES)
        f.addRow('작품 제목', title); f.addRow('대본 유형', kind)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); f.addRow(bb)
        bb.accepted.connect(d.accept); bb.rejected.connect(d.reject)
        if d.exec() != QDialog.Accepted or not title.text().strip(): return
        id = self.app.store.create(title.text().strip(), kind.currentText())
        self.refresh(); self.openWork.emit(id)

    def trash_selected(self):
        id = self.selected()
        if not id: return
        if self.show_trash.isChecked():
            if not confirm(self, '작품 복원', '선택한 작품을 휴지통에서 복원합니다.'): return
            self.app.with_work(id, lambda w: (w.trash(False), w.save())); self.refresh(); return
        if self.app.work and self.app.work.id == id:
            QMessageBox.information(self, '휴지통으로 이동', '지금 열려 있는 작품입니다. 다른 작품을 열거나 프로그램을 다시 시작한 뒤 이동해 주세요.'); return
        if not confirm(self, '휴지통으로 이동', '선택한 작품을 휴지통으로 옮깁니다. 원고는 삭제되지 않으며 복원할 수 있습니다.'): return
        self.app.with_work(id, lambda w: (w.trash(True), w.save()))
        self.refresh()


# ======================================================================= editor
class EditorPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.scene = None
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout(); lay.addLayout(head)
        col = QVBoxLayout(); head.addLayout(col, 1)
        self.title = label('씬을 선택하세요', 'Title'); col.addWidget(self.title)
        col.addWidget(label('전문 편집기 · 모든 보기는 같은 원고를 참조합니다', 'Muted'))
        fr = QPushButton('찾기·바꾸기'); fr.setToolTip('Ctrl+F / Ctrl+H'); fr.clicked.connect(app.find_replace); head.addWidget(fr)
        vb = QPushButton('원고 버전'); vb.setToolTip('이름을 붙여 원고 상태를 저장하고 비교·씬 복원'); vb.clicked.connect(lambda: app.open_versions()); head.addWidget(vb)
        self.focus_btn = QPushButton('집중 모드'); self.focus_btn.setObjectName('Primary'); self.focus_btn.clicked.connect(app.toggle_focus); head.addWidget(self.focus_btn)
        bar = QHBoxLayout(); lay.addLayout(bar)
        self.kind = QComboBox(); self.kind.addItems([KIND_NAMES[k] for k in ('action', 'speaker', 'parenthetical', 'transition', 'other')])
        self.kind.setToolTip('블록 유형 (Ctrl+1 지문 · Ctrl+2 화자 · Ctrl+3 괄호 지문 · Ctrl+4 전환 · Ctrl+5 기타)')
        self.kind.activated.connect(lambda i: self.editor.set_kind(['action', 'speaker', 'parenthetical', 'transition', 'other'][i]))
        bar.addWidget(self.kind)
        self.tool_buttons = []
        for name, tip, fn in (('undo', '실행 취소', lambda: self.editor.undo()), ('redo', '다시 실행', lambda: self.editor.redo()),
                              ('zoom_in', '확대', lambda: self.zoom(1)), ('zoom_out', '축소', lambda: self.zoom(-1))):
            b = QPushButton(); b.setToolTip(tip); b.setAccessibleName(tip); b.setProperty('icon_name', name)
            b.clicked.connect(fn); bar.addWidget(b); self.tool_buttons.append(b)
        bar.addStretch()
        bar.addWidget(label('Enter: 다음 블록 · Shift+Enter: 줄바꿈 · 화자 줄에서 이름 입력 후 Enter', 'Muted', False))
        ph = asset_path('character_placeholder_neutral') or next(iter(sorted((ASSETS / 'character_placeholder').glob('*.png'))), None)
        self.editor = ScriptEditor(candidates=self.candidates, name_of=self.name_of, candidate_icon=lambda c: self.app.char_icon(c['id']))   # 12-7 대표 이미지
        self.editor.committed.connect(self.schedule_sync)
        self.editor.kindChanged.connect(self.kind_changed)
        self.editor.cursorPositionChanged.connect(self.app.update_status)
        lay.addWidget(self.editor, 1)
        self.sync_timer = QTimer(self); self.sync_timer.setSingleShot(True); self.sync_timer.timeout.connect(self.sync_now)
        self.empty = EmptyState('empty_scenes', '씬이 없습니다', '회차·씬 화면에서 회차와 씬을 먼저 만들어 주세요.', app.mode)
        lay.addWidget(self.empty); self.empty.hide()
        self.set_enabled(False)

    def apply_icons(self, mode):
        for b in self.tool_buttons:
            f = icon_file(b.property('icon_name'), mode)
            if f: b.setIcon(QIcon(str(f)))
            else: b.setText(b.toolTip())

    def set_enabled(self, on):
        self.editor.setEnabled(on); self.editor.setVisible(on); self.empty.setVisible(not on)

    def candidates(self, q):
        return self.app.work.speaker_candidates(q, self.scene) if self.app.work and self.scene else []

    def name_of(self, sid):
        return self.app.char_name(sid)

    def kind_changed(self, kind):
        idx = ['action', 'speaker', 'parenthetical', 'transition', 'other']
        k = 'speaker' if kind == 'dialogue' else kind
        if k in idx: self.kind.setCurrentIndex(idx.index(k))
        self.app.update_status()

    def zoom(self, d):
        self.editor.zoomIn(d) if d > 0 else self.editor.zoomOut(-d)
        self.app.zoom = max(50, min(300, self.app.zoom + 10 * d)); self.app.update_status()

    def load_scene(self, scene):
        if not self.flush(): return False
        self.scene = scene
        if not scene:
            self.title.setText('씬을 선택하세요'); self.set_enabled(False); return True
        w = self.app.work
        heading = w.db.execute('SELECT heading FROM scene WHERE id=?', (scene,)).fetchone()[0]
        self.title.setText(heading); self.editor.set_rows(w.blocks(scene)); self.set_enabled(True)
        self.editor.setFocus(); self.app.refresh_reference(); self.app.update_status()
        return True

    def schedule_sync(self):
        if self.scene: self.sync_timer.start(400); self.app.set_save_state('편집 중 · 자동 저장 대기')

    def sync_now(self):
        """Push confirmed editor content into the canonical DB (not yet to disk; the 3-second
        Autosave writes to disk). Composing text is never pushed (13-3)."""
        if not self.scene or not self.app.work: return True
        if self.editor.composing: self.sync_timer.start(400); return False
        try:
            ids = self.app.work.sync_scene(self.scene, self.editor.rows())
            self.editor.apply_ids(ids); self.app.autosave.changed(); self.app.update_status(); self.app.schedule_draft()
            return True
        except Exception as ex:
            self.app.set_save_state('원고 반영 실패 · 입력 내용은 화면에 유지됨', error=True)
            return False

    def flush(self):
        if self.sync_timer.isActive(): self.sync_timer.stop()
        return self.sync_now()


# ======================================================================= characters
class CharactersPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.cid = None; self.fields = {}
        lay = QHBoxLayout(self)
        left = QVBoxLayout(); lay.addLayout(left, 1)
        left.addWidget(label('등장인물', 'Title'))
        self.search = QLineEdit(); self.search.setPlaceholderText('이름·초성 검색'); self.search.textChanged.connect(self.refresh); left.addWidget(self.search)
        from ui_charimages import RATIO_NAMES, THUMB_NAMES
        vrow = QHBoxLayout(); left.addLayout(vrow)
        self.thumb = QComboBox(); [self.thumb.addItem(n, k) for k, n in THUMB_NAMES.items()]; self.thumb.setCurrentIndex(max(0, self.thumb.findData(app.settings.get('char_thumb_size'))))
        self.ratio = QComboBox(); [self.ratio.addItem(n, k) for k, n in RATIO_NAMES.items()]; self.ratio.setCurrentIndex(max(0, self.ratio.findData(app.settings.get('char_image_ratio'))))
        vrow.addWidget(QLabel('크기')); vrow.addWidget(self.thumb); vrow.addWidget(QLabel('비율')); vrow.addWidget(self.ratio)
        self.thumb.currentIndexChanged.connect(self._view_changed); self.ratio.currentIndexChanged.connect(self._view_changed)
        self.list = QListWidget(); self.list.currentItemChanged.connect(self.select); left.addWidget(self.list, 1)
        row = QHBoxLayout(); left.addLayout(row)
        b = QPushButton('인물 추가'); b.setObjectName('Primary'); b.clicked.connect(self.add); row.addWidget(b)
        b = QPushButton('복제'); b.clicked.connect(self.dup); row.addWidget(b)
        self.trash_btn = QPushButton('휴지통으로'); self.trash_btn.setObjectName('Danger'); self.trash_btn.clicked.connect(self.trash); row.addWidget(self.trash_btn)
        self.show_trash = QCheckBox('휴지통 보기'); self.show_trash.toggled.connect(self.refresh); left.addWidget(self.show_trash)
        right = QVBoxLayout(); lay.addLayout(right, 3)
        top = QHBoxLayout(); right.addLayout(top)
        from ui_charimages import ClickLabel, RefImagesPanel
        pcol = QVBoxLayout(); top.addLayout(pcol)
        self.photo = ClickLabel(self.view_photo); self.photo.setFixedSize(120, 160); self.photo.setAlignment(Qt.AlignCenter); pcol.addWidget(self.photo)
        prow = QHBoxLayout(); pcol.addLayout(prow)
        self.photo_btn = QPushButton('대표 이미지…'); self.photo_btn.clicked.connect(self.pick_photo); prow.addWidget(self.photo_btn)
        self.photo_del = QPushButton('지우기'); self.photo_del.clicked.connect(self.delete_photo); prow.addWidget(self.photo_del)
        col = QVBoxLayout(); top.addLayout(col, 1)
        self.name = QLineEdit(); self.name.setPlaceholderText('이름'); col.addWidget(self.name)
        self.role = QComboBox(); self.role.addItems(ROLES); col.addWidget(self.role)
        col.addWidget(label('이미지는 직접 고른 로컬 파일(PNG·JPG·JPEG·WEBP)만 씁니다. 작품 안에 암호화된 사본으로 저장하고 원본 파일은 바꾸지 않습니다. 등록하지 않으면 기본 실루엣을 보여 줍니다.', 'Muted'))
        col.addStretch()
        self.tabs = QTabWidget(); right.addWidget(self.tabs, 1)
        names = {'A': '기본', 'B': '외형', 'C': '사회', 'D': '성격', 'E': '취향·생활', 'F': '관계·과거', 'G': '말투·행동', 'H': '서사', 'I': '이미지', 'J': '메모'}
        for g, s in GROUPS.items():
            page = QWidget(); f = QFormLayout(page)
            for k in s.split('|'):
                key = g + ':' + k
                if key in ('A:이름', 'A:역할'): continue
                e = QLineEdit(); self.fields[key] = e; f.addRow(k, e)
            sc = QScrollArea(); sc.setWidgetResizable(True); sc.setWidget(page); self.tabs.addTab(sc, names[g])
        self.refs = RefImagesPanel(self); self.tabs.addTab(self.refs, '참고 이미지')
        b = QPushButton('변경 적용'); b.setObjectName('Primary'); b.clicked.connect(self.apply); right.addWidget(b)
        self.show_photo()

    # ---------------------------------------------------------- images (3-2, 3-4, 12-8)
    def _view_changed(self, *_):
        s = self.app.settings; s.set('char_thumb_size', self.thumb.currentData()); s.set('char_image_ratio', self.ratio.currentData()); s.save(); self.refresh()

    def show_photo(self):
        from ui_charimages import char_pixmap
        w = self.app.work; png = w.main_image(self.cid) if (w and self.cid) else None
        self.photo.setPixmap(char_pixmap(png, QSize(120, 160), self.app.settings.get('char_image_ratio')))
        self.photo_btn.setText('대표 이미지 바꾸기…' if png else '대표 이미지 등록…'); self.photo_del.setEnabled(bool(png))
        self.photo_btn.setEnabled(bool(w and self.cid))

    def view_photo(self):
        from ui_charimages import ImageViewer
        w = self.app.work
        if w and self.cid: ImageViewer(w.main_image(self.cid), self.name.text(), self).exec()

    def pick_photo(self):
        from ui_charimages import pick_image, MAIN_LONG_SIDE
        w = self.app.work
        if not w or not self.cid: return
        data = pick_image(self, MAIN_LONG_SIDE)
        if not data: return
        try: w.set_main_image(self.cid, data)
        except ValueError: QMessageBox.warning(self, '대표 이미지', '이 작품에 등록할 수 있는 이미지 수(400장)를 넘었습니다.'); return
        self.images_changed(); self.show_photo()

    def delete_photo(self):
        w = self.app.work
        if not w or not self.cid: return
        if not confirm(self, '대표 이미지 지우기', '대표 이미지를 지우고 기본 실루엣을 표시합니다. 원본 파일은 그대로 남습니다.'): return
        w.delete_main_image(self.cid, confirmed=True); self.images_changed(); self.show_photo()

    def images_changed(self):
        self.app.changed(); self.refresh()

    def refresh(self):
        w = self.app.work; self.list.blockSignals(True); self.list.clear()
        if w:
            q = self.search.text().strip()
            ids = {c['id'] for c in w.speaker_candidates(q, None, 10000)} if q else None
            trash = self.show_trash.isChecked()
            self.trash_btn.setText('선택 인물 복원' if trash else '휴지통으로')
            from ui_charimages import char_pixmap, thumb_size, THUMB
            ratio = self.app.settings.get('char_image_ratio'); size = thumb_size(THUMB.get(self.app.settings.get('char_thumb_size'), 64), ratio)
            self.list.setIconSize(size); imgs = w.main_image_map()
            for c in w.characters(include_deleted=True):
                if c['deleted'] != trash: continue
                if ids is not None and c['id'] not in ids and not trash: continue
                it = QListWidgetItem(QIcon(char_pixmap(imgs.get(c['id'], (None, None))[1], size, ratio, imgs.get(c['id'], (None, None))[0])), f"{c['name']}   ·  {c['role']}")
                it.setData(Qt.UserRole, c['id'])
                self.list.addItem(it)
                if c['id'] == self.cid: self.list.setCurrentItem(it)
        self.list.blockSignals(False)

    def select(self, it, _prev=None):
        w = self.app.work
        if not it or not w: self.cid = None; self.show_photo(); self.refs.fill(); return
        self.cid = it.data(Qt.UserRole); p = w.profile(self.cid)
        self.name.setText(p['A:이름']); self.role.setCurrentText(p['A:역할'])
        for k, e in self.fields.items(): e.setText(p.get(k, ''))
        self.show_photo(); self.refs.fill()

    def apply(self):
        w = self.app.work
        if not w or not self.cid: return
        changes = {k: e.text() for k, e in self.fields.items()}; changes['A:이름'] = self.name.text(); changes['A:역할'] = self.role.currentText()
        try:
            w.update_profile(self.cid, changes)
        except Duplicate:
            if not confirm(self, '동명이인 확인', '같은 이름의 인물이 이미 있습니다. 별도 인물로 저장할까요? (기존 원고 본문은 바뀌지 않습니다)'): return
            w.update_profile(self.cid, changes, allow_duplicate=True)
        except ValueError:
            QMessageBox.warning(self, '적용 실패', '이름은 비워 둘 수 없습니다.'); return
        self.app.changed(); self.refresh()

    def add(self):
        w = self.app.work
        if not w: return
        name, ok = QInputDialog.getText(self, '인물 추가', '이름')
        if not ok or not name.strip(): return
        try:
            self.cid = w.add_character(name.strip())
        except Duplicate:
            if not confirm(self, '동명이인 확인', '같은 이름의 인물이 이미 있습니다. 별도 인물(동명이인)로 등록할까요?'): return
            self.cid = w.add_character(name.strip(), allow_duplicate=True)
        self.app.changed(); self.refresh()

    def dup(self):
        if self.app.work and self.cid:
            self.cid = self.app.work.duplicate_character(self.cid); self.app.changed(); self.refresh()

    def trash(self):
        w = self.app.work
        if not w or not self.cid: return
        if self.show_trash.isChecked():
            try:
                w.restore_character(self.cid)
            except Duplicate:
                if not confirm(self, '동명이인 확인', '같은 이름의 인물이 이미 있습니다. 그래도 복원할까요? (두 인물은 서로 다른 인물로 유지됩니다)'): return
                w.restore_character(self.cid, allow_duplicate=True)
            self.app.changed(); self.refresh(); return
        n, scenes = w.impact(self.cid)
        if not confirm(self, '인물 휴지통 이동', f'이 인물은 대사 {n}개, 씬 {scenes}개에 연결되어 있습니다.\n원고 본문은 바뀌지 않으며 복원할 수 있습니다. 이동할까요?'): return
        w.trash_character(self.cid, confirmed=True); self.cid = None; self.app.changed(); self.refresh()


# ======================================================================= backup
# ======================================================================= export
# ======================================================================= settings
class SettingsPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app
        lay = QHBoxLayout(self)
        self.cats = QListWidget(); self.cats.setFixedWidth(200); lay.addWidget(self.cats)
        self.stack = QTabWidget(); self.stack.tabBar().hide(); lay.addWidget(self.stack, 1)
        cats = ['일반 설정', '화면 및 테마', '화면 배치', '대본 편집기', '단축키', '인물 및 관계도', '집필 목표 및 통계', '알림', '저장 및 백업', '기기 및 동기화', '보안 및 개인정보', '내보내기', '프로그램 정보']
        for c in cats:
            self.cats.addItem(c); self.stack.addTab(self.page(c), c)
        self.cats.currentRowChanged.connect(self.stack.setCurrentIndex); self.cats.setCurrentRow(1)

    def page(self, c):
        w = QWidget(); l = QVBoxLayout(w); l.addWidget(label(c, 'Title'))
        s = self.app.settings
        if c == '화면 및 테마':
            f = QFormLayout(); l.addLayout(f)
            self.theme = QComboBox()
            for k, v in THEME_NAMES.items(): self.theme.addItem(v, k)
            self.theme.setCurrentIndex(list(THEME_NAMES).index(s.get('theme')))
            self.mode = QComboBox(); self.mode.addItem('라이트', 'light'); self.mode.addItem('다크', 'dark'); self.mode.setCurrentIndex(0 if s.get('mode') == 'light' else 1)
            self.font = QSpinBox(); self.font.setRange(12, 20); self.font.setValue(s.get('ui_font_px')); self.font.setSuffix(' px')
            f.addRow('색상 테마', self.theme); f.addRow('화면 모드', self.mode); f.addRow('UI 글자 크기', self.font)
            b = QPushButton('적용'); b.setObjectName('Primary'); b.clicked.connect(self.apply_theme); l.addWidget(b)
            l.addWidget(label('테마는 이 기기에만 저장되며 작품 데이터는 바뀌지 않습니다.', 'Muted'))
        elif c == '화면 배치':
            l.addWidget(label('메뉴 표시 (숨김은 데이터 삭제가 아닙니다)', 'Heading'))
            self.menu_checks = {}
            for key, name, _ in MENUS:
                cb = QCheckBox(name); cb.setChecked(key not in s.get('menu_hidden')); cb.setEnabled(key not in ('home', 'settings'))
                self.menu_checks[key] = cb; l.addWidget(cb)
            row = QHBoxLayout(); l.addLayout(row)
            b = QPushButton('메뉴 표시 적용'); b.setObjectName('Primary'); b.clicked.connect(self.apply_menu); row.addWidget(b)
            b = QPushButton('기본 메뉴 복원'); b.clicked.connect(self.reset_menu); row.addWidget(b)
            l.addWidget(label('메뉴 순서 변경은 아직 구현되지 않았습니다.', 'Muted'))
        elif c == '보안 및 개인정보':
            t = QPlainTextEdit(); t.setReadOnly(True)
            try: t.setPlainText((ASSETS / 'security_policy.md').read_text(encoding='utf-8'))
            except OSError: t.setPlainText('정책 파일을 찾을 수 없습니다.')
            l.addWidget(label('이 프로그램에는 AI 기능, 외부 서버, 자동 업데이트, 원격 오류 보고, 광고, 로그인이 없습니다.\n저장 암호화는 검증 전 후보 기능입니다. 비밀번호를 잃으면 복구할 수 없습니다.'))
            l.addWidget(t, 1)
        elif c == '프로그램 정보':
            l.addWidget(label(f'드라마 집필실 {APP_VERSION} (개발 버전 · 배포 금지)'))
            l.addWidget(label('사용 구성 요소: Python, Qt for Python (PySide6, LGPLv3), cryptography (Apache-2.0/BSD), python-docx (MIT), lxml (BSD). 상세 목록과 고지는 배포 폴더의 라이선스 문서를 참조하세요.', 'Muted'))
        elif c == '저장 및 백업':
            l.addWidget(label(f"데이터 폴더: {s.get('data_folder')}"))
            l.addWidget(label('자동 저장: 변경 후 3초 · 자동 백업: 변경 있는 날 하루 1회 · 수동 백업은 자동 삭제 안 함', 'Muted'))
        else:
            l.addWidget(label('이 분류의 설정은 아직 구현되지 않았습니다 (v1.42).', 'Muted'))
        if c == '일반 설정':
            b = QPushButton('화면 설정 초기화 (작품·원고·백업은 그대로)'); b.clicked.connect(self.reset_display); l.addWidget(b)
        l.addStretch(); return w

    def apply_theme(self):
        s = self.app.settings; s.set('theme', self.theme.currentData()); s.set('mode', self.mode.currentData()); s.set('ui_font_px', self.font.value()); s.save()
        self.app.apply_theme()

    def apply_menu(self):
        hidden = [k for k, cb in self.menu_checks.items() if not cb.isChecked()]
        self.app.settings.set('menu_hidden', hidden); self.app.settings.save(); self.app.apply_menu()

    def reset_menu(self):
        for cb in self.menu_checks.values(): cb.setChecked(True)
        self.apply_menu()

    def reset_display(self):
        if confirm(self, '화면 설정 초기화', '테마와 화면 배치 설정만 초기화합니다. 작품·원고·백업은 삭제되지 않습니다.'):
            self.app.settings.reset_display(); self.app.settings.save(); self.app.apply_theme(); self.app.apply_menu()


# ======================================================================= name book (v1.43)
class NamesPage(QWidget):
    """12-10 D안(이름 사전 + 상세 패널) 기본. B(카드)·C(표) 보기 전환은 아직 미구현."""
    def __init__(self, app):
        super().__init__(); self.app = app; self.book = None; self.cur = None
        from namebook import FIELDS, LABELS, STATES
        self.FIELDS, self.LABELS, self.STATES = FIELDS, LABELS, STATES
        lay = QVBoxLayout(self)
        lay.addWidget(label('이름 모음집', 'Title'))
        top = QHBoxLayout(); lay.addLayout(top)
        self.search = QLineEdit(); self.search.setPlaceholderText('이름·초성·별칭·뜻·작품·태그 검색'); self.search.textChanged.connect(self.fill); top.addWidget(self.search, 2)
        self.state = QComboBox(); self.state.addItem('전체 상태', ''); [self.state.addItem(s, s) for s in STATES]; self.state.addItem('중복 이름만', 'dup'); self.state.currentIndexChanged.connect(self.fill); top.addWidget(self.state)
        self.show_trash = QCheckBox('휴지통 보기'); self.show_trash.toggled.connect(self.fill); top.addWidget(self.show_trash)
        self.counts = label('', 'Muted'); lay.addWidget(self.counts)
        body = QHBoxLayout(); lay.addLayout(body, 1)
        self.index = QListWidget(); self.index.setFixedWidth(70); self.index.currentRowChanged.connect(lambda _: self.fill()); body.addWidget(self.index)
        self.list = QListWidget(); self.list.currentItemChanged.connect(self.select); body.addWidget(self.list, 2)
        right = QVBoxLayout(); body.addLayout(right, 3)
        self.src = label('', 'Muted'); right.addWidget(self.src)
        form = QWidget(); f = QFormLayout(form); self.inputs = {}
        for k in FIELDS:
            if k in ('created', 'modified'):
                w = QLabel('')
            elif k == 'status':
                w = QComboBox(); w.addItems(STATES[:5])
            elif k == 'favorite':
                w = QCheckBox('즐겨찾기')
            elif k == 'memo':
                w = QPlainTextEdit(); w.setFixedHeight(70)
            else:
                w = QLineEdit()
                if k in ('former_names', 'tags'): w.setPlaceholderText('쉼표로 구분')
                if k == 'image': w.setPlaceholderText('이미지 등록 미구현'); w.setEnabled(False)
            self.inputs[k] = w; f.addRow(LABELS[k], w)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setWidget(form); right.addWidget(sc, 1)
        row = QHBoxLayout(); right.addLayout(row)
        for t, fn, name in (('이름 추가', self.add, 'Primary'), ('줄 단위 일괄 추가', self.add_lines, None), ('변경 적용', self.apply, 'Primary'),
                            ('독립 복제', self.copy_ref, None), ('현재 작품 인물로 배정', self.assign, None), ('휴지통으로/복원', self.trash, 'Danger')):
            b = QPushButton(t); b.clicked.connect(fn); row.addWidget(b)
            if name: b.setObjectName(name)
        right.addWidget(label('이름·뜻·한자는 직접 입력하거나 기존 인물 정보를 참조합니다. 자동 생성·추천 기능은 없습니다. 작품 인물의 이름은 등장인물 화면에서 수정합니다.', 'Muted'))

    def refresh(self):
        from namebook import NameBook
        try:
            self.book = NameBook(self.app.store)
        except Exception:
            self.book = None; self.counts.setText('이름 모음집 파일을 열 수 없습니다. 원본은 변경하지 않았습니다.'); return
        self.fill()

    def fill(self):
        if not self.book: return
        from namebook import index_key
        rows = self.book.rows(include_trash=self.show_trash.isChecked())
        c = {s: 0 for s in self.STATES}; dup = 0
        for r in rows:
            c[r['status']] = c.get(r['status'], 0) + 1; dup += r['duplicate']
        self.counts.setText('  ·  '.join(f'{k} {v}' for k, v in c.items()) + f'  ·  중복 {dup}')
        keys = sorted({r['index'] for r in rows}, key=lambda k: (0 if k in 'ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ' else 1 if k != '기타' else 2, k))
        sel = self.index.currentItem().text() if self.index.currentItem() else '전체'
        self.index.blockSignals(True); self.index.clear(); self.index.addItem('전체')
        for k in keys: self.index.addItem(k)
        items = [self.index.item(i).text() for i in range(self.index.count())]
        self.index.setCurrentRow(items.index(sel) if sel in items else 0); self.index.blockSignals(False)
        sel = self.index.currentItem().text()
        rows = self.book.search(self.search.text(), rows)
        st = self.state.currentData()
        self.list.blockSignals(True); self.list.clear()
        for r in rows:
            if sel != '전체' and r['index'] != sel: continue
            if st == 'dup' and not r['duplicate']: continue
            if st and st != 'dup' and r['status'] != st: continue
            extra = f" · {r['work']} · {r['role_major']}" if r['source'] == 'character' else ''
            it = QListWidgetItem(f"{'★ ' if r['favorite'] else ''}{r['name']}   [{r['status']}]{' [중복]' if r['duplicate'] else ''}{extra}")
            it.setData(Qt.UserRole, r); self.list.addItem(it)
        self.list.blockSignals(False)
        if self.list.count() == 0:
            it = QListWidgetItem('검색 결과가 없습니다.' if self.search.text() else '등록된 이름이 없습니다.'); it.setFlags(Qt.NoItemFlags); self.list.addItem(it)

    def select(self, it, _p=None):
        self.cur = it.data(Qt.UserRole) if it else None
        r = self.cur
        if not r: return
        editable = r['source'] == 'candidate'
        self.src.setText('독립 이름 후보' if editable else f"작품 인물 참조 · {r['work']} (읽기 전용)")
        for k, w in self.inputs.items():
            v = r.get(k, '')
            if isinstance(w, QComboBox):
                w.setCurrentText(v if v in self.STATES[:5] else '미사용'); w.setEnabled(editable)
            elif isinstance(w, QCheckBox): w.setChecked(bool(v)); w.setEnabled(editable)
            elif isinstance(w, QPlainTextEdit): w.setPlainText(v); w.setReadOnly(not editable)
            elif isinstance(w, QLabel): w.setText(v)
            else:
                w.setText(', '.join(v) if isinstance(v, list) else v)
                if k != 'image': w.setReadOnly(not editable)

    def _save(self):
        try:
            self.book.save(); return True
        except Exception:
            QMessageBox.warning(self, '저장 실패', '이름 모음집을 저장하지 못했습니다. 다른 곳에서 동시에 수정 중일 수 있습니다. 화면을 다시 열어 주세요.'); return False

    def add(self):
        if not self.book: return
        name, ok = QInputDialog.getText(self, '이름 추가', '이름')
        if ok and name.strip():
            self.book.add(name.strip())
            if self._save(): self.fill()

    def add_lines(self):
        if not self.book: return
        text, ok = QInputDialog.getMultiLineText(self, '줄 단위 일괄 추가', '한 줄에 이름 하나씩 입력')
        if ok and text.strip():
            self.book.add_lines(text)
            if self._save(): self.fill()

    def apply(self):
        r = self.cur
        if not r or r['source'] != 'candidate': return
        ch = {}
        for k, w in self.inputs.items():
            if k in ('created', 'modified', 'image'): continue
            if isinstance(w, QComboBox): ch[k] = w.currentText()
            elif isinstance(w, QCheckBox): ch[k] = w.isChecked()
            elif isinstance(w, QPlainTextEdit): ch[k] = w.toPlainText()
            elif k in ('former_names', 'tags'): ch[k] = [x.strip() for x in w.text().split(',') if x.strip()]
            else: ch[k] = w.text()
        try:
            self.book.update(r['id'], ch)
        except ValueError:
            QMessageBox.warning(self, '적용 실패', '이름은 비워 둘 수 없습니다.'); return
        if self._save(): self.fill()

    def copy_ref(self):
        r = self.cur
        if r and r['source'] == 'character':
            self.book.copy_reference({'name': r['name'], 'role': r['role_major']})
            if self._save(): self.fill()

    def assign(self):
        r = self.cur; w = self.app.work
        if not r or r['source'] != 'candidate' or not w: return
        if not confirm(self, '인물로 배정', f"'{r['name']}'을(를) 현재 작품의 새 인물로 등록합니다. 다른 작품과 자동으로 연결하지 않습니다."): return
        try:
            w.add_character(r['name'])
        except Duplicate:
            if not confirm(self, '동명이인 확인', '현재 작품에 같은 이름의 인물이 있습니다. 별도 인물로 등록할까요?'): return
            w.add_character(r['name'], allow_duplicate=True)
        self.app.changed(); self.app.flush_all()
        self.book.update(r['id'], {'status': '사용 중', 'work': w.info()['title']})
        if self._save(): self.fill()

    def trash(self):
        r = self.cur
        if not r or r['source'] != 'candidate': return
        restoring = self.show_trash.isChecked()
        if not confirm(self, '이름 복원' if restoring else '이름 휴지통', '선택한 이름 후보를 ' + ('복원합니다.' if restoring else '휴지통으로 옮깁니다. 작품 인물에는 영향이 없습니다.')): return
        self.book.trash(r['id'], not restoring)
        if self._save(): self.fill()
