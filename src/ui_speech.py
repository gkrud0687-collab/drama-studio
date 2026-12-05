"""시기별 프로필(3-2)·말투·호칭·대사(3-6) 화면. 작가가 입력한 내용만 보여 주며 추천·분석·평가·자동 수정은 하지 않는다."""
from ui_flow import FlowLayout   # 12-16: 좁은 창에서 단추 줄바꿈
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem,
                               QHeaderView, QAbstractItemView, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QComboBox, QPlainTextEdit, QMessageBox,
                               QSplitter, QTextBrowser)
from PySide6.QtGui import QBrush, QColor
from speech import SCOPES, SCOPE_NAMES, LINE_KINDS
import dialogue_types


def wl(text, muted=False):
    l = QLabel(text); l.setWordWrap(True)
    if muted: l.setObjectName('Muted')
    return l


def _bb(dlg, ok='확인'):
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText(ok); bb.button(QDialogButtonBox.Cancel).setText('취소')
    bb.accepted.connect(dlg.accept); bb.rejected.connect(dlg.reject); return bb


def _confirm(parent, title, text):
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes


def episode_combo(work, current='', blank='(정하지 않음)'):
    cb = QComboBox(); cb.addItem(blank, '')
    for e in work.episodes(): cb.addItem(e['title'], e['id'])
    cb.setCurrentIndex(max(0, cb.findData(current))); return cb


# ============================================================ 시기별 프로필
class PeriodDialog(QDialog):
    def __init__(self, work, period=None, parent=None):
        super().__init__(parent); self.setWindowTitle('시기 편집' if period else '시기 추가'); self.resize(420, 220); f = QFormLayout(self)
        self.name = QLineEdit(period['name'] if period else ''); self.name.setPlaceholderText('예: 어린 시절, 1부, 10년 뒤'); self.name.setMaxLength(60); f.addRow('시기 이름', self.name)
        self.start = episode_combo(work, period['start_ep'] if period else ''); self.end = episode_combo(work, period['end_ep'] if period else '')
        f.addRow('시작 회차', self.start); f.addRow('끝 회차', self.end)
        f.addRow(wl('회차 범위를 정하면 그 회차의 씬에서 이 시기 정보를 참고 패널에 보여 줍니다. 비워 두면 직접 고를 때만 씁니다.', True))
        f.addRow(_bb(self, '저장'))


class PeriodsTab(QWidget):
    """시기 목록 관리. 시기별 값 입력은 위쪽 '시기' 선택 후 각 탭에서 합니다(공통 정보는 그대로 공유)."""
    def __init__(self, page):
        super().__init__(); self.page = page; v = QVBoxLayout(self)
        v.addWidget(wl('같은 인물(같은 ID)의 시기별 정보입니다. 위쪽 "시기"에서 고르면 나이·외형·직업·성격·말투 등 시기마다 다를 수 있는 칸만 따로 적을 수 있고, 적지 않은 칸은 공통 정보를 씁니다.', True))
        self.list = QListWidget(); self.list.itemDoubleClicked.connect(lambda _: self.edit()); v.addWidget(self.list, 1)
        row = FlowLayout(); v.addLayout(row)
        for text, fn in (('시기 추가…', self.add), ('편집…', self.edit), ('위로', lambda: self.move(-1)), ('아래로', lambda: self.move(1)), ('삭제', self.delete)):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        row.addStretch()

    def _w(self): return self.page.app.work

    def fill(self):
        self.list.clear(); w = self._w(); cid = self.page.cid
        if not (w and cid): return
        titles = {e['id']: e['title'] for e in w.episodes()}
        for p in w.periods(cid):
            rng = ' ~ '.join(x for x in (titles.get(p['start_ep'], ''), titles.get(p['end_ep'], '')) if x) or '범위 없음'
            it = QListWidgetItem(f"{p['name']}   ·  {rng}   ·  따로 적은 칸 {len(p['data'])}개" + ('  · 이미지' if p['has_image'] else ''))
            it.setData(Qt.UserRole, p['id']); self.list.addItem(it)

    def _sel(self):
        it = self.list.currentItem(); return it.data(Qt.UserRole) if it else None

    def add(self):
        w = self._w()
        if not (w and self.page.cid): return
        d = PeriodDialog(w, None, self)
        if d.exec() != QDialog.Accepted or not d.name.text().strip(): return
        try: pid = w.add_period(self.page.cid, d.name.text().strip(), {}, d.start.currentData(), d.end.currentData())
        except ValueError: QMessageBox.warning(self, '시기', '시작 회차가 끝 회차보다 뒤이거나 시기가 너무 많습니다(30개).'); return
        self.page.app.changed(); self.page.refresh_periods(select=pid); self.fill()

    def edit(self):
        w = self._w(); pid = self._sel()
        if not (w and pid): return
        p = next(x for x in w.periods(self.page.cid) if x['id'] == pid)
        d = PeriodDialog(w, p, self)
        if d.exec() != QDialog.Accepted or not d.name.text().strip(): return
        try: w.update_period(pid, name=d.name.text().strip(), start_ep=d.start.currentData(), end_ep=d.end.currentData())
        except ValueError: QMessageBox.warning(self, '시기', '시작 회차가 끝 회차보다 뒤입니다.'); return
        self.page.app.changed(); self.page.refresh_periods(); self.fill()

    def move(self, step):
        pid = self._sel()
        if pid: self._w().move_period(pid, step); self.page.app.changed(); self.page.refresh_periods(); self.fill()

    def delete(self):
        pid = self._sel()
        if not pid or not _confirm(self, '시기 삭제', '이 시기와 시기에 따로 적은 값을 지웁니다. 공통 정보와 원고는 그대로입니다.'): return
        self._w().trash_period(pid, confirmed=True); self.page.app.changed(); self.page.refresh_periods(); self.fill()


