"""내보내기·대본 양식 화면 (08, 09). 파일은 사용자가 고른 위치에만 만든다. 외부 전송 없음."""
import os, tempfile
from pathlib import Path
from PySide6.QtCore import Qt, QStandardPaths
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QTreeWidget, QTreeWidgetItem, QComboBox, QPushButton, QLabel,
                               QScrollArea, QFileDialog, QMessageBox, QListWidget, QListWidgetItem, QFormLayout, QLineEdit, QSpinBox,
                               QDoubleSpinBox, QCheckBox, QTableWidget, QTableWidgetItem, QSplitter, QHeaderView, QFontComboBox)
from templates import (PAPERS, SPEAKER_LAYOUTS, PAGE_NUMBERS, WRAPS, TEMPLATE_TYPES, BLOCK_KINDS, KIND_NAMES, ALIGNS, validate)
import typeset

FORMATS = (('pdf', 'PDF'), ('docx', 'DOCX (Word, 편집용)'), ('txt', 'TXT (UTF-8 글자만)'))
ALIGN_NAMES = {'left': '왼쪽', 'center': '가운데', 'right': '오른쪽'}


def muted(t):
    l = QLabel(t); l.setObjectName('Muted'); l.setWordWrap(True); return l


def unique_path(p):
    """같은 이름이 있으면 '이름 (2).확장자'처럼 새 이름을 만든다 (09: 충돌 시 새 이름 기본)."""
    p = Path(p); n = 2
    while p.exists():
        p = p.with_name(f'{p.stem.rsplit(" (", 1)[0]} ({n}){p.suffix}'); n += 1
    return p


