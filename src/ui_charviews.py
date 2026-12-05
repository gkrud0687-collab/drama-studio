"""12-8 인물 상세 보기: 잡지형 전체 열람 · 스크랩북 요약 보드 · 수정 이력 탭.

모든 보기는 같은 인물 ID의 원본 프로필을 읽기만 한다(고치기는 탭 분류형 편집에서). 이미지는 작품 안 사본만 쓴다."""
from ui_flow import FlowLayout
from html import escape
from PySide6.QtCore import Qt, QUrl, QByteArray, QBuffer, QIODevice
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTextBrowser, QCheckBox, QPushButton, QDialog, QListWidget,
                               QListWidgetItem, QLabel, QDialogButtonBox, QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView)
from characters import GROUPS, KEYS
from ui_charlist import role_color

GROUP_NAMES = {'A': '기본', 'B': '외형', 'C': '사회', 'D': '성격', 'E': '취향·생활', 'F': '관계·과거', 'G': '말투·행동', 'H': '서사', 'I': '이미지', 'J': '메모'}
LABEL = {k: k.split(':', 1)[1] for k in KEYS}
DEFAULT_SUMMARY = ['A:나이', 'A:성별', 'C:직업', 'D:성격', 'H:목표']
SKIP = ('A:이름', 'A:역할')


def chip_text(hexcol):
    """역할 색 위 글자 색: 밝기에 따라 검정/흰색 (사용자가 어두운 역할 색을 골라도 읽히게)."""
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    return '#2E2D25' if 0.299 * r + 0.587 * g + 0.114 * b > 140 else '#FFFFFF'


def clean_fields(v, limit=20):
    return [k for k in dict.fromkeys(v or []) if k in KEYS][:limit]


def _img(doc, w, cid, size):
    from ui_charimages import source_pixmap
    imgs = w.main_image_map(); h, png = imgs.get(cid, (None, None))
    pm = source_pixmap(png, h).scaled(size, size * 4 // 3, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    url = QUrl(f'img://{cid}/{size}'); doc.addResource(QTextDocument.ImageResource, url, pm); return url.toString()


def magazine_html(doc, w, cid, profile, settings, show_empty=False, colors=None):
    """잡지형 전체 열람: 왼쪽 위 대표 이미지, 아래 이름·역할 강조, 상단 고정 항목, 분류별 항목(빈 항목 숨김 선택)."""
    c = colors or {}; p = profile; role = p.get('A:역할', '')
    rc = role_color(settings, role).name()
    pinned = clean_fields(settings.get('char_pinned_fields'))
    out = [f"<table width='100%'><tr><td width='170' valign='top'><img src='{_img(doc, w, cid, 150)}'><br>"
           f"<span style='font-size:18pt; font-weight:bold'>{escape(p.get('A:이름', ''))}</span><br>"
           f"<span style='background:{rc}; color:{chip_text(rc)}; padding:2px 6px'>&nbsp;{escape(role)}&nbsp;</span></td><td valign='top'>"]
    if pinned:
        out.append(f"<div style='background:{c.get('soft', '#F2EBC8')}; padding:6px'><b>중요 설정</b><br>"
                   + '<br>'.join(f"<b>{escape(LABEL[k])}</b> {escape(p.get(k) or '—')}" for k in pinned) + '</div>')
    for g, s in GROUPS.items():
        rows = [(f'{g}:{k}', k) for k in s.split('|') if f'{g}:{k}' not in SKIP and f'{g}:{k}' not in pinned]
        rows = [(key, k) for key, k in rows if show_empty or (p.get(key) or '').strip()]
        if not rows: continue
        out.append(f"<h3 style='margin:12px 0 4px 0; color:{c.get('accent', '#6F7350')}'>{GROUP_NAMES[g]}</h3><table cellspacing='2'>")
        for key, k in rows:
            out.append(f"<tr><td width='110' valign='top' style='color:{c.get('muted', '#8A8778')}'>{escape(k)}</td><td>{escape(p.get(key) or '—').replace(chr(10), '<br>')}</td></tr>")
        out.append('</table>')
    out.append('</td></tr></table>')
    return ''.join(out)


def board_html(doc, w, cid, profile, settings, colors=None):
    """스크랩북 요약 보드: 사진·이름·역할, 고른 요약 정보 칩, 대표 대사, 포스트잇 메모, 등장 수, 등록된 관계."""
    c = colors or {}; p = profile; role = p.get('A:역할', '')
    rc = role_color(settings, role).name()
    fields = clean_fields(settings.get('char_summary_fields')) or DEFAULT_SUMMARY
    n, scenes = w.impact(cid)
    chips = ''.join(f"<span style='background:{c.get('soft', '#F2EBC8')}; padding:2px 6px'>&nbsp;{escape(LABEL[k])}: {escape(p.get(k))}&nbsp;</span> "
                    for k in fields if (p.get(k) or '').strip())
    rels = []
    names = {x['id']: x['name'] for x in w.characters(include_deleted=True)}
    for m in w.rel_maps():
        for e in w.edges(m['id'], include_secret=False):
            if cid in (e['a'], e['b']):
                other = names.get(e['b'] if e['a'] == cid else e['a'], '?'); what = e.get('rsub') or e.get('label') or e.get('rtype') or '관계'
                rels.append(f'{escape(other)} — {escape(what)}')
    out = [f"<table width='100%'><tr><td width='130' valign='top'><img src='{_img(doc, w, cid, 110)}'></td><td valign='top'>"
           f"<span style='font-size:16pt; font-weight:bold'>{escape(p.get('A:이름', ''))}</span> "
           f"<span style='background:{rc}; color:{chip_text(rc)}'>&nbsp;{escape(role)}&nbsp;</span><br>"
           f"<span style='color:{c.get('muted', '#8A8778')}'>{escape(p.get('A:한 줄 소개') or '')}</span><p>{chips or '요약 정보가 비어 있습니다.'}</p>"
           f"<p style='color:{c.get('muted', '#8A8778')}'>대사 {n}개 · 등장 씬 {scenes}개</p></td></tr></table>"]
    if (p.get('G:대표 대사') or '').strip():
        out.append(f"<p style='font-size:12pt'><i>“{escape(p['G:대표 대사'])}”</i></p>")
    if (p.get('J:작가 메모') or '').strip():
        out.append(f"<table cellpadding='8'><tr><td style='background:#FBF3CF; color:#3C3B30'>{escape(p['J:작가 메모']).replace(chr(10), '<br>')}</td></tr></table>")
    out.append('<h3>관계</h3>' + ('<br>'.join(rels[:12]) if rels else '<span>관계도에 등록된 관계가 없습니다 (비밀 관계는 보이지 않음).</span>'))
    return ''.join(out)


class FieldChooser(QDialog):
    """요약 보드 정보·상단 고정 항목 고르기(항목 이름만 기기 설정에 저장)."""
    def __init__(self, parent, title, chosen):
        super().__init__(parent); self.setWindowTitle(title); self.resize(360, 520); v = QVBoxLayout(self)
        self.q = QLineEdit(); self.q.setPlaceholderText('항목 이름 찾기'); v.addWidget(self.q); self.list = QListWidget(); v.addWidget(self.list, 1)
        for k in KEYS:
            if k in SKIP: continue
            it = QListWidgetItem(f"{GROUP_NAMES[k[0]]} · {LABEL[k]}"); it.setData(Qt.UserRole, k); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if k in chosen else Qt.Unchecked); self.list.addItem(it)
        self.q.textChanged.connect(lambda t: [self.list.item(i).setHidden(t.strip() not in self.list.item(i).text()) for i in range(self.list.count())])
        v.addWidget(QLabel('최대 20개'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); v.addWidget(bb)

    def values(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count()) if self.list.item(i).checkState() == Qt.Checked][:20]


