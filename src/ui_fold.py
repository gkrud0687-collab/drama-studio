"""접고 펼치는 목록(작가 요청 2026-12-08): 탭 대신 제목 줄을 눌러 내용을 접거나 펼친다.

* Accordion: 탭 위젯 자리에 그대로 쓸 수 있게 addTab·count·currentIndex·setCurrentIndex·setCurrentWidget·widget을 갖춘다.
  여러 칸을 함께 펼칠 수 있고, 펼친 칸끼리 높이를 나눠 가진다. '지금 칸'은 마지막으로 펼친 칸.
* FoldSection: 제목 줄 하나 + 내용 하나(설정 줄 묶음 등). 접힌 상태는 화면 표시만 바꾼다(기능 그대로).
* 펼침 상태는 기기 설정 'fold_state'에 이름별로 기억한다(작품 글자 없음, 고정된 키 이름만)."""
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import QWidget, QVBoxLayout, QToolButton, QSizePolicy


def _chev(btn, open_):
    try:
        import ui_icons
        from PySide6.QtWidgets import QApplication
        col = btn.palette().color(btn.foregroundRole()).name()
        ic = ui_icons.icon('chevron_down' if open_ else 'chevron_right', col, 16)
        if ic is not None: btn.setIcon(ic); btn.setIconSize(QSize(16, 16)); return
    except Exception: pass
    btn.setText(('▾ ' if open_ else '▸ ') + btn.property('title'))


def _head(title):
    b = QToolButton(); b.setObjectName('FoldHead'); b.setCheckable(True); b.setProperty('title', title); b.setText(title)
    b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon); b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); b.setCursor(Qt.PointingHandCursor)
    b.setToolTip(f'{title} 접기·펼치기'); return b


class Accordion(QWidget):
    currentChanged = Signal(int)

    def __init__(self, key='', settings=None, default_open=(0,)):
        super().__init__(); self.key = key; self.settings = settings; self.default_open = set(default_open)
        self.v = QVBoxLayout(self); self.v.setContentsMargins(0, 0, 0, 0); self.v.setSpacing(4)
        self.heads = []; self.pages = []; self._cur = -1; self.v.addStretch(0)     # 모두 접으면 제목 줄이 위로 모이게

    def _saved(self):
        try: return dict(self.settings.get('fold_state') or {}).get(self.key)
        except Exception: return None

    def _save(self):
        if self.settings is None or not self.key: return
        try:
            st = dict(self.settings.get('fold_state') or {}); st[self.key] = [i for i, h in enumerate(self.heads) if h.isChecked()]
            self.settings.set('fold_state', st); self.settings.save()
        except Exception: pass

    def addTab(self, w, title):
        i = len(self.pages); h = _head(title); saved = self._saved()
        on = (i in saved) if isinstance(saved, list) else (i in self.default_open)
        h.setChecked(on); w.setVisible(on); _chev(h, on)
        h.toggled.connect(lambda v, k=i: self._toggle(k, v))
        n = self.v.count() - 1; self.v.insertWidget(n, h); self.v.insertWidget(n + 1, w, 1); self.heads.append(h); self.pages.append(w)
        if on and self._cur < 0: self._cur = i
        return i

    def _toggle(self, i, on):
        self.pages[i].setVisible(on); _chev(self.heads[i], on)
        if on: self._cur = i; self.currentChanged.emit(i)
        self._save()

    def count(self): return len(self.pages)
    def widget(self, i): return self.pages[i] if 0 <= i < len(self.pages) else None
    def indexOf(self, w): return self.pages.index(w) if w in self.pages else -1
    def currentIndex(self): return self._cur
    def currentWidget(self): return self.widget(self._cur)

    def setCurrentIndex(self, i):
        if not (0 <= i < len(self.pages)): return
        if not self.heads[i].isChecked(): self.heads[i].setChecked(True)
        else: self._cur = i; self.currentChanged.emit(i)

    def setCurrentWidget(self, w): self.setCurrentIndex(self.indexOf(w))

    def refresh_icons(self):
        for h in self.heads: _chev(h, h.isChecked())


