"""작품 기획(12-12 D 기본 + A 전체 기획서 + C 아이디어 보드), 타임라인, 메모·할 일 화면.
자료는 하나의 원본(material)을 모든 보기에서 참조한다. 아이디어 보드는 기존 자료를 복제하지 않는다."""
from ui_flow import FlowLayout
from PySide6.QtCore import Qt, QRectF, QPointF, Signal, QSize
from PySide6.QtGui import QColor, QPen, QBrush, QPainter, QFont, QFontMetrics, QPixmap, QIcon
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QTreeWidget, QTreeWidgetItem, QStackedWidget, QPlainTextEdit,
                               QPushButton, QLabel, QLineEdit, QComboBox, QCheckBox, QListWidget, QListWidgetItem, QFormLayout, QMessageBox,
                               QInputDialog, QTextBrowser, QGraphicsScene, QGraphicsView, QGraphicsObject, QGraphicsItem, QTableWidget,
                               QTableWidgetItem, QHeaderView, QAbstractItemView, QSpinBox, QDialog, QDialogButtonBox, QColorDialog, QListView)
from planning import DOCS, FORESHADOW
from ui_theme import palette

ROLE_DOC, ROLE_CAT, ROLE_EPSUM = 'doc', 'cat', 'epsum'


def swatch(color, size=12):
    pm = QPixmap(size, size); pm.fill(Qt.transparent); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor('#00000040'))); p.setBrush(QColor(color)); p.drawEllipse(1, 1, size - 2, size - 2); p.end()
    return QIcon(pm)


def _confirm(parent, title, text):
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes


def link_label(w, l):
    kind, id = l['kind'], l['id']
    if kind == 'character':
        r = w.db.execute('SELECT name FROM character WHERE id=?', (id,)).fetchone(); return f"인물 · {r[0] if r else '?'}"
    if kind == 'scene':
        r = w.db.execute('SELECT heading FROM scene WHERE id=?', (id,)).fetchone(); return f"씬 · {r[0] if r else '?'}"
    if kind == 'episode':
        r = w.db.execute('SELECT title FROM episode WHERE id=?', (id,)).fetchone(); return f"회차 · {r[0] if r else '?'}"
    try: return f"자료 · {w.material(id)['title']}"
    except ValueError: return '자료 · ?'


def link_targets(w, kind, exclude=None):
    if kind == 'character': return [(c['id'], c['name']) for c in w.characters()]
    if kind == 'scene': return [(s['id'], f"{e['title']} · {s['heading']}") for e in w.episodes() for s in w.scenes(e['id'])]
    if kind == 'episode': return [(e['id'], e['title']) for e in w.episodes()]
    return [(m['id'], f"{m['category']} · {m['title']}") for m in w.materials() if m['id'] != exclude]


def _size_text(n):
    return f'{n} B' if n < 1024 else f'{n / 1024:.0f} KB' if n < 1024 * 1024 else f'{n / 1024 / 1024:.1f} MB'


