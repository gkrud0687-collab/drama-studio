"""Theme tokens (12-1/12-2/12-16) and local asset lookup. No network image loading."""
import csv, json, os, sys
from pathlib import Path

APP_VERSION = '2.16-dev'


def resource_dir():
    # PyInstaller onedir puts data next to the executable under _internal (sys._MEIPASS).
    base = getattr(sys, '_MEIPASS', None)
    return Path(base) if base else Path(__file__).resolve().parent


ASSETS = resource_dir() / 'assets'

THEME_NAMES = {
    'butter_olive': '버터 옐로 & 올리브 (기본)',
    'lime_lavender': '라임 & 라벤더',
    'honey_khaki': '허니 골드 & 카키',
    'butter_slate': '버터 옐로 & 슬레이트 블루',
}

# 12-15 notification colours (추천 설계값)
STATUS = {'success': '#819367', 'info': '#8CA6C5', 'wait': '#C3AC63', 'warn': '#C99B58', 'error': '#B86E62', 'offline': '#9EADC5'}
# 12-8 role colours (설계 예시) mapped onto the 6 approved roles. 특수/미정 mapping is
# still listed as 후속 검토 in 12-8, so they use the neutral colours here.
ROLE_COLORS = {'주연': '#D6A5B2', '조연': '#B6BC9A', '악역': '#C58F82', '단역': '#C9C5BB', '특수': '#B5ACD0', '미정·기타': '#B8B8B8'}


def load_tokens():
    with open(ASSETS / 'theme_tokens.json', encoding='utf-8') as f:
        return json.load(f)


def palette(theme='butter_olive', mode='light'):
    t = load_tokens()
    bg, surface, primary, secondary, text = t['themes'][theme][mode]
    return {'bg': bg, 'surface': surface, 'primary': primary, 'secondary': secondary, 'text': text, 'mode': mode, 'theme': theme}


def menu_colors(p, sel_text='#3C3B30'):
    """선택 메뉴 (배경, 글자). 기본 테마는 올리브, 다른 테마는 기존 보조색(명세 v2.0 04)."""
    if p.get('theme', 'butter_olive') == 'butter_olive': return ('#899153', '#25251F') if p['mode'] == 'light' else ('#687742', '#FFFFFF')
    return p['secondary'], sel_text


def _mix(a, b, r):
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]; b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{round(x * (1 - r) + y * r):02X}' for x, y in zip(a, b))


