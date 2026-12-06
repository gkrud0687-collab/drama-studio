"""11-추가 기기 직접 동기화 화면 (같은 공유기 안, 수동). 환경설정에서 켠 경우에만 열린다.
연결 대기·등록·동기화는 작가가 단추를 누른 동안에만 통신한다. 열린 작품은 먼저 닫는다(받은 내용과 섞이지 않게)."""
import threading
from PySide6.QtCore import Qt, QObject, Signal, QTimer
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, QSpinBox, QPushButton, QComboBox, QTableWidget,
                               QTableWidgetItem, QHeaderView, QAbstractItemView, QDialogButtonBox, QMessageBox, QApplication)

WARN = '시험 기능입니다. 실제 Windows 두 대에서 보안 검증을 마치기 전에는 실제 원고에 쓰지 마세요.'


def lan_addresses():
    """이 PC의 사설 IPv4 주소(화면 안내용). 네트워크 장치 목록만 읽고 통신하지 않는다."""
    try: from PySide6.QtNetwork import QNetworkInterface, QAbstractSocket
    except ImportError: return []      # 보안상 EXE에는 네트워크 부품(QtNetwork)을 넣지 않는다 → 주소는 작가가 ipconfig로 확인
    import ipaddress
    out = []
    for a in QNetworkInterface.allAddresses():
        if a.protocol() != QAbstractSocket.IPv4Protocol: continue
        ip = ipaddress.ip_address(a.toString())
        if ip.is_private and not ip.is_loopback and not ip.is_link_local: out.append(str(ip))
    return out


def _muted(t):
    x = QLabel(t); x.setObjectName('Muted'); x.setWordWrap(True); return x


def need_closed(app, parent):
    """동기화 전에 열린 작품을 저장하고 닫는다. 작가가 취소하면 False."""
    if not app.work: return True
    if QMessageBox.question(parent, '동기화', '동기화하려면 열린 작품을 저장하고 닫아야 합니다. 닫을까요?') != QMessageBox.Yes: return False
    return app.close_work()


class _Bridge(QObject):
    sas = Signal(str)
    event = Signal(str)
    done = Signal(object)


class _Asker:
    """통신 스레드에서 화면의 '같음/다름' 응답을 기다린다(최대 대기 시간 뒤에는 '다름')."""
    def __init__(self, bridge):
        self.bridge = bridge; self.ev = threading.Event(); self.ok = False

    def __call__(self, s):
        self.ev.clear(); self.bridge.sas.emit(s)
        self.ev.wait(600); return self.ok

    def answer(self, ok):
        self.ok = bool(ok); self.ev.set()