# ============================================================ 말투·호칭
class AddressDialog(QDialog):
    def __init__(self, work, cid, x=None, parent=None):
        super().__init__(parent); self.w = work; self.setWindowTitle('호칭 편집' if x else '호칭 추가'); self.resize(480, 340); f = QFormLayout(self)
        me = work.profile(cid)['A:이름']
        self.dir = QComboBox(); self.dir.addItem(f'{me} → 상대 (이 인물이 부름)', 'out'); self.dir.addItem(f'상대 → {me} (이 인물을 부름)', 'in')
        self.other = QComboBox()
        for c in work.characters():
            if c['id'] != cid: self.other.addItem(c['name'], c['id'])
        self.term = QLineEdit(); self.term.setMaxLength(60); self.term.setPlaceholderText('예: 오빠, 김 과장님, 야')
        self.scope = QComboBox(); [self.scope.addItem(SCOPE_NAMES[s], s) for s in SCOPES]
        self.ep_a = episode_combo(work, blank='(회차 선택)'); self.ep_b = episode_combo(work, blank='(같은 회차)')
        self.scene = QComboBox()
        for e in work.episodes():
            for s in work.scenes(e['id']) if hasattr(work, 'scenes') else []: self.scene.addItem(f"{e['title']} · {s['heading']}", s['id'])
        self.d_a = QLineEdit(); self.d_a.setPlaceholderText('YYYY-MM-DD'); self.d_b = QLineEdit(); self.d_b.setPlaceholderText('YYYY-MM-DD (비우면 하루)')
        self.note = QLineEdit(); self.note.setMaxLength(2000)
        f.addRow('방향', self.dir); f.addRow('상대', self.other); f.addRow('호칭', self.term); f.addRow('적용 범위', self.scope)
        f.addRow('회차', self.ep_a); f.addRow('끝 회차', self.ep_b); f.addRow('씬', self.scene); f.addRow('날짜', self.d_a); f.addRow('끝 날짜', self.d_b); f.addRow('메모', self.note)
        self.form = f; self.scope.currentIndexChanged.connect(self._scope_ui)
        if x:
            out = x['src'] == cid; self.dir.setCurrentIndex(0 if out else 1); self.dir.setEnabled(False)
            self.other.setCurrentIndex(max(0, self.other.findData(x['dst'] if out else x['src']))); self.other.setEnabled(False)
            self.term.setText(x['term']); self.scope.setCurrentIndex(self.scope.findData(x['scope'])); self.note.setText(x['note'])
            if x['scope'] == 'episode': self.ep_a.setCurrentIndex(max(0, self.ep_a.findData(x['a']))); self.ep_b.setCurrentIndex(max(0, self.ep_b.findData(x['b'])))
            if x['scope'] == 'scene': self.scene.setCurrentIndex(max(0, self.scene.findData(x['a'])))
            if x['scope'] == 'date': self.d_a.setText(x['a']); self.d_b.setText(x['b'])
        self._scope_ui(); f.addRow(_bb(self, '저장'))

    def _scope_ui(self, *_):
        s = self.scope.currentData()
        for wdg, on in ((self.ep_a, s == 'episode'), (self.ep_b, s == 'episode'), (self.scene, s == 'scene'), (self.d_a, s == 'date'), (self.d_b, s == 'date')):
            self.form.setRowVisible(wdg, on)

    def values(self):
        s = self.scope.currentData()
        a, b = {'work': ('', ''), 'episode': (self.ep_a.currentData() or '', self.ep_b.currentData() or ''), 'scene': (self.scene.currentData() or '', ''),
                'date': (self.d_a.text().strip(), self.d_b.text().strip())}[s]
        return s, a, b