def stylesheet(p, ui_font_px=14, strong=False, title_family='', ui_family=''):
    import contrast                                   # strong: 12-1 '글자 대비 높이기' (기본 꺼짐, 승인 기본색은 그대로)
    d = contrast.derived(p, strong)
    border, muted, hover = d['border'], d['muted'], d['hover']
    arrow = (ASSETS / 'icons' / 'arrow_down.png').as_posix()
    arrow_u = (ASSETS / 'icons' / 'arrow_up.png').as_posix()
    arrow_l = (ASSETS / 'icons' / 'arrow_left.png').as_posix(); arrow_r = (ASSETS / 'icons' / 'arrow_right.png').as_posix()
    sel_text = d['sel_text']  # 버터 옐로 위 글자는 어두운 색으로 고정 (다크 모드 포함)
    # v2.0 선택 메뉴색: 기본 테마는 올리브(라이트 #899153 + 어두운 글자 #25251F = 대비 4.58, 다크 #687742 + 흰 글자 4.88). 다른 테마는 기존 보조색.
    msel, msel_t = menu_colors(p, sel_text)
    q = lambda f: f.replace('\\', '').replace('"', '')       # 12-3: 설치 글꼴 이름만(따옴표·역슬래시 제거)
    title_css = f' font-family: "{q(title_family)}";' if title_family else ''      # 큰 제목·화면 제목: 마루부리(설치되어 있을 때)
    ui_css = f' font-family: "{q(ui_family)}";' if ui_family else ''               # 메뉴·단추·목록: Pretendard(설치되어 있을 때)
    return f"""
    QWidget {{ background: {p['bg']}; color: {p['text']}; font-size: {ui_font_px}px;{ui_css} }}
    QFrame#Panel, QWidget#Panel {{ background: {p['surface']}; border: 1px solid {border}; border-radius: 12px; }}
    QFrame#Panel QWidget {{ background: transparent; }}
    QFrame#Panel QDialog, QFrame#Panel QMessageBox, QFrame#Panel QMenu, QFrame#Panel QInputDialog {{ background: {p['bg']}; }}
    QToolButton {{ background: {p['surface']}; border: 1px solid {border}; border-radius: 7px; padding: 3px 1px; min-height: 24px; }}
    QToolButton:hover {{ background: {hover}; border-color: {p['secondary']}; }}
    QToolButton#Primary {{ background: {p['primary']}; color: {sel_text}; border: none; font-weight: 600; }}
    QFrame#Panel QPushButton, QFrame#Panel QToolButton {{ background: {p['surface']}; }}
    QFrame#Panel QPushButton:hover, QFrame#Panel QToolButton:hover {{ background: {hover}; }}
    QFrame#Panel QPushButton#Primary, QFrame#Panel QToolButton#Primary {{ background: {p['primary']}; }}
    QLabel, QCheckBox, QRadioButton {{ background: transparent; }}
    QCheckBox, QRadioButton {{ spacing: 8px; }}
    QCheckBox::indicator {{ width: 18px; height: 18px; border: 1.5px solid {muted}; border-radius: 4px; background: {p['surface']}; }}
    QCheckBox::indicator:checked {{ background: {p['primary']}; border-color: {p['secondary']}; }}
    QRadioButton::indicator {{ width: 18px; height: 18px; border: 1.5px solid {muted}; border-radius: 10px; background: {p['surface']}; }}
    QRadioButton::indicator:checked {{ background: {p['primary']}; border-color: {p['secondary']}; }}
    QMessageBox, QInputDialog {{ background: {p['bg']}; }}
    QMessageBox QLabel#qt_msgbox_label {{ font-size: {ui_font_px}px; min-width: 240px; padding-left: 6px; }}
    QMessageBox QPushButton, QInputDialog QPushButton, QDialogButtonBox QPushButton {{ min-width: 84px; min-height: 34px; }}
    QMessageBox QPushButton:default, QInputDialog QPushButton:default, QDialogButtonBox QPushButton:default {{ background: {p['primary']}; color: {sel_text}; border: none; font-weight: 600; }}
    QLabel#LogoTile {{ background: {p['primary']}; border-radius: 16px; }}
    QLabel#Title {{ font-size: 26px; font-weight: 600; }}
    QLabel#Heading {{ font-size: 18px; font-weight: 600; }}
    QLabel#WorkTitle {{ font-size: 26px; font-weight: 600;{title_css} }}
    QLabel#DetailTitle {{ font-size: 32px; font-weight: 600;{title_css} }}
    QLabel#DetailPill {{ background: transparent; border: 1px solid {border}; border-radius: 14px; padding: 3px 12px; font-size: 13px; }}
    QLabel#DetailPill[primary="true"] {{ background: {msel}; color: {msel_t}; border-color: {msel}; }}
    QLabel#FieldName {{ font-size: 14px; font-weight: 500; color: {muted}; }}
    QLabel#Muted {{ color: {muted}; font-size: 13px; }}
    QLabel#Badge {{ background: {p['secondary']}; color: {d['badge_text']}; border-radius: 7px; padding: 2px 8px; font-size: 13px; }}
    QToolButton#Menu {{ background: transparent; border: none; border-radius: 8px; padding: 0 12px; min-height: 0; text-align: left; font-size: 16px; font-weight: 500; }}
    QToolButton#Mini {{ background: transparent; border: none; border-radius: 7px; padding: 4px 5px; }}
    QToolButton#Mini:hover {{ background: {hover}; }}
    QToolButton#Mini:checked {{ background: {p['primary']}; color: {sel_text}; }}
    QToolButton#Menu:hover {{ background: {hover}; }}
    QToolButton#Menu:checked {{ background: {msel}; color: {msel_t}; font-weight: 500; }}
    QPushButton {{ background: {p['surface']}; border: 1px solid {border}; border-radius: 7px; padding: 0 16px; min-height: 34px; }}
    QPushButton:hover {{ background: {hover}; border-color: {p['secondary']}; }}
    QPushButton#Primary {{ background: {p['primary']}; color: {sel_text}; border: none; min-height: 40px; font-size: 15px; font-weight: 500; }}
    QPushButton#Chip {{ border-radius: 17px; padding: 6px 16px; }}
    QPushButton#Chip:checked, QFrame#Panel QPushButton#Chip:checked {{ background: {p['primary']}; color: {sel_text}; border: 1px solid {p['secondary']}; font-weight: 600; }}
    QPushButton#Danger {{ color: {d['danger']}; }}
    QPushButton:disabled {{ color: {muted}; }}
    QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QListWidget, QTreeWidget, QTableWidget {{
        background: {p['surface']}; border: 1px solid {border}; border-radius: 7px; padding: 5px; selection-background-color: {p['primary']}; selection-color: {sel_text}; }}
    QFrame#Panel QLineEdit, QFrame#Panel QPlainTextEdit, QFrame#Panel QTextEdit, QFrame#Panel QComboBox, QFrame#Panel QSpinBox, QFrame#Panel QListWidget, QFrame#Panel QTreeWidget, QFrame#Panel QTableWidget {{ background: {p['bg']}; }}
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit, QTimeEdit {{ min-height: 34px; padding: 0 12px; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QDateTimeEdit:focus, QTimeEdit:focus {{ border: 2px solid {msel}; padding: 0 11px; min-height: 32px; }}
    QComboBox {{ padding: 0 4px 0 12px; }}
    QComboBox:focus {{ padding: 0 3px 0 11px; }}
    QComboBox::drop-down {{ border: none; width: 20px; background: transparent; }}
    QComboBox::down-arrow {{ image: url({arrow}); width: 14px; height: 14px; }}
    QComboBox {{ combobox-popup: 0; }}
    QComboBox QAbstractItemView, QFrame#Panel QComboBox QAbstractItemView {{ background: {p['surface']}; border: 1px solid {border}; outline: 0; selection-background-color: {p['primary']}; selection-color: {sel_text}; }}
    QComboBox QAbstractItemView::item, QFrame#Panel QComboBox QAbstractItemView::item {{ min-height: 24px; padding: 3px 8px; background: {p['surface']}; }}
    QComboBox QAbstractItemView::item:selected, QFrame#Panel QComboBox QAbstractItemView::item:selected {{ background: {p['primary']}; color: {sel_text}; }}
    QToolButton[popupMode="2"] {{ padding: 3px 16px 3px 4px; }}
    QToolButton[popupMode="1"] {{ padding: 3px 18px 3px 4px; }}
    QToolButton::menu-indicator {{ image: url({arrow}); width: 9px; height: 9px; subcontrol-origin: padding; subcontrol-position: right center; right: 5px; }}
    QToolButton::menu-button {{ border: none; width: 16px; background: transparent; }}
    QToolButton::menu-arrow {{ image: url({arrow}); width: 9px; height: 9px; }}
    QSplitter::handle:horizontal {{ width: 10px; background: transparent; }}
    QSplitter::handle:vertical {{ height: 10px; background: transparent; }}
    QTabBar::scroller {{ width: 44px; }}
    QTabBar QToolButton, QFrame#Panel QTabBar QToolButton {{ background: transparent; border: none; border-radius: 6px; padding: 0; margin: 4px 1px; min-width: 18px; }}
    QTabBar QToolButton:hover, QFrame#Panel QTabBar QToolButton:hover {{ background: {hover}; }}
    QTabBar QToolButton::left-arrow {{ image: url({arrow_l}); width: 10px; height: 10px; }}
    QTabBar QToolButton::right-arrow {{ image: url({arrow_r}); width: 10px; height: 10px; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {border}; border-radius: 4px; min-height: 32px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {border}; border-radius: 4px; min-width: 32px; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
    QListWidget#CatTabs {{ background: transparent; border: none; }}
    QListWidget#CatTabs::item {{ background: {p['surface']}; border: 1px solid {border}; border-radius: 9px; padding: 4px 10px; }}
    QListWidget#CatTabs::item:selected {{ background: {p['primary']}; color: {sel_text}; font-weight: 600; border-color: {p['secondary']}; }}
    QListWidget::item, QTreeWidget::item {{ padding: 6px; border-radius: 6px; }}
    QToolButton#FoldHead {{ background: transparent; border: none; border-bottom: 1px solid {border}; border-radius: 0px; padding: 6px 4px; font-size: 15px; font-weight: 500; text-align: left; }}
    QToolButton#FoldHead:hover {{ color: {p['text']}; background: {hover}; }}
    QPushButton#IconBtn {{ padding: 0px; min-height: 0px; min-width: 0px; }}
    QListWidget::item:selected, QTreeWidget::item:selected {{ background: {hover}; color: {p['text']}; }}
    QTabWidget::pane {{ border: 1px solid {border}; border-radius: 8px; background: {p['surface']}; top: -2px; }}
    QTabBar::tab {{ background: transparent; padding: 0 16px; min-height: 42px; font-size: 15px; font-weight: 500; border-bottom: 2px solid transparent; }}
    QTabBar::tab:selected {{ border-bottom: 2px solid {msel}; font-weight: 500; }}
    QSpinBox::up-button, QDoubleSpinBox::up-button, QDateEdit::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 22px; border: none; border-left: 1px solid {border}; border-top-right-radius: 7px; background: transparent; }}
    QSpinBox::down-button, QDoubleSpinBox::down-button, QDateEdit::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; width: 22px; border: none; border-left: 1px solid {border}; border-bottom-right-radius: 7px; background: transparent; }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover, QDateEdit::up-button:hover, QDateEdit::down-button:hover {{ background: {hover}; }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QDateEdit::up-arrow {{ image: url({arrow_u}); width: 8px; height: 8px; }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QDateEdit::down-arrow {{ image: url({arrow}); width: 8px; height: 8px; }}
    QStatusBar {{ background: {p['surface']}; border-top: 1px solid {border}; }}
    QProgressBar#StatusProg {{ background: {p['bg']}; border: 1px solid {border}; border-radius: 8px; text-align: center; font-size: 12px; }}
    QProgressBar#StatusProg::chunk {{ background: {p['primary']}; border-radius: 7px; }}
    QStatusBar QLabel {{ padding: 0 10px; font-size: 13px; }}
    QStatusBar QToolButton {{ padding: 2px 10px; font-size: 13px; border-radius: 7px; }}
    QStatusBar QToolButton:checked {{ background: {p['primary']}; color: {sel_text}; border-color: {p['primary']}; }}
    QSplitter::handle {{ background: {p['bg']}; width: 6px; }}
    QScrollArea {{ border: none; }}
    QHeaderView::section {{ background: {p['bg']}; border: none; padding: 6px; font-size: 14px; font-weight: 500; }}
    QMenu {{ background: {p['surface']}; border: 1px solid {border}; }}
    QMenu::item:selected {{ background: {hover}; }}
    """


