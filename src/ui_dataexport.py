"""09 자료 출력 대화상자: 인물 프로필·작품 기획. 범위·항목 고르기 → 미리보기 → 작가가 고른 위치에 저장.
비밀·메모·이미지는 기본 제외. 저장 실패해도 작품은 그대로. 외부 전송 없음."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QCheckBox, QPushButton, QLabel,
                               QTreeWidget, QTreeWidgetItem, QTextBrowser, QSplitter, QWidget, QMessageBox)
import dataexport as dx
from characters import GROUPS


def _muted(t):
    l = QLabel(t); l.setObjectName('Muted'); l.setWordWrap(True); return l


class _Base(QDialog):
    FORMATS = dx.PLAN_FORMATS
    KIND = '자료'
    UNIT = '개 묶음'

    def __init__(self, parent, app):
        super().__init__(parent); self.app = app; self.work = app.work; self.last_path = None
        self.setWindowTitle(f'{self.KIND} 출력'); self.resize(980, 640)
        v = QVBoxLayout(self); sp = QSplitter(); v.addWidget(sp, 1)
        left = QWidget(); self.lv = QVBoxLayout(left); sp.addWidget(left)
        self.form = QFormLayout()
        self.build_left()
        self.lv.addLayout(self.form)
        self.fmt = QComboBox(); [self.fmt.addItem(n, k) for k, n in self.FORMATS]; self.fmt.currentIndexChanged.connect(self._fmt_changed); self.form.addRow('형식', self.fmt)
        self.lv.addWidget(_muted('파일은 직접 고른 위치에만 저장합니다. 외부로 보내지 않습니다. HWP·HWPX로는 저장하지 않습니다(한글에서는 DOCX를 열어 주세요).'))
        r = QHBoxLayout(); self.lv.addLayout(r)
        b = QPushButton('미리보기'); b.clicked.connect(self.preview); r.addWidget(b)
        self.save_btn = QPushButton('파일로 저장…'); self.save_btn.setObjectName('Primary'); self.save_btn.clicked.connect(self.save); r.addWidget(self.save_btn)
        b = QPushButton('닫기'); b.clicked.connect(self.reject); r.addWidget(b)
        right = QWidget(); rv = QVBoxLayout(right); sp.addWidget(right)
        self.info = _muted(''); rv.addWidget(self.info)
        self.view = QTextBrowser(); self.view.setOpenLinks(False); self.view.setOpenExternalLinks(False); rv.addWidget(self.view, 1)
        sp.setSizes([380, 600]); self._fmt_changed(); self.preview()

    def build_left(self): pass
    def _fmt_changed(self, *_): pass
    def title(self): return self.work.info()['title']

    def payload(self):
        """(sections, table) — 형식에 맞게 만들 자료."""
        raise NotImplementedError

    def preview(self):
        secs, table = self.payload(); fmt = self.fmt.currentData()
        if fmt in ('xlsx', 'csv'):
            head, rows = table
            from address_export import html_table
            self.view.setHtml(html_table(rows[:200], self.out_title(), head=head, footer=dx.NOTE)); n = len(rows)
            self.info.setText(f'표로 저장합니다: {n}줄 × {len(head)}열' + (' (미리보기는 앞 200줄)' if n > 200 else '') + '. 이미지는 표에 넣지 않습니다.')
        else:
            self.view.setHtml(dx.html(self.out_title(), [dict(s, image=None) for s in secs]))
            imgs = sum(1 for s in secs if s.get('image'))
            self.info.setText(f'{len(secs)}{self.UNIT}' + (f' · 이미지 {imgs}장은 파일에만 들어갑니다' if imgs else '') + ('. TXT는 글자만 담습니다.' if fmt == 'txt' else '.'))
        return secs, table

    def out_title(self): return f'{self.title()} · {self.KIND}'

    def save(self):
        from ui_storage import ask_save_path
        from ui_export import safe_write
        secs, table = self.payload(); fmt = self.fmt.currentData()
        if (fmt in ('xlsx', 'csv') and not table[1]) or (fmt not in ('xlsx', 'csv') and not secs):
            QMessageBox.information(self, f'{self.KIND} 출력', '출력할 내용이 없습니다. 범위와 항목을 확인해 주세요.'); return False
        name = ''.join(c for c in f'{self.title()}_{self.KIND}' if c not in '\\/:*?"<>|') + dx.SUFFIX[fmt]
        path = ask_save_path(self, name, dx.FILTERS[fmt])
        if not path: return False
        try: safe_write(path, dx.build(fmt, self.out_title(), secs, table))
        except Exception:
            QMessageBox.warning(self, f'{self.KIND} 출력', '파일을 만들지 못했습니다. 작품은 바뀌지 않았습니다. 다른 위치나 이름으로 다시 시도해 주세요.'); return False
        self.last_path = path
        if hasattr(self.app, 'toast'): self.app.toast(f'{self.KIND} 출력 완료 · {path.name}')
        return True


class CharExportDialog(_Base):
    """3-x·09 인물 프로필 출력: 범위(고른 인물·지금 목록·전체), 항목(묶음·항목별), 빈 항목 빼기, 대표 이미지."""
    FORMATS = dx.CHAR_FORMATS
    KIND = '인물 프로필'
    UNIT = '명'

    def __init__(self, parent, app, selected=(), listed=()):
        self.sel_ids = list(selected); self.list_ids = list(listed); super().__init__(parent, app)

    def build_left(self):
        self.scope = QComboBox()
        all_ids = [c['id'] for c in self.work.characters()]
        for key, n, ids in (('sel', '고른 인물', self.sel_ids), ('list', '지금 목록에 보이는 인물', self.list_ids), ('all', '전체 인물(휴지통 제외)', all_ids)):
            if ids or key == 'all': self.scope.addItem(f'{n} ({len(ids)}명)', ids)
        self.scope.currentIndexChanged.connect(self.preview); self.form.addRow('범위', self.scope)
        self.lv.addWidget(QLabel('출력 항목'))
        self.tree = QTreeWidget(); self.tree.setHeaderHidden(True); default = set(dx.default_keys())
        self.tree.blockSignals(True)
        for g, s in GROUPS.items():
            gi = QTreeWidgetItem([dx.GROUP_NAMES[g]]); gi.setFlags(gi.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate); self.tree.addTopLevelItem(gi)
            for k in s.split('|'):
                key = f'{g}:{k}'; it = QTreeWidgetItem([dx.label(key) + ('  (비밀·메모, 기본 제외)' if key in dx.PRIVATE_KEYS else '')])
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable); it.setCheckState(0, Qt.Checked if key in default else Qt.Unchecked); it.setData(0, Qt.UserRole, key); gi.addChild(it)
        self.tree.blockSignals(False); self.tree.itemChanged.connect(lambda *_: self.preview()); self.lv.addWidget(self.tree, 1)
        self.skip = QCheckBox('빈 항목 빼기'); self.skip.setChecked(True); self.skip.toggled.connect(self.preview); self.lv.addWidget(self.skip)
        self.custom = QCheckBox('인물의 "내 항목"도 넣기'); self.custom.toggled.connect(self.preview); self.lv.addWidget(self.custom)
        self.images = QCheckBox('대표 이미지 넣기 (PDF·DOCX만, 기본 제외)'); self.images.toggled.connect(self.preview); self.lv.addWidget(self.images)

    def _fmt_changed(self, *_):
        fmt = self.fmt.currentData()
        self.images.setEnabled(fmt in ('pdf', 'docx')); self.skip.setEnabled(fmt not in ('xlsx', 'csv'))
        if hasattr(self, 'view'): self.preview()

    def keys(self):
        out = []
        for i in range(self.tree.topLevelItemCount()):
            gi = self.tree.topLevelItem(i)
            out += [gi.child(j).data(0, Qt.UserRole) for j in range(gi.childCount()) if gi.child(j).checkState(0) == Qt.Checked]
        return out

    def set_keys(self, keys):
        keys = set(keys)
        for i in range(self.tree.topLevelItemCount()):
            gi = self.tree.topLevelItem(i)
            for j in range(gi.childCount()): gi.child(j).setCheckState(0, Qt.Checked if gi.child(j).data(0, Qt.UserRole) in keys else Qt.Unchecked)

    def payload(self):
        ids = self.scope.currentData() or []; keys = self.keys(); fmt = self.fmt.currentData()
        imgs = self.images.isChecked() and fmt in ('pdf', 'docx')
        return dx.char_sections(self.work, ids, keys, skip_empty=self.skip.isChecked(), images=imgs, custom=self.custom.isChecked()), dx.char_table(self.work, ids, keys, custom=self.custom.isChecked())


class PlanExportDialog(_Base):
    """07·09 작품 기획(설정 자료) 출력: 문서·회차 줄거리·분류별 자료 고르기. 비밀 자료·자유 메모 기본 제외."""
    KIND = '작품 기획'

    def build_left(self):
        self.lv.addWidget(QLabel('출력할 묶음'))
        self.tree = QTreeWidget(); self.tree.setHeaderHidden(True)
        for name, on in dx.plan_parts(self.work):
            it = QTreeWidgetItem([name + ('  (메모, 기본 제외)' if not on else '')]); it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(0, Qt.Checked if on else Qt.Unchecked); it.setData(0, Qt.UserRole, name); self.tree.addTopLevelItem(it)
        self.tree.itemChanged.connect(lambda *_: self.preview()); self.lv.addWidget(self.tree, 1)
        self.secret = QCheckBox('비밀 자료 넣기 (기본 제외, 제목 뒤에 "(비밀)" 표시)'); self.secret.toggled.connect(self.preview); self.lv.addWidget(self.secret)

    def _fmt_changed(self, *_):
        if hasattr(self, 'view'): self.preview()

    def parts(self):
        return [self.tree.topLevelItem(i).data(0, Qt.UserRole) for i in range(self.tree.topLevelItemCount()) if self.tree.topLevelItem(i).checkState(0) == Qt.Checked]

    def payload(self):
        return dx.plan_sections(self.work, self.parts(), include_secret=self.secret.isChecked()), None
