"""일반 문서 가져오기 창 (TXT·DOCX → 지금 작품 뒤에 새 회차·씬). 작가가 고른 파일 하나만 읽고, 미리보기에서 확인한 뒤에만 추가한다."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QCheckBox, QComboBox, QTreeWidget, QTreeWidgetItem,
                               QListWidget, QSplitter, QDialogButtonBox, QFileDialog, QMessageBox, QGroupBox)
import docimport

KIND_LABEL = {'action': '지문', 'dialogue': '대사', 'parenthetical': '괄호 지문'}


class DocImportDialog(QDialog):
    def __init__(self, app, parent=None):
        super().__init__(parent); self.app = app; self.w = app.work; self.lines = None; self.eps = []; self.stats = None; self.path = None
        self.setWindowTitle('문서 가져오기 (TXT·DOCX)'); self.resize(1000, 680); v = QVBoxLayout(self)
        n = QLabel('직접 고른 TXT·DOCX 파일 하나의 글자를 읽어 지금 작품 뒤에 새 회차·씬으로 붙입니다. 원본 파일은 바꾸지 않고, 기존 회차·씬도 그대로 둡니다. '
                   'HWP·HWPX·PDF는 가져올 수 없습니다.'); n.setWordWrap(True); n.setObjectName('Muted'); v.addWidget(n)
        r = QHBoxLayout(); v.addLayout(r)
        b = QPushButton('파일 고르기…'); b.clicked.connect(self.choose); r.addWidget(b)
        self.file_lbl = QLabel('아직 고른 파일이 없습니다'); r.addWidget(self.file_lbl, 1)
        g = QGroupBox('나누는 규칙 (줄 머리 글자로만 판단)'); gl = QHBoxLayout(g); v.addWidget(g)
        self.scene_boxes = {}
        for k, (t, _rx) in docimport.SCENE_RULES.items():
            c = QCheckBox('씬: ' + t); c.setChecked(k in docimport.DEFAULT_OPTS['scene']); c.toggled.connect(self.reparse); gl.addWidget(c); self.scene_boxes[k] = c
        self.ep_box = QCheckBox("회차: '1회'·'제1화'·'EP1'로 시작"); self.ep_box.setChecked(True); self.ep_box.toggled.connect(self.reparse); gl.addWidget(self.ep_box)
        self.dlg_mode = QComboBox()
        for k, (t, _rx) in docimport.DIALOGUE_RULES.items(): self.dlg_mode.addItem('대사: ' + t, k)
        self.dlg_mode.currentIndexChanged.connect(self.reparse); gl.addWidget(self.dlg_mode)
        self.paren_box = QCheckBox('대사 다음 (괄호) 줄은 괄호 지문'); self.paren_box.setChecked(True); self.paren_box.toggled.connect(self.reparse); gl.addWidget(self.paren_box)
        self.summary = QLabel(''); self.summary.setObjectName('Heading'); self.summary.setWordWrap(True); v.addWidget(self.summary)
        sp = QSplitter(Qt.Horizontal); v.addWidget(sp, 1)
        self.tree = QTreeWidget(); self.tree.setHeaderLabels(['회차·씬', '블록']); self.tree.setColumnWidth(0, 300); self.tree.currentItemChanged.connect(self.show_rows); sp.addWidget(self.tree)
        self.rows = QListWidget(); self.rows.setWordWrap(True); sp.addWidget(self.rows); sp.setSizes([420, 560])
        self.unreg = QLabel(''); self.unreg.setObjectName('Muted'); self.unreg.setWordWrap(True); v.addWidget(self.unreg)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); self.ok = bb.button(QDialogButtonBox.Ok); self.ok.setText('가져오기'); self.ok.setEnabled(False)
        bb.button(QDialogButtonBox.Cancel).setText('취소'); bb.accepted.connect(self.do_import); bb.rejected.connect(self.reject); v.addWidget(bb)

    def opts(self):
        return {'scene': [k for k, c in self.scene_boxes.items() if c.isChecked()], 'episode': self.ep_box.isChecked(),
                'dialogue': self.dlg_mode.currentData(), 'paren': self.paren_box.isChecked()}

    def choose(self):
        p, _ = QFileDialog.getOpenFileName(self, '가져올 문서', '', 'TXT·DOCX (*.txt *.docx)')
        if p: self.load(p)

    def load(self, path):
        try: self.lines, kind = docimport.read_lines(path)
        except docimport.ImportError_ as e:
            self.lines = None; self.path = None; self.file_lbl.setText('가져올 수 없음'); QMessageBox.warning(self, '문서 가져오기', str(e)); self.reparse(); return False
        self.path = Path(path); self.file_lbl.setText(f'{self.path.name} · {kind} · {len(self.lines):,}줄'); self.reparse(); return True

    def reparse(self, *_):
        self.tree.clear(); self.rows.clear(); self.eps, self.stats = [], None
        if self.lines is None:
            self.summary.setText(''); self.unreg.setText(''); self.ok.setEnabled(False); return
        chars = [(c['id'], c['name']) for c in self.w.characters()]
        try: self.eps, self.stats = docimport.parse(self.lines, self.opts(), chars, self.path.stem[:100] or '가져온 원고')
        except docimport.ImportError_ as e:
            self.summary.setText(str(e)); self.ok.setEnabled(False); return
        s = self.stats
        self.summary.setText(f"회차 {s['episodes']} · 씬 {s['scenes']} · 대사 {s['dialogue']} (등장인물 연결 {s['linked']}) · 지문 {s['action']} · 괄호 지문 {s['parenthetical']}")
        self.unreg.setText(('등장인물에 없는 화자(미등록으로 두고 자동 등록하지 않음): ' + ', '.join(s['unregistered'][:30]) + (' 외' if len(s['unregistered']) > 30 else ''))
                           if s['unregistered'] else '화자 이름이 등장인물 이름과 정확히 같을 때만 연결합니다.')
        for ei, e in enumerate(self.eps):
            top = QTreeWidgetItem([e['title'], str(sum(len(x['rows']) for x in e['scenes']))]); self.tree.addTopLevelItem(top)
            for si, sc in enumerate(e['scenes']):
                it = QTreeWidgetItem([sc['heading'], str(len(sc['rows']))]); it.setData(0, Qt.UserRole, (ei, si)); top.addChild(it)
            top.setExpanded(True)
        self.ok.setEnabled(s['scenes'] > 0)
        first = self.tree.topLevelItem(0)
        if first and first.childCount(): self.tree.setCurrentItem(first.child(0))

    def show_rows(self, cur, _prev=None):
        self.rows.clear()
        if not cur or cur.data(0, Qt.UserRole) is None: return
        ei, si = cur.data(0, Qt.UserRole); names = {c['id']: c['name'] for c in self.w.characters()}
        for r in self.eps[ei]['scenes'][si]['rows'][:500]:
            if r['kind'] == 'dialogue':
                who = names.get(r['speaker'], '') if r['speaker'] else f"{r['label']} (미등록)"
                self.rows.addItem(f"[대사] {who}: {r['body']}")
            else: self.rows.addItem(f"[{KIND_LABEL[r['kind']]}] {r['body']}")

    def do_import(self):
        if not self.eps: return
        self.app.editor_flush()
        try: self.new = docimport.apply(self.w, self.eps)
        except ValueError as e: QMessageBox.warning(self, '문서 가져오기', f'가져오지 못했습니다: {e}'); return
        self.app.changed(); self.accept()