# ---------------- assets ----------------
_manifest = None


def manifest():
    global _manifest
    if _manifest is None:
        _manifest = {}
        with open(ASSETS / 'asset_manifest.csv', encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                _manifest[r['asset_id']] = r
    return _manifest


def _local(path):
    # manifest paths are relative to the handoff root ("04_실사용에셋/..."); assets/ mirrors that folder
    if not path: return None
    rel = path.split('04_실사용에셋/', 1)[-1]
    p = (ASSETS / rel).resolve()
    if ASSETS.resolve() not in p.parents: return None  # never leave the bundled assets folder
    return p if p.is_file() else None


def asset_path(asset_id, mode='light'):
    r = manifest().get(asset_id)
    if not r: return None
    if mode == 'dark' and r.get('dark_png'):
        p = _local(r['dark_png'])
        if p: return p
    return _local(r['path'])


def icon_file(name, mode='light'):
    p = ASSETS / 'icons' / (f'icon_{name}_dark.png' if mode == 'dark' else f'icon_{name}.png')
    return p if p.is_file() else None


MENUS = [  # 12-6: 공통 메뉴 13종 (순서 = 기본 순서). UI 개정: 시안 9종 먼저, 나머지 4종은 그 아래
    ('home', '작품 관리', 'menu_home'),
    ('write', '대본 집필', 'menu_write'),
    ('episodes', '회차·씬 관리', 'menu_episodes'),
    ('characters', '등장인물', 'menu_person'),
    ('relations', '관계도', 'menu_network'),
    ('names', '이름 모음집', 'menu_book'),
    ('planning', '작품 기획', 'menu_plan'),
    ('backup', '백업·동기화', 'menu_sync'),
    ('timeline', '타임라인', 'menu_timeline'),
    ('notes', '메모·할 일', 'menu_note'),
    ('records', '집필 기록', 'menu_chart'),
    ('export', '내보내기', 'menu_export'),
    ('settings', '환경설정', 'menu_settings'),
]
