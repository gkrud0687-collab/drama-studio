"""12-7 집필 화면 보기 전환: 전문형(기본 편집기) / 문서형 / 씬 카드형.

모든 보기는 같은 원고(작품 파일의 블록)를 읽기만 한다. 문서형·씬 카드형에서는 원고를 바꾸지 않고,
고치려면 씬을 눌러 전문형으로 돌아간다(보기 변경으로 원고 복제·변경 없음)."""
from html import escape
from PySide6.QtCore import Qt, Signal, QSize, QUrl
from PySide6.QtWidgets import QTextBrowser, QListWidget, QListWidgetItem, QListView
import dialogue_types

VIEWS = (('script', '전문형'), ('doc', '문서형'), ('cards', '씬 카드형'))
SCOPES = (('scene', '현재 씬만'), ('episode', '현재 회차 전체'), ('all', '전체 회차'))


def scene_ids(w, scope, scene):
    """보기 범위의 씬 ID 목록 (휴지통 제외, 원고 순서)."""
    if not w: return []
    eps = w.episodes()
    if scope == 'all': return [s['id'] for e in eps for s in w.scenes(e['id'])]
    ep = w.db.execute('SELECT episode_id FROM scene WHERE id=?', (scene,)).fetchone() if scene else None
    if scope == 'episode' and ep: return [s['id'] for s in w.scenes(ep[0])]
    if scene: return [scene]
    return [s['id'] for s in w.scenes(eps[0]['id'])] if eps else []


def doc_html(w, ids, colors):
    """문서형 HTML. 씬 제목은 굵게·배경색, 화자 이름 굵게, 전환은 오른쪽. 씬 제목을 누르면 전문형으로."""
    ep_title = {e['id']: e['title'] for e in w.episodes()}; last_ep = None; out = []
    for sid in ids:
        row = w.db.execute('SELECT heading,episode_id FROM scene WHERE id=?', (sid,)).fetchone()
        if not row: continue
        heading, eid = row
        if eid != last_ep:
            out.append(f"<h2 style='margin:18px 0 6px 0'>{escape(ep_title.get(eid, ''))}</h2>"); last_ep = eid
        out.append(f"<p style='background:{colors['heading_bg']}; font-weight:bold; padding:4px 8px; margin:12px 0 6px 0'>"
                   f"<a href='scene:{sid}' style='color:{colors['text']}; text-decoration:none'>{escape(heading)}</a></p>")
        for bid, kind, speaker, label, body, style in w.blocks(sid):
            text = escape(body).replace('\n', '<br>').replace(' ', '<br>')
            if kind == 'dialogue':
                mk = escape(dialogue_types.mark(style or ''))
                out.append(f"<p style='margin:4px 0 4px 24px'><b>{escape(label or '')}</b><span style='color:{colors['muted']}'>{mk}</span> &nbsp; {text}</p>")
            elif kind == 'parenthetical':
                out.append(f"<p style='margin:2px 0 2px 48px; color:{colors['muted']}'>{text}</p>")
            elif kind == 'transition':
                out.append(f"<p align='right' style='margin:6px 0'>{text}</p>")
            else:
                out.append(f"<p style='margin:6px 0'>{text}</p>")
    if not out: out.append(f"<p style='color:{colors['muted']}'>보여 줄 씬이 없습니다.</p>")
    return '\n'.join(out)


class DocView(QTextBrowser):
    """문서형 보기 (읽기 전용)."""
    openScene = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent); self.setOpenLinks(False); self.setReadOnly(True)
        self.anchorClicked.connect(self._clicked)

    def _clicked(self, url):
        s = url.toString()
        if s.startswith('scene:'): self.openScene.emit(s[6:])

    def show_scenes(self, w, ids, colors):
        self.setHtml(doc_html(w, ids, colors))


class SceneCards(QListWidget):
    """씬 카드형 보기: 씬 제목·요약·대사 수·등장인물. 더블클릭하면 전문형에서 그 씬을 연다."""
    openScene = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListView.IconMode); self.setResizeMode(QListView.Adjust); self.setMovement(QListView.Static)
        self.setWordWrap(True); self.setSpacing(8); self.setGridSize(QSize(240, 150)); self.setUniformItemSizes(True)
        self.itemDoubleClicked.connect(lambda it: it.data(Qt.UserRole) and self.openScene.emit(it.data(Qt.UserRole)))

    def show_scenes(self, w, ids, current=None):
        self.clear()
        for sid in ids:
            row = w.db.execute('SELECT heading FROM scene WHERE id=?', (sid,)).fetchone()
            if not row: continue
            meta = w.scene_meta(sid); blocks = w.blocks(sid)
            names = []
            for b in blocks:
                if b[1] == 'dialogue' and b[3] and b[3] not in names: names.append(b[3])
            lines = sum(1 for b in blocks if b[1] == 'dialogue')
            summary = (meta.get('summary') or '').strip()
            text = '\n'.join(x for x in (row[0], summary[:60] + ('…' if len(summary) > 60 else ''), f'대사 {lines}개 · 블록 {len(blocks)}개',
                                         ('인물: ' + ', '.join(names[:4]) + (' 외' if len(names) > 4 else '')) if names else '') if x)
            it = QListWidgetItem(text); it.setData(Qt.UserRole, sid); it.setSizeHint(QSize(228, 138)); it.setTextAlignment(Qt.AlignLeft | Qt.AlignTop)
            it.setToolTip('더블클릭하면 전문형 편집기에서 엽니다'); self.addItem(it)
            if sid == current: self.setCurrentItem(it)
        if not self.count():
            it = QListWidgetItem('보여 줄 씬이 없습니다.'); it.setFlags(Qt.NoItemFlags); self.addItem(it)
