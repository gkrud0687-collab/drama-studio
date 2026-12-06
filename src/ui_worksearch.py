"""작품 목록 검색·필터·정렬 막대 (2-4). 화면 표시만 하며 작품 데이터는 바꾸지 않는다.
작품 글자(검색어·필터 값·조건 이름)는 기기 설정에 넣지 않고 암호화된 search.vault에만 둔다."""
from datetime import date
from PySide6.QtCore import Qt, Signal, QTimer, QDate
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLineEdit, QPushButton, QToolButton, QMenu, QComboBox, QCheckBox,
                               QDialog, QDialogButtonBox, QListWidget, QListWidgetItem, QLabel, QDateEdit, QSpinBox, QScrollArea, QInputDialog,
                               QMessageBox, QGroupBox, QFormLayout)
import worksearch as ws
from ui_pages import label, confirm


def ok_cancel(dlg, layout, ok='확인'):
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText(ok); bb.button(QDialogButtonBox.Cancel).setText('취소')
    bb.accepted.connect(dlg.accept); bb.rejected.connect(dlg.reject); layout.addWidget(bb); return bb


class SearchBar(QWidget):
    changed = Signal()

    def __init__(self, app, parent=None):
        super().__init__(parent); self.app = app; self.s = app.settings; self._prefs = None
        self.filters = ws.empty_filters(); self.index_rows = []
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(6)
        r1 = QHBoxLayout(); v.addLayout(r1)
        self.q = QLineEdit(); self.q.setPlaceholderText('작품 검색 · 제목·작가·인물 이름·키워드 (초성 가능)'); self.q.setClearButtonEnabled(True)
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(150); self.timer.timeout.connect(self.changed.emit)
        self.q.textChanged.connect(lambda _: self.timer.start()); self.q.returnPressed.connect(self.remember_query); r1.addWidget(self.q, 1)
        self.recent_btn = QToolButton(); self.recent_btn.setText('최근'); self.recent_btn.setPopupMode(QToolButton.InstantPopup)
        self.recent_menu = QMenu(self); self.recent_menu.aboutToShow.connect(self.fill_recent); self.recent_btn.setMenu(self.recent_menu); r1.addWidget(self.recent_btn)
        self.scope_btn = QPushButton('검색 범위…'); self.scope_btn.clicked.connect(self.edit_scopes); r1.addWidget(self.scope_btn)
        self.filter_btn = QPushButton('필터…'); self.filter_btn.clicked.connect(self.edit_filters); r1.addWidget(self.filter_btn)
        self.saved_btn = QToolButton(); self.saved_btn.setText('검색 조건'); self.saved_btn.setPopupMode(QToolButton.InstantPopup)
        self.saved_menu = QMenu(self); self.saved_menu.aboutToShow.connect(self.fill_saved); self.saved_btn.setMenu(self.saved_menu); r1.addWidget(self.saved_btn)
        self.more = QWidget(); mv_ = QVBoxLayout(self.more); mv_.setContentsMargins(0, 0, 0, 0); mv_.setSpacing(6); v.addWidget(self.more); self.more.setVisible(False)      # 정렬·적용 상태 줄은 '정렬·필터·폴더' 단추로 펼침
        r2 = QHBoxLayout(); mv_.addLayout(r2)
        r2.addWidget(QLabel('정렬'))
        self.sort = QComboBox()
        for k, n in ws.SORTS: self.sort.addItem(n, k)
        self.sort.setCurrentIndex(max(0, self.sort.findData(self.s.get('home_sort')))); r2.addWidget(self.sort)
        self.dir = QToolButton(); self.dir.setCheckable(True); self.dir.setChecked(self.s.get('home_sort_desc')); r2.addWidget(self.dir)
        self.fav = QCheckBox('즐겨찾기 먼저'); self.fav.setChecked(self.s.get('home_fav_first')); r2.addWidget(self.fav)
        self.up = QToolButton(); self.up.setText('위로'); self.down = QToolButton(); self.down.setText('아래로')
        self.reset_order = QToolButton(); self.reset_order.setText('자유 순서 초기화'); self.reset_order.clicked.connect(self.clear_order)
        for b in (self.up, self.down, self.reset_order): r2.addWidget(b)
        r2.addStretch()
        r3 = QHBoxLayout(); mv_.addLayout(r3)
        self.applied = label('', 'Muted'); r3.addWidget(self.applied, 1)
        self.clear_q = QPushButton('검색어 지우기'); self.clear_q.clicked.connect(lambda: self.q.clear()); r3.addWidget(self.clear_q)
        self.clear_f = QPushButton('필터 초기화'); self.clear_f.clicked.connect(self.reset_filters); r3.addWidget(self.clear_f)
        self.sort.currentIndexChanged.connect(self._sort_changed); self.dir.toggled.connect(self._sort_changed); self.fav.toggled.connect(self._sort_changed)
        self.scopes = [x for x in self.s.get('home_scopes') if x in ws.USABLE_SCOPES] or list(ws.DEFAULT_SCOPES)
        if self.s.get('search_remember'):
            c = self.prefs().remembered()
            if c: self.filters = c['filters']; self.scopes = c['scopes'] or self.scopes
        self._dir_text()

    # ------------------------------------------------------------ state
    def prefs(self):
        if self._prefs is None or self._prefs.store is not self.app.store: self._prefs = ws.SearchPrefs(self.app.store)
        return self._prefs

    def state(self):
        return {'query': self.q.text(), 'scopes': list(self.scopes), 'exact': self.s.get('search_exact'), 'filters': self.filters,
                'sort': self.sort.currentData(), 'desc': self.dir.isChecked(), 'fav_first': self.fav.isChecked()}

    def filtering(self):
        return bool(self.q.text().strip()) or bool(ws.active_conditions('', self.filters))

    def set_state(self, c):
        self.q.blockSignals(True); self.q.setText(c['query']); self.q.blockSignals(False)
        self.scopes = list(c['scopes']) or list(ws.DEFAULT_SCOPES); self.filters = ws.validate_filters(c['filters'])
        for w in (self.sort, self.dir, self.fav): w.blockSignals(True)
        self.sort.setCurrentIndex(max(0, self.sort.findData(c['sort']))); self.dir.setChecked(c['desc']); self.fav.setChecked(c['fav_first'])
        for w in (self.sort, self.dir, self.fav): w.blockSignals(False)
        self._sort_changed()

    def _dir_text(self):
        free = self.sort.currentData() in ('free', 'favorite')
        self.dir.setText('내림차순' if self.dir.isChecked() else '오름차순'); self.dir.setEnabled(not free)

    def _sort_changed(self, *_):
        s = self.s; s.set('home_sort', self.sort.currentData()); s.set('home_sort_desc', self.dir.isChecked()); s.set('home_fav_first', self.fav.isChecked()); s.save()
        self._dir_text(); self.changed.emit()

    def show_result(self, n, total):
        conds = ws.active_conditions(self.q.text(), self.filters)
        if self.scopes != ws.DEFAULT_SCOPES and self.q.text().strip(): conds.append('검색 범위 ' + ', '.join(ws.SCOPE_NAMES[x] for x in self.scopes))
        if self.s.get('search_exact') and self.q.text().strip(): conds.append('정확히 일치')
        self.applied.setText((f'결과 {n}개 / 전체 {total}개 · 적용 조건: ' + ' · '.join(conds)) if conds else f'전체 {total}개 · 정렬: {ws.SORT_NAMES[self.sort.currentData()]}')
        self.clear_q.setEnabled(bool(self.q.text())); self.clear_f.setEnabled(bool(ws.active_conditions('', self.filters)))
        free = self.sort.currentData() == 'free'; ok = free and not self.filtering()
        for b in (self.up, self.down): b.setVisible(free); b.setEnabled(ok)
        self.reset_order.setVisible(free)
        for b in (self.up, self.down): b.setToolTip('' if ok else '검색·필터 중에는 순서를 바꿀 수 없습니다.')

    # ------------------------------------------------------------ recent search words
    def remember_query(self):
        if self.s.get('search_recent_on') and self.q.text().strip():
            try: self.prefs().add_recent(self.q.text())
            except Exception: pass

    def fill_recent(self):
        m = self.recent_menu; m.clear()
        on = self.s.get('search_recent_on'); rec = self.prefs().data['recent'] if on else []
        for q in rec: m.addAction(q, lambda q=q: self.q.setText(q))
        if on and not rec: a = m.addAction('최근 검색어 없음'); a.setEnabled(False)
        if not on: a = m.addAction('최근 검색어 저장이 꺼져 있습니다'); a.setEnabled(False)
        m.addSeparator(); m.addAction('최근 검색어 관리…', self.manage_recent)

    def manage_recent(self):
        d = QDialog(self); d.setWindowTitle('최근 검색어'); v = QVBoxLayout(d)
        on = QCheckBox('최근 검색어를 이 데이터 폴더에 저장 (암호화)'); on.setChecked(self.s.get('search_recent_on')); v.addWidget(on)
        lst = QListWidget(); v.addWidget(lst)
        def fill():
            lst.clear(); [lst.addItem(q) for q in self.prefs().data['recent']]
        fill()
        row = QHBoxLayout(); v.addLayout(row)
        b = QPushButton('선택 삭제'); b.clicked.connect(lambda: lst.currentItem() and (self.prefs().remove_recent(lst.currentItem().text()), fill())); row.addWidget(b)
        b = QPushButton('전체 삭제'); b.clicked.connect(lambda: confirm(d, '최근 검색어', '최근 검색어를 모두 지웁니다.') and (self.prefs().clear_recent(), fill())); row.addWidget(b)
        v.addWidget(label('엔터를 눌러 검색한 낱말만 저장합니다. 기본은 저장하지 않음.', 'Muted'))
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(d.reject); v.addWidget(bb)
        d.finished.connect(lambda _: (self.s.set('search_recent_on', on.isChecked()), self.s.save()))
        d.exec()

    # ------------------------------------------------------------ scopes
    def edit_scopes(self):
        d = QDialog(self); d.setWindowTitle('검색 범위'); v = QVBoxLayout(d); g = QGridLayout(); v.addLayout(g); boxes = {}
        for i, (k, n, _dflt, usable) in enumerate(ws.SCOPES):
            c = QCheckBox(n + ('' if usable else (' (작품 안 찾기·바꾸기 사용)' if k == 'body' else ' (아직 없음)'))); c.setChecked(k in self.scopes); c.setEnabled(usable)
            g.addWidget(c, i // 2, i % 2); boxes[k] = c
        exact = QCheckBox('정확히 일치하는 것만 (기본은 부분 일치)'); exact.setChecked(self.s.get('search_exact')); v.addWidget(exact)
        b = QPushButton('기본 범위로'); b.clicked.connect(lambda: [c.setChecked(k in ws.DEFAULT_SCOPES) for k, c in boxes.items()]); v.addWidget(b, 0, Qt.AlignLeft)
        v.addWidget(label('공백과 영문 대소문자는 무시합니다. 띄어 쓴 낱말은 모두 맞아야 합니다. AI 유사 검색은 없습니다.', 'Muted'))
        ok_cancel(d, v)
        if d.exec() != QDialog.Accepted: return
        sel = [k for k, c in boxes.items() if c.isChecked() and k in ws.USABLE_SCOPES]
        if not sel: QMessageBox.information(self, '검색 범위', '범위를 하나 이상 골라 주세요.'); return
        self.scopes = sel; self.s.set('home_scopes', sel); self.s.set('search_exact', exact.isChecked()); self.s.save()
        self._remember(); self.changed.emit()

    # ------------------------------------------------------------ filters
    def edit_filters(self):
        d = FilterDialog(self.filters, self.index_rows, self.s.get('search_remember'), self)
        if d.exec() != QDialog.Accepted: return
        self.filters = d.result_filters(); self.s.set('search_remember', d.remember.isChecked()); self.s.save()
        self._remember(); self.changed.emit()

    def reset_filters(self):
        if not confirm(self, '필터 초기화', '적용한 필터를 모두 지웁니다. 작품은 바뀌지 않습니다.'): return
        self.filters = ws.empty_filters(); self._remember(); self.changed.emit()

    def _remember(self):
        try: self.prefs().remember(self.state() if self.s.get('search_remember') else None)
        except Exception: pass

    # ------------------------------------------------------------ free order
    def clear_order(self):
        if not confirm(self, '자유 순서 초기화', '직접 정한 작품 순서를 지우고 만든 순서로 되돌립니다.'): return
        self.s.set('work_order', []); self.s.save(); self.changed.emit()

    # ------------------------------------------------------------ saved conditions
    def fill_saved(self):
        m = self.saved_menu; m.clear(); m.addAction('현재 조건 저장…', self.save_current); m.addSeparator()
        try: saved = self.prefs().saved()
        except Exception: saved = []
        for c in saved: m.addAction(c['name'], lambda c=c: self.set_state(c))
        if not saved: a = m.addAction('저장한 조건 없음'); a.setEnabled(False)
        m.addSeparator(); m.addAction('검색 조건 관리…', self.manage_saved)

    def save_current(self):
        name, ok = QInputDialog.getText(self, '검색 조건 저장', '조건 이름')
        if not ok or not name.strip(): return
        try: self.prefs().save_condition(self.state(), name)
        except Exception: QMessageBox.warning(self, '검색 조건', '저장하지 못했습니다.'); return
        self.app.toast('검색 조건 저장 완료')

    def manage_saved(self):
        SavedDialog(self).exec()


class SavedDialog(QDialog):
    def __init__(self, bar):
        super().__init__(bar); self.bar = bar; self.setWindowTitle('검색 조건 관리'); self.resize(520, 380); v = QVBoxLayout(self)
        self.list = QListWidget(); v.addWidget(self.list, 1)
        row = QHBoxLayout(); v.addLayout(row)
        for text, fn in (('적용', self.apply), ('이름 바꾸기', self.rename), ('현재 조건으로 바꾸기', self.overwrite), ('복제', self.dup), ('삭제', self.delete), ('위로', lambda: self.move(-1)), ('아래로', lambda: self.move(1))):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        v.addWidget(label('저장한 조건은 적용할 때마다 지금 작품 목록으로 다시 계산됩니다.', 'Muted'))
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); v.addWidget(bb)
        self.fill()

    def fill(self, select=None):
        self.list.clear(); self.items = self.bar.prefs().saved()
        for c in self.items:
            it = QListWidgetItem(c['name']); it.setToolTip(' · '.join(ws.active_conditions(c['query'], c['filters'])) or '조건 없음'); self.list.addItem(it)
        if select is not None: self.list.setCurrentRow(next((i for i, c in enumerate(self.items) if c['id'] == select), 0))

    def cur(self):
        i = self.list.currentRow(); return self.items[i] if 0 <= i < len(self.items) else None

    def apply(self):
        c = self.cur()
        if c: self.bar.set_state(c); self.accept()

    def rename(self):
        c = self.cur()
        if not c: return
        name, ok = QInputDialog.getText(self, '이름 바꾸기', '조건 이름', text=c['name'])
        if ok and name.strip(): self.bar.prefs().update_condition(c['id'], name=name); self.fill(c['id'])

    def overwrite(self):
        c = self.cur()
        if c and confirm(self, '검색 조건', f"'{c['name']}'을(를) 지금 화면의 조건으로 바꿉니다."): self.bar.prefs().update_condition(c['id'], cond=self.bar.state()); self.fill(c['id'])

    def dup(self):
        c = self.cur()
        if c: self.fill(self.bar.prefs().duplicate_condition(c['id']))

    def delete(self):
        c = self.cur()
        if c and confirm(self, '검색 조건 삭제', f"'{c['name']}' 조건을 지웁니다. 작품은 바뀌지 않습니다."): self.bar.prefs().delete_condition(c['id'], confirmed=True); self.fill()

    def move(self, step):
        c = self.cur()
        if c: self.bar.prefs().move_condition(c['id'], step); self.fill(c['id'])


