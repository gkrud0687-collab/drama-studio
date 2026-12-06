"""공통 팝업 디자인: 시작 비밀번호 창(입력·새로 정하기). 앱 스타일시트를 그대로 쓴다.
암호화·인증 로직은 호출하는 쪽(app_main.choose_folder)이 그대로 맡고, 이 창은 입력만 받는다."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QCheckBox, QFrame, QApplication)
from ui_header import deco_file


def _eye_icon(color, off=False, size=18):
    from PySide6.QtGui import QPainter, QPen, QColor, QIcon, QPainterPath
    from PySide6.QtCore import QRectF, QPointF
    pm = QPixmap(size * 2, size * 2); pm.fill(Qt.transparent); s = size * 2
    q = QPainter(pm); q.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color)); pen.setWidthF(s * 0.08); pen.setCapStyle(Qt.RoundCap); q.setPen(pen); q.setBrush(Qt.NoBrush)
    path = QPainterPath(QPointF(s * .1, s * .5)); path.quadTo(QPointF(s * .5, s * .12), QPointF(s * .9, s * .5)); path.quadTo(QPointF(s * .5, s * .88), QPointF(s * .1, s * .5))
    q.drawPath(path); q.drawEllipse(QPointF(s * .5, s * .5), s * .12, s * .12)
    if off: q.drawLine(QPointF(s * .18, s * .84), QPointF(s * .82, s * .16))
    q.end(); return QIcon(pm)


class PasswordDialog(QDialog):
    """mode='enter': 비밀번호 한 칸 / mode='set': 새 비밀번호 + 확인. remember_ok 가 True 면 '이 PC에서 기억' 체크칸을 보인다."""
    def __init__(self, mode='enter', parent=None, remember_ok=False, error=''):
        super().__init__(parent); self.mode = mode
        from PySide6.QtGui import QIcon
        from PySide6.QtCore import QSize
        from ui_theme import icon_file, palette
        self.setWindowTitle('드라마 집필실'); self.setModal(True); self.setMinimumWidth(420)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        ui = QApplication.instance().property('ui_mode') or 'light'
        v = QVBoxLayout(self); v.setContentsMargins(36, 30, 36, 22); v.setSpacing(8)
        tile = QLabel(); tile.setFixedSize(56, 56); tile.setAlignment(Qt.AlignCenter); tile.setObjectName('LogoTile')
        f = icon_file('episodes', 'light')
        if f: tile.setPixmap(QPixmap(str(f)).scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        v.addWidget(tile, 0, Qt.AlignHCenter)
        t = QLabel('드라마 집필실'); t.setObjectName('Heading'); t.setAlignment(Qt.AlignCenter); v.addWidget(t)
        g = QLabel('안전한 집필 공간을 열어주세요.' if mode == 'enter' else '새 데이터 폴더의 비밀번호를 정합니다.\n잃어버리면 원고를 복구할 수 없습니다(복구 기능 없음).')
        g.setObjectName('Muted'); g.setAlignment(Qt.AlignCenter); g.setWordWrap(True); v.addWidget(g)
        v.addSpacing(10)
        lab = QLabel('데이터 폴더 비밀번호' if mode == 'enter' else '새 비밀번호 (8자 이상)'); v.addWidget(lab)
        self.pw = QLineEdit(); self.pw.setEchoMode(QLineEdit.Password); self.pw.setPlaceholderText('비밀번호')
        lk = icon_file('lock', ui)
        if lk: self.pw.addAction(QIcon(str(lk)), QLineEdit.LeadingPosition)
        pal_text = palette('butter_olive', ui)['text'] if ui else '#444'
        self._eye_on, self._eye_off = _eye_icon(pal_text), _eye_icon(pal_text, True)
        self.eye = self.pw.addAction(self._eye_off, QLineEdit.TrailingPosition); self.eye.setCheckable(True); self.eye.setToolTip('비밀번호 표시·숨김'); self.eye.toggled.connect(self._show)
        v.addWidget(self.pw)
        self.pw2 = None
        if mode == 'set':
            self.pw2 = QLineEdit(); self.pw2.setEchoMode(QLineEdit.Password); self.pw2.setPlaceholderText('비밀번호 다시 입력'); v.addWidget(self.pw2)
            c = QLabel('이 암호화는 아직 최종 보안 검증을 받지 않은 후보 기능입니다.'); c.setObjectName('Muted'); c.setWordWrap(True); v.addWidget(c)
        self.remember = QCheckBox('이 PC에서 비밀번호 기억 (이 Windows 계정에서만 열림)')
        self.remember.setVisible(bool(remember_ok)); v.addWidget(self.remember)
        self.err = QLabel(error); self.err.setObjectName('Muted'); self.err.setWordWrap(True); self.err.setStyleSheet('color:#c0392b;'); self.err.setVisible(bool(error)); v.addWidget(self.err)
        v.addSpacing(4)
        self.ok = QPushButton('집필실 열기' if mode == 'enter' else '비밀번호 정하기'); self.ok.setObjectName('Primary'); self.ok.setMinimumHeight(40); self.ok.setDefault(True); self.ok.clicked.connect(self._accept); v.addWidget(self.ok)
        self.cancel = QPushButton('종료' if mode == 'enter' else '취소'); self.cancel.setFlat(True); self.cancel.setStyleSheet('QPushButton{border:none;background:transparent;}'); self.cancel.clicked.connect(self.reject); v.addWidget(self.cancel, 0, Qt.AlignHCenter)
        self.pw.setFocus()

    def _show(self, on):
        m = QLineEdit.Normal if on else QLineEdit.Password
        self.pw.setEchoMode(m)
        if self.pw2: self.pw2.setEchoMode(m)
        self.eye.setIcon(self._eye_on if on else self._eye_off)

    def _accept(self):
        if self.mode == 'set' and (self.pw.text() != self.pw2.text() or len(self.pw.text()) < 8):
            self.err.setText('두 입력이 다르거나 8자 미만입니다.'); self.err.setVisible(True); return
        if self.mode == 'enter' and not self.pw.text():
            self.err.setText('비밀번호를 입력해 주세요.'); self.err.setVisible(True); return
        self.accept()

    def values(self):
        return self.pw.text(), self.remember.isChecked()
