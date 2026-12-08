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


# ---------------------------------------------------------------- 공통 알림·확인 팝업
# 프로그램 곳곳의 QMessageBox.information/warning/critical/question 호출을 문구·동작은 그대로 두고
# 같은 모양(아이콘 배지 + 제목 + 본문 + 오른쪽 단추)의 팝업으로 바꾼다. 긴 글은 줄바꿈하고 잘리지 않는다.
import re as _re


def _soft(text):
    """띄어쓰기 없이 긴 글(폴더 경로 등)은 구분자 뒤에서 줄바꿈될 수 있게 보이지 않는 줄바꿈 자리를 넣는다."""
    return _re.sub(r'\S{28,}', lambda m: _re.sub(r'([\\/_.\-])', '\\1\u200b', m.group(0)), text)


class _Badge(QFrame):
    """종류별 둥근 배지(그림 파일 없이 직접 그림: i · ! · × · ?). 색은 테마 팔레트에서."""
    def __init__(self, kind, color, glyph):
        super().__init__(); self.kind, self.color, self.glyph = kind, color, glyph; self.setFixedSize(44, 44)

    def paintEvent(self, _e):
        from PySide6.QtGui import QPainter, QPen, QColor, QBrush
        from PySide6.QtCore import QPointF
        q = QPainter(self); q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen); q.setBrush(QBrush(QColor(self.color))); q.drawEllipse(self.rect().adjusted(1, 1, -1, -1))
        pen = QPen(QColor(self.glyph)); pen.setWidthF(3.0); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin); q.setPen(pen); q.setBrush(Qt.NoBrush)
        c = 22.0
        if self.kind == 'info':
            q.drawPoint(QPointF(c, 13)); q.drawLine(QPointF(c, 19), QPointF(c, 31))
        elif self.kind == 'warn':
            q.drawLine(QPointF(c, 12), QPointF(c, 25)); q.drawPoint(QPointF(c, 32))
        elif self.kind == 'error':
            q.drawLine(QPointF(14, 14), QPointF(30, 30)); q.drawLine(QPointF(30, 14), QPointF(14, 30))
        else:   # question
            from PySide6.QtGui import QPainterPath
            p = QPainterPath(QPointF(16.5, 17)); p.cubicTo(QPointF(16.5, 8), QPointF(28, 8), QPointF(28, 17)); p.cubicTo(QPointF(28, 22.5), QPointF(22, 22), QPointF(22, 27.5))
            q.drawPath(p); q.drawPoint(QPointF(22, 33))
        q.end()


def _std_buttons():
    from PySide6.QtWidgets import QMessageBox as M
    S = M.StandardButton
    return [(S.Yes, '예'), (S.YesToAll, '모두 예'), (S.Save, '저장'), (S.SaveAll, '모두 저장'), (S.Ok, '확인'), (S.Open, '열기'), (S.Retry, '다시 시도'), (S.Apply, '적용'),
            (S.Discard, '저장 안 함'), (S.No, '아니오'), (S.NoToAll, '모두 아니오'), (S.Close, '닫기'), (S.Cancel, '취소'), (S.Abort, '중단'), (S.Ignore, '무시'), (S.Reset, '초기화'), (S.Help, '도움말')]