class Range(QWidget):
    """사용 여부 + 시작·끝 (날짜 또는 숫자)."""
    def __init__(self, kind, value):
        super().__init__(); h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0); self.kind = kind
        self.on = QCheckBox('사용'); h.addWidget(self.on)
        if kind == 'date':
            self.a, self.b = QDateEdit(), QDateEdit()
            for e in (self.a, self.b): e.setCalendarPopup(True); e.setDisplayFormat('yyyy-MM-dd'); e.setDate(QDate.currentDate())
        else:
            self.a, self.b = QSpinBox(), QSpinBox()
            for e in (self.a, self.b): e.setRange(0, 100000000)
            self.b.setValue(1000 if kind == 'episodes' else 100000)
        h.addWidget(self.a); h.addWidget(QLabel('~')); h.addWidget(self.b); h.addStretch()
        if value:
            self.on.setChecked(True)
            for e, x in ((self.a, value[0]), (self.b, value[1])):
                if x is None: continue
                if kind == 'date': e.setDate(QDate.fromString(x, 'yyyy-MM-dd'))
                else: e.setValue(int(x))
        for e in (self.a, self.b): e.setEnabled(self.on.isChecked())
        self.on.toggled.connect(lambda v: [e.setEnabled(v) for e in (self.a, self.b)])

    def value(self):
        if not self.on.isChecked(): return None
        if self.kind == 'date': lo, hi = self.a.date().toString('yyyy-MM-dd'), self.b.date().toString('yyyy-MM-dd')
        else: lo, hi = self.a.value(), self.b.value()
        return [min(lo, hi), max(lo, hi)]


