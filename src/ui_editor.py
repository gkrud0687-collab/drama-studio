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
from PySide6.QtGui import (QSyntaxHighlighter, QTextCharFormat, QTextBlockFormat, QTextFormat, QTextCursor, QPainter, QFont,
                           QColor, QFontMetrics, QTextBlockUserData, QIcon, QPixmap)
from PySide6.QtWidgets import QTextEdit, QListWidget, QListWidgetItem, QAbstractItemView
import dialogue_types
import block_style

P_KIND = QTextFormat.UserProperty + 1
P_SPEAKER = QTextFormat.UserProperty + 2
P_LABEL = QTextFormat.UserProperty + 3
P_DTYPE = QTextFormat.UserProperty + 4      # 대사 유형(작가 지정, dialogue_types 키)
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


class _KindFont(QSyntaxHighlighter):
    """블록 종류별 글자 크기·굵게·기울임 — 화면 표시 전용(문서 글자 서식·실행 취소 기록에 남지 않음)."""
    def __init__(self, editor):
        super().__init__(editor.document()); self.editor = editor

    def highlightBlock(self, text):
        if not text: return
        bs = self.editor.block_style.get(self.editor.block_kind(self.currentBlock()))
        if not bs or not (bs['size'] or bs['bold'] or bs['italic']): return
        f = QTextCharFormat()
        if bs['size']: f.setFontPointSize(max(6, self.editor.font().pointSizeF() + bs['size']))
        if bs['bold']: f.setFontWeight(QFont.Bold)
        if bs['italic']: f.setFontItalic(True)
        self.setFormat(0, len(text), f)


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
        self.document().setDocumentMargin(32)
        self.document().contentsChanged.connect(self._changed)
        self.cursorPositionChanged.connect(self._cursor_moved)
        self.muted = QColor('#8A8778')
        # 12-7 표시 설정 (기기별, 원고에는 저장하지 않음)
        self.kind_tint = True; self.line_highlight = False; self.line_numbers = False; self.line_spacing = 100
        self.tint = QColor(158, 173, 197, 28); self.hl = QColor(201, 186, 120, 45)
        self.cursorPositionChanged.connect(self.refresh_extras); self.document().contentsChanged.connect(self.refresh_extras)
        self.block_style = block_style.clean({}); self._hl = _KindFont(self)
        self.marks = []; self.show_marks = True; self.mark_color = QColor(214, 120, 90, 70)   # 10 수정 표시 (화면 표시 전용)

    # ---------- state ----------
    @property
    def composing(self):
        return bool(self._preedit)

    def block_kind(self, block=None):
        b = block if block is not None else self.textCursor().block()
        k = b.blockFormat().property(P_KIND)
        return k if k in KIND_NAMES else 'action'

    def _fmt(self, kind, speaker=None, label='', dtype=''):
        f = QTextBlockFormat()
        f.setProperty(P_KIND, kind)
        f.setProperty(P_DTYPE, dtype if kind == 'dialogue' else '')
        f.setProperty(P_SPEAKER, speaker or '')
        f.setProperty(P_LABEL, label or '')
        bs = self.block_style.get(kind) or block_style.DEFAULT['other']
        f.setTopMargin(bs['space'])
        f.setLeftMargin(bs['indent'])
        f.setAlignment({'right': Qt.AlignRight, 'center': Qt.AlignHCenter}.get(bs['align'], Qt.AlignLeft))
        if getattr(self, 'line_spacing', 100) != 100: f.setLineHeight(self.line_spacing, 1)   # 1 = 비율(ProportionalHeight)
        return f

    def set_marks(self, marks, show=None):
        """수정 표시 [(위치, 길이)] — 길이 0이면 그 줄 전체. 원고·실행 취소 기록에 남지 않음."""
        self.marks = list(marks)
        if show is not None: self.show_marks = bool(show)
        self.refresh_extras()

    def apply_block_style(self, style):
        """블록별 서식(이 PC 표시 전용). 들여쓰기·정렬·간격은 다음에 씬을 불러올 때, 글자 크기·굵게·기울임은 바로 적용."""
        self.block_style = block_style.clean(style); self._hl.rehighlight()

    def apply_display(self, kind_tint=None, line_highlight=None, line_numbers=None, line_spacing=None):
        """화면 표시만 바꾼다. 줄 간격은 다음에 씬을 불러올 때 적용된다(원고 글자·서식 저장 없음)."""
        if kind_tint is not None: self.kind_tint = kind_tint
        if line_highlight is not None: self.line_highlight = line_highlight
        if line_numbers is not None:
            self.line_numbers = line_numbers; self.document().setDocumentMargin(52 if line_numbers else 32)
        if line_spacing is not None: self.line_spacing = line_spacing
        self.refresh_extras(); self.viewport().update()

    def refresh_extras(self):
        """대사·지문 구분 표시와 현재 줄 강조 — 화면 표시 전용(ExtraSelection), 문서·실행 취소 기록에 남지 않음."""
        sels = []
        if self.kind_tint:
            b = self.document().begin()
            while b.isValid():
                if self.block_kind(b) in ('dialogue', 'parenthetical'):
                    sel = QTextEdit.ExtraSelection(); sel.format.setBackground(self.tint); sel.format.setProperty(QTextFormat.FullWidthSelection, True)
                    c = QTextCursor(b); sel.cursor = c; sels.append(sel)
                b = b.next()
        if self.show_marks:
            n = self.document().characterCount()
            for pos, ln in self.marks:
                if pos >= n: continue
                sel = QTextEdit.ExtraSelection(); c = QTextCursor(self.document()); c.setPosition(min(pos, n - 1))
                if ln > 0: c.setPosition(min(pos + ln, n - 1), QTextCursor.KeepAnchor); sel.format.setBackground(self.mark_color)
                else: sel.format.setBackground(self.mark_color); sel.format.setProperty(QTextFormat.FullWidthSelection, True)
                sel.format.setUnderlineStyle(QTextCharFormat.WaveUnderline); sel.format.setUnderlineColor(QColor(190, 80, 50)); sel.cursor = c; sels.append(sel)
        if self.line_highlight:
            sel = QTextEdit.ExtraSelection(); sel.format.setBackground(self.hl); sel.format.setProperty(QTextFormat.FullWidthSelection, True)
            c = self.textCursor(); c.clearSelection(); sel.cursor = c; sels.append(sel)
        self.setExtraSelections(sels)

    # ---------- load / serialise ----------
    def set_rows(self, rows):
        """rows from StudioProject.blocks(): (id, kind, speaker, label, body, style)."""
        self._loading = True
        doc = self.document(); doc.setUndoRedoEnabled(False)
        try:
            self.clear()
            cur = QTextCursor(doc)
            for i, (bid, kind, speaker, label, body, style) in enumerate(rows):
                stored_label = '' if speaker else label
                fmt = self._fmt(kind if kind in KIND_NAMES else 'other', speaker, stored_label, dialogue_types.clean(style))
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
                    out.append({'id': bid, 'kind': 'dialogue', 'body': '', 'speaker': None, 'label': text, 'dtype': ''}); blocks.append(b)
            else:
                sp = b.blockFormat().property(P_SPEAKER) or None
                lab = b.blockFormat().property(P_LABEL) or ''
                if kind != 'dialogue': sp, lab = None, ''
                elif not sp and not lab.strip(): lab = '(화자 미지정)'
                out.append({'id': bid, 'kind': kind, 'body': text, 'speaker': sp, 'label': lab, 'dtype': self.dtype(b) if kind == 'dialogue' else ''}); blocks.append(b)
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
        cur.setBlockFormat(self._fmt(kind, sp, lab, (old.property(P_DTYPE) or '') if kind == 'dialogue' else '')); cur.endEditBlock()
        self.kindChanged.emit(kind); self._update_popup(); self.viewport().update()
        return True

    def dtype(self, block=None):
        b = block if block is not None else self.textCursor().block()
        return dialogue_types.clean(b.blockFormat().property(P_DTYPE) or '') if self.block_kind(b) == 'dialogue' else ''

    def set_dtype(self, key):
        """대사 유형 수동 지정(04-2). 대사 블록에서만, 글자는 바꾸지 않음. 실행 취소 한 단계."""
        if self.composing or self.block_kind() != 'dialogue' or not dialogue_types.valid(key): return False
        cur = self.textCursor(); cur.beginEditBlock()
        f = cur.block().blockFormat(); f.setProperty(P_DTYPE, key); cur.setBlockFormat(f); cur.endEditBlock()
        self.viewport().update(); self._changed(); return True

    def reset_format(self):
        """04-2 서식 초기화: 선택한 블록(없으면 현재 블록)의 대사 유형을 '일반'으로. 글자·화자·블록 유형은 그대로, 실행 취소 한 단계."""
        if self.composing: return 0
        cur = self.textCursor(); doc = self.document()
        a, b = doc.findBlock(cur.selectionStart()), doc.findBlock(cur.selectionEnd())
        n = 0; edit = QTextCursor(doc); edit.beginEditBlock()
        blk = a
        while blk.isValid():
            if self.block_kind(blk) == 'dialogue' and (blk.blockFormat().property(P_DTYPE) or ''):
                c = QTextCursor(blk); f = blk.blockFormat(); f.setProperty(P_DTYPE, ''); c.setBlockFormat(f); n += 1
            if blk == b: break
            blk = blk.next()
        edit.endEditBlock()
        if n: self.viewport().update(); self._changed()
        return n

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
            if not getattr(self, 'auto_format', True):          # 04-2 자동 서식 끄기: 다음 블록 유형을 바꾸지 않고 지문 줄로 (작가가 직접 지정)
                self.new_block('action'); return
            self.new_block('speaker' if kind in ('dialogue', 'parenthetical') else 'action'); return
        super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e); self.popup.hide()

    def _cursor_moved(self):
        self._suppress_popup = False if self.block_kind() != 'speaker' else self._suppress_popup
        self._update_popup()
        self.kindChanged.emit(self.block_kind())

    COLONS = (':', '：')

    def colon_speaker(self):
        """작가 결정 2026-12-08: 지문 줄 맨 앞에 '등록 인물 이름 :'을 치면 그 줄을 그 인물의 대사 줄로 바꾼다.
        등록 인물(이름·표시명)과 정확히 같을 때만 바꾸고(예: '장소:'는 그대로), 실행 취소 한 번이면 되돌아간다."""
        if self._loading or self.composing or not getattr(self, 'colon_to_speaker', True): return False
        cur = self.textCursor(); blk = cur.block()
        if self.block_kind(blk) != 'action' or cur.hasSelection(): return False
        before = blk.text()[:cur.positionInBlock()]
        if not before or before[-1] not in self.COLONS: return False
        name = before[:-1].strip()
        if not name or len(name) > 20 or any(c in name for c in self.COLONS): return False
        from app_store import name_match
        hit = None
        for c in self.candidates(name) or []:
            if name_match(name, c.get('name') or '') == 0 or name_match(name, c.get('display') or '') == 0: hit = c; break
        if hit is None: return False
        rest = blk.text()[cur.positionInBlock():].lstrip()
        c = QTextCursor(blk); c.beginEditBlock()
        c.movePosition(QTextCursor.StartOfBlock); c.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        c.insertText(rest); c.setBlockFormat(self._fmt('dialogue', hit['id'], ''))
        c.movePosition(QTextCursor.StartOfBlock); c.endEditBlock(); self.setTextCursor(c)
        self.popup.hide(); self.kindChanged.emit('dialogue'); self.viewport().update(); return True

    def _changed(self):
        if self._loading: return
        if not self.composing and getattr(self, 'colon_to_speaker', True):
            b = self.textCursor().block(); t = b.text()[:self.textCursor().positionInBlock()]
            if t and t[-1] in self.COLONS and self.block_kind(b) == 'action':
                QTimer.singleShot(0, self.colon_speaker)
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
        b = self.document().begin(); n = 0
        while b.isValid():
            kind = self.block_kind(b); n += 1
            r = layout.blockBoundingRect(b).translated(-off_x, -off_y)
            if r.bottom() >= 0 and r.top() <= self.viewport().height():
                top = int(r.top() + b.blockFormat().topMargin())
                if self.line_numbers:      # 12-7 줄 번호 (블록 번호, 화면 표시 전용)
                    p.save(); nf = QFont(self.font()); nf.setBold(False); p.setFont(nf); p.setPen(self.muted)
                    p.drawText(QRect(2, top, margin - 8, fm.height()), Qt.AlignRight, str(n)); p.restore()
                if kind == 'dialogue':
                    sid = b.blockFormat().property(P_SPEAKER)
                    name = self.name_of(sid) if sid else (b.blockFormat().property(P_LABEL) or '')
                    p.setPen(self.palette().text().color())
                    mk = dialogue_types.mark(b.blockFormat().property(P_DTYPE) or '').strip()
                    room = NAME_COL - 16
                    if mk:      # 유형 표시는 이름 뒤에 작게·흐리게 (원고 글자 아님). 자리가 모자라면 이름을 줄임
                        sf = QFont(self.font()); sf.setBold(False)
                        if sf.pixelSize() > 0: sf.setPixelSize(max(9, int(sf.pixelSize() * 0.85)))
                        elif sf.pointSizeF() > 0: sf.setPointSizeF(max(7.0, sf.pointSizeF() * 0.85))
                        p.save(); p.setFont(sf); sfm = p.fontMetrics()
                        mw = min(sfm.horizontalAdvance(mk) + 2, room // 2); shown = fm.elidedText(name, Qt.ElideRight, room - mw - 4)
                        p.restore(); p.drawText(QRect(margin, top, room, fm.height()), Qt.AlignLeft, shown)
                        p.save(); p.setFont(sf); p.setPen(self.muted)
                        p.drawText(QRect(margin + fm.horizontalAdvance(shown) + 4, top, mw, fm.height()), Qt.AlignLeft | Qt.AlignVCenter, sfm.elidedText(mk, Qt.ElideRight, mw)); p.restore()
                    else:
                        p.drawText(QRect(margin, top, room, fm.height()), Qt.AlignLeft, fm.elidedText(name, Qt.ElideRight, room))
                elif kind == 'speaker' and not b.text() and not (self.composing and b == self.textCursor().block()):
                    p.setPen(self.muted)
                    p.drawText(QRect(margin, top, 600, fm.height()), Qt.AlignLeft, '화자 이름 입력 · Enter 확정 · 빈 줄 Enter = 지문')
            b = b.next()
        p.end()