class _ViewTab(QWidget):
    def __init__(self, page):
        super().__init__(); self.page = page; v = QVBoxLayout(self); self.bar = FlowLayout(); v.addLayout(self.bar)   # 12-16: 좁으면 다음 줄로
        self.view = QTextBrowser(); self.view.setOpenLinks(False); v.addWidget(self.view, 1)

    def colors(self):
        from ui_theme import palette
        st = self.page.app.settings; p = palette(st.get('theme'), st.get('mode'))
        return {'soft': p['surface'], 'accent': p['secondary'], 'muted': p['secondary']}

    def choose(self, key, title):
        st = self.page.app.settings; d = FieldChooser(self, title, clean_fields(st.get(key)) or (DEFAULT_SUMMARY if key == 'char_summary_fields' else []))
        if d.exec() == QDialog.Accepted: st.set(key, d.values()); st.save(); self.page.refresh_char_views()


class MagazineTab(_ViewTab):
    def __init__(self, page):
        super().__init__(page)
        self.empty = QCheckBox('빈 항목도 보기'); self.empty.setChecked(page.app.settings.get('char_view_empty'))
        self.empty.toggled.connect(self._empty); self.bar.addWidget(self.empty)
        b = QPushButton('상단 고정 항목…'); b.clicked.connect(lambda: self.choose('char_pinned_fields', '중요 설정(상단 고정) 항목')); self.bar.addWidget(b)
        self.bar.addStretch(); self.bar.addWidget(QLabel('읽기 전용 · 고치기는 분류 탭에서'))

    def _empty(self, v):
        st = self.page.app.settings; st.set('char_view_empty', bool(v)); st.save(); self.page.refresh_char_views()

    def show_char(self, w, cid, profile):
        doc = self.view.document(); self.view.setHtml(magazine_html(doc, w, cid, profile, self.page.app.settings, self.empty.isChecked(), self.colors()))


class BoardTab(_ViewTab):
    def __init__(self, page):
        super().__init__(page)
        b = QPushButton('요약 정보 항목…'); b.clicked.connect(lambda: self.choose('char_summary_fields', '요약 보드에 보일 항목')); self.bar.addWidget(b)
        self.bar.addStretch(); self.bar.addWidget(QLabel('대표 대사·작가 메모는 프로필 칸에서 고칩니다'))

    def show_char(self, w, cid, profile):
        doc = self.view.document(); self.view.setHtml(board_html(doc, w, cid, profile, self.page.app.settings, self.colors()))


class HistoryTab(QWidget):
    """수정 이력 별도 탭(03-9 이력 창과 같은 기능)."""
    def __init__(self, page):
        super().__init__(); self.page = page; v = QVBoxLayout(self)
        self.q = QLineEdit(); self.q.setPlaceholderText('날짜·항목·값 검색'); self.q.textChanged.connect(lambda _: self.page.refresh_char_views()); v.addWidget(self.q)
        self.table = QTableWidget(0, 4); self.table.setHorizontalHeaderLabels(['날짜', '항목', '이전 값', '새 값']); self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch); self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch); v.addWidget(self.table, 1)
        b = QPushButton('되돌리기 창 열기…'); b.clicked.connect(self.page.profile_history); v.addWidget(b, 0, Qt.AlignRight)

    def show_char(self, w, cid, profile):
        rows = w.profile_changes(cid, self.q.text()); self.table.setRowCount(len(rows))
        for i, e in enumerate(rows):
            for j, t in enumerate(((e['at'] or '')[:16].replace('T', ' '), e['field'], e['old'] or '(빈 값)', e['new'] or '(빈 값)')): self.table.setItem(i, j, QTableWidgetItem(t))
        self.table.resizeColumnToContents(0)