class FilterDialog(QDialog):
    def __init__(self, f, rows, remember, parent=None):
        super().__init__(parent); self.setWindowTitle('작품 필터'); self.resize(860, 640)
        from core import TYPES
        from works import STATES
        outer = QVBoxLayout(self); sc = QScrollArea(); sc.setWidgetResizable(True); outer.addWidget(sc, 1)
        body = QWidget(); sc.setWidget(body); g = QGridLayout(body); self.lists = {}
        def values(fn):
            out = set()
            for r in rows:
                v = fn(r); out |= set(x for x in (v if isinstance(v, list) else [v]) if x)
            return sorted(out)
        opts = {'types': list(TYPES), 'statuses': list(STATES), 'main_genres': values(lambda r: r['search'].get('main_genre')),
                'subgenres': values(lambda r: r['search'].get('subgenres') or []), 'tags': values(lambda r: r['search'].get('tags') or []),
                'ratings': values(lambda r: r['search'].get('rating')), 'authors': values(lambda r: [r['search'].get('author')] + (r['search'].get('coauthors') or [])),
                'producers': values(lambda r: r['search'].get('producer'))}
        for i, k in enumerate(ws.LIST_FILTERS):
            box = QGroupBox(ws.FILTER_NAMES[k]); bl = QVBoxLayout(box); lst = QListWidget(); lst.setMaximumHeight(110); bl.addWidget(lst)
            for o in sorted(set(opts[k]) | set(f.get(k) or []), key=lambda x: (x not in opts[k], opts[k].index(x) if x in opts[k] else 0, x)):
                it = QListWidgetItem(o); it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Checked if o in (f.get(k) or []) else Qt.Unchecked); lst.addItem(it)
            if not lst.count(): it = QListWidgetItem('입력된 값 없음'); it.setFlags(Qt.NoItemFlags); lst.addItem(it)
            self.lists[k] = lst; g.addWidget(box, i // 2, i % 2)
        form = QFormLayout(); fw = QWidget(); fw.setLayout(form); g.addWidget(fw, 4, 0, 1, 2)
        self.fav = QComboBox(); [self.fav.addItem(n, v) for n, v in (('전체', None), ('즐겨찾기만', True), ('즐겨찾기 제외', False))]
        self.fav.setCurrentIndex(self.fav.findData(f.get('favorite'))); form.addRow('즐겨찾기', self.fav)
        self.orig = QComboBox(); [self.orig.addItem(n, v) for n, v in (('전체', None), ('원작 있음', True), ('원작 없음', False))]
        self.orig.setCurrentIndex(self.orig.findData(f.get('has_original'))); form.addRow('원작 유무', self.orig)
        self.cat = QComboBox(); [self.cat.addItem(ws.CATEGORY_NAMES[c], c) for c in ws.CATEGORIES]; self.cat.setCurrentIndex(self.cat.findData(f.get('category', 'normal'))); form.addRow('작품 분류', self.cat)
        self.ranges = {}
        for k in ws.RANGE_FILTERS:
            kind = 'date' if k in ('created', 'modified', 'worked', 'target_date') else ('episodes' if k != 'chars' else 'num')
            self.ranges[k] = Range(kind, f.get(k)); form.addRow(ws.FILTER_NAMES[k], self.ranges[k])
        self.remember = QCheckBox('다음에 프로그램을 열 때도 이 필터 기억 (데이터 폴더에 암호화 저장)'); self.remember.setChecked(remember); outer.addWidget(self.remember)
        outer.addWidget(label('서로 다른 항목은 모두 만족(그리고), 같은 항목 안에서 여러 개를 고르면 하나라도 맞으면(또는) 보여 줍니다.', 'Muted'))
        ok_cancel(self, outer, '적용')

    def result_filters(self):
        f = ws.empty_filters()
        for k, lst in self.lists.items():
            f[k] = [lst.item(i).text() for i in range(lst.count()) if lst.item(i).flags() & Qt.ItemIsUserCheckable and lst.item(i).checkState() == Qt.Checked]
        f['favorite'] = self.fav.currentData(); f['has_original'] = self.orig.currentData(); f['category'] = self.cat.currentData()
        for k, r in self.ranges.items(): f[k] = r.value()
        return f