class SpeechTab(QWidget):
    """말투(기본·상황/감정별)와 방향 있는 호칭. 내용 검사·추천 없음, 겹치는 범위만 표시."""
    def __init__(self, page):
        super().__init__(); self.page = page; v = QVBoxLayout(self)
        sp = QSplitter(Qt.Vertical); v.addWidget(sp, 1)
        top = QWidget(); tv = QVBoxLayout(top); tv.setContentsMargins(0, 0, 0, 0); sp.addWidget(top)
        tv.addWidget(wl('말투 — 작가가 직접 적은 내용만 저장합니다. 상황을 비우면 기본 말투입니다.', True))
        self.tones = QTableWidget(0, 2); self.tones.setHorizontalHeaderLabels(['상황·감정', '말투']); self.tones.verticalHeader().hide()
        self.tones.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch); self.tones.setSelectionBehavior(QAbstractItemView.SelectRows); self.tones.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tv.addWidget(self.tones, 1)
        r = QHBoxLayout(); tv.addLayout(r)
        self.sit = QLineEdit(); self.sit.setPlaceholderText('상황·감정 (예: 화날 때)'); self.sit.setMaxLength(60); r.addWidget(self.sit)
        self.tone = QLineEdit(); self.tone.setPlaceholderText('말투'); r.addWidget(self.tone, 1)
        b = QPushButton('추가'); b.clicked.connect(self.add_tone); r.addWidget(b)
        b = QPushButton('삭제'); b.clicked.connect(self.del_tone); r.addWidget(b)
        bot = QWidget(); bv = QVBoxLayout(bot); bv.setContentsMargins(0, 0, 0, 0); sp.addWidget(bot)
        bv.addWidget(wl('호칭 — 방향이 있습니다(누가 누구를 부르는지). 같은 방향·겹치는 범위에 서로 다른 호칭이 있으면 "겹침"으로 표시만 합니다.', True))
        self.addr = QTableWidget(0, 5); self.addr.setHorizontalHeaderLabels(['방향', '호칭', '적용 범위', '메모', '확인']); self.addr.verticalHeader().hide()
        self.addr.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.addr.setSelectionBehavior(QAbstractItemView.SelectRows); self.addr.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.addr.itemDoubleClicked.connect(lambda _: self.edit_addr()); bv.addWidget(self.addr, 1)
        r = FlowLayout(); bv.addLayout(r)
        for text, fn in (('호칭 추가…', self.add_addr), ('편집…', self.edit_addr), ('수정 이력', self.history), ('삭제', self.del_addr)):
            b = QPushButton(text); b.clicked.connect(fn); r.addWidget(b)
        r.addStretch()
        b = QPushButton('호칭표 PDF…'); b.clicked.connect(lambda: self.export('pdf')); r.addWidget(b)
        b = QPushButton('호칭표 XLSX…'); b.clicked.connect(lambda: self.export('xlsx')); r.addWidget(b)

    def _w(self): return self.page.app.work

    def fill(self):
        w = self._w(); cid = self.page.cid; self.tones.setRowCount(0); self.addr.setRowCount(0)
        if not (w and cid): return
        for t in w.tones(cid):
            i = self.tones.rowCount(); self.tones.insertRow(i)
            a = QTableWidgetItem(t['situation'] or '기본'); a.setData(Qt.UserRole, t['id']); self.tones.setItem(i, 0, a); self.tones.setItem(i, 1, QTableWidgetItem(t['text']))
        names = {c['id']: c['name'] for c in w.characters(include_deleted=True)}
        bad = {i for pair in w.address_conflicts() for i in pair}
        for x in w.addresses(cid):
            i = self.addr.rowCount(); self.addr.insertRow(i)
            d = QTableWidgetItem(f"{names.get(x['src'], '?')} → {names.get(x['dst'], '?')}"); d.setData(Qt.UserRole, x['id'])
            flag = QTableWidgetItem('겹침' if x['id'] in bad else '')
            if x['id'] in bad: flag.setForeground(QBrush(QColor('#9A6B2E')))
            for c, it in enumerate((d, QTableWidgetItem(x['term']), QTableWidgetItem(w.scope_text(x)), QTableWidgetItem(x['note']), flag)): self.addr.setItem(i, c, it)

    def add_tone(self):
        w = self._w()
        if not (w and self.page.cid and self.tone.text().strip()): return
        w.add_tone(self.page.cid, self.sit.text(), self.tone.text()); self.sit.clear(); self.tone.clear(); self.page.app.changed(); self.fill()

    def del_tone(self):
        r = self.tones.currentRow()
        if r < 0 or not _confirm(self, '말투 삭제', '이 말투 기록을 지웁니다. 원고는 그대로입니다.'): return
        self._w().delete_tone(self.tones.item(r, 0).data(Qt.UserRole), confirmed=True); self.page.app.changed(); self.fill()

    def _sel(self):
        r = self.addr.currentRow(); return self.addr.item(r, 0).data(Qt.UserRole) if r >= 0 else None

    def _save(self, d, id=None):
        s, a, b = d.values()
        try:
            if id: self._w().update_address(id, term=d.term.text(), scope=s, a=a, b=b, note=d.note.text())
            else:
                other = d.other.currentData(); me = self.page.cid
                src, dst = (me, other) if d.dir.currentData() == 'out' else (other, me)
                self._w().add_address(src, dst, d.term.text(), s, a, b, d.note.text())
        except ValueError:
            QMessageBox.warning(self, '호칭', '저장하지 못했습니다. 호칭을 적었는지, 범위(회차 순서·날짜 YYYY-MM-DD)가 맞는지 확인해 주세요.'); return False
        self.page.app.changed(); self.fill(); return True

    def add_addr(self):
        w = self._w()
        if not (w and self.page.cid): return
        if len(w.characters()) < 2: QMessageBox.information(self, '호칭', '상대 인물이 있어야 호칭을 적을 수 있습니다.'); return
        d = AddressDialog(w, self.page.cid, None, self)
        while d.exec() == QDialog.Accepted and not self._save(d): pass

    def edit_addr(self):
        id = self._sel()
        if not id: return
        x = next(a for a in self._w().addresses(self.page.cid) if a['id'] == id)
        d = AddressDialog(self._w(), self.page.cid, x, self)
        while d.exec() == QDialog.Accepted and not self._save(d, id): pass

    def del_addr(self):
        id = self._sel()
        if id and _confirm(self, '호칭 삭제', '이 호칭 기록을 지웁니다(수정 이력에는 남습니다). 원고는 그대로입니다.'):
            self._w().delete_address(id, confirmed=True); self.page.app.changed(); self.fill()

    def history(self):
        id = self._sel()
        if not id: return
        rows = self._w().address_history(id)
        text = '\n'.join(f"{h['at'][:16].replace('T', ' ')}  {h['old'].get('term', '(새로 적음)')} → {'(삭제)' if h['new'].get('deleted') else h['new'].get('term')}" for h in rows)
        QMessageBox.information(self, '호칭 수정 이력', text or '이력이 없습니다.')

    def export(self, kind):
        from ui_storage import ask_save_path
        import address_export
        w = self._w()
        if not w: return
        rows = w.address_table()
        if not rows: QMessageBox.information(self, '호칭표', '적어 둔 호칭이 없습니다.'); return
        path = ask_save_path(self, f'호칭표.{kind}', 'PDF (*.pdf)' if kind == 'pdf' else 'Excel 통합 문서 (*.xlsx)')
        if not path: return
        try:
            data = address_export.pdf_bytes(rows, '호칭표') if kind == 'pdf' else address_export.xlsx_bytes(rows, '호칭표')
            tmp = Path(str(path) + '.tmp'); tmp.write_bytes(data); tmp.replace(path)
        except OSError:
            QMessageBox.warning(self, '호칭표', '파일을 저장하지 못했습니다. 작품은 그대로입니다.'); return
        self.page.app.toast(f'내보내기 완료 · {Path(path).name}')


