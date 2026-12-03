"""등장인물 이미지 화면 도우미 (3-2, 3-4, 12-7, 12-8, 12-9).
이미지는 사용자가 고른 로컬 파일만 쓴다. 외부 이미지 검색·업로드 없음. 미등록 인물은 제공 실루엣."""
from PySide6.QtCore import Qt, QSize, QRect
from PySide6.QtGui import QPixmap, QImage, QIcon, QPainter, QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QListWidget, QListWidgetItem, QListView, QDialog, QDialogButtonBox,
                               QFormLayout, QLineEdit, QComboBox, QPlainTextEdit, QLabel, QScrollArea, QFileDialog, QMessageBox, QApplication)
from ui_theme import ASSETS
from charimages import REF_CATEGORIES

RATIOS = {'1:1': (1, 1), '3:4': (3, 4), '2:3': (2, 3), 'original': None}
RATIO_NAMES = {'1:1': '1:1', '3:4': '3:4 (기본)', '2:3': '2:3', 'original': '원본 비율'}
THUMB = {'small': 44, 'medium': 64, 'large': 96}
THUMB_NAMES = {'small': '작게', 'medium': '보통 (기본)', 'large': '크게'}
FILE_FILTER = '이미지 (*.png *.jpg *.jpeg *.webp)'
MAIN_LONG_SIDE = 1200
REF_LONG_SIDE = 1600
_cache = {}


def placeholder():
    if 'ph' not in _cache:
        p = next(iter(sorted((ASSETS / 'character_placeholder').glob('*.png'))), None)
        _cache['ph'] = QPixmap(str(p)) if p else QPixmap()
    return _cache['ph']


def source_pixmap(png, key=None):
    if png is None: return placeholder()
    k = ('src', key) if key else None
    if k and k in _cache: return _cache[k]
    pm = QPixmap(); pm.loadFromData(png, 'PNG')
    if pm.isNull(): pm = placeholder()            # 손상 이미지는 기본 실루엣으로 대체 (3-4 오류 대체)
    if k:
        if len(_cache) > 300: _cache.clear()
        _cache[k] = pm
    return pm


