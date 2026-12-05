"""알림 화면 (12-15): A안 모던 미니멀 토스트(우측 하단), 상단 배너, 지속 중요 알림, 알림 기록, C안 스크랩북 메모창.
중앙 확인창(B안 성격)은 기존 confirm()/QMessageBox를 그대로 쓴다."""
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QWidget, QFrame, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QDialog, QDialogButtonBox, QTableWidget,
                               QTableWidgetItem, QHeaderView, QAbstractItemView, QLineEdit, QPlainTextEdit, QMessageBox)
from notify import LEVELS
from ui_theme import icon_file, ASSETS


def level_icon(level, size=18, mode='light'):
    f = icon_file(LEVELS[level][0], 'light')
    return QPixmap(str(f)).scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation) if f else QPixmap()


class NoticeCard(QFrame):
    """색 막대 + 아이콘 + 글자(색만으로 구분하지 않음)."""
    def __init__(self, notice, closable=False, on_close=None):
        super().__init__(); self.notice = notice
        icon_name, color, word = LEVELS[notice.level]
        self.setObjectName('Notice')
        self.setStyleSheet(f"QFrame#Notice {{ background: #FFFDF6; border: 1px solid {color}; border-left: 6px solid {color}; border-radius: 8px; }}"
                           f" QLabel {{ color: #3C3B30; background: transparent; border: none; }}")
        h = QHBoxLayout(self); h.setContentsMargins(10, 8, 10, 8)
        ic = QLabel(); ic.setPixmap(level_icon(notice.level)); h.addWidget(ic)
        self.text = QLabel(); self.text.setWordWrap(True); h.addWidget(self.text, 1); self.update_text()
        if closable:
            b = QPushButton('확인'); b.clicked.connect(lambda: on_close and on_close(self)); h.addWidget(b)

    def update_text(self):
        word = LEVELS[self.notice.level][2]
        self.text.setText(f"[{word}] {self.notice.text}" + (f'  (×{self.notice.count})' if self.notice.count > 1 else ''))


class ToastHost(QWidget):
    """우측 하단 토스트 (최대 3개). 표시 시간은 설정값."""
    MAX = 3

    def __init__(self, window):
        super().__init__(window); self.win = window
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.v = QVBoxLayout(self); self.v.setContentsMargins(0, 0, 0, 0); self.v.setSpacing(6); self.cards = []
        self.hide()

    def show_notice(self, notice, ms):
        card = NoticeCard(notice); card.setFixedWidth(360); self.v.addWidget(card); self.cards.append(card)
        while len(self.cards) > self.MAX: self._drop(self.cards[0])
        QTimer.singleShot(ms, card, lambda c=card: self._drop(c))   # 창·카드가 먼저 사라지면 자동 취소
        self.relayout(); self.show(); self.raise_()
        c = getattr(self.win, '_cover', None)
        if c is not None and c.isVisible(): c.raise_()     # 화면 가리기 중에는 알림도 가림

    def _drop(self, card):
        if card in self.cards:
            self.cards.remove(card); card.setParent(None); card.deleteLater()
        self.relayout()
        if not self.cards: self.hide()

    def refresh_counts(self):
        for c in self.cards: c.update_text()

    def relayout(self):
        total = 0
        for c in self.cards:     # 글자 줄바꿈을 반영해 카드 높이를 직접 계산 (자식 위젯이라 레이아웃이 크기를 정해 주지 않음)
            lay = c.layout(); h = lay.totalHeightForWidth(360) if lay.hasHeightForWidth() else c.sizeHint().height()
            c.setFixedHeight(max(44, h)); total += c.height()
        self.resize(360, total + self.v.spacing() * max(0, len(self.cards) - 1)); w = self.win
        sb = w.statusBar().height() if w.statusBar() else 0
        self.move(w.width() - self.width() - 24, w.height() - self.height() - sb - 24)