class MaterialEditor(QWidget):
    """자료 하나 편집. 확인(저장 대상 반영) 버튼을 눌러야 적용된다."""
    changed = Signal(); navigate = Signal(dict); images_changed = Signal()

    def __init__(self, app):
        super().__init__(); self.app = app; self.id = None; self.links = []
        f = QFormLayout(self); f.setRowWrapPolicy(QFormLayout.WrapLongRows); self.form = f
        self.head = QLabel('자료를 선택하세요'); self.head.setObjectName('Heading'); f.addRow(self.head)
        self.cat = QComboBox(); f.addRow('분류', self.cat)
        self.title = QLineEdit(); f.addRow('제목', self.title)
        self.body = QPlainTextEdit(); self.body.setMinimumHeight(120); f.addRow('내용', self.body)
        self.tags = QLineEdit(); self.tags.setPlaceholderText('쉼표로 구분'); f.addRow('태그', self.tags)
        flags = QHBoxLayout(); self.secret = QCheckBox('비밀 (출력 기본 제외)'); self.fav = QCheckBox('★ 즐겨찾기'); self.pin = QCheckBox('상단 고정')
        for x in (self.secret, self.fav, self.pin): flags.addWidget(x)
        f.addRow(flags)
        # 07 사용자 정의 항목: 작가가 이름을 정하는 칸 (예: 규모, 소속, 주의할 점). 자료 하나에 30개까지.
        self.fields = QTableWidget(0, 2); self.fields.setHorizontalHeaderLabels(['항목 이름', '내용']); self.fields.verticalHeader().hide()
        self.fields.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive); self.fields.horizontalHeader().setStretchLastSection(True)
        self.fields.setColumnWidth(0, 120); self.fields.setMaximumHeight(150)
        f.addRow('내 항목', self.fields)
        fr = FlowLayout()
        for text, fn in (('항목 추가', self.add_field), ('항목 빼기', self.remove_field), ('같은 분류 항목 불러오기', self.load_cat_fields)):
            b = QPushButton(text); b.clicked.connect(fn); fr.addWidget(b)
        frw = QWidget(); frw.setLayout(fr); f.addRow(frw)
        self.alias = QLineEdit(); f.addRow('별칭 (장소)', self.alias)
        self.io = QComboBox(); self.io.addItems(['', '내부', '외부', '내/외부']); f.addRow('내·외부 (장소)', self.io)
        self.date = QLineEdit(); self.date.setPlaceholderText('직접 입력 · 불명확해도 됨 (예: 그해 겨울쯤)'); f.addRow('날짜 (사건)', self.date)
        self.time = QLineEdit(); f.addRow('시각 (사건)', self.time)
        self.order = QSpinBox(); self.order.setRange(0, 100000); self.order.setSpecialValueText('미정'); f.addRow('타임라인 순서 (사건)', self.order)
        self.status = QComboBox(); self.status.addItems(FORESHADOW); f.addRow('복선 상태 (직접 지정)', self.status)
        self.plan = QLineEdit(); self.plan.setPlaceholderText('예정 회수 위치 (직접 입력)'); f.addRow('예정 회수', self.plan)
        self.planted = QComboBox(); self.payoff = QComboBox(); f.addRow('등록 위치 씬', self.planted); f.addRow('실제 회수 씬', self.payoff)
        self.link_list = QListWidget(); self.link_list.setMaximumHeight(110); self.link_list.itemDoubleClicked.connect(lambda it: self.navigate.emit(it.data(Qt.UserRole)))
        f.addRow('연결 (더블 클릭: 이동)', self.link_list)
        lr = QHBoxLayout(); a = QPushButton('연결 추가…'); a.clicked.connect(self.add_link); r = QPushButton('연결 빼기'); r.clicked.connect(self.remove_link)
        lr.addWidget(a); lr.addWidget(r); f.addRow(lr)
        # 07·12-12 (13)(14)(15): 참고 이미지. 등록하면 보이고, 누르면 원본 크기로 보며, 없으면 그림 칸 자체를 숨긴다.
        self.imgs = QListWidget(); self.imgs.setViewMode(QListView.IconMode); self.imgs.setIconSize(QSize(72, 54)); self.imgs.setMaximumHeight(110)
        self.imgs.setMovement(QListView.Static); self.imgs.setResizeMode(QListView.Adjust); self.imgs.setWordWrap(True)
        self.imgs.setToolTip('누르면 원본 크기로 봅니다. "카드에 숨김"인 이미지는 자료 카드에 나오지 않습니다.'); self.imgs.itemClicked.connect(self.view_image)
        f.addRow('참고 이미지 (누르면 크게)', self.imgs)
        ir = FlowLayout(); self.img_add = QPushButton('이미지 추가…'); self.img_add.clicked.connect(self.add_image)
        self.img_hide = QPushButton('카드에 숨김/표시'); self.img_hide.clicked.connect(self.toggle_image)
        self.img_left = QPushButton('◀ 앞으로'); self.img_left.clicked.connect(lambda: self.move_image(-1))
        self.img_del = QPushButton('이미지 삭제'); self.img_del.clicked.connect(self.delete_image)
        for x in (self.img_add, self.img_hide, self.img_left, self.img_del): ir.addWidget(x)
        self.img_row = QWidget(); self.img_row.setLayout(ir); f.addRow(self.img_row)
        # 07 첨부: 고른 파일의 사본을 작품 안에 보관. 프로그램은 열거나 실행하지 않고, 꺼낼 때는 사본을 저장만 한다.
        self.files = QListWidget(); self.files.setMaximumHeight(100); self.files.setToolTip('첨부 파일은 프로그램에서 열지 않습니다. "사본 저장…"으로 꺼내 쓰세요.')
        f.addRow('첨부 파일', self.files)
        fr2 = FlowLayout()
        self.file_add = QPushButton('파일 첨부…'); self.file_add.clicked.connect(self.add_file)
        self.file_save = QPushButton('사본 저장…'); self.file_save.clicked.connect(self.save_file)
        self.file_ren = QPushButton('이름 바꾸기'); self.file_ren.clicked.connect(self.rename_file)
        self.file_del = QPushButton('첨부 삭제'); self.file_del.clicked.connect(self.delete_file)
        for x in (self.file_add, self.file_save, self.file_ren, self.file_del): fr2.addWidget(x)
        self.file_row = QWidget(); self.file_row.setLayout(fr2); f.addRow(self.file_row)
        br = QHBoxLayout()
        self.apply_btn = QPushButton('적용'); self.apply_btn.setObjectName('Primary'); self.apply_btn.clicked.connect(self.apply)
        h = QPushButton('수정 이력'); h.clicked.connect(self.history); d = QPushButton('복제'); d.clicked.connect(self.duplicate)
        t = QPushButton('휴지통으로'); t.setObjectName('Danger'); t.clicked.connect(self.trash)
        for x in (self.apply_btn, h, d, t): br.addWidget(x)
        f.addRow(br)
        self.setEnabled(False)

    def load(self, id):
        w = self.app.work; self.id = id
        if not id: self.head.setText('자료를 선택하세요'); self.setEnabled(False); self.fill_images(); self.fill_files(); return
        m = w.material(id); d = m['data']; self.setEnabled(True)
        self.head.setText(f"{m['category']} 자료"); self.cat.clear(); self.cat.addItems(w.categories()); self.cat.setCurrentText(m['category'])
        self.title.setText(m['title']); self.body.setPlainText(m['body']); self.tags.setText(', '.join(d.get('tags', [])))
        self.secret.setChecked(m['secret']); self.fav.setChecked(m['favorite']); self.pin.setChecked(m['pinned'])
        self.alias.setText(d.get('alias', '')); self.io.setCurrentText(d.get('io', '')); self.date.setText(d.get('date', '')); self.time.setText(d.get('time', ''))
        self.order.setValue(d.get('order') or 0); self.status.setCurrentText(d.get('status', '미회수')); self.plan.setText(d.get('payoff_plan', ''))
        scenes = [('', '(없음)')] + link_targets(w, 'scene')
        for cb, key in ((self.planted, 'planted'), (self.payoff, 'payoff')):
            cb.clear(); [cb.addItem(t, i) for i, t in scenes]; cb.setCurrentIndex(max(0, cb.findData(d.get(key) or '')))
        cat = m['category']
        for wd, on in ((self.alias, cat == '장소'), (self.io, cat == '장소'), (self.date, cat == '사건'), (self.time, cat == '사건'), (self.order, cat == '사건'),
                       (self.status, cat == '복선'), (self.plan, cat == '복선'), (self.planted, cat == '복선'), (self.payoff, cat == '복선')):
            self.form.setRowVisible(wd, on)   # 분류에 맞는 항목만 보인다
        self.links = list(d.get('links', [])); self._fill_links()
        self.fields.setRowCount(0)
        for x in d.get('fields', []): self.add_field(x['name'], x['value'])
        self.fill_images(); self.fill_files()

    # ------------------------------------------------------------ 첨부 파일 (07)
    def fill_files(self, keep=None):
        w = self.app.work; self.files.clear()
        xs = w.material_files(self.id) if (w and self.id) else []
        for x in xs:
            it = QListWidgetItem(f"{x['name']}  ·  {_size_text(x['size'])}"); it.setData(Qt.UserRole, x['id']); it.setData(Qt.UserRole + 1, x['name']); self.files.addItem(it)
            if x['id'] == keep: self.files.setCurrentItem(it)
        self.form.setRowVisible(self.files, bool(xs))
        for b in (self.file_save, self.file_ren, self.file_del): b.setVisible(bool(xs))

    def _cur_file(self):
        it = self.files.currentItem()
        if not it: QMessageBox.information(self, '첨부 파일', '먼저 첨부 파일을 하나 고르세요.')
        return it

    def add_file(self):
        import os
        from materialfiles import MAX_FILE
        from PySide6.QtWidgets import QFileDialog
        w = self.app.work
        if not w or not self.id: return
        path, _ = QFileDialog.getOpenFileName(self, '첨부할 파일 선택', '', '모든 파일 (*)')
        if not path: return
        try:
            if os.path.getsize(path) > MAX_FILE: raise ValueError('file too large')
            with open(path, 'rb') as fh: data = fh.read(MAX_FILE + 1)        # 원본은 읽기만 한다
            new = w.add_material_file(self.id, os.path.basename(path), data)
        except OSError:
            QMessageBox.warning(self, '첨부 파일', '파일을 읽을 수 없습니다. 원본은 그대로입니다.'); return
        except ValueError as e:
            msg = {'file too large': '파일 하나는 10MB까지 첨부할 수 있습니다.', 'too many files': '자료 하나에 첨부 파일은 10개까지입니다.',
                   'work attachments full': '작품 전체 첨부 파일은 100MB까지입니다. 필요 없는 첨부를 지운 뒤 다시 해 주세요.'}.get(str(e), '첨부할 수 없습니다.')
            QMessageBox.warning(self, '첨부 파일', msg); return
        self.app.changed(); self.fill_files(new)

    def save_file(self):
        from ui_storage import ask_save_path
        from ui_export import safe_write
        it = self._cur_file()
        if not it: return
        path = ask_save_path(self, it.data(Qt.UserRole + 1), '모든 파일 (*)')
        if not path: return
        try: safe_write(path, self.app.work.material_file_data(it.data(Qt.UserRole)))
        except Exception: QMessageBox.warning(self, '사본 저장', '저장하지 못했습니다. 작품은 바뀌지 않았습니다.'); return
        self.app.toast('첨부 파일 사본을 저장했습니다')

    def rename_file(self):
        it = self._cur_file()
        if not it: return
        t, ok = QInputDialog.getText(self, '첨부 이름 바꾸기', '새 이름', text=it.data(Qt.UserRole + 1))
        if not ok or not t.strip(): return
        self.app.work.rename_material_file(it.data(Qt.UserRole), t); self.app.changed(); self.fill_files(it.data(Qt.UserRole))

    def delete_file(self):
        it = self._cur_file()
        if not it: return
        if QMessageBox.question(self, '첨부 삭제', '이 첨부 파일 사본을 작품에서 지웁니다. 원본 파일은 그대로입니다.') != QMessageBox.Yes: return
        self.app.work.delete_material_file(it.data(Qt.UserRole), confirmed=True); self.app.changed(); self.fill_files()

    # ------------------------------------------------------------ 사용자 정의 항목
    def add_field(self, name='', value=''):
        if self.fields.rowCount() >= 30: QMessageBox.information(self, '내 항목', '자료 하나에 항목은 30개까지 넣을 수 있습니다.'); return
        r = self.fields.rowCount(); self.fields.insertRow(r)
        self.fields.setItem(r, 0, QTableWidgetItem(name if isinstance(name, str) else '')); self.fields.setItem(r, 1, QTableWidgetItem(value))

    def remove_field(self):
        r = self.fields.currentRow()
        if r >= 0: self.fields.removeRow(r)

    def load_cat_fields(self):
        w = self.app.work
        if not w or not self.id: return
        have = {self.fields.item(r, 0).text().strip() for r in range(self.fields.rowCount()) if self.fields.item(r, 0)}
        new = [n for n in w.category_field_names(self.cat.currentText()) if n not in have]
        if not new: QMessageBox.information(self, '내 항목', '이 분류의 다른 자료에 불러올 새 항목이 없습니다.'); return
        for n in new: self.add_field(n, '')

    def field_values(self):
        out = []
        for r in range(self.fields.rowCount()):
            n = (self.fields.item(r, 0).text() if self.fields.item(r, 0) else '').strip(); v = self.fields.item(r, 1).text() if self.fields.item(r, 1) else ''
            if n: out.append({'name': n, 'value': v})
            elif v.strip(): raise ValueError('항목 이름이 빈 칸이 있습니다')
        return out

    # ------------------------------------------------------------ 참고 이미지
    def _cur_image(self):
        it = self.imgs.currentItem(); return it.data(Qt.UserRole) if it else None

    def fill_images(self, keep=None):
        from ui_charimages import source_pixmap, fitted
        w = self.app.work; self.imgs.clear()
        xs = w.material_images(self.id, with_png=True) if (w and self.id) else []
        for x in xs:
            it = QListWidgetItem(QIcon(fitted(source_pixmap(x['png'], 'mat:' + x['sha256']), 72, 54)), (x['title'] or '이미지') + (' (카드에 숨김)' if x['hidden'] else ''))
            it.setData(Qt.UserRole, x['id']); it.setData(Qt.UserRole + 1, x['title']); self.imgs.addItem(it)
            if x['id'] == keep: self.imgs.setCurrentItem(it)
        self.form.setRowVisible(self.imgs, bool(xs))                     # (15) 미등록이면 그림 칸 숨김
        for b in (self.img_hide, self.img_left, self.img_del): b.setVisible(bool(xs))

    def view_image(self, it):
        from ui_charimages import ImageViewer
        if it and self.app.work: ImageViewer(self.app.work.material_image_png(it.data(Qt.UserRole)), it.data(Qt.UserRole + 1) or '참고 이미지', self).exec()

    def add_image(self):
        from ui_charimages import pick_image, REF_LONG_SIDE
        w = self.app.work
        if not w or not self.id: return
        data = pick_image(self, REF_LONG_SIDE)
        if not data: return
        try: new = w.add_material_image(self.id, data)
        except ValueError: QMessageBox.warning(self, '자료 참고 이미지', '자료 하나에 10장, 한 작품에 400장까지 등록할 수 있습니다.'); return
        self.app.changed(); self.fill_images(new); self.images_changed.emit()

    def toggle_image(self):
        i = self._cur_image()
        if not i: QMessageBox.information(self, '자료 참고 이미지', '먼저 이미지를 하나 고르세요.'); return
        hidden = next(x['hidden'] for x in self.app.work.material_images(self.id) if x['id'] == i)
        self.app.work.set_material_image(i, hidden=not hidden); self.app.changed(); self.fill_images(i); self.images_changed.emit()

    def move_image(self, step):
        i = self._cur_image()
        if not i: return
        self.app.work.move_material_image(i, step); self.app.changed(); self.fill_images(i); self.images_changed.emit()

    def delete_image(self):
        i = self._cur_image()
        if not i: QMessageBox.information(self, '자료 참고 이미지', '먼저 이미지를 하나 고르세요.'); return
        if QMessageBox.question(self, '참고 이미지 삭제', '이 이미지를 작품에서 지웁니다. 원본 파일은 그대로입니다.') != QMessageBox.Yes: return
        self.app.work.delete_material_image(i, confirmed=True); self.app.changed(); self.fill_images(); self.images_changed.emit()

    def _fill_links(self):
        self.link_list.clear()
        for l in self.links:
            it = QListWidgetItem(link_label(self.app.work, l)); it.setData(Qt.UserRole, l); self.link_list.addItem(it)

    def add_link(self):
        w = self.app.work
        kinds = {'인물': 'character', '씬': 'scene', '회차': 'episode', '다른 자료': 'material'}
        k, ok = QInputDialog.getItem(self, '연결 추가', '연결할 대상 종류', list(kinds), 0, False)
        if not ok: return
        targets = link_targets(w, kinds[k], exclude=self.id)
        if not targets: QMessageBox.information(self, '연결 추가', '연결할 대상이 없습니다.'); return
        t, ok = QInputDialog.getItem(self, '연결 추가', '대상', [x[1] for x in targets], 0, False)
        if not ok: return
        self.links.append({'kind': kinds[k], 'id': targets[[x[1] for x in targets].index(t)][0]}); self._fill_links()

    def remove_link(self):
        r = self.link_list.currentRow()
        if r >= 0: self.links.pop(r); self._fill_links()

    def apply(self):
        w = self.app.work
        if not self.id: return
        cat = self.cat.currentText()
        try: fields = self.field_values()
        except ValueError as e: QMessageBox.warning(self, '자료 적용', f'{e}. 이름을 적거나 그 줄을 빼 주세요.'); return
        data = {'tags': [x.strip() for x in self.tags.text().split(',') if x.strip()], 'links': self.links, 'fields': fields}
        if cat == '장소': data.update(alias=self.alias.text(), io=self.io.currentText())
        if cat == '사건': data.update(date=self.date.text(), time=self.time.text(), order=self.order.value() or None)
        if cat == '복선': data.update(status=self.status.currentText(), payoff_plan=self.plan.text(), planted=self.planted.currentData() or None, payoff=self.payoff.currentData() or None)
        try:
            w.update_material(self.id, title=self.title.text(), body=self.body.toPlainText(), category=cat, secret=self.secret.isChecked(),
                              favorite=self.fav.isChecked(), pinned=self.pin.isChecked(), data=data)
        except ValueError as e:
            QMessageBox.warning(self, '자료 적용', f'입력값을 확인해 주세요. 제목은 비울 수 없습니다. ({e})'); return
        self.app.changed(); self.changed.emit()

    def history(self):
        if not self.id: return
        hs = self.app.work.material_history(self.id)
        d = QDialog(self); d.setWindowTitle('자료 수정 이력 (이전 판)'); l = QVBoxLayout(d)
        lst = QListWidget(); view = QPlainTextEdit(); view.setReadOnly(True)
        for h in hs:
            it = QListWidgetItem(f"{h['at'][:16].replace('T', ' ')} UTC · {h['title']}"); it.setData(Qt.UserRole, h['body']); lst.addItem(it)
        lst.currentItemChanged.connect(lambda cur, _p: view.setPlainText(cur.data(Qt.UserRole) if cur else ''))
        if not hs: l.addWidget(QLabel('이전 판이 없습니다.'))
        l.addWidget(lst); l.addWidget(view, 1); l.addWidget(QLabel('이력은 열람 전용입니다. 필요한 문장은 복사해서 쓰세요.'))
        d.resize(640, 480); d.exec()

    def duplicate(self):
        if not self.id: return
        new = self.app.work.duplicate_material(self.id); self.app.changed(); self.changed.emit(); self.load(new)

    def trash(self):
        if not self.id: return
        if not _confirm(self, '자료 휴지통 이동', '선택한 자료를 휴지통으로 옮깁니다. 연결된 인물·씬·원고는 바뀌지 않으며 복원할 수 있습니다.'): return
        self.app.work.trash_material(self.id, confirmed=True); self.app.changed(); self.load(None); self.changed.emit()


