"""저장·백업 화면 (11, 12-14), 휴지통 관리 창 (2-7, 2-10 A), 원고 버전 창.
네트워크 없음. 파일은 데이터 폴더와 사용자가 대화상자에서 직접 고른 경로만 읽고 쓴다.
* 기본 화면: C안 안전 관리 대시보드. '상세 관리'(A안)와 '기기 연결'(B안, 동기화 꺼짐 안내) 탭.
* 동기화(11-추가)는 환경설정에서 켠 경우에만 '기기 연결' 탭에서 쓴다. 통신은 ui_sync·syncnet이 단추를 누른 동안에만 한다."""
import shutil
from datetime import datetime, timezone
from pathlib import Path
from PySide6.QtCore import Qt, QStandardPaths
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton, QTabWidget, QTableWidget, QTableWidgetItem,
                               QHeaderView, QAbstractItemView, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QPlainTextEdit, QComboBox,
                               QCheckBox, QListWidget, QListWidgetItem, QMessageBox, QFileDialog, QInputDialog, QLabel, QTreeWidget, QTreeWidgetItem,
                               QSplitter)
from ui_pages import label, panel, confirm
from ui_theme import STATUS, asset_path
from ui_export import unique_path, safe_write
from storage import TRASH_CHOICES, EMPTY_PHRASE, plan_move, copy_data_folder, remove_old_data
from app_store import FolderPassword, cloud_folder_warning

KIND_NAMES = {'auto': '자동(하루 1회)', 'manual': '수동', 'snapshot': '복원 전 안전 백업', 'recovery': '복구 전 보관', 'backup': '이전 형식 백업'}
KIND_COLORS = {'auto': STATUS['info'], 'manual': STATUS['success'], 'snapshot': STATUS['warn'], 'recovery': STATUS['wait'], 'backup': STATUS['offline']}
PROBLEMS = {'package too large': '파일이 너무 큽니다 (1GB 초과).', 'not a backup package': '드라마 집필실 백업 파일이 아닙니다.',
            'unsafe entry': '허용되지 않는 항목(링크·과대 항목)이 들어 있습니다.', 'unexpected entry': '알 수 없는 항목이 들어 있습니다.',
            'bad manifest': '백업 설명 파일이 올바르지 않습니다.', 'manifest does not match contents': '설명 파일과 실제 내용이 다릅니다.',
            'bad manifest entry': '작품 항목 정보가 올바르지 않습니다.'}


def local_time(ts):
    if ts is None: return '-'
    if isinstance(ts, str):
        try: return datetime.fromisoformat(ts).astimezone().strftime('%Y-%m-%d %H:%M')
        except ValueError: return ts
    return datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M')


def human_size(n):
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB': return f'{n:.0f} {unit}' if unit == 'B' else f'{n:.1f} {unit}'
        n /= 1024


def ask_save_path(parent, suggested, filt):
    """저장 위치는 사용자가 고른다. 같은 이름이 있으면 기본은 새 이름."""
    start = str(Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)) / suggested)
    path, _ = QFileDialog.getSaveFileName(parent, '저장 위치와 파일 이름', start, filt, options=QFileDialog.DontConfirmOverwrite)
    if not path: return None
    p = Path(path)
    if p.suffix.lower() != Path(suggested).suffix.lower(): p = p.with_name(p.name + Path(suggested).suffix)
    if p.exists():
        box = QMessageBox(parent); box.setWindowTitle('같은 이름의 파일'); box.setText(f'"{p.name}" 파일이 이미 있습니다.')
        new = unique_path(p); box.setInformativeText(f'기본으로 새 이름 "{new.name}"(으)로 저장합니다.')
        b_new = box.addButton('새 이름으로 저장', QMessageBox.AcceptRole); b_over = box.addButton('덮어쓰기', QMessageBox.DestructiveRole); box.addButton('취소', QMessageBox.RejectRole)
        box.setDefaultButton(b_new); box.exec()
        if box.clickedButton() is b_new: return new
        if box.clickedButton() is b_over: return p
        return None
    return p


def breakable(path):
    """12-16: 긴 경로가 화면 폭을 늘리지 않게 폴더 구분 기호 뒤에 줄바꿈 자리(보이지 않는 글자)를 넣는다. 화면 표시용으로만 쓴다."""
    s = str(path)
    for ch in ('\\', '/', '_', '-', '.'): s = s.replace(ch, ch + '\u200b')
    return s


def tag_item(kind):
    it = QTableWidgetItem(KIND_NAMES.get(kind, kind)); c = QColor(KIND_COLORS.get(kind, STATUS['offline']))
    c.setAlpha(90); it.setBackground(c); return it