class BannerArea(QWidget):
    """상단 배너(확인 필요)와 지속 중요 알림(해결·확인 전까지 유지)."""
    def __init__(self, notifier):
        super().__init__(); self.notifier = notifier; self.v = QVBoxLayout(self); self.v.setContentsMargins(0, 0, 0, 6); self.v.setSpacing(4); self.cards = []
        self.hide()

    def show_notice(self, notice):
        for c in self.cards:     # 같은 내용의 미해결 알림이 이미 떠 있으면 횟수만 늘린다 (15)
            if c.notice is notice or (c.notice.key == notice.key and not c.notice.resolved):
                if c.notice is not notice: c.notice.count += 1
                c.update_text(); return
        card = NoticeCard(notice, closable=True, on_close=self.close_card); self.v.addWidget(card); self.cards.append(card); self.show()

    def close_card(self, card):
        self.notifier.resolve(card.notice)
        if card in self.cards: self.cards.remove(card); card.setParent(None); card.deleteLater()
        self.setVisible(bool(self.cards))

    def resolve_where(self, pred):
        for c in list(self.cards):
            if pred(c.notice): self.close_card(c)

    def refresh_counts(self):
        for c in self.cards: c.update_text()


class NoticeLogDialog(QDialog):
    """이 실행 동안의 알림 기록 (디스크에 저장하지 않음)."""
    def __init__(self, notifier, parent=None):
        super().__init__(parent); self.n = notifier; self.setWindowTitle('알림 기록'); self.resize(720, 420); v = QVBoxLayout(self)
        v.addWidget(QLabel('이번 실행 동안의 알림입니다. 파일로 저장하지 않으며 프로그램을 닫으면 지워집니다.'))
        self.t = QTableWidget(0, 4); self.t.setHorizontalHeaderLabels(['시각', '종류', '내용', '횟수']); self.t.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.t.verticalHeader().hide(); self.t.setEditTriggers(QAbstractItemView.NoEditTriggers); v.addWidget(self.t, 1)
        row = QHBoxLayout(); v.addLayout(row)
        b = QPushButton('기록 지우기'); b.clicked.connect(self.clear); row.addWidget(b); row.addStretch()
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.button(QDialogButtonBox.Close).setText('닫기'); bb.rejected.connect(self.reject); row.addWidget(bb)
        self.fill()

    def fill(self):
        self.t.setRowCount(0)
        for n in reversed(self.n.log):
            i = self.t.rowCount(); self.t.insertRow(i)
            it = QTableWidgetItem(LEVELS[n.level][2]); it.setIcon(level_icon(n.level))
            for c, x in enumerate((QTableWidgetItem(datetime.fromtimestamp(n.at).strftime('%H:%M:%S')), it, QTableWidgetItem(n.text), QTableWidgetItem(str(n.count)))): self.t.setItem(i, c, x)

    def clear(self):
        self.n.clear_log(); self.fill()


class QuickMemoDialog(QDialog):
    """C안 스크랩북 메모창: 현재 작품의 '자유 메모'에 바로 적는다."""
    def __init__(self, app, parent=None):
        super().__init__(parent); self.app = app; self.setWindowTitle('빠른 메모'); self.resize(420, 360)
        self.setObjectName('Memo'); self.setStyleSheet("QDialog#Memo { background: #FBF3CF; } QLabel, QLineEdit, QPlainTextEdit { color: #3C3B30; }"
                                                      " QLineEdit, QPlainTextEdit { background: #FFF9E3; border: 1px solid #E2D49A; border-radius: 6px; }")
        v = QVBoxLayout(self)
        tape = ASSETS / 'scrapbook' / 'decor_tape.png'
        if tape.is_file():
            t = QLabel(); t.setPixmap(QPixmap(str(tape)).scaledToHeight(28, Qt.SmoothTransformation)); t.setAlignment(Qt.AlignHCenter); v.addWidget(t)
        self.title = QLineEdit(); self.title.setPlaceholderText('메모 제목'); self.title.setMaxLength(300); v.addWidget(self.title)
        self.body = QPlainTextEdit(); self.body.setPlaceholderText('떠오른 내용을 적어 두세요. 작품 기획 > 자유 메모에 저장됩니다.'); v.addWidget(self.body, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.button(QDialogButtonBox.Ok).setText('메모 저장'); bb.button(QDialogButtonBox.Cancel).setText('취소')
        bb.accepted.connect(self.save); bb.rejected.connect(self.reject); v.addWidget(bb)

    def save(self):
        w = self.app.work
        if not w: QMessageBox.information(self, '빠른 메모', '먼저 작품을 열어 주세요.'); return
        title = self.title.text().strip() or (self.body.toPlainText().strip().splitlines() or [''])[0][:40] or '빠른 메모'
        try: w.add_material('자유 메모', title, self.body.toPlainText())
        except ValueError: QMessageBox.warning(self, '빠른 메모', '메모를 저장하지 못했습니다.'); return
        self.app.changed(); self.app.toast('메모 저장'); self.accept()