# ---------------------------------------------------------------------- idea board (C안)
class IdeaCard(QGraphicsObject):
    moved = Signal(str)

    def __init__(self, m, color, pal):
        super().__init__(); self.m = m; self.color = QColor(color); self.pal = pal
        b = m['data'].get('board') or {}
        self.w, self.h = b.get('w', 200), b.get('h', 130)
        self.setPos(b.get('x', 0), b.get('y', 0))
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)

    def boundingRect(self): return QRectF(-4, -4, self.w + 8, self.h + 8)

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0, 0, self.w, self.h)
        p.setPen(QPen(QColor(self.pal['primary']) if self.isSelected() else QColor('#00000030'), 2 if self.isSelected() else 1))
        p.setBrush(QColor('#FBF3CF') if self.m['category'] == '자유 메모' else QColor(self.pal['surface'])); p.drawRoundedRect(r, 6, 6)
        p.fillRect(QRectF(0, 0, self.w, 6), self.color)
        f = QFont(p.font()); f.setBold(True); f.setPixelSize(13); p.setFont(f); fm = QFontMetrics(f)
        p.setPen(QColor(self.pal['text']) if self.m['category'] != '자유 메모' else QColor('#3C3B30'))
        star = '★ ' if self.m['favorite'] else ''
        p.drawText(QRectF(10, 12, self.w - 20, 20), Qt.AlignLeft, fm.elidedText(star + self.m['title'], Qt.ElideRight, int(self.w - 20)))
        f.setBold(False); f.setPixelSize(12); p.setFont(f)
        p.drawText(QRectF(10, 36, self.w - 20, self.h - 44), Qt.AlignLeft | Qt.TextWordWrap, self.m['body'][:600])

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e); self.moved.emit(self.m['id'])