# ======================================================================= backup page
class BackupPage(QWidget):
    TABS = ('dashboard', 'detail', 'device')

    def __init__(self, app):
        super().__init__(); self.app = app; self.rows = []
        lay = QVBoxLayout(self)
        from ui_header import PageTitle; lay.addWidget(PageTitle('backup', '백업·동기화'))
        self.sub = label('', 'Muted'); lay.addWidget(self.sub)
        self.tabs = QTabWidget(); lay.addWidget(self.tabs, 1)
        self.tabs.addTab(self._dashboard(), '안전 관리'); self.tabs.addTab(self._detail(), '상세 관리'); self.tabs.addTab(self._device(), '기기 연결')
        v = app.settings.get('backup_view'); self.tabs.setCurrentIndex(self.TABS.index(v) if v in self.TABS else 0)
        self.tabs.currentChanged.connect(self._tab_changed)

    def _tab_changed(self, i):
        self.app.settings.set('backup_view', self.TABS[i]); self.app.settings.save(); self.refresh()

    # ------------------------------------------------------------ C안: 안전 관리
    def _dashboard(self):
        w = QWidget(); l = QVBoxLayout(w)
        grid = QGridLayout(); l.addLayout(grid); self.cards = {}
        for i, (key, title) in enumerate((('save', '저장 상태'), ('backup', '마지막 백업'), ('sync', '동기화'), ('folder', '데이터 폴더'), ('disk', '남은 저장 공간'), ('trash', '휴지통'))):
            f, fl = panel(); fl.addWidget(label(title, 'Muted')); v = label('-', 'Heading'); v.setWordWrap(True); v.setMinimumWidth(80); fl.addWidget(v); self.cards[key] = v   # 긴 경로도 카드 폭을 늘리지 않음(전체는 풍선 도움말)
            grid.addWidget(f, i // 3, i % 3)
        self.advice = label('', None); l.addWidget(self.advice)
        row = QHBoxLayout(); l.addLayout(row)
        for text, fn, name in (('지금 백업', self.manual, 'Primary'), ('작품 백업 파일 만들기', self.export_package, None), ('백업 파일에서 복원', self.import_package, None)):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
            if name: b.setObjectName(name)
        row.addStretch()
        row = QHBoxLayout(); l.addLayout(row)
        for text, fn in (('휴지통 관리', self.open_trash), ('원고 버전', self.open_versions), ('작품 비교', self.open_compare), ('저장 위치 변경', self.move_folder), ('보안 정책 보기', self.show_policy)):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        row.addStretch(); l.addStretch()
        return w

    # ------------------------------------------------------------ A안: 상세 관리
    def _detail(self):
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(label('백업 기록 (현재 작품)', 'Heading'))
        sp = QSplitter(Qt.Horizontal); l.addWidget(sp, 1)
        self.table = QTableWidget(0, 3); self.table.setHorizontalHeaderLabels(['날짜', '유형', '크기']); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.SingleSelection); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide(); self.table.itemSelectionChanged.connect(self.show_detail); sp.addWidget(self.table)
        f, fl = panel(); sp.addWidget(f); sp.setSizes([600, 320])
        fl.addWidget(label('백업 상세', 'Heading')); self.detail = label('백업을 선택하세요.'); self.detail.setMinimumHeight(self.detail.fontMetrics().lineSpacing() * 5); self.detail.setAlignment(Qt.AlignTop); fl.addWidget(self.detail)
        b = QPushButton('파일 검사'); b.clicked.connect(self.verify); fl.addWidget(b)
        self.verify_label = label('', 'Muted'); fl.addWidget(self.verify_label)
        b = QPushButton('이 백업으로 복원'); b.setObjectName('Primary'); b.clicked.connect(self.restore); fl.addWidget(b); fl.addStretch()
        row = QHBoxLayout(); l.addLayout(row)
        b = QPushButton('지금 수동 백업'); b.clicked.connect(self.manual); row.addWidget(b); row.addStretch()
        self.over = label('', 'Muted'); l.addWidget(self.over)
        return w

    # ------------------------------------------------------------ B안: 기기 연결 (11-추가, 같은 공유기 안 수동 동기화)
    def _device(self):
        w = QWidget(); l = QVBoxLayout(w)
        f, fl = panel(QHBoxLayout); l.addWidget(f)
        for a in ('device_desktop', 'device_laptop'):
            p = Path(__file__).resolve().parent / 'assets' / 'device' / f'{a}.png'
            if p.is_file():
                im = QLabel(); im.setPixmap(QPixmap(str(p)).scaledToHeight(96, Qt.SmoothTransformation)); fl.addWidget(im)
        col = QVBoxLayout(); fl.addLayout(col, 1)
        self.dev_head = label('', 'Heading'); col.addWidget(self.dev_head)
        self.dev_text = label(''); self.dev_text.setWordWrap(True); col.addWidget(self.dev_text)
        self.dev_list = QListWidget(); self.dev_list.setMaximumHeight(140); l.addWidget(self.dev_list)
        r = QHBoxLayout(); l.addLayout(r); self.dev_btns = []
        for t, fn in (('이 PC를 연결 대기 (등록 받기)', lambda: self.sync_wait('pair')), ('다른 PC 등록…', self.sync_pair), ('동기화 요청 받기', lambda: self.sync_wait('sync')),
                      ('지금 동기화…', self.sync_now), ('등록 해제', self.sync_forget)):
            b = QPushButton(t); b.clicked.connect(lambda _=False, f=fn: f()); r.addWidget(b); self.dev_btns.append(b)
        r.addStretch()
        l.addWidget(label('다른 PC로 옮기는 다른 방법: "작품 백업 파일 만들기"로 만든 파일을 직접 옮겨 "백업 파일에서 복원"을 사용하세요.', 'Muted'))
        l.addStretch(); return w

    def refresh_device(self):
        on = self.app.settings.get('sync_enabled')
        peers = {}
        if on:
            try:
                import syncnet; peers = (syncnet.load_identity(self.app.store, create=False) or {}).get('peers', {})
            except Exception: peers = {}
        self.dev_head.setText('기기 직접 동기화: ' + ('켜짐 (같은 공유기 안 · 수동)' if on else '꺼짐'))
        if on:
            last = self.app.settings.get('sync_last')
            import time
            self.dev_text.setText('단추를 누른 동안에만 통신합니다. 등록된 두 기기끼리 TLS 1.3 암호화로 직접 연결하고, 외부 서버·중계·클라우드는 쓰지 않습니다.\n'
                                  f"등록 기기 {len(peers)}대 · 마지막 동기화 {time.strftime('%Y-%m-%d %H:%M', time.localtime(last)) if last else '없음'}\n"
                                  '시험 기능: 실제 Windows 두 대에서 보안 검증을 마치기 전에는 실제 원고에 쓰지 마세요.')
        else:
            self.dev_text.setText('등록된 기기 없음 · 통신 없음.\n동기화가 꺼진 상태에서 이 프로그램은 네트워크 통신을 전혀 하지 않습니다.\n'
                                  '환경설정 → 기기 및 동기화에서 켤 수 있습니다(같은 공유기 안 수동 동기화). 외부 서버·클라우드 저장·제3자 중계는 쓰지 않습니다.')
        self.dev_list.clear(); self._peers = list(peers.items())
        for pid, p in self._peers: self.dev_list.addItem(f"{p.get('label') or '등록 기기'} · 인증서 지문 {p['fp'][:16]}… · {p.get('host') or '주소 미입력'}")
        self.dev_list.setVisible(on)
        for b in self.dev_btns: b.setVisible(on)
        self.dev_btns[2].setEnabled(bool(peers)); self.dev_btns[3].setEnabled(bool(peers)); self.dev_btns[4].setEnabled(bool(peers))

    def sync_wait(self, mode):
        import ui_sync
        if not ui_sync.need_closed(self.app, self): return False
        try: dlg = ui_sync.WaitDialog(self.app, mode, self)
        except OSError as e: QMessageBox.warning(self, '연결 대기', f'이 포트를 열 수 없습니다. 환경설정에서 포트를 바꿔 보세요.\n(원인: {e})'); return False
        except Exception as e:     # 화면이 아무 말 없이 안 뜨는 일이 없게 원인을 보여 준다(원고 내용 없음)
            QMessageBox.warning(self, '연결 대기', f'연결 대기를 시작하지 못했습니다.\n원인: {type(e).__name__}: {e}'); return False
        dlg.setWindowModality(Qt.ApplicationModal); dlg.show(); dlg.raise_(); dlg.activateWindow()
        dlg.exec(); self.refresh(); return True

    def sync_pair(self):
        import ui_sync
        try: dlg = ui_sync.PairDialog(self.app, self)
        except Exception as e: QMessageBox.warning(self, '기기 등록', f'등록 창을 열지 못했습니다.\n원인: {type(e).__name__}: {e}'); return
        dlg.exec(); self.refresh()

    def sync_now(self):
        import ui_sync
        if not ui_sync.need_closed(self.app, self): return False
        ui_sync.SyncDialog(self.app, self).exec(); self.refresh(); self.app.refresh_sync_status(); return True

    def sync_forget(self):
        i = self.dev_list.currentRow()
        if not (0 <= i < len(self._peers)): QMessageBox.information(self, '등록 해제', '해제할 기기를 고르세요.'); return
        pid, p = self._peers[i]
        if QMessageBox.question(self, '등록 해제', f"'{p.get('label') or '등록 기기'}' 등록을 해제할까요?\n이후 그 기기는 연결할 수 없습니다. 어느 쪽의 원고도 지우지 않습니다.") != QMessageBox.Yes: return
        import syncnet; syncnet.remove_peer(self.app.store, syncnet.load_identity(self.app.store), pid); self.refresh()

    # ------------------------------------------------------------ refresh
    def refresh(self):
        st = self.app.store; s = self.app.settings
        saved_at = None
        if self.app.work:
            try: saved_at = self.app.work.flags().get('modified')
            except Exception: saved_at = None
        self.cards['save'].setText(self.app.save_status_text() + (f'\n마지막 저장 {local_time(saved_at)}' if saved_at else ''))
        self.cards['backup'].setText(local_time(st.last_backup_time()))
        self.sub.setText('원고는 이 기기의 데이터 폴더에만 암호화되어 저장됩니다. ' + ('동기화는 켜져 있으며, 기기 연결 탭의 단추를 누른 동안에만 등록된 기기와 통신합니다.' if self.app.settings.get('sync_enabled') else '동기화는 꺼져 있고 이 화면은 통신하지 않습니다.'))
        self.cards['sync'].setText(('켜짐 · 수동 (단추를 누를 때만 통신)' if self.app.settings.get('sync_enabled') else '꺼짐 · 통신 없음')); self.refresh_device()
        self.cards['folder'].setText(breakable(st.root)); self.cards['folder'].setToolTip(str(st.root))
        try: self.cards['disk'].setText(human_size(shutil.disk_usage(st.root).free))
        except OSError: self.cards['disk'].setText('확인 불가')
        try: trash = st.trash_rows(s.get('trash_days'))[0]
        except Exception: trash = []
        days = s.get('trash_days')
        self.cards['trash'].setText(f"{len(trash)}개 · {'보관 기간 ' + str(days) + '일' if days else '기간 제한 없음'}")
        tips = []
        if cloud_folder_warning(st.root): tips.append('데이터 폴더가 클라우드 동기화 폴더로 보입니다. 원고가 그 서비스로 전송될 수 있으니 로컬 폴더로 옮기는 것을 권장합니다.')
        last = st.last_backup_time()
        if last is None: tips.append('아직 백업이 없습니다. "지금 백업"을 눌러 주세요.')
        elif (datetime.now().timestamp() - last) > 7 * 86400: tips.append('마지막 백업이 7일 이상 지났습니다.')
        if any(r['expired'] for r in trash): tips.append('보관 기간이 지난 휴지통 작품이 있습니다. 자동 영구 삭제는 꺼져 있으므로 직접 정리하거나 그대로 둘 수 있습니다.')
        self.advice.setText('\n'.join(tips) or '안전 상태 양호 · 저장과 백업이 정상입니다.')
        self.advice.setStyleSheet(f"color: {STATUS['warn'] if tips else STATUS['success']};")
        self.refresh_table()

    def refresh_table(self):
        self.table.setRowCount(0); self.rows = []; w = self.app.work
        self.detail.setText('백업을 선택하세요.'); self.verify_label.setText('')
        if not w: self.over.setText('열린 작품이 없습니다.'); return
        self.rows = list(reversed(self.app.store.backup_details(w.id)))
        for r in self.rows:
            i = self.table.rowCount(); self.table.insertRow(i)
            self.table.setItem(i, 0, QTableWidgetItem(local_time(r['mtime']))); self.table.setItem(i, 1, tag_item(r['kind'])); self.table.setItem(i, 2, QTableWidgetItem(human_size(r['size'])))
        over = self.app.store.auto_backups_over_limit(w.id)
        self.over.setText(f'보관 개수(10개)를 넘은 자동 백업 {len(over)}개가 있습니다. 자동 삭제는 하지 않습니다.' if over else '자동 백업은 변경이 있는 날 하루 1회 만들어지며, 수동 백업은 자동으로 지우지 않습니다.')

    def current_row(self):
        i = self.table.currentRow(); return self.rows[i] if 0 <= i < len(self.rows) else None

    def show_detail(self):
        r = self.current_row(); self.verify_label.setText('')
        if not r: self.detail.setText('백업을 선택하세요.'); return
        self.detail.setText(f"유형: {KIND_NAMES.get(r['kind'], r['kind'])}\n만든 시각: {local_time(r['mtime'])}\n크기: {human_size(r['size'])}\n작품: {self.app.work.info()['title']}")

    def verify(self):
        r = self.current_row()
        if not r: return
        ok, text = self.app.store.verify_backup(self.app.work.id, r['name'])
        self.verify_label.setText(text); self.verify_label.setStyleSheet(f"color: {STATUS['success'] if ok else STATUS['error']};")

    # ------------------------------------------------------------ actions
    def manual(self):
        w = self.app.work
        if not w: QMessageBox.information(self, '수동 백업', '먼저 작품을 열어 주세요.'); return
        if not self.app.flush_all(ask=True): return
        with self.app.store.write_guard(w.id): self.app.store.manual_backup(w.id)
        self.app.toast('수동 백업 완료'); self.refresh()

    def restore(self):
        w = self.app.work; r = self.current_row()
        if not w or not r: return
        ok, text = self.app.store.verify_backup(w.id, r['name'])
        if not ok: QMessageBox.warning(self, '백업 복원', '이 백업 파일은 열 수 없습니다. 복원하지 않았습니다.'); return
        if not confirm(self, '백업 복원', f"현재 작품을 {local_time(r['mtime'])} 백업({text})으로 되돌립니다.\n현재 상태는 '복원 전 안전 백업'으로 먼저 보관됩니다. 진행할까요?"): return
        if not self.app.flush_all(ask=True): return
        self.app.store.restore_snapshot(w.id, r['name'])   # 내부에서 잠금을 잡는다
        self.app.reopen_work(); self.app.toast('복원 완료 · 이전 상태는 안전 백업으로 보관됨')

    def export_package(self):
        d = PackageDialog(self.app, self)
        if d.exec() != QDialog.Accepted: return
        ids, nb = d.selected()
        if not ids: return
        if not self.app.flush_all(ask=True): return
        pos = self.app.settings.get('work_pos') if d.positions.isChecked() else None
        try: raw = self.app.store.export_package(ids, nb, pos)
        except Exception: QMessageBox.warning(self, '백업 파일', '작품 파일을 검사하는 중 문제가 있어 만들지 않았습니다.'); return
        path = ask_save_path(self, f"드라마집필실 백업 {datetime.now().strftime('%Y%m%d')}.dsbackup", '드라마 집필실 백업 (*.dsbackup)')
        if not path: return
        try: safe_write(path, raw)
        except OSError: QMessageBox.warning(self, '백업 파일', '파일을 저장하지 못했습니다. 다른 위치를 선택해 주세요.'); return
        QMessageBox.information(self, '백업 파일', f'작품 {len(ids)}개를 담았습니다.\n이 파일은 데이터 폴더 비밀번호로 암호화된 상태 그대로이며, 복원할 때 같은 비밀번호가 필요합니다.')

    def import_package(self):
        path, _ = QFileDialog.getOpenFileName(self, '백업 파일 선택', '', '드라마 집필실 백업 (*.dsbackup)')
        if not path: return
        p = Path(path)
        try:
            if p.is_symlink() or p.stat().st_size > 1024 ** 3: raise ValueError('package too large')
            raw = p.read_bytes()
        except (OSError, ValueError): QMessageBox.warning(self, '복원', '파일을 읽을 수 없거나 너무 큽니다.'); return
        pw, ok = QInputDialog.getText(self, '백업 파일 비밀번호', '이 백업을 만들 때 쓰던 데이터 폴더 비밀번호', QLineEdit.Password)
        if not ok: return
        try: info = self.app.store.inspect_package(raw, pw)
        except ValueError as e: QMessageBox.warning(self, '복원 검사 실패', PROBLEMS.get(str(e), '백업 파일을 검사할 수 없습니다.') + '\n아무것도 바꾸지 않았습니다.'); return
        d = ImportDialog(info, self)
        if d.exec() != QDialog.Accepted: return
        modes = d.modes()
        if self.app.work and modes.get(self.app.work.id) == 'replace':
            if not self.app.flush_all(ask=True): return
            cur = self.app.work.id; self.app.close_work()
        else: cur = None
        try: results = self.app.store.import_package(raw, pw, modes)
        except Exception: QMessageBox.warning(self, '복원', '복원 중 문제가 있었습니다. 기존 작품은 그대로입니다.'); results = []
        if d.restore_pos.isChecked():
            import workpos
            for k, v in self.app.store.package_positions(info, results).items(): workpos.remember(self.app.settings, k, v)
            self.app.settings.save()
        if cur: self.app.open_work(cur, go_editor=False); self.app.go('backup')
        names = {it['id']: it['title'] or it['id'][:8] for it in info['works']}
        QMessageBox.information(self, '복원 결과', '\n'.join(f"{names.get(a, '이름 모음집')}: {t}" for a, b, t in results) or '복원한 항목이 없습니다.')
        self.refresh(); self.app.home.refresh()

    def open_trash(self):
        TrashDialog(self.app, self).exec(); self.refresh(); self.app.home.refresh()

    def open_compare(self, a=None, b=None):
        """두 작품(예: 원래 작품과 충돌 사본) 글자 차이 비교 — 읽기 전용."""
        from ui_workdiff import WorkDiffDialog
        WorkDiffDialog(self.app, self, a, b).exec()

    def open_versions(self):
        if not self.app.work: QMessageBox.information(self, '원고 버전', '먼저 작품을 열어 주세요.'); return
        VersionsDialog(self.app, self).exec()

    def show_policy(self):
        d = QDialog(self); d.setWindowTitle('보안 정책'); d.resize(720, 560); l = QVBoxLayout(d)
        t = QPlainTextEdit(); t.setReadOnly(True)
        try: t.setPlainText((Path(__file__).resolve().parent / 'assets' / 'security_policy.md').read_text(encoding='utf-8'))
        except OSError: t.setPlainText('정책 파일을 찾을 수 없습니다.')
        l.addWidget(t); bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(d.reject); l.addWidget(bb); d.exec()

    def move_folder(self):
        st = self.app.store; src = Path(st.root)
        QMessageBox.information(self, '저장 위치 변경', '새 위치로 모든 작품·백업을 복사하고 하나하나 검사한 뒤 전환합니다.\n원래 위치의 파일은 전환 후 따로 확인했을 때만 지웁니다.\n비어 있는 새 폴더를 선택해 주세요.')
        dst = QFileDialog.getExistingDirectory(self, '새 데이터 폴더 선택')
        if not dst: return
        if cloud_folder_warning(dst) and QMessageBox.warning(self, '클라우드 동기화 폴더 경고', '선택한 폴더가 클라우드 동기화 폴더로 보입니다.\n원고가 그 서비스로 전송될 수 있습니다. 그래도 사용할까요?',
                                                             QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes: return
        try: files = plan_move(src, dst)
        except ValueError as e:
            QMessageBox.warning(self, '저장 위치 변경', {'destination not empty': '새 폴더가 비어 있지 않습니다.', 'nested folder': '현재 폴더 안이나 바깥 상위 폴더는 선택할 수 없습니다.',
                                                     'linked destination': '바로가기(링크) 폴더는 사용할 수 없습니다.'}.get(str(e), '이 폴더는 사용할 수 없습니다.')); return
        size = sum(p.stat().st_size for p in files)
        try:
            if shutil.disk_usage(Path(dst)).free < size * 1.1: QMessageBox.warning(self, '저장 위치 변경', '새 위치의 남은 공간이 부족합니다.'); return
        except OSError: pass
        if not confirm(self, '저장 위치 변경', f'파일 {len(files)}개({human_size(size)})를 복사합니다.\n{src}\n→ {dst}\n진행할까요?'): return
        cur = self.app.work.id if self.app.work else None
        if cur and not self.app.close_work(): return
        try:
            copied = copy_data_folder(src, dst, st.password, FolderPassword.verify)
        except Exception:
            QMessageBox.warning(self, '저장 위치 변경', '복사 또는 검사에 실패했습니다. 새 위치에 만든 파일은 지웠고, 원래 위치를 계속 사용합니다.')
            if cur: self.app.open_work(cur, go_editor=False); self.app.go('backup')
            return
        from app_store import StudioCatalog
        self.app.store = StudioCatalog(dst, st.password)
        self.app.settings.set('data_folder', str(dst)); self.app.settings.save()
        if cur and self.app._exists(cur): self.app.open_work(cur, go_editor=False)
        self.app.go('backup')
        if confirm(self, '원래 위치 정리', f'새 위치로 전환했습니다 (파일 {len(copied)}개 검사 완료).\n원래 위치의 같은 파일을 지울까요?\n지우지 않으면 그대로 남습니다. 내용이 같은 파일만 지웁니다.'):
            removed = remove_old_data(src, dst, copied, confirmed=True)
            QMessageBox.information(self, '원래 위치 정리', f'{len(removed)}개 파일을 지웠습니다.')
        self.refresh()


# ======================================================================= package choice
class PackageDialog(QDialog):
    def __init__(self, app, parent=None):
        super().__init__(parent); self.setWindowTitle('작품 백업 파일 만들기'); self.resize(460, 480); l = QVBoxLayout(self)
        l.addWidget(label('백업 파일에 담을 작품을 고르세요. 휴지통의 작품도 고를 수 있습니다.'))
        self.list = QListWidget(); l.addWidget(self.list, 1)
        rows = app.store.listing()[0] + app.store.listing(archived=True)[0] + app.store.listing(trash=True)[0]
        for r in rows:
            it = QListWidgetItem(r['title'] + ('  (휴지통)' if r.get('trashed_at') else '')); it.setData(Qt.UserRole, r['id'])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Checked); self.list.addItem(it)
        row = QHBoxLayout(); l.addLayout(row)
        for text, state in (('모두 선택', Qt.Checked), ('모두 해제', Qt.Unchecked)):
            b = QPushButton(text); b.clicked.connect(lambda _=False, s=state: [self.list.item(i).setCheckState(s) for i in range(self.list.count())]); row.addWidget(b)
        row.addStretch()
        self.namebook = QCheckBox('이름 모음집도 함께 담기'); l.addWidget(self.namebook)
        self.positions = QCheckBox('작업 위치도 함께 담기 (다른 PC에서 이어 쓰기용, 작품 ID·숫자만)'); self.positions.setChecked(True); l.addWidget(self.positions)
        l.addWidget(label('파일에는 암호화된 작품 파일과 검사값만 들어갑니다 (제목 등 평문 없음).', 'Muted'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.button(QDialogButtonBox.Ok).setText('확인'); bb.button(QDialogButtonBox.Cancel).setText('취소'); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); l.addWidget(bb)

    def selected(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count()) if self.list.item(i).checkState() == Qt.Checked], self.namebook.isChecked()