def fitted(src, w, h, crop=True):
    """w×h 칸에 맞춘다. crop=True면 가운데를 잘라 채우고(비율 고정), False면 원본 비율 그대로 안에 넣는다."""
    out = QPixmap(w, h); out.fill(Qt.transparent)
    if src.isNull(): return out
    s = src.scaled(w, h, Qt.KeepAspectRatioByExpanding if crop else Qt.KeepAspectRatio, Qt.SmoothTransformation)
    p = QPainter(out); p.setRenderHint(QPainter.SmoothPixmapTransform)
    if crop: p.drawPixmap(0, 0, s, (s.width() - w) // 2, (s.height() - h) // 2, w, h)
    else: p.drawPixmap((w - s.width()) // 2, (h - s.height()) // 2, s)
    p.end(); return out


def thumb_size(width, ratio):
    r = RATIOS.get(ratio) or (3, 4)
    return QSize(width, int(width * r[1] / r[0]))


def char_pixmap(png, size, ratio='3:4', key=None):
    return fitted(source_pixmap(png, key), size.width(), size.height(), crop=ratio != 'original')


def import_image(path, long_side):
    from ui_workinfo import import_cover_image
    return import_cover_image(path, long_side)


def pick_image(parent, long_side):
    """사용자가 직접 고른 파일 1개 → 메타데이터를 지운 PNG 사본. 실패하면 None (원본은 바꾸지 않음)."""
    path, _ = QFileDialog.getOpenFileName(parent, '이미지 선택', '', FILE_FILTER)
    if not path: return None
    try: return import_image(path, long_side)
    except ValueError as e: QMessageBox.warning(parent, '이미지 등록', str(e) or '이미지를 읽을 수 없습니다.'); return None


class ImageViewer(QDialog):
    """클릭 확대 · 원본 보기 (12-8)."""
    def __init__(self, png, title, parent=None):
        super().__init__(parent); self.setWindowTitle(title or '이미지 보기'); v = QVBoxLayout(self)
        pm = source_pixmap(png); sc = QScrollArea(); sc.setAlignment(Qt.AlignCenter); lab = QLabel(); lab.setPixmap(pm); sc.setWidget(lab); v.addWidget(sc, 1)
        v.addWidget(QLabel(f'{pm.width()} × {pm.height()} 픽셀' if png else '등록된 이미지가 없습니다 (기본 실루엣).'))
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); v.addWidget(bb)
        scr = QApplication.primaryScreen().availableGeometry() if QApplication.primaryScreen() else QRect(0, 0, 1200, 900)
        self.resize(min(pm.width() + 60, int(scr.width() * 0.8)), min(pm.height() + 110, int(scr.height() * 0.85)))


class ClickLabel(QLabel):
    def __init__(self, on_click):
        super().__init__(); self.on_click = on_click; self.setCursor(Qt.PointingHandCursor); self.setToolTip('클릭하면 원본 크기로 봅니다')

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self.on_click()


class RefEditDialog(QDialog):
    def __init__(self, parent, category='기타', title='', note=''):
        super().__init__(parent); self.setWindowTitle('참고 이미지 정보'); f = QFormLayout(self)
        self.cat = QComboBox(); self.cat.setEditable(True); self.cat.addItems(REF_CATEGORIES); self.cat.setCurrentText(category)
        self.cat.setToolTip('목록에서 고르거나 직접 분류 이름을 입력 (사용자 정의, 20자 이내)')
        self.title = QLineEdit(title); self.title.setMaxLength(100); self.note = QPlainTextEdit(note); self.note.setFixedHeight(80)
        f.addRow('분류', self.cat); f.addRow('제목', self.title); f.addRow('설명', self.note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.button(QDialogButtonBox.Ok).setText('확인'); bb.button(QDialogButtonBox.Cancel).setText('취소')
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); f.addRow(bb)

    def values(self):
        return self.cat.currentText().strip() or '기타', self.title.text(), self.note.toPlainText()[:1000]


class RefImagesPanel(QWidget):
    """참고 이미지 탭: 분류·제목·설명·순서·확대·대표로 지정."""
    def __init__(self, page):
        super().__init__(); self.page = page; v = QVBoxLayout(self)
        self.list = QListWidget(); self.list.setViewMode(QListView.IconMode); self.list.setIconSize(QSize(96, 128)); self.list.setGridSize(QSize(130, 190))
        self.list.setResizeMode(QListView.Adjust); self.list.setMovement(QListView.Static); self.list.setWordWrap(True)
        self.list.itemDoubleClicked.connect(lambda _: self.view()); v.addWidget(self.list, 1)
        from PySide6.QtWidgets import QGridLayout
        row = QGridLayout(); v.addLayout(row)      # 두 줄 배치: 좁은 화면에서도 가로로 넘치지 않게
        for i, (text, fn) in enumerate((('추가…', self.add), ('정보 수정…', self.edit), ('앞으로', lambda: self.move(-1)), ('뒤로', lambda: self.move(1)),
                         ('대표 이미지로', self.make_main), ('원본 보기', self.view), ('삭제', self.delete))):
            b = QPushButton(text); b.clicked.connect(fn); row.addWidget(b, i // 4, i % 4)
            if text == '삭제': b.setObjectName('Danger')
        self.note = QLabel('고른 파일을 복사해 작품 안에 암호화 저장합니다. 원본 파일은 바꾸지 않고, 위치 정보 등 메타데이터는 지웁니다.'); self.note.setObjectName('Muted'); self.note.setWordWrap(True); v.addWidget(self.note)
        self.rows = []

    @property
    def work(self): return self.page.app.work

    def fill(self, select=None):
        self.list.clear(); cid = self.page.cid; self.rows = self.work.ref_images(cid) if (self.work and cid) else []
        for r in self.rows:
            it = QListWidgetItem(QIcon(char_pixmap(r['png'], QSize(96, 128), '3:4')), f"[{r['category']}] {r['title'] or '제목 없음'}")
            it.setToolTip(r['note'] or ''); it.setData(Qt.UserRole, r['id']); self.list.addItem(it)
            if r['id'] == select: self.list.setCurrentItem(it)
        if not self.rows:
            it = QListWidgetItem('참고 이미지가 없습니다.' if cid else '인물을 선택하세요.'); it.setFlags(Qt.NoItemFlags); self.list.addItem(it)

    def cur(self):
        it = self.list.currentItem(); id = it.data(Qt.UserRole) if it else None
        return next((r for r in self.rows if r['id'] == id), None)

    def add(self):
        if not self.work or not self.page.cid: return
        data = pick_image(self, REF_LONG_SIDE)
        if not data: return
        d = RefEditDialog(self)
        if d.exec() != QDialog.Accepted: return
        try: id = self.work.add_ref_image(self.page.cid, data, *d.values())
        except ValueError as e:
            QMessageBox.warning(self, '참고 이미지', '인물 한 명에 참고 이미지는 30장까지 등록할 수 있습니다.' if 'too many' in str(e) else '등록하지 못했습니다 (분류 이름은 20자 이내).'); return
        self.page.images_changed(); self.fill(id)

    def edit(self):
        r = self.cur()
        if not r: return
        d = RefEditDialog(self, r['category'], r['title'], r['note'])
        if d.exec() != QDialog.Accepted: return
        c, t, n = d.values()
        try: self.work.update_ref_image(r['id'], c, t, n)
        except ValueError: QMessageBox.warning(self, '참고 이미지', '분류 이름은 20자 이내로 입력해 주세요.'); return
        self.page.images_changed(); self.fill(r['id'])

    def move(self, step):
        r = self.cur()
        if r: self.work.move_ref_image(r['id'], step); self.page.images_changed(); self.fill(r['id'])

    def make_main(self):
        r = self.cur()
        if r: self.work.make_ref_main(r['id']); self.page.images_changed(); self.page.show_photo()

    def view(self):
        r = self.cur()
        if r: ImageViewer(r['png'], f"[{r['category']}] {r['title']}", self).exec()

    def delete(self):
        r = self.cur()
        if not r: return
        from ui_pages import confirm
        if not confirm(self, '참고 이미지 삭제', '이 참고 이미지를 작품에서 지웁니다. 원본 파일은 그대로 남습니다.'): return
        self.work.delete_ref_image(r['id'], confirmed=True); self.page.images_changed(); self.fill()
