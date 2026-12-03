"""Professional script editor (12-7 B안 기본) with IME-safe speaker autocomplete.

Design (13-3):
* The database (StudioProject.sync_scene) is the canonical manuscript. This widget is a
  view/edit representation; one paragraph = one block.
* Block kind / speaker ID / unregistered label live in QTextBlockFormat properties so that
  Qt's undo/redo restores them together with the text.
* While the Korean IME is composing (preeditString not empty) the editor never handles
  Enter/Tab/Esc itself, never changes formats and never reports a change for saving.
* Speaker autocomplete appears only at the speaker position (kind == 'speaker').
"""
from PySide6.QtCore import Qt, Signal, QTimer, QRect, QSize
from PySide6.QtGui import (QTextBlockFormat, QTextFormat, QTextCursor, QPainter, QFont,
                           QColor, QFontMetrics, QTextBlockUserData, QIcon, QPixmap)
from PySide6.QtWidgets import QTextEdit, QListWidget, QListWidgetItem, QAbstractItemView

P_KIND = QTextFormat.UserProperty + 1
P_SPEAKER = QTextFormat.UserProperty + 2
P_LABEL = QTextFormat.UserProperty + 3
KIND_NAMES = {'action': '지문', 'dialogue': '대사', 'parenthetical': '괄호 지문', 'transition': '전환', 'other': '기타', 'speaker': '화자 입력'}
NAME_COL = 150
SOFT_BREAK = ' '


class _Id(QTextBlockUserData):
    def __init__(self, id):
        super().__init__(); self.id = id


class CompletionPopup(QListWidget):
    """Child widget (not a separate window) so it never steals keyboard focus from the IME."""
    def __init__(self, editor):
        super().__init__(editor.viewport())
        self.setFocusPolicy(Qt.NoFocus)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setIconSize(QSize(28, 28))
        self.setObjectName('Completion')
        self.hide()

    def set_candidates(self, cands, icon=None):
        self.clear()
        for c in cands:
            extra = c['role']
            if c.get('homonym'):
                extra += ' · 동명이인' + (f" · {c['note']}" if c.get('note') else ' · ID ' + c['id'][:6])
            it = QListWidgetItem(f"{c['name']}   {extra}")
            ic = icon(c) if callable(icon) else icon
            if ic: it.setIcon(ic)
            it.setData(Qt.UserRole, c)
            self.addItem(it)
        if cands: self.setCurrentRow(0)

    def current(self):
        it = self.currentItem()
        return it.data(Qt.UserRole) if it else None