def safe_write(path, data):
    """임시 파일에 다 쓴 뒤 바꿔 넣는다. 실패하면 임시 파일만 지우고 기존 파일·원고는 그대로 둔다."""
    path = Path(path); fd, tmp = tempfile.mkstemp(prefix='.export-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise


class ExportPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.lay = None; self.page_i = 0
        v = QVBoxLayout(self)
        t = QLabel('내보내기'); t.setObjectName('Title'); v.addWidget(t)
        v.addWidget(muted('사용자가 직접 고른 위치에만 파일을 만들고, 외부로 보내지 않습니다. 출력 양식을 바꿔도 원고는 바뀌지 않습니다. 비밀 자료·메모는 대본 출력에 들어가지 않습니다.'))
        self.tabs = QTabWidget(); v.addWidget(self.tabs, 1)
        self.tabs.addTab(self._output_tab(), '대본 출력'); self.tabs.addTab(self._template_tab(), '대본 양식')

    # ================================================================== output tab
    def _output_tab(self):
        w = QWidget(); h = QHBoxLayout(w); sp = QSplitter(); h.addWidget(sp)
        left = QWidget(); lv = QVBoxLayout(left); sp.addWidget(left)
        lv.addWidget(QLabel('출력 범위 (회차·씬 선택)'))
        self.tree = QTreeWidget(); self.tree.setHeaderHidden(True); self.tree.itemChanged.connect(self._tree_changed); lv.addWidget(self.tree, 1)
        r = QHBoxLayout(); lv.addLayout(r)
        for text, on in (('전체 선택', True), ('전체 해제', False)):
            b = QPushButton(text); b.clicked.connect(lambda _=False, on=on: self._check_all(on)); r.addWidget(b)
        f = QFormLayout(); lv.addLayout(f)
        self.fmt = QComboBox(); [self.fmt.addItem(n, k) for k, n in FORMATS]; f.addRow('형식', self.fmt)
        self.tpl = QComboBox(); self.tpl.activated.connect(self._tpl_picked); f.addRow('출력 양식', self.tpl)
        r = QHBoxLayout(); lv.addLayout(r)
        b = QPushButton('미리보기'); b.clicked.connect(self.preview); r.addWidget(b)
        b = QPushButton('파일로 저장…'); b.setObjectName('Primary'); b.clicked.connect(self.export); r.addWidget(b)
        b = QPushButton('인쇄…'); b.clicked.connect(self.print_); r.addWidget(b)
        r = QHBoxLayout(); lv.addLayout(r); r.addWidget(QLabel('다른 자료'))
        b = QPushButton('인물 프로필…'); b.clicked.connect(self.export_profiles); r.addWidget(b)
        b = QPushButton('작품 기획…'); b.clicked.connect(self.export_plan); r.addWidget(b)
        lv.addWidget(muted('이름 목록·호칭표·관계도는 각 화면의 출력 단추에서 저장합니다. HWP·HWPX는 지원하지 않습니다.'))
        right = QWidget(); rv = QVBoxLayout(right); sp.addWidget(right)
        nav = QHBoxLayout(); rv.addLayout(nav)
        b = QPushButton('◀'); b.clicked.connect(lambda: self.turn(-1)); nav.addWidget(b)
        self.page_lbl = QLabel('미리보기를 누르세요'); nav.addWidget(self.page_lbl, 1, Qt.AlignCenter)
        b = QPushButton('▶'); b.clicked.connect(lambda: self.turn(1)); nav.addWidget(b)
        self.info = muted(''); rv.addWidget(self.info)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setAlignment(Qt.AlignHCenter)
        self.page_img = QLabel(); self.page_img.setAlignment(Qt.AlignHCenter | Qt.AlignTop); sc.setWidget(self.page_img); rv.addWidget(sc, 1)
        sp.setSizes([340, 760])
        return w

    def refresh(self):
        w = self.app.work
        self.tree.blockSignals(True); self.tree.clear()
        if w:
            for e in w.episodes():
                ei = QTreeWidgetItem([e['title']]); ei.setFlags(ei.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate); ei.setCheckState(0, Qt.Checked)
                ei.setData(0, Qt.UserRole, ('episode', e['id'])); self.tree.addTopLevelItem(ei)
                for s in w.scenes(e['id']):
                    si = QTreeWidgetItem([s['heading']]); si.setFlags(si.flags() | Qt.ItemIsUserCheckable); si.setCheckState(0, Qt.Checked); si.setData(0, Qt.UserRole, ('scene', s['id'])); ei.addChild(si)
            self.tree.expandAll()
        self.tree.blockSignals(False)
        self.fill_templates(); self.lay = None; self.page_img.clear(); self.page_lbl.setText('미리보기를 누르세요' if w else '작품을 먼저 여세요'); self.info.setText('')

    def fill_templates(self):
        w = self.app.work
        for cb in (self.tpl, self.tlist):
            cb.blockSignals(True); cb.clear()
        if w:
            cur = w.current_template_id()
            for id, t in w.templates().items():
                self.tpl.addItem(t['name'], id)
                it = QListWidgetItem(t['name'] + ('  · 기본(읽기 전용)' if t['builtin'] else '') + ('  · 이 작품 사용 중' if id == cur else '')); it.setToolTip(it.text()); it.setData(Qt.UserRole, id); self.tlist.addItem(it)
            self.tpl.setCurrentIndex(max(0, self.tpl.findData(cur)))
            for i in range(self.tlist.count()):
                if self.tlist.item(i).data(Qt.UserRole) == (self.edit_id or cur): self.tlist.setCurrentRow(i)
        for cb in (self.tpl, self.tlist): cb.blockSignals(False)
        if w and self.tlist.currentItem(): self.load_template(self.tlist.currentItem().data(Qt.UserRole))

    def _tpl_picked(self, *_):
        if self.app.work: self.app.work.set_current_template(self.tpl.currentData()); self.app.changed(); self.fill_templates(); self.lay = None

    def _tree_changed(self, *_):
        self.lay = None

    def _check_all(self, on):
        for i in range(self.tree.topLevelItemCount()): self.tree.topLevelItem(i).setCheckState(0, Qt.Checked if on else Qt.Unchecked)

    def select_scenes(self, ids):
        """주어진 씬만 체크 (편집기 '출력 미리보기'에서 사용)."""
        self.tree.blockSignals(True)
        for i in range(self.tree.topLevelItemCount()):
            ei = self.tree.topLevelItem(i)
            for j in range(ei.childCount()):
                ch = ei.child(j); ch.setCheckState(0, Qt.Checked if ch.data(0, Qt.UserRole)[1] in ids else Qt.Unchecked)
        self.tree.blockSignals(False); self.lay = None

    def selection(self):
        """(episodes, scenes) — 모두 선택이면 (None, None) = 작품 전체."""
        scenes, total = set(), 0
        for i in range(self.tree.topLevelItemCount()):
            ei = self.tree.topLevelItem(i)
            for j in range(ei.childCount()):
                total += 1
                if ei.child(j).checkState(0) == Qt.Checked: scenes.add(ei.child(j).data(0, Qt.UserRole)[1])
        return (None, None) if len(scenes) == total else (None, scenes)

    def _template(self):
        return self.app.work.template(self.tpl.currentData() or self.app.work.current_template_id())

    def preview(self):
        w = self.app.work
        if not w: return
        self.app.editor_flush(); ep, sc = self.selection()
        if sc is not None and not sc: self.page_lbl.setText('선택한 씬이 없습니다.'); self.page_img.clear(); return
        t = self._template(); self.lay = typeset.layout(w, t, ep, sc); self.page_i = 0
        note = f"실제 조판 기준 {self.lay.pages}쪽 (선택 양식: {t['name']})"
        if self.lay.substituted: note += f"\n양식 글꼴 '{t['font']}'이(가) 이 컴퓨터에 없어 '{self.lay.font_name}'(으)로 대신 보여 줍니다. 페이지 수가 달라질 수 있습니다."
        if self.fmt.currentData() != 'pdf': note += '\nDOCX·TXT는 열어 보는 프로그램에 따라 쪽 나눔이 달라질 수 있습니다. 미리보기는 PDF 기준입니다.'
        self.info.setText(note); self.show_page()

    def show_page(self):
        if not self.lay: return
        n = max(1, self.lay.pages); self.page_i = max(0, min(self.page_i, n - 1))
        self.page_lbl.setText(f'{self.page_i + 1} / {n} 쪽'); self.page_img.setPixmap(QPixmap.fromImage(typeset.preview_image(self.lay, self.page_i, 620)))

    def turn(self, d):
        self.page_i += d; self.show_page()

    def _ask_path(self, suggested, filt):
        start = str(Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)) / suggested)
        path, _ = QFileDialog.getSaveFileName(self, '내보내기 위치와 파일 이름', start, filt, options=QFileDialog.DontConfirmOverwrite)
        if not path: return None
        p = Path(path)
        if p.exists():
            box = QMessageBox(self); box.setWindowTitle('같은 이름의 파일'); box.setText(f'"{p.name}" 파일이 이미 있습니다.')
            new = unique_path(p); box.setInformativeText(f'기본으로 새 이름 "{new.name}"(으)로 저장합니다.')
            b_new = box.addButton('새 이름으로 저장', QMessageBox.AcceptRole); b_over = box.addButton('덮어쓰기', QMessageBox.DestructiveRole); box.addButton('취소', QMessageBox.RejectRole)
            box.setDefaultButton(b_new); box.exec()
            if box.clickedButton() is b_new: return new
            if box.clickedButton() is b_over: return p
            return None
        return p

    def export(self):
        w = self.app.work
        if not w: return
        self.app.editor_flush(); ep, sc = self.selection()
        if sc is not None and not sc: QMessageBox.information(self, '내보내기', '출력할 씬을 하나 이상 선택해 주세요.'); return
        fmt = self.fmt.currentData(); t = self._template()
        suffix = {'pdf': '.pdf', 'docx': '.docx', 'txt': '.txt'}[fmt]; filt = {'pdf': 'PDF (*.pdf)', 'docx': 'Word (*.docx)', 'txt': 'Text (*.txt)'}[fmt]
        name = w.info()['title'] + ('' if sc is None else ' (선택 범위)') + suffix
        path = self._ask_path(''.join(c for c in name if c not in '\\/:*?"<>|'), filt)
        if not path: return
        if path.suffix.lower() != suffix: path = path.with_suffix(suffix)
        try:
            if fmt == 'pdf': data, _ = typeset.pdf_bytes(w, t, ep, sc)
            elif fmt == 'docx': data = w.docx_with_template(t, ep, sc)
            else: data = w.text_with_template(t, ep, sc).encode('utf-8')
            safe_write(path, data)
        except Exception:
            QMessageBox.warning(self, '내보내기 실패', '파일을 만들지 못했습니다. 원고는 바뀌지 않았습니다. 다른 위치나 이름으로 다시 시도해 주세요.'); return
        self.last_path = path; self.app.toast(f'내보내기 완료 · {path.name}')

    def export_profiles(self):
        if not self.app.work: return None
        from ui_dataexport import CharExportDialog
        ids = [c['id'] for c in self.app.work.characters()]
        d = CharExportDialog(self, self.app, (), ids); d.exec(); return d

    def export_plan(self):
        if not self.app.work: return None
        from ui_dataexport import PlanExportDialog
        d = PlanExportDialog(self, self.app); d.exec(); return d

    def print_(self):
        w = self.app.work
        if not w: return
        from PySide6.QtPrintSupport import QPrinter, QPrintDialog
        if QMessageBox.question(self, '인쇄', '인쇄 창에서 고른 프린터로만 보냅니다.\n네트워크·공유 프린터나 PDF 저장 프린터를 고르면 원고가 그 장치나 프로그램으로 넘어갑니다. 계속할까요?',
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
        self.app.editor_flush(); ep, sc = self.selection(); printer = QPrinter(QPrinter.HighResolution)
        if QPrintDialog(printer, self).exec() != QPrintDialog.Accepted: return
        try: typeset.print_to(printer, w, self._template(), ep, sc)
        except Exception: QMessageBox.warning(self, '인쇄 실패', '인쇄하지 못했습니다. 원고는 바뀌지 않았습니다.'); return
        self.app.toast('인쇄를 보냈습니다')

    # ================================================================== template tab
    def _template_tab(self):
        self.edit_id = None
        w = QWidget(); h = QHBoxLayout(w); sp = QSplitter(); h.addWidget(sp)
        left = QWidget(); lv = QVBoxLayout(left); sp.addWidget(left)
        self.tlist = QListWidget(); self.tlist.currentItemChanged.connect(lambda cur, _p: cur and self.load_template(cur.data(Qt.UserRole))); lv.addWidget(self.tlist, 1)
        for text, fn in (('이 작품 출력 양식으로 사용', self.use_template), ('복제해서 새 양식 만들기', self.dup_template), ('양식 파일로 내보내기…', self.export_template),
                         ('양식 파일 가져오기…', self.import_template), ('사용자 양식 지우기', self.trash_template)):
            b = QPushButton(text); b.clicked.connect(fn); lv.addWidget(b)
        lv.addWidget(muted('기본 양식 6종은 자체 예시이며 공모전·방송사·제작사 공식 규격이 아닙니다. 기본 양식은 복제한 뒤 고칠 수 있습니다.'))
        mid = QScrollArea(); mid.setWidgetResizable(True); form = QWidget(); mid.setWidget(form); sp.addWidget(mid)
        f = QFormLayout(form); self.form = f; self.fields = {}
        def add(key, label, wd): self.fields[key] = wd; f.addRow(label, wd); return wd
        add('name', '양식 이름', QLineEdit())
        tp = add('type', '작품 유형', QComboBox()); tp.addItems(TEMPLATE_TYPES)
        pp = add('paper', '용지', QComboBox()); pp.addItems(list(PAPERS))
        add('landscape', '가로 방향', QCheckBox())
        for k, n in (('margin_top', '위 여백'), ('margin_bottom', '아래 여백'), ('margin_left', '왼쪽 여백'), ('margin_right', '오른쪽 여백')):
            s = add(k, n + ' (mm)', QSpinBox()); s.setRange(0, 60)
        add('font', '글꼴 (설치된 글꼴)', QFontComboBox())
        s = add('font_pt', '글자 크기 (pt)', QSpinBox()); s.setRange(6, 36)
        s = add('line_spacing', '줄 간격 (%)', QSpinBox()); s.setRange(80, 300)
        s = add('stretch', '장평 (%)', QSpinBox()); s.setRange(50, 200)
        s = add('letter_spacing', '자간 (pt)', QDoubleSpinBox()); s.setRange(-3, 10); s.setSingleStep(0.1)
        sl = add('speaker_layout', '화자 배치', QComboBox()); [sl.addItem(n, k) for k, n in SPEAKER_LAYOUTS.items()]
        s = add('speaker_width', '화자 칸 너비·대사 들여쓰기 (mm)', QSpinBox()); s.setRange(10, 80)
        add('speaker_bold', '화자 이름 굵게', QCheckBox())
        wr = add('wrap', '한글 줄바꿈', QComboBox()); [wr.addItem(n, k) for k, n in WRAPS.items()]
        add('heading_format', '씬 제목 구성 ({n}=번호, {heading}=씬 제목)', QLineEdit())
        add('heading_bold', '씬 제목 굵게', QCheckBox())
        s = add('scene_gap', '씬 사이 빈 줄', QSpinBox()); s.setRange(0, 3)
        add('scene_page_break', '씬마다 새 쪽', QCheckBox())
        add('episode_title', '회차 제목 넣기', QCheckBox())
        add('episode_page_break', '회차마다 새 쪽', QCheckBox())
        pn = add('page_number', '쪽 번호', QComboBox()); [pn.addItem(n, k) for k, n in PAGE_NUMBERS.items()]
        add('header', '머리말', QLineEdit()); add('footer', '꼬리말', QLineEdit())
        self.styles = QTableWidget(len(BLOCK_KINDS), 4); self.styles.setHorizontalHeaderLabels(['굵게', '기울임', '들여쓰기(mm)', '정렬'])
        self.styles.setVerticalHeaderLabels([KIND_NAMES[k] for k in BLOCK_KINDS]); self.styles.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.style_w = {}
        for i, k in enumerate(BLOCK_KINDS):
            b, it, ind, al = QCheckBox(), QCheckBox(), QSpinBox(), QComboBox(); ind.setRange(0, 120); [al.addItem(ALIGN_NAMES[a], a) for a in ALIGNS]
            for c, wd in enumerate((b, it, ind, al)): self.styles.setCellWidget(i, c, wd)
            self.style_w[k] = (b, it, ind, al)
        self.styles.setMinimumHeight(220); f.addRow('유형별 서식', self.styles)
        r = QHBoxLayout()
        self.save_btn = QPushButton('양식 저장'); self.save_btn.setObjectName('Primary'); self.save_btn.clicked.connect(self.save_template); r.addWidget(self.save_btn)
        b = QPushButton('이 설정으로 미리보기'); b.clicked.connect(self.preview_template); r.addWidget(b); f.addRow(r)
        self.ro_note = muted(''); f.addRow(self.ro_note)
        right = QScrollArea(); right.setWidgetResizable(True); self.tpl_img = QLabel(); self.tpl_img.setAlignment(Qt.AlignHCenter | Qt.AlignTop); right.setWidget(self.tpl_img); sp.addWidget(right)
        sp.setSizes([260, 520, 440])
        return w

    def load_template(self, id):
        w = self.app.work
        if not w: return
        t = w.template(id); self.edit_id = id; fw = self.fields
        for k, wd in fw.items():
            v = t[k]
            if isinstance(wd, QLineEdit): wd.setText(v)
            elif isinstance(wd, QCheckBox): wd.setChecked(v)
            elif isinstance(wd, QFontComboBox): wd.setCurrentText(v)
            elif isinstance(wd, QComboBox): wd.setCurrentIndex(max(0, wd.findData(v) if wd.findData(v) >= 0 else wd.findText(v)))
            else: wd.setValue(v)
        for k, (b, it, ind, al) in self.style_w.items():
            s = t['styles'][k]; b.setChecked(s['bold']); it.setChecked(s['italic']); ind.setValue(int(s['indent'])); al.setCurrentIndex(al.findData(s['align']))
        ro = t['builtin']
        for wd in list(fw.values()) + [x for ws in self.style_w.values() for x in ws]: wd.setEnabled(not ro)
        self.save_btn.setEnabled(not ro)
        self.ro_note.setText('기본 양식은 읽기 전용입니다. "복제해서 새 양식 만들기"로 고쳐 쓰세요.' if ro else '저장하면 이 작품 파일 안(암호화)에 보관됩니다. 원고는 바뀌지 않습니다.')

    def form_values(self):
        d = {}
        for k, wd in self.fields.items():
            if isinstance(wd, QLineEdit): d[k] = wd.text()
            elif isinstance(wd, QCheckBox): d[k] = wd.isChecked()
            elif isinstance(wd, QFontComboBox): d[k] = wd.currentText()
            elif isinstance(wd, QComboBox): d[k] = wd.currentData() if wd.currentData() is not None else wd.currentText()
            elif isinstance(wd, QDoubleSpinBox): d[k] = round(wd.value(), 1)
            else: d[k] = wd.value()
        d['styles'] = {k: {'bold': b.isChecked(), 'italic': it.isChecked(), 'indent': ind.value(), 'align': al.currentData()} for k, (b, it, ind, al) in self.style_w.items()}
        return d

    def preview_template(self):
        w = self.app.work
        if not w: return
        try: t = validate(self.form_values())
        except ValueError as e: QMessageBox.warning(self, '대본 양식', f'설정값을 확인해 주세요. ({e})'); return
        self.app.editor_flush(); lay = typeset.layout(w, t)
        self.tpl_img.setPixmap(QPixmap.fromImage(typeset.preview_image(lay, 0, 420)))

    def save_template(self):
        w = self.app.work
        if not w or not self.edit_id or self.edit_id.startswith('builtin:'): return
        try: w.save_template(self.form_values(), self.edit_id)
        except ValueError as e: QMessageBox.warning(self, '대본 양식', f'저장하지 않았습니다. 설정값을 확인해 주세요. ({e})'); return
        self.app.changed(); self.fill_templates(); self.app.toast('양식 저장')

    def _selected_tpl(self):
        it = self.tlist.currentItem(); return it.data(Qt.UserRole) if it else None

    def use_template(self):
        id = self._selected_tpl()
        if id and self.app.work: self.app.work.set_current_template(id); self.app.changed(); self.fill_templates()

    def dup_template(self):
        id = self._selected_tpl()
        if id and self.app.work: self.edit_id = self.app.work.duplicate_template(id); self.app.changed(); self.fill_templates()

    def trash_template(self):
        id = self._selected_tpl(); w = self.app.work
        if not id or not w: return
        if id.startswith('builtin:'): QMessageBox.information(self, '대본 양식', '기본 양식은 지울 수 없습니다.'); return
        if QMessageBox.question(self, '양식 지우기', '선택한 사용자 양식을 지웁니다. 원고는 바뀌지 않습니다.', QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
        w.trash_template(id, confirmed=True); self.edit_id = None; self.app.changed(); self.fill_templates()

    def export_template(self):
        id = self._selected_tpl(); w = self.app.work
        if not id or not w: return
        name = ''.join(c for c in w.template(id)['name'] if c not in '\\/:*?"<>|') + '.dstemplate'
        path = self._ask_path(name, '드라마 집필실 양식 (*.dstemplate)')
        if not path: return
        try: safe_write(path, w.export_template_bytes(id))
        except OSError: QMessageBox.warning(self, '양식 내보내기', '파일을 만들지 못했습니다.'); return
        self.app.toast('양식 파일 저장')

    def import_template(self):
        w = self.app.work
        if not w: return
        path, _ = QFileDialog.getOpenFileName(self, '양식 파일 가져오기', '', '드라마 집필실 양식 (*.dstemplate)')
        if not path: return
        try:
            p = Path(path)
            if p.stat().st_size > 64 * 1024: raise ValueError('too large')
            self.edit_id = w.import_template_bytes(p.read_bytes())
        except (OSError, ValueError):
            QMessageBox.warning(self, '양식 가져오기', '이 파일은 드라마 집필실 양식 파일이 아니거나 허용하지 않는 값이 들어 있어 가져오지 않았습니다.'); return
        self.app.changed(); self.fill_templates(); self.app.toast('양식 가져오기 완료')