def _facts_text(f):
    if not f: return '정보 없음'
    return f"수정 {local_time(f['modified']) if f.get('modified') else '-'} · 회차 {f.get('episodes')} · 씬 {f.get('scenes')} · 인물 {f.get('characters')}"


class ImportDialog(QDialog):
    """2-8 다른 PC에서 가져오기: 검사 결과, 이 PC와의 관계(새 작품·이름 같은 다른 작품·같은 내용·충돌), 복원 방법 선택. 자동 덮어쓰기·병합 없음."""
    def __init__(self, info, parent=None):
        super().__init__(parent); self.setWindowTitle('백업 파일 검사 결과'); self.resize(920, 460); l = QVBoxLayout(self)
        l.addWidget(label(f"만든 시각: {local_time(info['created'])} · 작품 {len(info['works'])}개"))
        self.table = QTableWidget(0, 4); self.table.setHorizontalHeaderLabels(['작품', '검사', '이 PC와 비교', '복원 방법'])
        hh = self.table.horizontalHeader(); hh.setSectionResizeMode(QHeaderView.ResizeToContents); hh.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.verticalHeader().hide(); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.setWordWrap(True); l.addWidget(self.table, 1); self.combos = {}
        for it in info['works']:
            i = self.table.rowCount(); self.table.insertRow(i)
            self.table.setItem(i, 0, QTableWidgetItem(it['title'] or '(열 수 없음)'))
            self.table.setItem(i, 1, QTableWidgetItem('정상' if it['ok'] else it['problem']))
            if not it['ok']: rel = '-'
            elif it['exists'] and it.get('same_content'): rel = '같은 작품이 이미 있고 내용도 같습니다 (중복)'
            elif it['exists']: rel = f"같은 작품이지만 내용이 다릅니다 (충돌)\n백업 파일: {_facts_text(it.get('facts'))}\n이 PC: {_facts_text(it.get('local'))}"
            elif it.get('same_title'): rel = '제목이 같은 다른 작품이 있습니다. 별개 작품으로 등록됩니다.'
            else: rel = f"새 작품 · {_facts_text(it.get('facts'))}"
            self.table.setItem(i, 2, QTableWidgetItem(rel))
            if it['ok'] and it['exists']:
                c = QComboBox()
                if it.get('same_content'): c.addItem('건너뛰기 (기본, 내용 같음)', 'skip'); c.addItem('새 작품으로 따로 복원', 'new')
                else: c.addItem('새 작품으로 따로 복원 (기본)', 'new'); c.addItem('기존 작품 교체 (먼저 백업)', 'replace'); c.addItem('건너뛰기 (기존 유지)', 'skip')
                self.table.setCellWidget(i, 3, c); self.combos[it['id']] = c
            else: self.table.setItem(i, 3, QTableWidgetItem('복원' if it['ok'] else '복원하지 않음'))
        self.table.resizeRowsToContents()
        nb = info.get('namebook')
        if nb: l.addWidget(label('이름 모음집: ' + ('기존 것을 유지 (덮어쓰지 않음)' if nb['exists'] else '함께 복원') if nb['ok'] else '이름 모음집: 검사값 불일치로 복원하지 않음', 'Muted'))
        self.restore_pos = QCheckBox(f"작업 위치도 복원 (백업에 담긴 작품 {len(info.get('positions') or {})}개의 마지막 메뉴·씬·커서)"); l.addWidget(self.restore_pos)
        self.restore_pos.setChecked(bool(info.get('positions'))); self.restore_pos.setEnabled(bool(info.get('positions')))
        l.addWidget(label('같은 작품이 이미 있으면 자동으로 덮어쓰거나 합치지 않습니다. 원래 백업 파일은 바뀌지 않습니다. 인터넷 연결은 필요 없습니다.', 'Muted'))
        bb = QDialogButtonBox(); bb.addButton('복원', QDialogButtonBox.AcceptRole); bb.addButton('취소', QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); l.addWidget(bb)
        if not any(it['ok'] for it in info['works']) and not (nb and nb['ok']): bb.buttons()[0].setEnabled(False)

    def modes(self):
        return {id: c.currentData() for id, c in self.combos.items()}


