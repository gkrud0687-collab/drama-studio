"""UI 개정: 공통 화면 머리(아이콘 + 큰 제목 + 설명 한 줄). 아이콘은 프로그램에 들어 있는 로컬 파일만 쓴다."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel
from PySide6.QtWidgets import QSizePolicy
from ui_theme import icon_file, ASSETS

DECO = {'home': ('deco_home_corner', 72), 'settings': ('deco_settings_corner', 72), 'backup': ('hero_backup', 84)}


def deco_file(name, mode):
    """다크용 이미지(name_dark.png)가 있으면 쓰고, 없으면 밝은 이미지를 쓴다."""
    d = ASSETS / 'deco'
    for n in ((f'{name}_dark.png',) if mode == 'dark' else ()) + (f'{name}.png',):
        if (d / n).exists(): return d / n
    return None


ICONS = {'home': 'home', 'write': 'write', 'episodes': 'episodes', 'characters': 'person', 'relations': 'network', 'names': 'book', 'planning': 'plan',
         'timeline': 'timeline', 'notes': 'note', 'records': 'chart', 'export': 'export', 'backup': 'sync', 'settings': 'settings'}
SUBTITLES = {
    'home': '진행 중인 작품을 관리하고, 새 작품을 시작하세요.',
    'episodes': '작품의 회차와 씬을 구성하고, 순서와 진행 상태를 관리하세요.',
    'characters': '작품의 등장인물을 등록하고, 설정과 관계, 메모를 관리하세요.',
    'relations': '등장인물 간의 관계를 시각적으로 설정하고 관리하세요.',
    'names': '등장인물 이름 후보를 수집하고 분류, 메모하며 관리하세요.',
    'planning': '작품의 기획안, 로그라인, 주요 설정을 정리하고 관리하세요.',
    'backup': '작품과 설정 데이터를 안전하게 백업하고 복원할 수 있습니다.',
    'settings': '프로그램 사용 환경과 기본 설정을 관리합니다.',
}


class PageTitle(QWidget):
    def __init__(self, key, title, sub=None):
        super().__init__(); h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(12)
        from PySide6.QtWidgets import QApplication
        mode = QApplication.instance().property('ui_mode') or 'light' if QApplication.instance() else 'light'
        self.key = key; self.icon = QLabel(); self.set_mode(mode)
        self.icon.setFixedSize(38, 38); h.addWidget(self.icon, 0, Qt.AlignTop)
        col = QVBoxLayout(); col.setSpacing(2); col.setContentsMargins(0, 0, 0, 0); h.addLayout(col, 1)
        self.title = QLabel(title); self.title.setObjectName('Title'); col.addWidget(self.title)
        self.sub = QLabel(sub if sub is not None else SUBTITLES.get(key, '')); self.sub.setObjectName('Muted'); self.sub.setWordWrap(True); col.addWidget(self.sub)
        self.sub.setVisible(bool(self.sub.text()))
        self.deco = None
        if key in DECO:     # 장식 그림: 폭 정책 Ignored라 창 최소 폭을 늘리지 않는다
            self.deco = QLabel(); self.deco.setObjectName('Deco'); self.deco.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.deco.setFixedHeight(DECO[key][1]); self.deco.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed); self.deco.setMinimumWidth(0)
            h.addWidget(self.deco, 1); self._deco_mode(mode)

    def _deco_mode(self, mode):
        if not self.deco: return
        f = deco_file(DECO[self.key][0], mode)
        if f: self.deco.setPixmap(QPixmap(str(f)).scaledToHeight(DECO[self.key][1], Qt.SmoothTransformation))

    def set_mode(self, mode):
        self._deco_mode(mode) if getattr(self, 'deco', None) else None
        f = icon_file(ICONS.get(self.key, 'home'), mode)
        if f: self.icon.setPixmap(QPixmap(str(f)).scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation))