# ============================================================ 대사
class SwapDialog(QDialog):
    """교체 미리보기 → 승인."""
    def __init__(self, old, new, parent=None):
        super().__init__(parent); self.setWindowTitle('대사 교체 미리보기'); self.resize(560, 320); v = QVBoxLayout(self)
        v.addWidget(wl('원고의 대사 한 개를 아래처럼 바꿉니다. 바꾼 뒤에도 "마지막 교체 실행 취소"로 되돌릴 수 있습니다.'))
        v.addWidget(QLabel('지금 원고')); a = QPlainTextEdit(old); a.setReadOnly(True); v.addWidget(a)
        v.addWidget(QLabel('바꿀 대사')); b = QPlainTextEdit(new); b.setReadOnly(True); v.addWidget(b)
        v.addWidget(_bb(self, '바꾸기'))


class LinesTab(QWidget):
    """기존 대사 읽기·검색·문맥·원고 이동, 대표·대체 대사 보관, 수동 교체(미리보기·승인·실행 취소). 대사 추천 없음."""
    def __init__(self, page):
        super().__init__(); self.page = page; self.last_swap = None; v = QVBoxLayout(self)
        r = QHBoxLayout(); v.addLayout(r)
        self.q = QLineEdit(); self.q.setPlaceholderText('이 인물의 대사에서 찾기'); self.q.setClearButtonEnabled(True); self.q.textChanged.connect(self.fill_dialogues); r.addWidget(self.q, 1)
        self.ep = QComboBox(); self.ep.setToolTip('회차로 거르기'); self.ep.activated.connect(self.fill_dialogues); r.addWidget(self.ep)
        self.dt = QComboBox(); self.dt.addItem('모든 유형', None); [self.dt.addItem(n, k) for k, n in dialogue_types.DTYPES]
        self.dt.setToolTip('작가가 지정한 대사 유형으로 거르기'); self.dt.activated.connect(self.fill_dialogues); r.addWidget(self.dt)
        self.count = QLabel(''); r.addWidget(self.count)
        sp = QSplitter(Qt.Vertical); v.addWidget(sp, 1)
        self.list = QListWidget(); self.list.currentItemChanged.connect(self.show_context); self.list.itemDoubleClicked.connect(lambda _: self.go()); sp.addWidget(self.list)
        self.ctx = QTextBrowser(); sp.addWidget(self.ctx)
        box = QWidget(); bv = QVBoxLayout(box); bv.setContentsMargins(0, 0, 0, 0); sp.addWidget(box)
        r = FlowLayout(); bv.addLayout(r)
        for text, fn in (('원고로 이동', self.go), ('대표 대사로 보관', lambda: self.keep('대표')), ('대체 대사로 보관', lambda: self.keep('대체'))):
            b = QPushButton(text); b.clicked.connect(fn); r.addWidget(b)
        r.addStretch()
        bv.addWidget(wl('보관한 대사 — 직접 적거나 위에서 골라 보관합니다. 보관을 지워도 원고는 그대로입니다.', True))
        self.kept = QTableWidget(0, 3); self.kept.setHorizontalHeaderLabels(['종류', '대사', '원문 연결']); self.kept.verticalHeader().hide()
        self.kept.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch); self.kept.setSelectionBehavior(QAbstractItemView.SelectRows); self.kept.setEditTriggers(QAbstractItemView.NoEditTriggers)
        bv.addWidget(self.kept, 1)
        r = QHBoxLayout(); bv.addLayout(r)
        self.kind = QComboBox(); self.kind.addItems(LINE_KINDS); r.addWidget(self.kind)
        self.new_line = QLineEdit(); self.new_line.setPlaceholderText('직접 적어 보관'); r.addWidget(self.new_line, 1)
        b = QPushButton('보관'); b.clicked.connect(self.add_own); r.addWidget(b)
        r = FlowLayout(); bv.addLayout(r)
        b = QPushButton('선택한 보관 대사로 위 원고 대사 바꾸기…'); b.clicked.connect(self.swap); r.addWidget(b)
        self.undo_btn = QPushButton('마지막 교체 실행 취소'); self.undo_btn.setEnabled(False); self.undo_btn.clicked.connect(self.undo); r.addWidget(self.undo_btn)
        b = QPushButton('보관 삭제'); b.clicked.connect(self.del_kept); r.addWidget(b); r.addStretch()

    def _w(self): return self.page.app.work

    def fill(self):
        w = self._w(); keep = self.ep.currentData()
        self.ep.blockSignals(True); self.ep.clear(); self.ep.addItem('모든 회차', None)
        if w:
            for e in w.episodes(): self.ep.addItem(e['title'], e['id'])
        self.ep.setCurrentIndex(max(0, self.ep.findData(keep)) if keep else 0); self.ep.blockSignals(False)
        self.fill_dialogues(); self.fill_kept()

    def fill_dialogues(self, *_):
        w = self._w(); cid = self.page.cid; self.list.clear(); self.ctx.clear()
        if not (w and cid): self.count.setText(''); return
        rows = w.dialogues(cid, self.q.text()[:200], self.ep.currentData(), self.dt.currentData())
        for d in rows:
            it = QListWidgetItem(f"{d['episode']} · {d['heading']}{dialogue_types.mark(d['dtype'])}   {d['body'][:60]}"); it.setData(Qt.UserRole, (d['block'], d['scene'])); self.list.addItem(it)
        self.count.setText(f'대사 {len(rows)}개')

    def fill_kept(self):
        w = self._w(); cid = self.page.cid; self.kept.setRowCount(0)
        if not (w and cid): return
        for x in w.lines(cid):
            i = self.kept.rowCount(); self.kept.insertRow(i)
            k = QTableWidgetItem(x['kind']); k.setData(Qt.UserRole, x['id']); k.setData(Qt.UserRole + 1, x['text'])
            self.kept.setItem(i, 0, k); self.kept.setItem(i, 1, QTableWidgetItem(x['text'])); self.kept.setItem(i, 2, QTableWidgetItem('있음' if x['block'] else ''))

    def _cur(self):
        it = self.list.currentItem(); return it.data(Qt.UserRole) if it else None

    def show_context(self, *_):
        cur = self._cur(); self.ctx.clear()
        if not cur: return
        w = self._w(); name = self.page.app.char_name
        from html import escape
        html = []
        for b in w.block_context(cur[0]):
            who = escape(name(b['speaker'])) + ': ' if b['speaker'] else ''
            line = who + escape(b['body'])
            html.append(f'<p><b>{line}</b></p>' if b['current'] else f'<p style="color:#7A776B">{line}</p>')
        self.ctx.setHtml(''.join(html))

    def go(self):
        cur = self._cur()
        if cur: self.page.app.open_scene(cur[1]); self.page.app.go('write')

    def keep(self, kind):
        cur = self._cur(); w = self._w()
        if not cur: return
        body = next(d['body'] for d in w.dialogues(self.page.cid) if d['block'] == cur[0])
        w.add_line(self.page.cid, kind, body, cur[0]); self.page.app.changed(); self.fill_kept()

    def add_own(self):
        w = self._w(); t = self.new_line.text().strip()
        if not (w and self.page.cid and t): return
        w.add_line(self.page.cid, self.kind.currentText(), t); self.new_line.clear(); self.page.app.changed(); self.fill_kept()

    def del_kept(self):
        r = self.kept.currentRow()
        if r < 0 or not _confirm(self, '보관 삭제', '보관한 대사를 지웁니다. 원고는 지워지지 않습니다.'): return
        self._w().delete_line(self.kept.item(r, 0).data(Qt.UserRole), confirmed=True); self.page.app.changed(); self.fill_kept()

    def swap(self):
        cur = self._cur(); r = self.kept.currentRow(); w = self._w()
        if not cur or r < 0: QMessageBox.information(self, '대사 교체', '위에서 바꿀 원고 대사를, 아래에서 보관한 대사를 하나씩 골라 주세요.'); return
        if not self.page.app.flush_all(ask=True): return
        new = self.kept.item(r, 0).data(Qt.UserRole + 1); p = w.swap_preview(cur[0], new)
        if p['old'] == new: QMessageBox.information(self, '대사 교체', '지금 원고와 같은 대사입니다.'); return
        if SwapDialog(p['old'], new, self).exec() != QDialog.Accepted: return
        self.last_swap = w.swap_line(cur[0], new, approved=True); self.undo_btn.setEnabled(True)
        self._after_change(cur[1]); self.page.app.toast('원고 대사 1개를 바꿨습니다 (실행 취소 가능)')

    def undo(self):
        if not self.last_swap: return
        if not self.page.app.flush_all(ask=True): return
        try: self._w().undo_swap(self.last_swap)
        except ValueError:
            QMessageBox.warning(self, '실행 취소', '교체한 뒤 그 대사가 다시 바뀌어서 되돌리지 않았습니다. 원고 버전에서 복원할 수 있습니다.'); return
        self.last_swap = None; self.undo_btn.setEnabled(False); self._after_change(None); self.page.app.toast('대사 교체를 되돌렸습니다')

    def _after_change(self, scene):
        app = self.page.app; app.changed()
        if app.editor.scene:      # 열린 씬이 있으면 화면을 원고 데이터로 다시 읽음
            s = app.editor.scene; app.editor.scene = None; app.editor.load_scene(s)
        self.fill()