class ScriptEditor(QTextEdit):
    committed = Signal()          # confirmed (non-composing) content change
    kindChanged = Signal(str)

    def __init__(self, candidates=lambda q: [], name_of=lambda sid: '', parent=None, candidate_icon=None):
        super().__init__(parent)
        self.setAcceptRichText(False)
        self.candidates = candidates
        self.name_of = name_of
        self.candidate_icon = candidate_icon
        self._preedit = ''
        self._loading = False
        self._suppress_popup = False
        self.popup = CompletionPopup(self)
        self.document().setDocumentMargin(24)
        self.document().contentsChanged.connect(self._changed)
        self.cursorPositionChanged.connect(self._cursor_moved)
        self.muted = QColor('#8A8778')

    # ---------- state ----------
    @property
    def composing(self):
        return bool(self._preedit)

    def block_kind(self, block=None):
        b = block if block is not None else self.textCursor().block()
        k = b.blockFormat().property(P_KIND)
        return k if k in KIND_NAMES else 'action'

    def _fmt(self, kind, speaker=None, label=''):
        f = QTextBlockFormat()
        f.setProperty(P_KIND, kind)
        f.setProperty(P_SPEAKER, speaker or '')
        f.setProperty(P_LABEL, label or '')
        f.setTopMargin(6)
        f.setLeftMargin({'dialogue': NAME_COL, 'parenthetical': NAME_COL + 24}.get(kind, 0))
        f.setAlignment(Qt.AlignRight if kind == 'transition' else Qt.AlignLeft)
        return f

    # ---------- load / serialise ----------
    def set_rows(self, rows):
        """rows from StudioProject.blocks(): (id, kind, speaker, label, body, style)."""
        self._loading = True
        doc = self.document(); doc.setUndoRedoEnabled(False)
        try:
            self.clear()
            cur = QTextCursor(doc)
            for i, (bid, kind, speaker, label, body, _style) in enumerate(rows):
                stored_label = '' if speaker else label
                fmt = self._fmt(kind if kind in KIND_NAMES else 'other', speaker, stored_label)
                if i == 0: cur.setBlockFormat(fmt)
                else: cur.insertBlock(fmt)
                cur.insertText(body.replace('\n', SOFT_BREAK))
                cur.block().setUserData(_Id(bid))
            if not rows:
                cur.setBlockFormat(self._fmt('action'))
        finally:
            doc.setUndoRedoEnabled(True); self._loading = False
        self.moveCursor(QTextCursor.Start)
        self.viewport().update()

    def rows(self):
        """Serialise the document into rows for StudioProject.sync_scene."""
        out, blocks = [], []
        b = self.document().begin()
        while b.isValid():
            kind = self.block_kind(b)
            text = b.text().replace(SOFT_BREAK, '\n')
            data = b.userData()
            bid = data.id if isinstance(data, _Id) else None
            if kind == 'speaker':
                if text.strip():  # unconfirmed name is kept as an unregistered speaker label
                    out.append({'id': bid, 'kind': 'dialogue', 'body': '', 'speaker': None, 'label': text}); blocks.append(b)
            else:
                sp = b.blockFormat().property(P_SPEAKER) or None
                lab = b.blockFormat().property(P_LABEL) or ''
                if kind != 'dialogue': sp, lab = None, ''
                elif not sp and not lab.strip(): lab = '(화자 미지정)'
                out.append({'id': bid, 'kind': kind, 'body': text, 'speaker': sp, 'label': lab}); blocks.append(b)
            b = b.next()
        self._last_blocks = blocks
        return out

    def apply_ids(self, ids):
        for b, i in zip(getattr(self, '_last_blocks', []), ids):
            if b.isValid(): b.setUserData(_Id(i))

    # ---------- editing commands ----------
    def set_kind(self, kind):
        if self.composing: return False
        cur = self.textCursor(); cur.beginEditBlock()
        old = cur.block().blockFormat()
        sp = old.property(P_SPEAKER) if kind == 'dialogue' else ''
        lab = old.property(P_LABEL) if kind == 'dialogue' else ''
        cur.setBlockFormat(self._fmt(kind, sp, lab)); cur.endEditBlock()
        self.kindChanged.emit(kind); self._update_popup(); self.viewport().update()
        return True

    def confirm_candidate(self, cand):
        """화자 확정 + 서식 + ID 연결 = one undo step (13-3)."""
        cur = self.textCursor(); cur.beginEditBlock()
        cur.movePosition(QTextCursor.StartOfBlock)
        cur.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        cur.removeSelectedText()
        cur.setBlockFormat(self._fmt('dialogue', cand['id'], ''))
        cur.endEditBlock()
        self.setTextCursor(cur)
        self.popup.hide(); self.kindChanged.emit('dialogue'); self.viewport().update()

    def confirm_unregistered(self):
        cur = self.textCursor(); name = cur.block().text().strip()
        if not name:  # empty speaker line + Enter → back to action (지문)
            return self.set_kind('action')
        cur.beginEditBlock()
        cur.movePosition(QTextCursor.StartOfBlock)
        cur.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        cur.removeSelectedText()
        cur.setBlockFormat(self._fmt('dialogue', None, name))  # 미등록 화자: 등록하지 않음
        cur.endEditBlock(); self.setTextCursor(cur)
        self.popup.hide(); self.kindChanged.emit('dialogue'); self.viewport().update()

    def new_block(self, kind):
        cur = self.textCursor(); cur.beginEditBlock()
        cur.insertBlock(self._fmt(kind)); cur.endEditBlock()
        self.setTextCursor(cur); self.kindChanged.emit(kind); self._update_popup()

    # ---------- events ----------
    def inputMethodEvent(self, e):
        self._preedit = e.preeditString()
        super().inputMethodEvent(e)
        self._update_popup()  # read-only lookup while composing is allowed (13-3)
        if not self._preedit: self._changed()

    def keyPressEvent(self, e):
        if self.composing:  # 한글 조합 중: IME 처리 우선, 후보 확정/블록 전환 금지
            if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab, Qt.Key_Escape):
                e.accept(); return  # 글자 확정은 IME가 처리; 이 Enter로 블록/후보를 바꾸지 않음
            return super().keyPressEvent(e)
        key, mods = e.key(), e.modifiers()
        if self.popup.isVisible():
            if key in (Qt.Key_Down, Qt.Key_Up):
                r = self.popup.currentRow() + (1 if key == Qt.Key_Down else -1)
                self.popup.setCurrentRow(max(0, min(self.popup.count() - 1, r))); return
            if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab):
                c = self.popup.current()
                if c: self.confirm_candidate(c); return
            if key == Qt.Key_Escape:
                self.popup.hide(); self._suppress_popup = True; return
        if mods & Qt.ControlModifier and Qt.Key_1 <= key <= Qt.Key_5:
            self.set_kind(['action', 'speaker', 'parenthetical', 'transition', 'other'][key - Qt.Key_1]); return
        if key in (Qt.Key_Return, Qt.Key_Enter):
            if mods & Qt.ShiftModifier:  # 줄바꿈 (같은 블록 안)
                self.textCursor().insertText(SOFT_BREAK); return
            kind = self.block_kind()
            if kind == 'speaker':
                self.confirm_unregistered(); return
            self.new_block('speaker' if kind in ('dialogue', 'parenthetical') else 'action'); return
        super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e); self.popup.hide()

    def _cursor_moved(self):
        self._suppress_popup = False if self.block_kind() != 'speaker' else self._suppress_popup
        self._update_popup()
        self.kindChanged.emit(self.block_kind())

    def _changed(self):
        if self._loading: return
        self._suppress_popup = False if not self.textCursor().block().text() else self._suppress_popup
        self._update_popup()
        if not self.composing: self.committed.emit()

    def _update_popup(self):
        if self.block_kind() != 'speaker' or self._suppress_popup or not getattr(self, 'autocomplete', True):
            self.popup.hide(); return
        q = self.textCursor().block().text() + self._preedit
        cands = self.candidates(q) if q.strip() else []
        if not cands:
            self.popup.hide(); return
        self.popup.set_candidates(cands, self.candidate_icon)
        r = self.cursorRect()
        rh = max(36, self.popup.sizeHintForRow(0)) if self.popup.count() else 36
        h = min(6, len(cands)) * rh + 8
        self.popup.setGeometry(QRect(r.left(), r.bottom() + 4, 320, h))
        self.popup.show(); self.popup.raise_()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self.viewport())
        f = QFont(self.font()); f.setBold(True); p.setFont(f)
        fm = QFontMetrics(f)
        layout = self.document().documentLayout()
        off_x = self.horizontalScrollBar().value(); off_y = self.verticalScrollBar().value()
        margin = int(self.document().documentMargin())
        b = self.document().begin()
        while b.isValid():
            kind = self.block_kind(b)
            r = layout.blockBoundingRect(b).translated(-off_x, -off_y)
            if r.bottom() >= 0 and r.top() <= self.viewport().height():
                top = int(r.top() + b.blockFormat().topMargin())
                if kind == 'dialogue':
                    sid = b.blockFormat().property(P_SPEAKER)
                    name = self.name_of(sid) if sid else (b.blockFormat().property(P_LABEL) or '')
                    p.setPen(self.palette().text().color())
                    p.drawText(QRect(margin, top, NAME_COL - 16, fm.height()), Qt.AlignLeft, fm.elidedText(name, Qt.ElideRight, NAME_COL - 16))
                elif kind == 'speaker' and not b.text() and not (self.composing and b == self.textCursor().block()):
                    p.setPen(self.muted)
                    p.drawText(QRect(margin, top, 600, fm.height()), Qt.AlignLeft, '화자 이름 입력 · Enter 확정 · 빈 줄 Enter = 지문')
            b = b.next()
        p.end()