class Popup(QDialog):
    """알림·확인 팝업. 반환값은 눌린 표준 단추(QMessageBox.StandardButton)."""
    def __init__(self, kind, parent, title, text, buttons, default):
        super().__init__(parent)
        from PySide6.QtWidgets import QMessageBox as M
        from PySide6.QtGui import QFontMetrics
        from ui_theme import palette
        S = M.StandardButton
        self.setWindowTitle(title or '드라마 집필실'); self.setModal(True); self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        ui = QApplication.instance().property('ui_mode') or 'light'
        pal = palette('butter_olive', ui)
        color = {'info': pal['primary'], 'question': pal['primary'], 'warn': '#d9962b', 'error': '#c0392b'}[kind]
        glyph = pal['text'] if kind in ('info', 'question') else '#ffffff'
        text = _soft(str(text or ''))
        fm = QFontMetrics(self.font()); longest = max((fm.horizontalAdvance(x) for x in text.split('\n')), default=200)
        base = 420 if longest + 12 <= 312 else 560                           # v2.0: 확인 팝업 기본 폭 420, 긴 글은 560 (내부 여백 24)
        body_w = base - 48 - 16 - 44                                          # 좌우 여백 48 + 간격 16 + 아이콘(44)
        v = QVBoxLayout(self); v.setContentsMargins(24, 24, 24, 24); v.setSpacing(16); self.setFixedWidth(base)
        top = QHBoxLayout(); top.setSpacing(16); v.addLayout(top)
        top.addWidget(_Badge(kind, color, glyph), 0, Qt.AlignTop)
        col = QVBoxLayout(); col.setSpacing(6); top.addLayout(col, 1)
        if title:
            h = QLabel(str(title)); h.setObjectName('Heading'); h.setWordWrap(True); h.setFixedWidth(body_w); col.addWidget(h)
        self.body = QLabel(text); self.body.setWordWrap(True); self.body.setFixedWidth(body_w); self.body.setTextInteractionFlags(Qt.NoTextInteraction); col.addWidget(self.body)
        row = QHBoxLayout(); row.setSpacing(8); row.addStretch(1); v.addLayout(row)
        order = [(b, t) for b, t in _std_buttons() if buttons & b] or [(S.Ok, '확인')]
        self.buttons_by = {}; self.result_button = order[-1][0] if len(order) == 1 else S.NoButton
        first = next((b for b, _t in order if b in (S.Yes, S.Save, S.Ok, S.Open, S.Retry, S.Apply)), order[0][0])
        want = default if default != S.NoButton and any(b == default for b, _t in order) else first
        for b, t in order:
            btn = QPushButton(t); btn.setMinimumHeight(36); btn.setMinimumWidth(84); btn.clicked.connect(lambda _=False, bb=b: self._pick(bb))
            if b == want: btn.setObjectName('Primary'); btn.setDefault(True); btn.setAutoDefault(True)
            else: btn.setAutoDefault(False)
            row.addWidget(btn); self.buttons_by[b] = btn
        self._esc = next((b for b in (S.Cancel, S.No, S.Close, S.Abort, S.Ok, S.Discard, S.Ignore) if b in self.buttons_by), order[-1][0])
        self.buttons_by[want].setFocus()

    def _pick(self, b):
        self.result_button = b; self.accept()

    def reject(self):
        self.result_button = self._esc; super().reject()


def _show(kind, default_buttons):
    def fn(parent=None, title='', text='', buttons=None, defaultButton=None):
        from PySide6.QtWidgets import QMessageBox as M
        S = M.StandardButton
        if buttons is None: buttons = default_buttons
        d = Popup(kind, parent, title, text, buttons, defaultButton if defaultButton is not None else S.NoButton)
        d.exec(); return d.result_button
    return fn


def install_popups():
    """앱 시작 때: 정보·경고·오류·확인 창을 공통 팝업으로 바꾼다(호출하는 코드는 그대로).
    이미 다른 함수로 바뀌어 있으면(자동 시험이 일부러 대체한 경우) 건드리지 않는다."""
    import types
    from PySide6.QtWidgets import QMessageBox as M
    S = M.StandardButton
    for name, kind, db in (('information', 'info', S.Ok), ('warning', 'warn', S.Ok), ('critical', 'error', S.Ok), ('question', 'question', S.Yes | S.No)):
        cur = getattr(M, name)
        if isinstance(cur, types.FunctionType): continue           # 우리 함수이거나 시험이 대체한 함수
        fn = _show(kind, db); fn._drama = True; setattr(M, name, staticmethod(fn))