# ======================================================================= trash
class TrashDialog(QDialog):
    def __init__(self, app, parent=None):
        super().__init__(parent); self.app = app; self.rows = []
        self.setWindowTitle('휴지통 관리'); self.resize(820, 520); l = QVBoxLayout(self)
        top = QHBoxLayout(); l.addLayout(top)
        top.addWidget(QLabel('보관 기간'))
        self.days = QComboBox()
        for d in TRASH_CHOICES: self.days.addItem(f'{d}일' if d else '기간 제한 없음', d)
        self.days.setCurrentIndex(max(0, self.days.findData(app.settings.get('trash_days')))); self.days.currentIndexChanged.connect(self.save_settings); top.addWidget(self.days)
        self.auto = QCheckBox('보관 기간이 지나면 자동 영구 삭제'); self.auto.setChecked(app.settings.get('trash_auto_delete')); self.auto.toggled.connect(self.toggle_auto); top.addWidget(self.auto)
        top.addStretch()
        self.search = QLineEdit(); self.search.setPlaceholderText('제목 검색'); self.search.textChanged.connect(self.fill); top.addWidget(self.search)
        self.table = QTableWidget(0, 5); self.table.setHorizontalHeaderLabels(['작품', '유형', '삭제한 시각', '보관 예정일', '크기'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.ExtendedSelection); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        l.addWidget(self.table, 1)
        self.note = label('', 'Muted'); l.addWidget(self.note)
        row = QHBoxLayout(); l.addLayout(row)
        b = QPushButton('선택 작품 복원'); b.setObjectName('Primary'); b.clicked.connect(self.restore); row.addWidget(b)
        b = QPushButton('선택 작품 영구 삭제'); b.setObjectName('Danger'); b.clicked.connect(self.delete); row.addWidget(b)
        b = QPushButton('휴지통 비우기'); b.setObjectName('Danger'); b.clicked.connect(self.empty); row.addWidget(b); row.addStretch()
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); row.addWidget(bb)
        self.load()

    def save_settings(self):
        self.app.settings.set('trash_days', self.days.currentData()); self.app.settings.save(); self.load()

    def toggle_auto(self, on):
        if on and not confirm(self, '자동 영구 삭제', '보관 기간이 지난 휴지통 작품을 프로그램 시작 시 자동으로 영구 삭제합니다.\n영구 삭제한 작품은 되돌릴 수 없습니다 (백업 파일은 남습니다). 켤까요?'):
            self.auto.blockSignals(True); self.auto.setChecked(False); self.auto.blockSignals(False); return
        self.app.settings.set('trash_auto_delete', bool(on)); self.app.settings.save(); self.load()

    def load(self):
        try: self.rows, errors = self.app.store.trash_rows(self.days.currentData())
        except Exception: self.rows, errors = [], []
        self.fill()
        self.note.setText(('자동 영구 삭제: 켜짐' if self.auto.isChecked() else '자동 영구 삭제: 꺼짐 (기본) · 보관 기간이 지나도 직접 지우기 전까지 남습니다.')
                          + ' · 영구 삭제해도 백업 파일은 남습니다.' + (f' · 읽을 수 없는 작품 파일 {len(errors)}개' if errors else ''))

    def fill(self):
        q = self.search.text().strip().casefold(); self.table.setRowCount(0); self.shown = []
        for r in self.rows:
            if q and q not in r['title'].casefold(): continue
            i = self.table.rowCount(); self.table.insertRow(i); self.shown.append(r)
            until = local_time(r['until']) if r['until'] else '기간 제한 없음'
            vals = [r['title'], r['type'], local_time(r.get('trashed_at')), until + (' (지남)' if r['expired'] else ''), human_size(r['size'])]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 3 and r['expired']: it.setForeground(QColor(STATUS['error']))
                self.table.setItem(i, c, it)
        if not self.shown:
            self.table.insertRow(0); it = QTableWidgetItem('휴지통이 비어 있습니다.' if not self.rows else '검색 결과가 없습니다.'); it.setFlags(Qt.NoItemFlags); self.table.setItem(0, 0, it)

    def picked(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}); return [self.shown[i] for i in rows if i < len(self.shown)]

    def restore(self):
        rs = self.picked()
        if not rs: return
        if not confirm(self, '작품 복원', f'{len(rs)}개 작품을 휴지통에서 복원합니다.'): return
        import ui_bulk
        def back(w):
            w.trash(False)
            if w is not self.app.work: w.save()
        res = ui_bulk.run(self, '작품 복원', rs, lambda r: self.app.with_work(r['id'], back), name=lambda r: r['title'], fail_text='복원하지 못함')
        if len(rs) > 1 or res['failed']: QMessageBox.information(self, '작품 복원', ui_bulk.summary(res, '복원'))
        self.load()

    def delete(self):
        rs = self.picked()
        if len(rs) != 1: QMessageBox.information(self, '영구 삭제', '영구 삭제는 한 번에 한 작품씩 합니다. 작품 하나를 선택해 주세요.'); return
        r = rs[0]
        if self.app.work and self.app.work.id == r['id']: QMessageBox.information(self, '영구 삭제', '지금 열려 있는 작품입니다.'); return
        text, ok = QInputDialog.getText(self, '영구 삭제', f"'{r['title']}'을(를) 영구 삭제합니다. 되돌릴 수 없습니다.\n백업 파일은 남습니다.\n확인을 위해 작품 제목을 그대로 입력하세요.")
        if not ok: return
        if text != r['title']: QMessageBox.warning(self, '영구 삭제', '제목이 일치하지 않아 삭제하지 않았습니다.'); return
        try: self.app.store.permanent_delete(r['id'], text, confirmed=True)
        except Exception: QMessageBox.warning(self, '영구 삭제', '삭제하지 못했습니다. 작품은 그대로입니다.')
        self.load()

    def empty(self):
        if not self.rows: return
        text, ok = QInputDialog.getText(self, '휴지통 비우기', f"휴지통의 작품 {len(self.rows)}개를 모두 영구 삭제합니다. 되돌릴 수 없습니다 (백업 파일은 남습니다).\n확인을 위해 '{EMPTY_PHRASE}'를 입력하세요.")
        if not ok: return
        if text != EMPTY_PHRASE: QMessageBox.warning(self, '휴지통 비우기', '문구가 일치하지 않아 비우지 않았습니다.'); return
        import ui_bulk
        try: rows = self.app.store.trash_rows(0)[0]
        except Exception: QMessageBox.warning(self, '휴지통 비우기', '휴지통 목록을 읽지 못했습니다. 아무것도 지우지 않았습니다.'); return
        res = ui_bulk.run(self, '휴지통 비우기', rows, lambda r: self.app.store.permanent_delete(r['id'], r['title'], confirmed=True),
                          name=lambda r: r['title'], fail_text='삭제하지 못함(그대로 남음)')
        QMessageBox.information(self, '휴지통 비우기', ui_bulk.summary(res, '영구 삭제'))
        self.load()