class FoldSection(QWidget):
    """제목 줄 + 내용 묶음. content는 QWidget(안에 설정 줄들)."""
    def __init__(self, title, content, key='', settings=None, default_open=True):
        super().__init__(); self.key = key; self.settings = settings; self.content = content
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(4)
        self.head = _head(title); v.addWidget(self.head); v.addWidget(content)
        on = default_open
        try:
            st = dict(settings.get('fold_state') or {})
            if key in st: on = bool(st[key])
        except Exception: pass
        self.head.setChecked(on); content.setVisible(on); _chev(self.head, on); self.head.toggled.connect(self._toggle)

    def _toggle(self, on):
        self.content.setVisible(on); _chev(self.head, on)
        if self.settings is not None and self.key:
            try:
                st = dict(self.settings.get('fold_state') or {}); st[self.key] = bool(on); self.settings.set('fold_state', st); self.settings.save()
            except Exception: pass


from PySide6.QtWidgets import QTabWidget, QMenu


class PickTabs(QTabWidget):
    """탭이 너무 많을 때(등장인물 20칸) 자주 쓰는 탭만 줄에 보이고, 나머지는 오른쪽 '탭 더 보기' 메뉴에서 고른다.
    메뉴에서 고른 탭은 그때만 줄에 나타나고, 체크하면 늘 보인다. 탭 자체·내용·순서는 그대로(숨김만)."""
    def __init__(self, key='', settings=None, default_shown=()):
        super().__init__(); self.key = key; self.settings = settings; self.default_shown = set(default_shown); self._temp = -1
        self.more = QToolButton(); self.more.setText('탭 더 보기'); self.more.setObjectName('FoldMore')
        self.more.setPopupMode(QToolButton.InstantPopup); self.more.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.menu = QMenu(self.more); self.more.setMenu(self.menu); self.menu.aboutToShow.connect(self._fill)
        corner = QWidget(); cl = QVBoxLayout(corner); cl.setContentsMargins(0, 0, 2, 6); cl.addWidget(self.more)   # 작가 지적: 아래 선과 맞닿지 않게
        self.setCornerWidget(corner, Qt.TopRightCorner); self.currentChanged.connect(self._on_cur)

    def _on_cur(self, i):
        t = self._temp
        if t >= 0 and t != i and t not in self._shown(): self._temp = -1; self.setTabVisible(t, False)

    def _shown(self):
        try: v = dict(self.settings.get('fold_state') or {}).get(self.key)
        except Exception: v = None
        return set(v) if isinstance(v, list) else set(self.default_shown)

    def addTab(self, w, title):
        i = super().addTab(w, title); self.setTabVisible(i, i in self._shown()); return i

    def _save(self, shown):
        if self.settings is None or not self.key: return
        try:
            st = dict(self.settings.get('fold_state') or {}); st[self.key] = sorted(shown); self.settings.set('fold_state', st); self.settings.save()
        except Exception: pass

    def _fill(self):
        self.menu.clear(); shown = self._shown()
        self.menu.addSection('바로 열기')
        for i in range(self.count()):
            if i not in shown: self.menu.addAction(self.tabText(i), lambda i=i: self.setCurrentIndex(i))
        self.menu.addSection('탭 줄에 늘 보이기')
        for i in range(self.count()):
            a = self.menu.addAction(self.tabText(i)); a.setCheckable(True); a.setChecked(i in shown)
            a.toggled.connect(lambda on, i=i: self._pin(i, on))
        self.menu.addSeparator(); self.menu.addAction('처음 설정으로', self._reset)

    def _pin(self, i, on):
        shown = self._shown(); (shown.add if on else shown.discard)(i)
        if not shown: shown.add(0)
        self._save(shown); self._apply(shown)

    def _reset(self):
        if self.settings is not None and self.key:
            try:
                st = dict(self.settings.get('fold_state') or {}); st.pop(self.key, None); self.settings.set('fold_state', st); self.settings.save()
            except Exception: pass
        self._apply(set(self.default_shown))

    def _apply(self, shown):
        cur = self.currentIndex()
        for i in range(self.count()): self.setTabVisible(i, i in shown or i == cur)
        self._temp = cur if cur not in shown else -1

    def setCurrentIndex(self, i):
        if not (0 <= i < self.count()): return
        shown = self._shown()
        if self._temp >= 0 and self._temp != i and self._temp not in shown: self.setTabVisible(self._temp, False)
        self._temp = -1
        if not self.isTabVisible(i): self.setTabVisible(i, True); self._temp = i
        super().setCurrentIndex(i)

    def setCurrentWidget(self, w): self.setCurrentIndex(self.indexOf(w))