class WaitDialog(QDialog):
    """이 PC를 연결 대기 상태로 둔다. mode 'pair'(다른 PC 등록 받기) / 'sync'(등록된 PC의 동기화 요청 받기)."""
    def __init__(self, app, mode, parent=None, port=None, bind='0.0.0.0', allow_loopback=False):
        super().__init__(parent); self.app = app; self.mode = mode
        import syncnet
        self.setWindowTitle('기기 등록 대기' if mode == 'pair' else '동기화 요청 받기'); self.resize(620, 420); v = QVBoxLayout(self)
        v.addWidget(_muted(WARN))
        addrs = lan_addresses()
        port = port or app.settings.get('sync_port')
        self.bridge = _Bridge(); self.ask = _Asker(self.bridge)
        self.bridge.sas.connect(self.show_sas); self.bridge.event.connect(self.add_event)
        self.listener = syncnet.Listener(app.store, syncnet.load_identity(app.store), mode, port=port, bind=bind, confirm=self.ask,
                                         on_event=self.bridge.event.emit, allow_loopback=allow_loopback, label=app.settings.get('sync_label_kind') == 'laptop' and '노트북' or '데스크톱')
        info = QLabel(); info.setObjectName('Heading'); info.setWordWrap(True); v.addWidget(info)
        txt = f"이 PC 주소: {', '.join(addrs) or '(자동 표시 없음 — Windows 명령 프롬프트에서 ipconfig 를 쳐 ‘IPv4 주소’를 확인하세요)'}   포트: {port}"
        if mode == 'pair': txt += f'\n등록 코드: {self.listener.code}'
        info.setText(txt); self.info = info
        v.addWidget(_muted('다른 PC에서 위 주소·포트' + ('·등록 코드를 입력하세요. 두 화면에 뜨는 확인 숫자가 같을 때만 "같음"을 누르세요.' if mode == 'pair'
                                                    else "로 '지금 동기화'를 누르세요. 등록된 기기만 연결됩니다.") + ' 창을 닫으면 대기를 끝냅니다(최대 10분).'))
        self.sas_lbl = QLabel(''); self.sas_lbl.setObjectName('Title'); v.addWidget(self.sas_lbl)
        r = QHBoxLayout(); v.addLayout(r)
        self.same = QPushButton('같음 — 등록'); self.diff = QPushButton('다름 — 거부')
        for b, ok in ((self.same, True), (self.diff, False)): b.setEnabled(False); b.clicked.connect(lambda _=False, ok=ok: self.answer(ok)); r.addWidget(b)
        r.addStretch()
        self.log = QLabel('연결을 기다리는 중…'); self.log.setWordWrap(True); v.addWidget(self.log, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('대기 끝내기'); bb.rejected.connect(self.reject); v.addWidget(bb)
        self.timer = QTimer(self); self.timer.timeout.connect(self.poll); self.timer.start(300)
        self.listener.start()

    def show_sas(self, s):
        self.sas_lbl.setText(f'확인 숫자  {s}'); self.same.setEnabled(True); self.diff.setEnabled(True)

    def answer(self, ok):
        self.same.setEnabled(False); self.diff.setEnabled(False); self.ask.answer(ok)

    def add_event(self, t): self.log.setText(t)

    def poll(self):
        if not self.listener.thread.is_alive():
            self.timer.stop(); self.log.setText(self.log.text() + '\n대기를 마쳤습니다.')

    def done(self, r):
        self.timer.stop(); self.ask.answer(False); self.listener.stop(); self.listener.thread.join(2); super().done(r)


class PairDialog(QDialog):
    """다른 PC(대기 중)에 등록 요청."""
    def __init__(self, app, parent=None, allow_loopback=False):
        super().__init__(parent); self.app = app; self.allow_loopback = allow_loopback; self.peer = None
        self.setWindowTitle('다른 PC 등록'); self.resize(560, 340); v = QVBoxLayout(self); v.addWidget(_muted(WARN))
        f = QFormLayout(); v.addLayout(f)
        self.host = QLineEdit(); self.host.setPlaceholderText('예: 192.168.0.12'); f.addRow('상대 PC 주소', self.host)
        self.port = QSpinBox(); self.port.setRange(1024, 65535); self.port.setValue(app.settings.get('sync_port')); f.addRow('포트', self.port)
        self.code = QLineEdit(); self.code.setMaxLength(6); self.code.setPlaceholderText('상대 화면의 6자리'); f.addRow('등록 코드', self.code)
        self.sas_lbl = QLabel(''); self.sas_lbl.setObjectName('Title'); v.addWidget(self.sas_lbl)
        r = QHBoxLayout(); v.addLayout(r)
        self.go = QPushButton('등록 요청'); self.go.setObjectName('Primary'); self.go.clicked.connect(self.start); r.addWidget(self.go)
        self.same = QPushButton('같음'); self.diff = QPushButton('다름')
        for b, ok in ((self.same, True), (self.diff, False)): b.setEnabled(False); b.clicked.connect(lambda _=False, ok=ok: self.answer(ok)); r.addWidget(b)
        r.addStretch()
        self.msg = _muted('상대 PC에서 먼저 "이 PC를 연결 대기"를 눌러 주세요.'); v.addWidget(self.msg, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); v.addWidget(bb)
        self.bridge = _Bridge(); self.ask = _Asker(self.bridge); self.bridge.sas.connect(self.show_sas); self.bridge.done.connect(self.finished_)

    def start(self):
        import syncnet
        try: syncnet.check_address(self.host.text(), self.allow_loopback)
        except syncnet.SyncError as e: self.msg.setText(str(e)); return
        self.go.setEnabled(False); self.msg.setText('연결 중…')
        ident = syncnet.load_identity(self.app.store); label = '노트북' if self.app.settings.get('sync_label_kind') == 'laptop' else '데스크톱'
        args = (self.app.store, ident, self.host.text().strip(), self.port.value(), self.code.text().strip(), self.ask, label, self.allow_loopback)
        def work():
            try: self.bridge.done.emit(('ok', syncnet.pair(*args)))
            except Exception as e: self.bridge.done.emit(('err', str(e) if isinstance(e, syncnet.SyncError) else '연결하지 못했습니다 (주소·포트·방화벽 확인).'))
        self.thread = threading.Thread(target=work, daemon=True); self.thread.start()

    def show_sas(self, s):
        self.sas_lbl.setText(f'확인 숫자  {s}'); self.msg.setText('상대 PC 화면의 확인 숫자와 같은지 비교하세요.'); self.same.setEnabled(True); self.diff.setEnabled(True)

    def answer(self, ok):
        self.same.setEnabled(False); self.diff.setEnabled(False); self.ask.answer(ok)

    def finished_(self, r):
        kind, val = r; self.go.setEnabled(True)
        if kind == 'ok': self.peer = val; self.msg.setText('등록했습니다. 이제 "지금 동기화"를 쓸 수 있습니다.')
        else: self.msg.setText(val)

    def done(self, r):
        self.ask.answer(False); super().done(r)


CHOICES = {'conflict': (('skip', '그대로 두기'), ('mine', '이 PC 내용으로 맞추기'), ('theirs', '상대 PC 내용으로 맞추기'), ('both', '상대 내용을 충돌 사본으로 받기')),
           'gone_remote': (('skip', '그대로 두기'), ('mine', '상대 PC에 다시 보내기')),
           'gone_local': (('skip', '그대로 두기'), ('theirs', '이 PC로 다시 받기'))}


class SyncDialog(QDialog):
    """등록된 PC와 수동 동기화: 비교(미리보기) → 실행. 충돌·사라진 작품은 작가가 고른 것만 처리(기본 그대로 두기)."""
    def __init__(self, app, parent=None, allow_loopback=False):
        super().__init__(parent); self.app = app; self.allow_loopback = allow_loopback; self.session = None; self.rows = []
        import syncnet
        self.ident = syncnet.load_identity(app.store)
        self.setWindowTitle('지금 동기화'); self.resize(900, 560); v = QVBoxLayout(self); v.addWidget(_muted(WARN))
        f = QHBoxLayout(); v.addLayout(f)
        self.peer = QComboBox()
        for pid, p in self.ident['peers'].items(): self.peer.addItem(f"{p['label'] or '등록 기기'} · {p['fp'][:8]}", pid)
        self.peer.currentIndexChanged.connect(self.fill_addr); f.addWidget(QLabel('기기')); f.addWidget(self.peer)
        self.host = QLineEdit(); self.host.setPlaceholderText('상대 PC 주소'); f.addWidget(self.host, 1)
        self.port = QSpinBox(); self.port.setRange(1024, 65535); f.addWidget(self.port)
        self.cmp = QPushButton('비교하기'); self.cmp.clicked.connect(self.compare); f.addWidget(self.cmp)
        self.table = QTableWidget(0, 3); self.table.setHorizontalHeaderLabels(['작품', '판단', '처리']); self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); v.addWidget(self.table, 1)
        self.msg = _muted('상대 PC에서 먼저 "동기화 요청 받기"를 눌러 주세요. 바뀐 쪽만 옮기며, 덮어쓰기 전에 받는 쪽 작품을 먼저 백업합니다. 시간이나 기기 종류로 덮어쓰지 않습니다.'); v.addWidget(self.msg)
        bb = QDialogButtonBox(); self.run_btn = bb.addButton('동기화 실행', QDialogButtonBox.AcceptRole); self.run_btn.setEnabled(False); self.run_btn.clicked.connect(self.run)
        bb.addButton('닫기', QDialogButtonBox.RejectRole).clicked.connect(self.reject); v.addWidget(bb)
        self.fill_addr()

    def fill_addr(self, *_):
        p = self.ident['peers'].get(self.peer.currentData() or '', {})
        self.host.setText(p.get('host', '')); self.port.setValue(p.get('port') or self.app.settings.get('sync_port'))

    def _titles(self):
        t = {}
        for r in self.app.store.listing()[0] + self.app.store.listing(archived=True)[0] + self.app.store.listing(trash=True)[0]: t[r['id']] = r['title']
        return t

    def compare(self):
        import syncnet
        pid = self.peer.currentData()
        if not pid: self.msg.setText('등록된 기기가 없습니다.'); return False
        try:
            p = self.ident['peers'][pid]; p['host'] = syncnet.check_address(self.host.text(), self.allow_loopback); p['port'] = self.port.value()
            syncnet.save_identity(self.app.store, self.ident)
            if self.session: self.session.close()
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try: self.session = syncnet.Session(self.app.store, self.ident, pid, self.allow_loopback); plan = self.session.plan()
            finally: QApplication.restoreOverrideCursor()
        except Exception as e:
            self.session = None; self.msg.setText(str(e) if isinstance(e, syncnet.SyncError) else '연결하지 못했습니다 (상대 PC 대기·주소·포트·방화벽 확인).'); return False
        import syncplan
        titles = self._titles(); self.rows = plan; self.table.setRowCount(len(plan)); self.combos = {}
        for i, (wid, a) in enumerate(plan):
            self.table.setItem(i, 0, QTableWidgetItem(titles.get(wid, '상대 PC의 작품 (받으면 제목 표시)')))
            self.table.setItem(i, 1, QTableWidgetItem(syncplan.ACTIONS[a]))
            if a in CHOICES:
                cb = QComboBox(); [cb.addItem(t, k) for k, t in CHOICES[a]]; self.table.setCellWidget(i, 2, cb); self.combos[wid] = cb
            else: self.table.setItem(i, 2, QTableWidgetItem('-' if a == 'same' else '자동'))
        n = sum(1 for _, a in plan if a != 'same')
        self.msg.setText(f'바뀐 작품 {n}개 · 같은 작품 {len(plan) - n}개. 충돌은 고르기 전까지 그대로 둡니다.'); self.run_btn.setEnabled(True); return True

    def run(self):
        if not self.session: return
        choices = {wid: cb.currentData() for wid, cb in self.combos.items()}
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try: res = self.session.run(choices)
        finally: QApplication.restoreOverrideCursor()
        self.session.close(); self.session = None; self.run_btn.setEnabled(False); self.results = res
        titles = self._titles(); self.table.setRowCount(len(res))
        for i, (wid, a, why) in enumerate(res):
            self.table.setItem(i, 0, QTableWidgetItem(titles.get(wid, wid[:8]))); self.table.setItem(i, 1, QTableWidgetItem(a)); self.table.setItem(i, 2, QTableWidgetItem(why))
            self.table.removeCellWidget(i, 2)
        fails = sum(1 for r in res if r[2].startswith('실패'))
        self.msg.setText(f'동기화를 마쳤습니다. 처리 {len(res)}건' + (f', 실패 {fails}건(정상본 유지)' if fails else '') + '.')
        if 'both' in choices.values(): self.msg.setText(self.msg.text() + "\n충돌 사본은 백업·동기화 → 안전 관리 → '작품 비교'에서 원래 작품과 글자 단위로 비교할 수 있습니다.")
        import time; self.app.settings.set('sync_last', int(time.time())); self.app.settings.save()

    def done(self, r):
        if self.session:
            try: self.session.close()
            except Exception: pass
        super().done(r)
