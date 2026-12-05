"""작품 기본 정보 24항목·표지·변경 이력 (2-2 / 12-5). 표지는 코드로 합성, 사용자 이미지는 직접 고른 로컬 파일만."""
from PySide6.QtCore import Qt, QRectF, QBuffer, QIODevice, QSize, QDate
from PySide6.QtGui import QPainter, QPixmap, QColor, QFont, QFontMetrics, QImage, QImageReader
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QTabWidget, QWidget, QLineEdit, QComboBox,
                               QPlainTextEdit, QSpinBox, QCheckBox, QLabel, QPushButton, QDialogButtonBox, QMessageBox,
                               QFileDialog, QColorDialog, QTableWidget, QTableWidgetItem, QHeaderView, QDateEdit, QAbstractItemView, QApplication)
from core import TYPES
from covers import check_png, MAX_SIDE
from ui_theme import ASSETS

LABELS = {'title': '작품명', 'type': '대본 유형', 'subtitle': '부제', 'english_title': '영문 제목', 'former_titles': '이전 제목 및 가제',
          'cover': '표지', 'author': '작가명', 'coauthors': '공동 작가명', 'main_genre': '메인 장르', 'subgenres': '서브 장르',
          'tags': '키워드(태그)', 'introduction': '작품 소개', 'logline': '로그라인', 'has_original': '원작 유무', 'original_title': '원작명',
          'original_author': '원작자', 'rating': '목표 시청 등급', 'target_episodes': '목표 회차', 'episode_runtime': '회차당 목표 러닝타임(분)',
          'total_runtime': '전체 목표 러닝타임(분)', 'start_date': '집필 시작일', 'target_date': '집필 완료 목표일',
          'producer': '제출처 및 제작사', 'memo': '작품 메모', 'status': '진행 상태'}
# 2-2 원문 4단계 묶음 (기본 정보 / 장르 및 소개 / 집필 목표 / 추가 정보)
GROUPS = (('기본 정보', ('title', 'type', 'subtitle', 'english_title', 'former_titles', 'author', 'coauthors')),
          ('장르 및 소개', ('main_genre', 'subgenres', 'tags', 'introduction', 'logline')),
          ('집필 목표', ('target_episodes', 'episode_runtime', 'total_runtime', 'start_date', 'target_date', 'rating')),
          ('추가 정보', ('has_original', 'original_title', 'original_author', 'producer', 'memo')))
GENRES = ('로맨스', '로맨틱 코미디', '멜로', '판타지', '로맨스 판타지', '현대극', '시대극', '사극', '코미디', '가족', '휴먼', '힐링', '성장', '청춘',
          '학원', '오피스', '의학', '법정', '범죄', '수사', '추리', '미스터리', '스릴러', '공포', '느와르', '액션', '복수', '막장', 'SF', '재난',
          '스포츠', '음악', 'BL', 'GL', '기타')
IMAGE_FILTER = '이미지 (*.png *.jpg *.jpeg *.webp)'
ALLOWED_FORMATS = {b'png', b'jpeg', b'jpg', b'webp'}
STORE_LONG_SIDE = 1600


def split_list(text):
    return [x.strip() for x in text.replace('\n', ',').split(',') if x.strip()]


def runtime_visibility(kind):
    """2-2: 일반/숏/웹 회차·시간 표시, 단막 표시(선택), 영화 기본 숨김, 사용자 정의 표시."""
    return kind != '영화 시나리오'


