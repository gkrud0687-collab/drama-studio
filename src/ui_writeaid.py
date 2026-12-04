"""10 집필 보조 창: 인물별 대사·대사 모아보기, 장소 사용 현황, 미등록 인물/장소, 예상 러닝타임, 분량 비교, 복선 집계, 북마크.
원고·씬 정보·설정 자료에 작가가 적은 것만 센다. 분석·추천 없음."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget, QTableWidget, QTableWidgetItem, QHeaderView, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPushButton, QSpinBox, QFormLayout, QComboBox, QDialogButtonBox, QMessageBox, QInputDialog, QSplitter,
                               QAbstractItemView)
import writeaid


def _table(headers):
    t = QTableWidget(0, len(headers)); t.setHorizontalHeaderLabels(headers); t.verticalHeader().hide()
    t.setEditTriggers(QAbstractItemView.NoEditTriggers); t.setSelectionBehavior(QAbstractItemView.SelectRows); t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch); return t


def _fill(t, rows):
    t.setRowCount(len(rows))
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            it = QTableWidgetItem(str(v)); t.setItem(i, j, it)
            if isinstance(v, (int, float)): it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    t.resizeColumnsToContents(); t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)


class WriteAidDialog(QDialog):
    def __init__(self, app, parent=None, tab=0):
        super().__init__(parent); self.app = app; self.w = app.work
        self.setWindowTitle('집필 보조'); self.resize(980, 640); v = QVBoxLayout(self)
        n = QLabel('원고의 화자·글자와 작가가 입력한 씬 정보·설정 자료만 셉니다. 문체·감정 분석이나 추천은 하지 않습니다.'); n.setObjectName('Muted'); n.setWordWrap(True); v.addWidget(n)
        self.tabs = QTabWidget(); v.addWidget(self.tabs, 1)
        self._lines_tab(); self._places_tab(); self._unreg_tab(); self._runtime_tab(); self._volume_tab(); self._foreshadow_tab(); self._bookmark_tab(); self._revmark_tab(); self._kept_tab()
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); v.addWidget(bb)
        self.tabs.setCurrentIndex(tab); self.refresh()

    # ---------------------------------------------------------------- 대사
    def _lines_tab(self):
        w = QWidget(); l = QVBoxLayout(w); top = QHBoxLayout(); l.addLayout(top)
        self.ep = QComboBox(); self.ep.addItem('전체 회차', '')
        for e in self.w.episodes(): self.ep.addItem(e['title'], e['id'])
        self.ep.currentIndexChanged.connect(self.refresh); top.addWidget(QLabel('범위')); top.addWidget(self.ep)
        self.q = QLineEdit(); self.q.setPlaceholderText('고른 인물의 대사에서 찾기'); self.q.setClearButtonEnabled(True); self.q.textChanged.connect(self.show_lines); top.addWidget(self.q, 1)
        sp = QSplitter(Qt.Vertical); l.addWidget(sp, 1)
        self.stats = _table(['인물', '등록', '대사 수', '글자(공백 포함)', '글자(공백 제외)', '등장 씬', '대사 비중 %', '첫 대사'])
        self.stats.itemSelectionChanged.connect(self.show_lines); sp.addWidget(self.stats)
        self.lines = QListWidget(); self.lines.setWordWrap(True); self.lines.itemDoubleClicked.connect(lambda it: self.goto(it.data(Qt.UserRole))); sp.addWidget(self.lines)
        l.addWidget(self._muted('대사를 두 번 누르면 그 씬을 엽니다. 비중은 공백 제외 글자 수 기준입니다.'))
        self.tabs.addTab(w, '인물별 대사')

    def _places_tab(self):
        w = QWidget(); l = QVBoxLayout(w)
        sp = QSplitter(Qt.Vertical); l.addWidget(sp, 1)
        self.places = _table(['장소', '설정 자료에 등록', '씬 수']); self.places.itemSelectionChanged.connect(self.show_place_scenes); sp.addWidget(self.places)
        self.place_scenes = QListWidget(); self.place_scenes.itemDoubleClicked.connect(lambda it: self.goto(it.data(Qt.UserRole))); sp.addWidget(self.place_scenes)
        l.addWidget(self._muted("장소는 씬 정보의 '장소' 칸에 적은 그대로 묶습니다. 비슷한 이름을 합치지 않습니다."))
        self.tabs.addTab(w, '장소 사용')

    def _unreg_tab(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(QLabel('등장인물에 없는 화자 (이름만 적은 대사)')); self.un_people = _table(['화자 이름', '대사 수', '첫 대사']); l.addWidget(self.un_people, 1)
        l.addWidget(QLabel("설정 자료 '장소'에 없는 장소")); self.un_places = _table(['장소', '씬 수']); l.addWidget(self.un_places, 1)
        l.addWidget(self._muted('자동으로 등록하지 않습니다. 필요하면 등장인물·작품 기획 화면에서 직접 등록하세요.'))
        self.tabs.addTab(w, '미등록 인물·장소')

    def _runtime_tab(self):
        w = QWidget(); l = QVBoxLayout(w); f = QFormLayout(); l.addLayout(f); c = writeaid.runtime_config(self.w)
        self.cpm = QSpinBox(); self.cpm.setRange(0, 2000); self.cpm.setSpecialValueText('정하지 않음'); self.cpm.setSuffix(' 자/분'); self.cpm.setValue(c['cpm'] or 0)
        self.act = QSpinBox(); self.act.setRange(0, 600); self.act.setSuffix(' 초'); self.act.setValue(c['action_sec'])
        self.scn = QSpinBox(); self.scn.setRange(0, 600); self.scn.setSuffix(' 초'); self.scn.setValue(c['scene_sec'])
        f.addRow('분당 대사 글자 수 (공백 제외)', self.cpm); f.addRow('지문 한 줄(블록)당 시간', self.act); f.addRow('씬 하나당 추가 시간', self.scn)
        b = QPushButton('이 값으로 저장·계산'); b.clicked.connect(self.save_runtime); l.addWidget(b)
        self.rt_total = QLabel(); self.rt_total.setObjectName('Heading'); l.addWidget(self.rt_total)
        self.rt = _table(['회차', '대사 글자(공백 제외)', '지문 블록', '씬', '예상 분']); l.addWidget(self.rt, 1)
        l.addWidget(self._muted('예상 러닝타임 = 대사 글자 수 ÷ 분당 글자 수 + (지문 블록 × 지문 시간 + 씬 × 씬 시간). 작가가 정한 값으로만 계산하며 실제 상영 시간이 아닙니다.'))
        self.tabs.addTab(w, '예상 러닝타임')

    def _volume_tab(self):
        from ui_records import Chart, _pal
        w = QWidget(); l = QVBoxLayout(w); top = QHBoxLayout(); l.addLayout(top)
        self.vol_basis = QComboBox()
        for k, t in (('chars_ns', '글자(공백 제외)'), ('chars', '글자(공백 포함)'), ('dialogue_ns', '대사 글자'), ('action_ns', '지문 등 글자'), ('scenes', '씬 수')): self.vol_basis.addItem(t, k)
        self.vol_basis.currentIndexChanged.connect(self.refresh_volume); top.addWidget(QLabel('비교 기준')); top.addWidget(self.vol_basis); top.addStretch()
        self.vol_avg = QLabel(); top.addWidget(self.vol_avg)
        self.vol_chart = Chart('hbar', _pal(self.app), 180); self.vol_chart.empty_text = '회차가 없습니다.'; self.vol_chart.clicked.connect(self.open_episode); l.addWidget(self.vol_chart, 1)
        self.vol = _table(['회차', '씬', '블록', '글자(공백 포함)', '글자(공백 제외)', '대사 글자', '지문 등 글자', '대사 비율 %', '평균 대비 %']); l.addWidget(self.vol, 1)
        self.vol.itemDoubleClicked.connect(lambda it: self.open_episode(self._vol[it.row()]['episode']))
        l.addWidget(self._muted('회차별 분량을 나란히 보여 줄 뿐 많고 적음을 판정하거나 권장 분량을 제시하지 않습니다. 평균은 글자가 있는 회차만으로 냅니다. 막대나 행을 누르면 그 회차 첫 씬을 엽니다.'))
        self.tabs.addTab(w, '분량 비교')

    def _foreshadow_tab(self):
        w = QWidget(); l = QVBoxLayout(w); top = QHBoxLayout(); l.addLayout(top)
        self.fs_filter = QComboBox()
        for k, t in (('', '전체'), ('미회수', '미회수'), ('회수', '회수'), ('보류', '보류'), ('notes', '확인할 것 있음')): self.fs_filter.addItem(t, k)
        self.fs_filter.currentIndexChanged.connect(self.refresh_foreshadow); top.addWidget(QLabel('보기')); top.addWidget(self.fs_filter)
        self.fs_secret = QPushButton('비밀 자료 포함'); self.fs_secret.setCheckable(True); self.fs_secret.setChecked(True); self.fs_secret.toggled.connect(self.refresh_foreshadow); top.addWidget(self.fs_secret)
        top.addStretch(); self.fs_sum = QLabel(); self.fs_sum.setObjectName('Heading'); top.addWidget(self.fs_sum)
        sp = QSplitter(Qt.Vertical); l.addWidget(sp, 1)
        self.fs = _table(['복선', '상태', '등록 위치', '예정 회수', '실제 회수 위치', '회차 간격', '확인']); sp.addWidget(self.fs)
        self.fs.itemDoubleClicked.connect(lambda it: self.open_foreshadow(it.column()))
        self.fs_ep = _table(['등록 회차', '미회수', '회수', '보류']); sp.addWidget(self.fs_ep); sp.setSizes([420, 160])
        r = QHBoxLayout(); l.addLayout(r)
        for t, col in (('등록 위치 열기', 2), ('회수 위치 열기', 4)):
            b = QPushButton(t); b.clicked.connect(lambda _=False, c=col: self.open_foreshadow(c)); r.addWidget(b)
        r.addStretch()
        l.addWidget(self._muted("작품 기획 → 설정 자료 '복선'에 작가가 적은 상태·위치만 셉니다. 상태를 자동으로 바꾸지 않으며, '확인'은 위치와 상태가 서로 맞지 않을 때만 표시합니다. 행을 두 번 누르면 등록 위치(회수 칸에서는 회수 위치)를 엽니다."))
        self.tabs.addTab(w, '복선 집계')

    def refresh_volume(self, *_):
        self._vol, avg = writeaid.volume_compare(self.w); k = self.vol_basis.currentData()
        _fill(self.vol, [(r['title'], r['scenes'], r['blocks'], r['chars'], r['chars_ns'], r['dialogue_ns'], r['action_ns'], r['dialogue_pct'],
                          '-' if r['vs_avg'] is None else r['vs_avg']) for r in self._vol])
        self.vol_chart.set_items([(r['episode'], r['title'], r[k], f"{r['title']} · {self.vol_basis.currentText()} {r[k]:,}", set()) for r in self._vol])
        self.vol_avg.setText(f'회차 평균(공백 제외) {avg:,}자' if avg else '아직 글자가 없습니다')

    def open_episode(self, eid):
        for e in self.w.episodes():
            if e['id'] == eid:
                sc = self.w.scenes(eid)
                if sc: self.goto(sc[0]['id'])
                return

    def refresh_foreshadow(self, *_):
        rows, sm, by_ep = writeaid.foreshadow_report(self.w, include_secret=self.fs_secret.isChecked()); f = self.fs_filter.currentData()
        self._fs = [r for r in rows if not f or (f == 'notes' and r['notes']) or r['status'] == f]
        _fill(self.fs, [(r['title'] + (' (비밀)' if r['secret'] else ''), r['status'], r['planted_label'] or '(미지정)', r['plan'], r['payoff_label'] or '-',
                         '-' if r['gap'] is None else f"{r['gap']}회 뒤" if r['gap'] > 0 else '같은 회차' if r['gap'] == 0 else f"{-r['gap']}회 앞", ' · '.join(r['notes'])) for r in self._fs])
        _fill(self.fs_ep, [(e['title'], e['미회수'], e['회수'], e['보류']) for e in by_ep])
        self.fs_sum.setText(f"미회수 {sm['미회수']} · 회수 {sm['회수']} · 보류 {sm['보류']} · 위치 미지정 {sm['unplaced']} · 확인 {sm['notes']}")

    def open_foreshadow(self, col):
        i = self.fs.currentRow()
        if not (0 <= i < len(self._fs)): return
        r = self._fs[i]; sid = r['payoff'] if col == 4 else r['planted']
        if sid: self.goto(sid)

    def _bookmark_tab(self):
        w = QWidget(); l = QVBoxLayout(w)
        self.bm = QListWidget(); self.bm.itemDoubleClicked.connect(self.open_bookmark); l.addWidget(self.bm, 1)
        r = QHBoxLayout(); l.addLayout(r)
        for t, fn in (('열기', self.open_bookmark), ('이름 바꾸기…', self.rename_bookmark), ('지우기', self.delete_bookmark)):
            b = QPushButton(t); b.clicked.connect(lambda _=False, f=fn: f()); r.addWidget(b)
        r.addStretch()
        l.addWidget(self._muted("대본 집필 화면의 '북마크' 단추로 지금 커서 위치를 저장합니다. 씬을 지우면 북마크는 '지워진 씬'으로 남고 열리지 않습니다."))
        self.tabs.addTab(w, '북마크')

    def _revmark_tab(self):
        w = QWidget(); l = QVBoxLayout(w); top = QHBoxLayout(); l.addLayout(top)
        self.rv_open = QPushButton('남은 것만'); self.rv_open.setCheckable(True); self.rv_open.setChecked(True); self.rv_open.toggled.connect(self.refresh_revmarks); top.addWidget(self.rv_open)
        top.addStretch(); self.rv_sum = QLabel(); self.rv_sum.setObjectName('Heading'); top.addWidget(self.rv_sum)
        self.rv = _table(['위치', '표시한 글자', '메모', '상태']); self.rv.itemDoubleClicked.connect(lambda *_: self.open_revmark()); l.addWidget(self.rv, 1)
        r = QHBoxLayout(); l.addLayout(r)
        for t, fn in (('열기', self.open_revmark), ('완료/되돌리기', self.toggle_revmark), ('메모 고치기…', self.edit_revmark), ('지우기', self.delete_revmark)):
            b = QPushButton(t); b.clicked.connect(lambda _=False, f=fn: f()); r.addWidget(b)
        r.addStretch()
        l.addWidget(self._muted("대본 집필 화면의 '수정 표시' 단추로 고칠 곳을 표시합니다. 표시는 원고 글자를 바꾸지 않으며, 글자를 많이 고치면 표시 위치가 조금 어긋날 수 있습니다."))
        self.tabs.addTab(w, '수정 표시')

    def _kept_tab(self):
        w = QWidget(); l = QVBoxLayout(w); top = QHBoxLayout(); l.addLayout(top)
        self.kp_kind = QComboBox(); [self.kp_kind.addItem(t, k) for k, t in (('', '대표·대체 모두'), ('대체', '대체 대사'), ('대표', '대표 대사'))]
        self.kp_kind.currentIndexChanged.connect(self.refresh_kept); top.addWidget(self.kp_kind)
        self.kp_q = QLineEdit(); self.kp_q.setPlaceholderText('보관 대사·메모·인물 이름에서 찾기'); self.kp_q.setClearButtonEnabled(True); self.kp_q.textChanged.connect(self.refresh_kept); top.addWidget(self.kp_q, 1)
        self.kp = _table(['인물', '종류', '보관한 대사', '원문 대사', '메모']); self.kp.itemDoubleClicked.connect(lambda *_: self.open_kept()); l.addWidget(self.kp, 1)
        l.addWidget(self._muted('등장인물 → 말투·호칭·대사에서 작가가 보관한 대표·대체 대사를 모아 봅니다. 원문 대사가 연결된 것은 두 번 누르면 그 씬을 엽니다. 원고 교체는 인물 화면에서 미리보기·승인 후에만 합니다.'))
        self.tabs.addTab(w, '대사 보관함')

    def refresh_revmarks(self, *_):
        self._rv = writeaid.revmarks(self.w, include_done=not self.rv_open.isChecked()); c = writeaid.mark_counts(self.w)
        _fill(self.rv, [(f"{r['episode_title']} · {r['heading']}" + (' [지워진 씬]' if r['missing'] else ''), r['excerpt'] or '(줄 전체)', r['note'], '완료' if r['done'] else '남음') for r in self._rv])
        self.rv_sum.setText(f"수정 표시 남음 {c['revmarks_open']} / 전체 {c['revmarks']} · 북마크 {c['bookmarks']}")

    def _rvsel(self):
        i = self.rv.currentRow(); return self._rv[i] if 0 <= i < len(self._rv) else None

    def open_revmark(self):
        r = self._rvsel()
        if r and not r['missing']: self.goto(r['scene'], r['pos'])

    def toggle_revmark(self):
        r = self._rvsel()
        if r: writeaid.update_revmark(self.w, r['id'], done=not r['done']); self.app.changed(); self.refresh_revmarks()

    def edit_revmark(self):
        r = self._rvsel()
        if not r: return
        t, ok = QInputDialog.getText(self, '수정 표시 메모', '메모 (500자 이내)', text=r['note'])
        if ok: writeaid.update_revmark(self.w, r['id'], note=t[:500]); self.app.changed(); self.refresh_revmarks()

    def delete_revmark(self):
        r = self._rvsel()
        if r: writeaid.delete_revmark(self.w, r['id']); self.app.changed(); self.refresh_revmarks()

    def refresh_kept(self, *_):
        self._kp = writeaid.kept_lines(self.w, self.kp_kind.currentData() or None, self.kp_q.text())
        _fill(self.kp, [(r['name'], r['kind'], r['text'], ('(원문이 지워짐)' if r['source_missing'] else r['source']), r['note']) for r in self._kp])

    def open_kept(self):
        i = self.kp.currentRow()
        if 0 <= i < len(self._kp) and self._kp[i]['scene']: self.goto(self._kp[i]['scene'])

    def _muted(self, t):
        x = QLabel(t); x.setObjectName('Muted'); x.setWordWrap(True); return x

    # ---------------------------------------------------------------- 채우기
    def refresh(self, *_):
        self._stats = writeaid.line_stats(self.w, self.ep.currentData() or None)
        _fill(self.stats, [(r['name'] or '(이름 없음)', '예' if r['registered'] else '미등록', r['lines'], r['chars'], r['chars_ns'], r['scenes'], r['share'],
                            ' · '.join(r['first']) if r['first'] else '') for r in self._stats])
        self._places = writeaid.place_usage(self.w)
        _fill(self.places, [(r['place'], '-' if r['blank'] else ('예' if r['registered'] else '미등록'), len(r['scenes'])) for r in self._places])
        ppl, pl = writeaid.unregistered(self.w)
        _fill(self.un_people, [(r['name'], r['lines'], ' · '.join(r['first']) if r['first'] else '') for r in ppl])
        _fill(self.un_places, [(r['place'], len(r['scenes'])) for r in pl])
        self.refresh_runtime(); self.refresh_volume(); self.refresh_foreshadow(); self.refresh_bookmarks(); self.refresh_revmarks(); self.refresh_kept(); self.show_lines()

    def show_lines(self, *_):
        self.lines.clear(); i = self.stats.currentRow()
        if i < 0 or i >= len(self._stats): return
        for et, h, sid, body in writeaid.lines_of(self.w, self._stats[i]['key'], self.q.text()):
            it = QListWidgetItem(f'{et} · {h}\n  {body}'); it.setData(Qt.UserRole, sid); self.lines.addItem(it)

    def show_place_scenes(self):
        self.place_scenes.clear(); i = self.places.currentRow()
        if i < 0 or i >= len(self._places): return
        for et, h, sid in self._places[i]['scenes']:
            it = QListWidgetItem(f'{et} · {h}'); it.setData(Qt.UserRole, sid); self.place_scenes.addItem(it)

    def refresh_runtime(self):
        rows, total = writeaid.runtime(self.w)
        _fill(self.rt, [(r['title'], r['dialogue_chars'], r['action_blocks'], r['scenes'], '미산정' if r['minutes'] is None else r['minutes']) for r in rows])
        self.rt_total.setText('예상 러닝타임: 미산정 (분당 글자 수를 정해 주세요)' if total is None else f'예상 러닝타임 합계: 약 {total}분 (추정)')

    def save_runtime(self):
        writeaid.set_runtime_config(self.w, self.cpm.value() or None, self.act.value(), self.scn.value()); self.app.changed(); self.refresh_runtime()

    def refresh_bookmarks(self):
        self.bm.clear(); self._bms = writeaid.bookmarks(self.w)
        for b in self._bms:
            it = QListWidgetItem(f"{b['label'] or '(이름 없음)'} — {b['episode_title']} · {b['heading']}" + ('  [지워진 씬]' if b['missing'] else '')); it.setData(Qt.UserRole, b['id']); self.bm.addItem(it)

    def _bm(self):
        i = self.bm.currentRow(); return self._bms[i] if 0 <= i < len(self._bms) else None

    def open_bookmark(self, *_):
        b = self._bm()
        if not b or b['missing']: return
        self.goto(b['scene'], b['pos'])

    def rename_bookmark(self):
        b = self._bm()
        if not b: return
        t, ok = QInputDialog.getText(self, '북마크 이름', '이름 (100자 이내)', text=b['label'])
        if ok: writeaid.rename_bookmark(self.w, b['id'], t[:100]); self.app.changed(); self.refresh_bookmarks()

    def delete_bookmark(self):
        b = self._bm()
        if b: writeaid.delete_bookmark(self.w, b['id']); self.app.changed(); self.refresh_bookmarks()

    def goto(self, sid, pos=None):
        if not sid: return
        self.app.open_scene(sid)
        if pos is not None:
            ed = self.app.editor.editor; c = ed.textCursor(); c.setPosition(max(0, min(pos, ed.document().characterCount() - 1))); ed.setTextCursor(c); ed.ensureCursorVisible()
        self.accept()