# ======================================================================= manuscript versions
class VersionsDialog(QDialog):
    def __init__(self, app, parent=None):
        super().__init__(parent); self.app = app; self.diff = []
        self.setWindowTitle('원고 버전'); self.resize(980, 600); l = QHBoxLayout(self)
        left = QVBoxLayout(); l.addLayout(left, 2)
        left.addWidget(label('저장한 버전', 'Heading'))
        self.list = QListWidget(); self.list.currentRowChanged.connect(self.compare); left.addWidget(self.list, 1)
        self.info = label('', 'Muted'); left.addWidget(self.info)
        row = QHBoxLayout(); left.addLayout(row)
        b = QPushButton('지금 버전 저장'); b.setObjectName('Primary'); b.clicked.connect(lambda: self.save()); row.addWidget(b)
        b = QPushButton('삭제'); b.setObjectName('Danger'); b.clicked.connect(self.delete); row.addWidget(b)
        right = QVBoxLayout(); l.addLayout(right, 3)
        right.addWidget(label('현재 원고와 비교 (바뀐 씬만, 글자 비교)', 'Heading'))
        self.tree = QTreeWidget(); self.tree.setHeaderLabels(['씬', '상태']); self.tree.setRootIsDecorated(False); self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch); self.tree.header().setStretchLastSection(False); self.tree.currentItemChanged.connect(self.show_scene); right.addWidget(self.tree, 1)
        self.text = QPlainTextEdit(); self.text.setReadOnly(True); right.addWidget(self.text, 2)
        row = QHBoxLayout(); right.addLayout(row)
        self.restore_btn = QPushButton('이 씬을 이 버전으로 복원'); self.restore_btn.clicked.connect(self.restore); row.addWidget(self.restore_btn); row.addStretch()
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); row.addWidget(bb)
        self.fill()

    def fill(self):
        self.list.clear(); self.vs = self.app.work.versions()
        for v in self.vs:
            it = QListWidgetItem(f"{v['name']}  ·  {local_time(v['created'])}"); it.setToolTip(v['note']); self.list.addItem(it)
        if not self.vs: self.info.setText('아직 저장한 버전이 없습니다. 중요한 수정 전에 버전을 저장해 두세요. 버전은 자동으로 지워지지 않습니다.')
        self.compare()

    def current(self):
        i = self.list.currentRow(); return self.vs[i] if 0 <= i < len(self.vs) else None

    def compare(self, *_):
        self.tree.clear(); self.text.clear(); v = self.current(); self.restore_btn.setEnabled(False)
        if not v: return
        self.info.setText(v['note'] or '메모 없음')
        self.app.editor_flush()
        self.diff = self.app.work.compare_versions(v['id'])
        for sid, heading, state, lines in self.diff:
            it = QTreeWidgetItem([heading, state]); it.setData(0, Qt.UserRole, sid); self.tree.addTopLevelItem(it)
        if not self.diff: self.text.setPlainText('이 버전과 현재 원고가 같습니다.')

    def show_scene(self, it, _prev=None):
        if not it: self.restore_btn.setEnabled(False); return
        sid = it.data(0, Qt.UserRole); entry = next((d for d in self.diff if d[0] == sid), None)
        if not entry: return
        self.text.setPlainText('\n'.join(('버전에만 있음: ' + x[1:]) if x.startswith('-') else ('현재에만 있음: ' + x[1:]) if x.startswith('+') else x for x in entry[3]))
        self.restore_btn.setEnabled(entry[2] == '바뀜')

    def ask_name(self):
        d = QDialog(self); d.setWindowTitle('버전 저장'); f = QFormLayout(d)
        name = QLineEdit(); name.setMaxLength(100); note = QPlainTextEdit(); note.setFixedHeight(80)
        f.addRow('버전 이름', name); f.addRow('메모', note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.button(QDialogButtonBox.Ok).setText('저장'); bb.button(QDialogButtonBox.Cancel).setText('취소'); bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); f.addRow(bb)
        if d.exec() != QDialog.Accepted: return None, ''
        return name.text(), note.toPlainText()[:2000]

    def save(self, name=None, note=''):
        if name is None: name, note = self.ask_name()
        if not name or not name.strip(): return
        if not self.app.flush_all(ask=True): return
        try: self.app.work.save_version(name, note); self.app.work.save()
        except Exception: QMessageBox.warning(self, '버전 저장', '버전을 저장하지 못했습니다.'); return
        self.app.toast('원고 버전 저장 완료'); self.fill(); self.list.setCurrentRow(0)

    def delete(self):
        v = self.current()
        if not v: return
        if not confirm(self, '버전 삭제', f"'{v['name']}' 버전을 삭제합니다. 원고 본문은 바뀌지 않습니다."): return
        self.app.work.delete_version(v['id'], confirmed=True); self.app.work.save(); self.fill()

    def restore(self):
        v = self.current(); it = self.tree.currentItem()
        if not v or not it: return
        if not confirm(self, '씬 복원', f"'{it.text(0)}' 씬을 '{v['name']}' 버전 내용으로 되돌립니다.\n현재 원고는 '복원 전 자동 보관' 버전으로 먼저 남깁니다. 진행할까요?"): return
        if not self.app.flush_all(ask=True): return
        sid = it.data(0, Qt.UserRole)
        try: self.app.work.restore_version_scene(v['id'], sid); self.app.work.save()
        except Exception: QMessageBox.warning(self, '씬 복원', '이 씬은 복원할 수 없습니다 (휴지통에 있거나 삭제된 씬).'); return
        if self.app.editor.scene == sid: self.app.editor.scene = None; self.app.editor.load_scene(sid)   # 편집기 버퍼를 DB 정본으로 다시 읽음
        self.app.refresh_tree(); self.app.toast('씬 복원 완료 · 이전 상태는 버전으로 보관됨'); self.fill()