# ------------------------------------------------------------------ cover rendering
def render_cover(info, png=None, size=QSize(240, 360)):
    """자동 표지 = 제공 배경(또는 단색) 위에 제목·작가명을 코드로 합성. 사용자 이미지가 손상되면 자동 표지로 대체."""
    img = QPixmap(size); img.fill(QColor('#F3F0E8'))
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
    mode = info.get('cover') or 'auto:1'
    r = QRectF(0, 0, size.width(), size.height())
    drawn = False
    if mode == 'image' and png:
        user = QPixmap(); user.loadFromData(png, 'PNG')
        if not user.isNull():
            s = user.scaled(size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.drawPixmap(int((size.width() - s.width()) / 2), int((size.height() - s.height()) / 2), s); drawn = True
            p.end(); return img
    if mode.startswith('color:'):
        p.fillRect(r, QColor(mode[6:]))
    else:
        n = mode[5:] if mode.startswith('auto:') and mode[5:] in '123' else '1'
        bg = QPixmap(str(ASSETS / 'work_cover' / f'placeholder_work_cover_0{n}.png'))
        if not bg.isNull(): p.drawPixmap(r.toRect(), bg)
    # 제목·작가명 합성
    dark = QColor(mode[6:]).lightness() < 110 if mode.startswith('color:') else False
    p.setPen(QColor('#FFFDF5') if dark else QColor('#3C3B30'))
    f = QFont(p.font()); f.setBold(True); f.setPixelSize(max(12, int(size.height() * 0.075))); p.setFont(f)
    title = info.get('title') or '제목 미정'
    # 제공 배경의 빈 영역(높이 37~62%)에 제목, 언덕 아래쪽(86% 이후)에 작가명
    box = QRectF(size.width() * 0.1, size.height() * 0.37, size.width() * 0.8, size.height() * 0.25)
    while f.pixelSize() > 9 and QFontMetrics(f).boundingRect(box.toRect(), Qt.AlignCenter | Qt.TextWordWrap, title).height() > box.height():
        f.setPixelSize(f.pixelSize() - 1); p.setFont(f)   # 긴 제목은 글자 크기를 줄여 영역 안에 맞춤
    p.drawText(box, Qt.AlignCenter | Qt.TextWordWrap, title)
    if info.get('author'):
        f.setBold(False); f.setPixelSize(max(9, int(size.height() * 0.042))); p.setFont(f)
        p.drawText(QRectF(10, size.height() * 0.86, size.width() - 20, size.height() * 0.1), Qt.AlignCenter, info['author'])
    p.end(); return img


def import_cover_image(path, long_side=None):
    """사용자가 고른 파일 1개를 읽어 PNG로 다시 그린 사본을 돌려준다. 원본 파일은 바꾸지 않는다.
    다시 그리기 때문에 EXIF·위치 정보 같은 메타데이터는 사본에 남지 않는다."""
    reader = QImageReader(path); reader.setAutoTransform(True)
    if bytes(reader.format()).lower() not in ALLOWED_FORMATS: raise ValueError('지원하지 않는 형식입니다 (PNG·JPG·JPEG·WEBP).')
    sz = reader.size()
    if not sz.isValid() or sz.width() > 12000 or sz.height() > 12000: raise ValueError('이미지 크기를 확인할 수 없거나 너무 큽니다.')
    img = reader.read()
    if img.isNull(): raise ValueError('이미지를 읽을 수 없습니다.')
    long_side = long_side or STORE_LONG_SIDE
    if max(img.width(), img.height()) > long_side:
        img = img.scaled(long_side, long_side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    # 픽셀만 새 이미지에 옮겨 그린다. convertToFormat/copy는 텍스트 메타데이터(EXIF 설명·위치 등)를 그대로 넘기므로 쓰지 않는다.
    clean = QImage(img.size(), QImage.Format_RGB32); clean.fill(QColor('#FFFFFF'))
    p = QPainter(clean); p.drawImage(0, 0, img); p.end(); img = clean
    if img.textKeys(): raise ValueError('메타데이터 제거 실패')
    buf = QBuffer(); buf.open(QIODevice.WriteOnly); img.save(buf, 'PNG'); data = bytes(buf.data())
    check_png(data); return data


# ------------------------------------------------------------------ dialog
def fmt_size(n):
    for u in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or u == 'GB': return f'{n:.0f} {u}' if u == 'B' else f'{n:.1f} {u}'
        n /= 1024


def file_info(repo, wid):
    """작품 파일 정보(2-5): 경로·크기·백업 수·용량·마지막 백업. 내용은 읽지 않는다."""
    from datetime import datetime
    p = repo.path(wid); det = repo.backup_details(wid)
    last = max((d['mtime'] for d in det), default=None)
    return {'path': str(p), 'size': p.stat().st_size if p.exists() else 0, 'backups': len(det), 'backup_size': sum(d['size'] for d in det),
            'last_backup': datetime.fromtimestamp(last).strftime('%Y-%m-%d %H:%M') if last else ''}


class WorkInfoDialog(QDialog):
    """기본 정보 수정 + 표지 + 변경 이력. 확인을 눌러야 한 번에 반영(취소 시 변경 없음)."""
    def __init__(self, parent, work):
        super().__init__(parent); self.work = work; self.setWindowTitle('작품 상세 정보'); self.resize(760, 640)
        self.info = work.info(); self.cover = self.info['cover'] or 'auto:1'; self.new_png = None; self.delete_png = False
        lay = QVBoxLayout(self); self.tabs = QTabWidget(); lay.addWidget(self.tabs, 1)
        self.w = {}
        for name, keys in GROUPS:
            page = QWidget(); f = QFormLayout(page); self.tabs.addTab(page, name)
            for k in keys: self.w[k] = self._widget(k); f.addRow(LABELS[k], self.w[k])
            if name == '집필 목표': self._progress_rows(f)
        self.w['type'].currentTextChanged.connect(self._type_changed); self._type_changed(self.info['type'])
        for k in ('target_episodes', 'episode_runtime'): self.w[k].valueChanged.connect(self._auto_total)
        self.w['has_original'].toggled.connect(self._orig); self._orig(self.info['has_original'] is True)
        from ui_newwork import CustomFieldsEditor
        self.custom0 = work.custom_fields(); self.custom = CustomFieldsEditor(self.custom0); self.tabs.addTab(self.custom, '사용자 정의 항목')
        self.tabs.addTab(self._cover_tab(), '표지')
        self.tabs.addTab(self._history_tab(), '변경 이력')
        self.tabs.addTab(self._file_tab(), '파일 정보')
        lay.addWidget(QLabel('작품명과 대본 유형만 필수입니다. 나머지는 비워 두어도 됩니다. 확인을 눌러야 저장 대상에 반영됩니다.'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.apply); bb.rejected.connect(self.reject); lay.addWidget(bb)

    def _widget(self, k):
        v = self.info[k]
        if k == 'type':
            w = QComboBox(); w.addItems(TYPES); w.setCurrentText(v); return w
        if k == 'main_genre':
            w = QComboBox(); w.setEditable(True); w.addItem(''); w.addItems(GENRES); w.setCurrentText(v or ''); return w
        if k in ('former_titles', 'coauthors', 'subgenres', 'tags'):
            w = QLineEdit(', '.join(v)); w.setPlaceholderText('쉼표로 구분'); return w
        if k in ('introduction', 'logline', 'memo'):
            w = QPlainTextEdit(v); w.setTabChangesFocus(True); w.setFixedHeight(90 if k != 'logline' else 60); return w
        if k in ('target_episodes', 'episode_runtime', 'total_runtime'):
            w = QSpinBox(); w.setRange(-1, 100000); w.setSpecialValueText('미정'); w.setValue(-1 if v is None else v); return w
        if k == 'has_original':
            w = QCheckBox('원작 있음'); w.setTristate(False); w.setChecked(v is True); return w
        if k in ('start_date', 'target_date'):
            w = QLineEdit(v); w.setPlaceholderText('예: 2026-12-31'); w.setInputMask(''); return w
        return QLineEdit(v)

    def _progress_rows(self, f):
        """2-6 진행률 기준(작품별). 상태와 독립, 목표가 없으면 미설정."""
        import progress
        self.pcfg = progress.config(self.work)
        self.p_mode = QComboBox(); self.p_mode.addItem('유형 기본값', None)
        for k, n in progress.MODES: self.p_mode.addItem(n, k)
        self.p_mode.setCurrentIndex(max(0, self.p_mode.findData(self.pcfg['mode'])) if self.pcfg['mode'] else 0)
        def spin(v, hi, suffix):
            w = QSpinBox(); w.setRange(-1, hi); w.setSpecialValueText('미정'); w.setSuffix(suffix); w.setValue(-1 if v is None else v); return w
        self.p_scenes = spin(self.pcfg['target_scenes'], 100000, ' 씬'); self.p_chars = spin(self.pcfg['target_chars'], 100_000_000, ' 자')
        self.p_manual = spin(self.pcfg['manual'], 100, ' %')
        f.addRow('진행률 기준', self.p_mode); f.addRow('목표 씬 수', self.p_scenes); f.addRow('목표 글자 수', self.p_chars); f.addRow('진행률 직접 입력', self.p_manual)
        f.addRow('', QLabel('완료 회차·씬은 회차·씬 상태를 직접 \'완료\'로 지정한 것만 셉니다. 진행률은 진행 상태를 바꾸지 않습니다.'))

    def progress_values(self):
        n = lambda w: None if w.value() < 0 else w.value()
        return {'mode': self.p_mode.currentData(), 'target_scenes': n(self.p_scenes), 'target_chars': n(self.p_chars), 'manual': n(self.p_manual)}

    def _type_changed(self, kind):
        vis = runtime_visibility(kind)
        for k in ('target_episodes', 'episode_runtime', 'total_runtime'):
            self.w[k].setEnabled(vis)
            if not vis: self.w[k].setToolTip('영화 시나리오는 기본으로 숨김(2-2). 필요하면 사용자 정의 유형을 쓰세요.')
        self._auto_total()

    def _auto_total(self, *_):
        kind = self.w['type'].currentText(); e, m = self.w['target_episodes'].value(), self.w['episode_runtime'].value()
        auto = kind in TYPES[:3] and e >= 0 and m >= 0
        self.w['total_runtime'].setReadOnly(auto)
        if auto: self.w['total_runtime'].setValue(e * m)

    def _orig(self, on):
        for k in ('original_title', 'original_author'): self.w[k].setEnabled(on)

    def values(self):
        out = {}
        for k, w in self.w.items():
            if k in ('former_titles', 'coauthors', 'subgenres', 'tags'): v = split_list(w.text())
            elif isinstance(w, QPlainTextEdit): v = w.toPlainText()
            elif isinstance(w, QSpinBox): v = None if w.value() < 0 else w.value()
            elif isinstance(w, QCheckBox): v = True if w.isChecked() else (None if self.info['has_original'] is None else False)
            elif isinstance(w, QComboBox): v = w.currentText().strip()
            else: v = w.text().strip() if k == 'title' else w.text()
            out[k] = v
        if not runtime_visibility(out['type']):
            for k in ('target_episodes', 'episode_runtime', 'total_runtime'): out[k] = self.info[k]   # 숨김 항목은 값 보존
        return out

    # -------------------------------------------------------------- cover
    def _cover_tab(self):
        page = QWidget(); h = QHBoxLayout(page)
        self.preview = QLabel(); self.preview.setFixedSize(240, 360); h.addWidget(self.preview)
        col = QVBoxLayout(); h.addLayout(col, 1)
        col.addWidget(QLabel('자동 표지 (기본): 배경 위에 제목과 작가명을 프로그램이 그립니다.'))
        for i in (1, 2, 3):
            b = QPushButton(f'자동 표지 {i}'); b.clicked.connect(lambda _=False, i=i: self._set_cover(f'auto:{i}')); col.addWidget(b)
        b = QPushButton('배경색 선택…'); b.clicked.connect(self._pick_color); col.addWidget(b)
        col.addSpacing(12)
        col.addWidget(QLabel('사용자 이미지: 직접 고른 파일 1개만 사용합니다 (PNG·JPG·JPEG·WEBP).\n원본 파일은 바꾸지 않고, 사본을 작품 파일 안에 암호화해 저장합니다.\n외부 이미지 검색·업로드는 하지 않습니다.'))
        b = QPushButton('이미지 파일 선택…'); b.setObjectName('Primary'); b.clicked.connect(self._pick_image); col.addWidget(b)
        self.del_btn = QPushButton('사용자 이미지 삭제 (자동 표지로)'); self.del_btn.setObjectName('Danger'); self.del_btn.clicked.connect(self._delete_image); col.addWidget(self.del_btn)
        col.addStretch(); self._preview(); return page

    def _current_png(self):
        if self.delete_png: return None
        return self.new_png or self.work.cover_png()

    def _preview(self):
        info = dict(self.info, cover=self.cover, title=self.w['title'].text() or self.info['title'], author=self.w['author'].text())
        self.preview.setPixmap(render_cover(info, self._current_png() if self.cover == 'image' else None))
        self.del_btn.setEnabled(self._current_png() is not None)

    def _set_cover(self, c):
        self.cover = c; self._preview()

    def _pick_color(self):
        c = QColorDialog.getColor(QColor('#E9DFC6'), self, '표지 배경색')
        if c.isValid(): self._set_cover('color:' + c.name().upper())

    def _pick_image(self):
        path, _ = QFileDialog.getOpenFileName(self, '표지 이미지 선택', '', IMAGE_FILTER)
        if not path: return
        try:
            self.new_png = import_cover_image(path); self.delete_png = False
        except ValueError as e:
            QMessageBox.warning(self, '표지 이미지', str(e)); return
        self._set_cover('image')

    def _delete_image(self):
        if QMessageBox.question(self, '사용자 이미지 삭제', '이 작품에 저장된 표지 이미지 사본을 지우고 자동 표지로 바꿉니다.\n원래 골랐던 원본 파일은 그대로 남습니다.',
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
        self.delete_png = True; self.new_png = None
        if self.cover == 'image': self.cover = 'auto:1'
        self._preview()

    # -------------------------------------------------------------- history
    def _history_tab(self):
        page = QWidget(); v = QVBoxLayout(page)
        self.hist = QTableWidget(0, 4); self.hist.setHorizontalHeaderLabels(['시각(UTC)', '항목', '이전 값', '바뀐 값'])
        self.hist.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.hist.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.hist.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._hist_rows = list(reversed(self.work.history())); self._hist_ids = []
        top = QHBoxLayout(); self.hist_q = QLineEdit(); self.hist_q.setPlaceholderText('항목·값 검색'); self.hist_q.textChanged.connect(self._fill_history); top.addWidget(self.hist_q, 1)
        self.hist_days = QComboBox(); [self.hist_days.addItem(n, d) for n, d in (('전체 기간', 0), ('최근 7일', 7), ('최근 30일', 30), ('최근 1년', 365))]
        self.hist_days.currentIndexChanged.connect(self._fill_history); top.addWidget(self.hist_days); v.addLayout(top)
        v.addWidget(self.hist, 1); self._fill_history()
        b = QPushButton('선택한 변경 이전 값으로 되돌리기'); b.clicked.connect(self._restore); v.addWidget(b)
        v.addWidget(QLabel('되돌리기도 새 변경으로 기록됩니다. 고유 ID와 원고는 바뀌지 않습니다.'))
        return page

    def _fill_history(self, *_):
        from datetime import datetime, timedelta, timezone
        q = self.hist_q.text().strip().lower(); days = self.hist_days.currentData() or 0
        cut = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec='seconds') if days else ''
        self.hist.setRowCount(0); self._hist_ids = []
        for hid, at, k, before, after in self._hist_rows:
            if cut and at < cut: continue
            cells = (at[:19].replace('T', ' '), LABELS.get(k, k), _fmt(before), _fmt(after))
            if q and q not in ' '.join(cells).lower(): continue
            i = self.hist.rowCount(); self.hist.insertRow(i); self._hist_ids.append(hid)
            for j, t in enumerate(cells): self.hist.setItem(i, j, QTableWidgetItem(t))

    def _file_tab(self):
        page = QWidget(); v = QVBoxLayout(page); f = QFormLayout(); v.addLayout(f)
        i = file_info(self.work.repo, self.work.id); self.file_data = i
        for lab, val in (('저장 경로', i['path']), ('작품 파일 크기', fmt_size(i['size'])), ('백업 수', f"{i['backups']}개"), ('백업 합계 용량', fmt_size(i['backup_size'])), ('마지막 백업', i['last_backup'] or '없음')):
            l = QLabel(val); l.setWordWrap(True); l.setTextInteractionFlags(Qt.TextSelectableByMouse); f.addRow(lab, l)
        row = QHBoxLayout(); b = QPushButton('저장 폴더 열기'); b.clicked.connect(self._open_folder); row.addWidget(b)
        c = QPushButton('경로 복사'); c.clicked.connect(lambda: QApplication.clipboard().setText(i['path'])); row.addWidget(c); row.addStretch(1); v.addLayout(row)
        v.addWidget(QLabel('원고 내용은 이 화면에 나오지 않습니다. 파일은 암호화되어 있습니다.')); v.addStretch(1); return page

    def _open_folder(self):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.work.repo.root)))

    def _restore(self):
        r = self.hist.currentRow()
        if r < 0: return
        try:
            self.work.restore_field(self._hist_ids[r])
        except ValueError:
            QMessageBox.warning(self, '되돌리기', '이 변경은 되돌릴 수 없습니다.'); return
        self.restored = True; self.accept()

    # -------------------------------------------------------------- apply
    def apply(self):
        vals = self.values()
        if not vals['title']:
            QMessageBox.warning(self, '작품 상세 정보', '작품명은 비울 수 없습니다.'); return
        changes = {k: v for k, v in vals.items() if v != self.info[k]}
        w = self.work
        w.db.execute('SAVEPOINT workinfo')
        try:
            if changes: w.update_info(changes)
            if self.custom.items() != self.custom0: w.set_custom_fields(self.custom.items())
            if hasattr(self, 'p_mode') and self.progress_values() != self.pcfg:
                import progress
                progress.set_config(w, **self.progress_values())
            if self.new_png: w.set_cover_image(self.new_png)
            if self.delete_png and w.cover_png() is not None: w.delete_cover_image(confirmed=True)
            if self.cover != (w.info()['cover'] or 'auto:1'):
                w.use_cover_image() if self.cover == 'image' else w.set_auto_cover(self.cover)
            w.db.execute('RELEASE workinfo')
        except ValueError as e:
            w.db.execute('ROLLBACK TO workinfo'); w.db.execute('RELEASE workinfo')
            QMessageBox.warning(self, '작품 상세 정보', f'입력값을 확인해 주세요. ({e})'); return
        self.accept()


def _fmt(v):
    if v is None: return '미정'
    if isinstance(v, bool): return '예' if v else '아니요'
    if isinstance(v, list): return ', '.join(v)
    return str(v)