class IdeaBoard(QWidget):
    open_material = Signal(str)

    def __init__(self, app):
        super().__init__(); self.app = app; self.cards = {}
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout(); v.addLayout(bar)
        self.which = QComboBox(); self.which.addItem('아이디어', '아이디어'); self.which.addItem('자유 메모 (포스트잇)', '자유 메모'); self.which.currentIndexChanged.connect(self.refresh)
        bar.addWidget(QLabel('보드에 놓을 분류')); bar.addWidget(self.which)
        for t, fn in (('새 카드', self.add), ('카드 크게', lambda: self.resize_sel(1.2)), ('카드 작게', lambda: self.resize_sel(1 / 1.2)), ('자료로 열기', self.open_sel)):
            b = QPushButton(t); b.clicked.connect(fn); bar.addWidget(b)
        bar.addStretch()
        self.scene = QGraphicsScene(self); self.view = QGraphicsView(self.scene); self.view.setRenderHint(QPainter.Antialiasing)
        self.view.setDragMode(QGraphicsView.RubberBandDrag); self.view.setAlignment(Qt.AlignLeft | Qt.AlignTop); v.addWidget(self.view, 1)
        bl = QLabel('카드는 끌어서 자유롭게 놓을 수 있고, 위치·크기는 작품 파일에 저장됩니다. 보드는 기존 자료를 그대로 보여 주며 복사본을 만들지 않습니다.'); bl.setWordWrap(True); v.addWidget(bl)   # 12-16: 긴 안내는 줄바꿈

    def refresh(self):
        self.scene.clear(); self.cards = {}
        w = self.app.work
        if not w: return
        pal = palette(self.app.settings.get('theme'), self.app.settings.get('mode')); self.view.setBackgroundBrush(QColor(pal['bg']))
        colors = w.category_colors(); cat = self.which.currentData()
        for i, m in enumerate(w.materials(cat)):
            if not m['data'].get('board'): m['data']['board'] = {'x': (i % 4) * 230.0, 'y': (i // 4) * 160.0, 'w': 200.0, 'h': 130.0}
            c = IdeaCard(m, colors.get(cat, '#C9C5BB'), pal); c.moved.connect(self.save_pos); self.scene.addItem(c); self.cards[m['id']] = c
        self.scene.setSceneRect(self.scene.itemsBoundingRect().united(QRectF(0, 0, 1600, 1000)).adjusted(-40, -40, 400, 400))

    def save_pos(self, id):
        c = self.cards[id]
        self.app.work.update_material(id, data={'board': {'x': c.pos().x(), 'y': c.pos().y(), 'w': c.w, 'h': c.h}}); self.app.changed()

    def add(self):
        w = self.app.work
        if not w: return
        t, ok = QInputDialog.getText(self, '새 카드', '제목')
        if not ok or not t.strip(): return
        c = self.view.mapToScene(self.view.viewport().rect().center())
        w.add_material(self.which.currentData(), t.strip(), data={'board': {'x': c.x() - 100, 'y': c.y() - 65, 'w': 200, 'h': 130}})
        self.app.changed(); self.refresh()

    def resize_sel(self, k):
        for c in [i for i in self.scene.selectedItems() if isinstance(i, IdeaCard)]:
            c.prepareGeometryChange(); c.w = max(60, min(800, c.w * k)); c.h = max(40, min(800, c.h * k)); self.save_pos(c.m['id'])
        self.scene.update()

    def open_sel(self):
        sel = [i for i in self.scene.selectedItems() if isinstance(i, IdeaCard)]
        if sel: self.open_material.emit(sel[0].m['id'])


# ---------------------------------------------------------------------- planning page
class PlanningPage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.current = (None, None)
        lay = QVBoxLayout(self)
        top = FlowLayout(); lay.addLayout(top)        # 12-16: 좁은 창에서는 다음 줄로
        from ui_header import PageTitle; top.addWidget(PageTitle('planning', '작품 기획'))
        self.view = QComboBox(); [self.view.addItem(n, k) for k, n in (('mixed', '문서·자료 혼합 (기본)'), ('editorial', '전체 기획서'), ('board', '아이디어 보드'))]
        self.view.setCurrentIndex(max(0, self.view.findData(app.settings.get('planning_view')))); self.view.currentIndexChanged.connect(self.view_changed); top.addWidget(self.view)
        self.search = QLineEdit(); self.search.setPlaceholderText('자료 검색 (제목·내용·태그·별칭·내 항목)'); self.search.textChanged.connect(self.fill_cards); top.addWidget(self.search, 1)
        self.card_mode = QComboBox(); self.card_mode.addItem('카드형', 'cards'); self.card_mode.addItem('목록형', 'list')
        self.card_mode.setCurrentIndex(max(0, self.card_mode.findData(app.settings.get('material_view')))); self.card_mode.currentIndexChanged.connect(self.mode_changed); top.addWidget(self.card_mode)
        self.sort = QComboBox(); [self.sort.addItem(n, k) for k, n in (('manual', '내 순서'), ('title', '제목순'), ('modified', '수정일순'), ('created', '작성일순'))]
        self.sort.setToolTip('자료 정렬 (상단 고정 자료는 늘 맨 위). "내 순서"일 때만 끌어서 순서를 바꿀 수 있습니다.')
        self.sort.setCurrentIndex(max(0, self.sort.findData(app.settings.get('material_sort')))); self.sort.currentIndexChanged.connect(self.sort_changed); top.addWidget(self.sort)
        self.sort_desc = QCheckBox('거꾸로'); self.sort_desc.setChecked(bool(app.settings.get('material_sort_desc'))); self.sort_desc.toggled.connect(self.sort_changed); top.addWidget(self.sort_desc)
        for text, fn in (('분류 관리…', self.manage_categories), ('휴지통 보기', self.show_trash), ('출력…', self.export_plan)):
            b = QPushButton(text); b.clicked.connect(fn); top.addWidget(b)
        self.fold = QPushButton('참고 패널 접기'); self.fold.clicked.connect(self.toggle_ref); top.addWidget(self.fold)
        self.stack = QStackedWidget(); lay.addWidget(self.stack, 1)
        # D mixed
        mixed = QSplitter(); self.stack.addWidget(mixed)
        self.toc = QTreeWidget(); self.toc.setHeaderHidden(True); self.toc.currentItemChanged.connect(self.toc_changed); mixed.addWidget(self.toc)
        self.center = QStackedWidget(); mixed.addWidget(self.center)
        docw = QWidget(); dv = QVBoxLayout(docw); dv.setContentsMargins(0, 0, 0, 0)
        self.doc_title = QLabel(''); self.doc_title.setObjectName('Heading'); dv.addWidget(self.doc_title)
        self.doc_note = QLabel(''); self.doc_note.setObjectName('Muted'); self.doc_note.setWordWrap(True); dv.addWidget(self.doc_note)
        self.doc = QPlainTextEdit(); dv.addWidget(self.doc, 1)
        dr = QHBoxLayout(); dv.addLayout(dr)
        self.doc_save = QPushButton('문서 적용'); self.doc_save.setObjectName('Primary'); self.doc_save.clicked.connect(self.save_doc); dr.addWidget(self.doc_save)
        b = QPushButton('문서 수정 이력'); b.clicked.connect(self.doc_history); dr.addWidget(b); dr.addStretch()
        self.center.addWidget(docw)
        catw = QSplitter(Qt.Vertical); self.center.addWidget(catw)
        top2 = QWidget(); tv = QVBoxLayout(top2); tv.setContentsMargins(0, 0, 0, 0)
        cr = QHBoxLayout(); tv.addLayout(cr)
        self.cat_title = QLabel(''); self.cat_title.setObjectName('Heading'); cr.addWidget(self.cat_title, 1)
        b = QPushButton('새 자료'); b.setObjectName('Primary'); b.clicked.connect(self.add_material); cr.addWidget(b)
        self.cards = QListWidget(); self.cards.setDragDropMode(QAbstractItemView.InternalMove); self.cards.model().rowsMoved.connect(self.cards_moved)
        import ui_states        # 12-16 (19)(20)
        ui_states.attach(self.cards, lambda: '' if not self.app.work else ('검색 결과가 없습니다.' if self.search.text().strip() else '이 분류에는 아직 자료가 없습니다. "새 자료"를 눌러 주세요.'))
        self.cards.currentItemChanged.connect(lambda cur, _p: self.editor.load(cur.data(Qt.UserRole) if cur else None)); tv.addWidget(self.cards, 1)
        self.cards.itemDoubleClicked.connect(self.view_card_image)     # (14) 카드 그림 두 번 누르면 원본 크기
        catw.addWidget(top2)
        self.editor = MaterialEditor(app); self.editor.changed.connect(self.refresh_keep); self.editor.navigate.connect(self.navigate); self.editor.images_changed.connect(self.fill_cards)
        from PySide6.QtWidgets import QScrollArea, QFrame
        esa = QScrollArea(); esa.setWidgetResizable(True); esa.setFrameShape(QFrame.NoFrame); esa.setWidget(self.editor)   # 12-16: 작은 창에서는 자료 편집만 스크롤
        catw.addWidget(esa); catw.setSizes([300, 600])
        self.ref = QWidget(); rv = QVBoxLayout(self.ref); mixed.addWidget(self.ref)
        h = QLabel('참고 · 이 자료를 연결한 자료'); h.setObjectName('Heading'); rv.addWidget(h)
        self.back = QListWidget(); self.back.itemDoubleClicked.connect(lambda it: self.select_material(it.data(Qt.UserRole))); rv.addWidget(self.back, 1)
        self.fs = QLabel(''); self.fs.setObjectName('Muted'); self.fs.setWordWrap(True); rv.addWidget(self.fs)
        mixed.setSizes([220, 760, 260]); mixed.setChildrenCollapsible(False); self.toc.setMinimumWidth(150)
        # A editorial
        edw = QWidget(); ev = QVBoxLayout(edw); self.stack.addWidget(edw)
        self.ed_secret = QCheckBox('비밀 자료 포함 (화면에서만, 기본 제외)'); self.ed_secret.toggled.connect(self.fill_editorial); ev.addWidget(self.ed_secret)
        self.editorial = QTextBrowser(); self.editorial.setOpenLinks(False); self.editorial.setOpenExternalLinks(False); ev.addWidget(self.editorial, 1)
        # C board
        self.board = IdeaBoard(app); self.board.open_material.connect(self.open_from_board); self.stack.addWidget(self.board)
        self.stack.setCurrentIndex(self.view.currentIndex())
        if not app.settings.get('planning_ref'): self.ref.hide(); self.fold.setText('참고 패널 펼치기')

    # ------------------------------------------------------------ settings (27, 28)
    def view_changed(self, *_):
        self.app.settings.set('planning_view', self.view.currentData()); self.app.settings.save(); self.stack.setCurrentIndex(self.view.currentIndex()); self.refresh()

    def sort_changed(self, *_):
        self.app.settings.set('material_sort', self.sort.currentData()); self.app.settings.set('material_sort_desc', self.sort_desc.isChecked()); self.app.settings.save()
        self.sort_desc.setEnabled(self.sort.currentData() != 'manual'); self.fill_cards()

    def mode_changed(self, *_):
        self.app.settings.set('material_view', self.card_mode.currentData()); self.app.settings.save(); self.fill_cards()

    def toggle_ref(self):
        v = not self.ref.isVisible(); self.ref.setVisible(v); self.fold.setText('참고 패널 접기' if v else '참고 패널 펼치기')
        self.app.settings.set('planning_ref', v); self.app.settings.save()

    # ------------------------------------------------------------ fill
    def refresh(self):
        w = self.app.work
        self.toc.blockSignals(True); self.toc.clear(); self.toc.blockSignals(False)
        if not w: return
        k = self.view.currentData()
        if k == 'editorial': self.fill_editorial(); return
        if k == 'board': self.board.refresh(); return
        docs = QTreeWidgetItem(['기획 문서']); self.toc.addTopLevelItem(docs)
        for n in ('로그라인', '작품 소개') + DOCS:
            it = QTreeWidgetItem([n]); it.setData(0, Qt.UserRole, (ROLE_DOC, n)); docs.addChild(it)
        it = QTreeWidgetItem(['회차 줄거리']); it.setData(0, Qt.UserRole, (ROLE_EPSUM, None)); docs.addChild(it)
        mats = QTreeWidgetItem(['설정 자료']); self.toc.addTopLevelItem(mats)
        colors = w.category_colors()
        for c in w.categories():
            n = len(w.materials(c)); it = QTreeWidgetItem([f'{c} ({n})']); it.setIcon(0, swatch(colors.get(c, '#C9C5BB'))); it.setData(0, Qt.UserRole, (ROLE_CAT, c)); mats.addChild(it)
            it.setToolTip(0, c)
        self.toc.expandAll()
        last = self.app.settings.get('planning_last')    # 27: 마지막 열람 위치
        target = None
        for i in range(self.toc.topLevelItemCount()):
            top = self.toc.topLevelItem(i)
            for j in range(top.childCount()):
                d = top.child(j).data(0, Qt.UserRole)
                if self.current != (None, None) and tuple(d) == tuple(self.current): target = top.child(j)
                elif target is None and last and f'{d[0]}:{d[1]}' == last: target = top.child(j)
        self.toc.setCurrentItem(target or docs.child(0))
        s = w.foreshadow_summary(); self.fs.setText(f"복선 집계 · 미회수 {s['미회수']} · 회수 {s['회수']} · 보류 {s['보류']}")

    def refresh_keep(self):
        keep = self.editor.id; self.refresh()
        if keep: self.select_material(keep)

    def toc_changed(self, cur, _prev):
        if not cur or not cur.data(0, Qt.UserRole): return
        role, key = cur.data(0, Qt.UserRole); self.current = (role, key)
        if role != ROLE_CAT:   # 기기 설정(암호화 안 됨)에는 고정된 문서 이름만 남긴다. 사용자 분류 이름은 남기지 않는다.
            self.app.settings.set('planning_last', f'{role}:{key}'); self.app.settings.save()
        w = self.app.work
        if role == ROLE_DOC:
            self.center.setCurrentIndex(0); self.doc_title.setText(key); self.doc.setReadOnly(False); self.doc_save.setEnabled(True)
            self.doc.setPlainText(w.planning_doc(key))
            self.doc_note.setText('작품 상세 정보와 같은 원본입니다. 여기서 고치면 작품 정보에도 그대로 반영됩니다.' if key in ('로그라인', '작품 소개') else '')
        elif role == ROLE_EPSUM:
            self.center.setCurrentIndex(0); self.doc_title.setText('회차 줄거리'); self.doc.setReadOnly(True); self.doc_save.setEnabled(False)
            self.doc.setPlainText('\n\n'.join(f'{t}\n{s or "(줄거리 없음)"}' for _, t, s in w.episode_summaries()))
            self.doc_note.setText('회차·씬 화면의 회차 요약을 원본으로 보여 줍니다. 수정은 회차·씬 화면에서 합니다.')
        else:
            self.center.setCurrentIndex(1); self.cat_title.setText(key); self.fill_cards()

    def fill_cards(self, *_):
        w = self.app.work
        if not w or self.current[0] != ROLE_CAT: return
        keep = self.editor.id
        self.cards.blockSignals(True); self.cards.clear()
        cards = self.card_mode.currentData() == 'cards'
        self.cards.setViewMode(QListView.IconMode if cards else QListView.ListMode); self.cards.setWordWrap(True)
        self.cards.setGridSize(QSize(220, 96) if cards else QSize()); self.cards.setMovement(QListView.Snap if cards else QListView.Free)
        manual = self.sort.currentData() == 'manual'; self.sort_desc.setEnabled(not manual)
        self.cards.setDragDropMode(QAbstractItemView.InternalMove if (manual and not self.search.text()) else QAbstractItemView.NoDragDrop)
        color = QColor(w.category_colors().get(self.current[1], '#C9C5BB'))
        mats = w.materials(self.current[1], query=self.search.text(), sort=self.sort.currentData(), desc=self.sort_desc.isChecked() and not manual); covers = w.material_cover_map()
        has_img = any(m['id'] in covers for m in mats)                   # (15) 이미지가 하나도 없으면 카드에 그림 칸이 생기지 않는다
        self.cards.setIconSize(QSize(96, 64) if cards else QSize(40, 28))
        if cards: self.cards.setGridSize(QSize(220, 168 if has_img else 96))
        from ui_charimages import source_pixmap, fitted
        for m in mats:
            mark = ('[고정] ' if m['pinned'] else '') + ('★ ' if m['favorite'] else '') + ('[비밀] ' if m['secret'] else '')
            text = f"{mark}{m['title']}" + (f"\n{m['body'][:60]}" if cards else f"   ·  {m['body'][:80]}")
            it = QListWidgetItem(text.replace('\n\n', '\n').strip()); it.setData(Qt.UserRole, m['id']); it.setToolTip(m['title'])
            if m['id'] in covers:                                          # (13) 등록 이미지 표시
                h, png = covers[m['id']]; sz = self.cards.iconSize(); it.setIcon(QIcon(fitted(source_pixmap(png, 'mat:' + h), sz.width(), sz.height())))
                it.setToolTip(m['title'] + ' · 두 번 누르면 이미지를 크게 봅니다')
            it.setBackground(QBrush(QColor(color.red(), color.green(), color.blue(), 60))); self.cards.addItem(it)
            if m['id'] == keep: self.cards.setCurrentItem(it)
        self.cards.blockSignals(False)
        if self.cards.currentItem() is None: self.editor.load(None)
        self.fill_back()

    def view_card_image(self, it):
        from ui_charimages import ImageViewer
        w = self.app.work; mid = it.data(Qt.UserRole) if it else None
        xs = [x for x in w.material_images(mid) if not x['hidden']] if (w and mid) else []
        if xs: ImageViewer(w.material_image_png(xs[0]['id']), xs[0]['title'] or it.toolTip().split(' · ')[0], self).exec()

    def fill_back(self):
        self.back.clear(); w = self.app.work
        if not w or not self.editor.id: return
        for m in w.backlinks('material', self.editor.id):
            it = QListWidgetItem(f"{m['category']} · {m['title']}"); it.setData(Qt.UserRole, m['id']); self.back.addItem(it)

    def cards_moved(self, *_):
        w = self.app.work; ids = [self.cards.item(i).data(Qt.UserRole) for i in range(self.cards.count())]
        others = [m['id'] for m in w.materials() if m['id'] not in ids]
        w.reorder_materials(ids + others); self.app.changed()

    def export_plan(self):
        """09: 작품 기획·설정 자료 출력 (PDF·DOCX·TXT). 비밀 자료·자유 메모 기본 제외."""
        from ui_dataexport import PlanExportDialog
        if not self.app.work: return None
        d = PlanExportDialog(self, self.app); d.exec(); return d

    def fill_editorial(self, *_):
        w = self.app.work
        if w: self.editorial.setPlainText(w.editorial_text(include_secret=self.ed_secret.isChecked()))

    # ------------------------------------------------------------ actions
    def save_doc(self):
        role, key = self.current
        if role != ROLE_DOC: return
        try: self.app.work.set_planning_doc(key, self.doc.toPlainText())
        except ValueError as e: QMessageBox.warning(self, '문서 적용', f'저장할 수 없습니다. ({e})'); return
        self.app.changed(); self.app.toast(f'{key} 적용')

    def doc_history(self):
        role, key = self.current
        if role != ROLE_DOC or key in ('로그라인', '작품 소개'):
            QMessageBox.information(self, '문서 수정 이력', '로그라인·작품 소개의 이력은 작품 상세 정보의 변경 이력에서 볼 수 있습니다.'); return
        hs = self.app.work.planning_doc_history(key)
        d = QDialog(self); d.setWindowTitle(f'{key} 수정 이력'); l = QVBoxLayout(d); lst = QListWidget(); view = QPlainTextEdit(); view.setReadOnly(True)
        for h in hs:
            it = QListWidgetItem(h['at'][:16].replace('T', ' ') + ' UTC'); it.setData(Qt.UserRole, h['body']); lst.addItem(it)
        lst.currentItemChanged.connect(lambda cur, _p: view.setPlainText(cur.data(Qt.UserRole) if cur else ''))
        l.addWidget(lst); l.addWidget(view, 1); d.resize(640, 480); d.exec()

    def add_material(self):
        if self.current[0] != ROLE_CAT: return
        t, ok = QInputDialog.getText(self, '새 자료', f'{self.current[1]} · 제목')
        if not ok or not t.strip(): return
        id = self.app.work.add_material(self.current[1], t.strip()); self.app.changed(); self.fill_cards(); self.select_material(id)

    def select_material(self, id):
        w = self.app.work
        try: m = w.material(id)
        except ValueError: return
        if self.view.currentData() != 'mixed': self.view.setCurrentIndex(0)
        self.current = (ROLE_CAT, m['category']); self.refresh()
        for i in range(self.cards.count()):
            if self.cards.item(i).data(Qt.UserRole) == id: self.cards.setCurrentRow(i)
        self.fill_back()

    def open_from_board(self, id):
        self.select_material(id)

    def navigate(self, link):
        """17, 18: 연결된 씬·회차·인물·자료로 바로 이동."""
        kind, id = link['kind'], link['id']
        if kind == 'scene': self.app.open_scene(id)
        elif kind == 'episode': self.app.episodes.episode = id; self.app.go('episodes')
        elif kind == 'character':
            self.app.characters.cid = id; self.app.go('characters')
        else: self.select_material(id)

    def manage_categories(self):
        w = self.app.work
        if not w: return
        d = QDialog(self); d.setWindowTitle('분류 관리'); l = QVBoxLayout(d)
        lst = QListWidget(); lst.setDragDropMode(QAbstractItemView.InternalMove); l.addWidget(lst)
        for c in w.categories(): lst.addItem(c)
        row = QHBoxLayout(); l.addLayout(row)
        def add():
            t, ok = QInputDialog.getText(d, '분류 추가', '새 분류 이름')
            if ok and t.strip() and not lst.findItems(t.strip(), Qt.MatchExactly): lst.addItem(t.strip())
        def color():
            it = lst.currentItem()
            if not it: return
            c = QColorDialog.getColor(QColor(w.category_colors().get(it.text(), '#C9C5BB')), d, it.text())
            if c.isValid():
                try: w.set_category_color(it.text(), c.name()); self.app.changed()
                except ValueError: QMessageBox.information(d, '분류 색상', '먼저 확인을 눌러 새 분류를 저장한 뒤 색을 바꿔 주세요.')
        def remove():
            it = lst.currentItem()
            if it: lst.takeItem(lst.row(it))
        for t, fn in (('분류 추가', add), ('색상 바꾸기', color), ('목록에서 빼기', remove)):
            b = QPushButton(t); b.clicked.connect(fn); row.addWidget(b)
        l.addWidget(QLabel('끌어서 순서를 바꿀 수 있습니다. 자료가 들어 있는 분류는 뺄 수 없습니다.'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); l.addWidget(bb)
        if d.exec() != QDialog.Accepted: return
        try: w.set_categories([lst.item(i).text() for i in range(lst.count())])
        except ValueError: QMessageBox.warning(self, '분류 관리', '자료가 남아 있는 분류는 뺄 수 없습니다. 자료를 다른 분류로 옮기거나 휴지통으로 보낸 뒤 다시 해 주세요.'); return
        self.app.changed(); self.refresh()

    def show_trash(self):
        w = self.app.work
        if not w: return
        items = w.materials(trash=True)
        d = QDialog(self); d.setWindowTitle('기획 자료 휴지통'); l = QVBoxLayout(d); lst = QListWidget(); l.addWidget(lst)
        for m in items:
            it = QListWidgetItem(f"{m['category']} · {m['title']}"); it.setData(Qt.UserRole, m['id']); lst.addItem(it)
        if not items: l.addWidget(QLabel('휴지통이 비어 있습니다.'))
        l.addWidget(QLabel('영구 삭제 기능은 없습니다.'))
        b = QPushButton('선택 복원'); l.addWidget(b)
        def restore():
            it = lst.currentItem()
            if it: w.trash_material(it.data(Qt.UserRole), confirmed=True, deleted=False); lst.takeItem(lst.row(it)); self.app.changed(); self.refresh()
        b.clicked.connect(restore); d.resize(480, 400); d.exec()


# ---------------------------------------------------------------------- timeline page
class TimelinePage(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app
        lay = QVBoxLayout(self)
        t = QLabel('타임라인'); t.setObjectName('Title'); lay.addWidget(t)
        tl = QLabel('사건 자료를 직접 정한 순서대로 보여 줍니다. 날짜는 입력한 글자 그대로이며, 컴퓨터 날짜로 추측하지 않습니다.'); tl.setWordWrap(True); lay.addWidget(tl)
        self.secret = QCheckBox('비밀 사건 보기'); self.secret.setChecked(True); self.secret.toggled.connect(self.refresh); lay.addWidget(self.secret)
        self.table = QTableWidget(0, 5); self.table.setHorizontalHeaderLabels(['순서', '날짜', '시각', '사건', '연결'])
        import ui_states        # 12-16 (19)
        ui_states.attach(self.table, lambda: '아직 사건이 없습니다. "사건 추가"를 누르거나 작품 기획에서 "사건" 분류 자료를 만들어 주세요.' if self.app.work else '')
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide(); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.cellDoubleClicked.connect(self.edit); lay.addWidget(self.table, 1)
        row = QHBoxLayout(); lay.addLayout(row)
        for text, fn in (('사건 추가', self.add), ('▲', lambda: self.shift(-1)), ('▼', lambda: self.shift(1)), ('작품 기획에서 편집', self.edit)):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        row.addStretch()

    def refresh(self):
        self.table.setRowCount(0); w = self.app.work
        if not w: return
        self.events = w.timeline(include_secret=self.secret.isChecked())
        for i, m in enumerate(self.events):
            self.table.insertRow(i); d = m['data']
            vals = (str(d.get('order') or '미정'), d.get('date', ''), d.get('time', ''), ('[비밀] ' if m['secret'] else '') + m['title'],
                    ', '.join(link_label(w, l) for l in d.get('links', [])))
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v); it.setData(Qt.UserRole, m['id']); self.table.setItem(i, c, it)

    def add(self):
        w = self.app.work
        if not w: return
        t, ok = QInputDialog.getText(self, '사건 추가', '사건 제목')
        if not ok or not t.strip(): return
        n = max([m['data'].get('order') or 0 for m in w.timeline()] + [0]) + 1
        w.add_material('사건', t.strip(), data={'order': n}); self.app.changed(); self.refresh()

    def shift(self, d):
        r = self.table.currentRow(); w = self.app.work
        if r < 0 or not (0 <= r + d < len(self.events)): return
        ev = list(self.events); ev[r], ev[r + d] = ev[r + d], ev[r]
        for i, m in enumerate(ev, 1): w.update_material(m['id'], data={'order': i})
        self.app.changed(); self.refresh(); self.table.selectRow(r + d)

    def edit(self, *_):
        r = self.table.currentRow()
        if r < 0: return
        id = self.events[r]['id']; self.app.go('planning'); self.app.planning.select_material(id)


# ---------------------------------------------------------------------- notes & todo page
class NotesPage(QWidget):
    """메모·할 일 (12-4 C안 메모·할 일 디자인, 07 메모와 할 일 공통 참조). 메모 = '자유 메모' 분류 자료."""
    def __init__(self, app):
        super().__init__(); self.app = app; self.memo_id = None
        lay = QHBoxLayout(self)
        left = QVBoxLayout(); lay.addLayout(left, 3)
        t = QLabel('메모'); t.setObjectName('Title'); left.addWidget(t)
        self.memos = QListWidget(); self.memos.currentItemChanged.connect(self.memo_selected); left.addWidget(self.memos, 1)
        import ui_states        # 12-16 (19)
        ui_states.attach(self.memos, lambda: '아직 메모가 없습니다. "새 메모"를 눌러 주세요.' if self.app.work else '')
        self.memo_title = QLineEdit(); left.addWidget(self.memo_title)
        self.memo_body = QPlainTextEdit(); self.memo_body.setPlaceholderText('포스트잇 메모 · 출력에는 기본으로 포함되지 않습니다'); left.addWidget(self.memo_body, 1)
        r = QHBoxLayout(); left.addLayout(r)
        for text, fn, name in (('새 메모', self.new_memo, 'Primary'), ('메모 적용', self.save_memo, ''), ('휴지통으로', self.trash_memo, 'Danger')):
            b = QPushButton(text); b.clicked.connect(fn); b.setObjectName(name); r.addWidget(b)
        right = QVBoxLayout(); lay.addLayout(right, 2)
        t = QLabel('할 일'); t.setObjectName('Title'); right.addWidget(t)
        self.show_done = QCheckBox('완료한 일 보기'); self.show_done.setChecked(True); self.show_done.toggled.connect(self.refresh); right.addWidget(self.show_done)
        self.todos = QListWidget(); self.todos.itemChanged.connect(self.todo_toggled); right.addWidget(self.todos, 1)
        ui_states.attach(self.todos, lambda: '' if not self.app.work else ('할 일이 모두 끝났습니다. 완료한 일은 "완료한 일 보기"로 볼 수 있습니다.' if not self.show_done.isChecked() else '아직 할 일이 없습니다. 아래에 적고 Enter를 눌러 주세요.'))
        r = QHBoxLayout(); right.addLayout(r)
        self.todo_text = QLineEdit(); self.todo_text.setPlaceholderText('할 일 입력 후 Enter'); self.todo_text.returnPressed.connect(self.add_todo); r.addWidget(self.todo_text, 1)
        self.todo_due = QLineEdit(); self.todo_due.setPlaceholderText('기한 (선택)'); self.todo_due.setMaximumWidth(120); r.addWidget(self.todo_due)
        b = QPushButton('추가'); b.clicked.connect(self.add_todo); r.addWidget(b)
        b = QPushButton('선택 할 일 지우기'); b.setObjectName('Danger'); b.clicked.connect(self.trash_todo); right.addWidget(b)

    def refresh(self):
        w = self.app.work
        self.memos.blockSignals(True); self.memos.clear(); self.todos.blockSignals(True); self.todos.clear()
        if w:
            for m in w.materials('자유 메모'):
                it = QListWidgetItem(('★ ' if m['favorite'] else '') + m['title']); it.setData(Qt.UserRole, m['id']); it.setBackground(QBrush(QColor('#FBF3CF'))); it.setForeground(QBrush(QColor('#3C3B30')))
                self.memos.addItem(it)
                if m['id'] == self.memo_id: self.memos.setCurrentItem(it)
            for t in w.todos(include_done=self.show_done.isChecked()):
                it = QListWidgetItem(t['text'] + (f"  · 기한 {t['due']}" if t['due'] else '') + (f"  · {link_label(w, t['link'])}" if t['link'] else ''))
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(Qt.Checked if t['done'] else Qt.Unchecked); it.setData(Qt.UserRole, t['id']); self.todos.addItem(it)
        self.memos.blockSignals(False); self.todos.blockSignals(False)
        if not self.memos.currentItem(): self.memo_id = None; self.memo_title.clear(); self.memo_body.clear()

    def memo_selected(self, cur, _p):
        if not cur: return
        m = self.app.work.material(cur.data(Qt.UserRole)); self.memo_id = m['id']; self.memo_title.setText(m['title']); self.memo_body.setPlainText(m['body'])

    def new_memo(self):
        w = self.app.work
        if not w: return
        self.memo_id = w.add_material('자유 메모', '새 메모'); self.app.changed(); self.refresh(); self.memo_title.setFocus(); self.memo_title.selectAll()

    def save_memo(self):
        if not self.memo_id: return
        try: self.app.work.update_material(self.memo_id, title=self.memo_title.text(), body=self.memo_body.toPlainText())
        except ValueError: QMessageBox.warning(self, '메모', '메모 제목은 비울 수 없습니다.'); return
        self.app.changed(); self.refresh()

    def trash_memo(self):
        if not self.memo_id or not _confirm(self, '메모 휴지통 이동', '선택한 메모를 휴지통으로 옮깁니다. 작품 기획 화면의 휴지통에서 복원할 수 있습니다.'): return
        self.app.work.trash_material(self.memo_id, confirmed=True); self.memo_id = None; self.app.changed(); self.refresh()

    def add_todo(self):
        w = self.app.work
        if not w or not self.todo_text.text().strip(): return
        try: w.add_todo(self.todo_text.text().strip(), due=self.todo_due.text().strip())
        except ValueError: QMessageBox.warning(self, '할 일', '입력값을 확인해 주세요.'); return
        self.todo_text.clear(); self.todo_due.clear(); self.app.changed(); self.refresh()

    def todo_toggled(self, it):
        self.app.work.set_todo(it.data(Qt.UserRole), done=it.checkState() == Qt.Checked); self.app.changed()

    def trash_todo(self):
        it = self.todos.currentItem()
        if not it or not _confirm(self, '할 일 지우기', '선택한 할 일을 지웁니다.'): return
        self.app.work.trash_todo(it.data(Qt.UserRole), confirmed=True); self.app.changed(); self.refresh()
