"""Per-device display settings (12-2, 12-6: 기기별 저장). Never synced, never contains
manuscript text. Stored beside the portable program in `user_settings/device.json`
(무설치 폴더형). For tests the folder can be overridden with DRAMA_STUDIO_SETTINGS_DIR."""
import json, os, sys, tempfile
import workpos
from pathlib import Path

DEFAULTS = {
    'theme': 'butter_olive', 'mode': 'light', 'data_folder': '',
    'menu_order': [], 'menu_hidden': [], 'menu_collapsed': False,
    'show_detail': True, 'show_reference': True, 'panel_page_default': True, 'panel_by_page': {}, 'panel_widths': {}, 'fold_state': {}, 'panel_auto_fold': True, 'last_menu': 'home',
    'last_work': '', 'editor_font_pt': 13, 'ui_font_family': '', 'title_font_family': '', 'editor_font_family': '', 'editor_letter_spacing': 100, 'editor_zoom': 100, 'ui_font_px': 14, 'home_view': 'bookshelf', 'home_v2': False,
    'episode_view': 'cards', 'scene_view': 'story', 'card_size': 'medium', 'sections_detail': True,
    'planning_view': 'mixed', 'material_view': 'cards', 'material_sort': 'manual', 'material_sort_desc': False, 'planning_ref': True, 'planning_last': '',
    'records_view': 'mixed', 'records_unit': 'chars', 'records_stamp': True, 'records_hidden': [], 'records_order': [], 'records_range': 30,
    'home_hidden': ['last', 'recent', 'today', 'memo', 'todo'], 'home_card_order': [], 'char_trash_days': 30, 'char_view_empty': False, 'char_summary_fields': [], 'char_pinned_fields': [], 'relmap_bg_mode': 'theme', 'relmap_minimap': False, 'relmap_toolbar': True, 'relmap_view': {}, 'theme_strong': True, 'editor_auto_format': True, 'editor_colon_speaker': True, 'editor_block_style': {}, 'sync_enabled': False, 'sync_port': 47820, 'sync_label_kind': 'desktop', 'sync_last': 0, 'relmap_snap': False, 'relmap_grid': 20, 'hide_titles': False, 'names_view': 'dict', 'names_cols': [], 'names_sort': 'name', 'names_sort_desc': False, 'names_colors': {}, 'work_state_colors': {}, 'names_hide_empty': False, 'names_panel': True, 'relmap_node_fields': ['role'], 'relmap_node_name': 'name', 'work_tabs': [], 'work_tabs_limit': 5, 'work_tabs_restore': 'ask', 'trash_days': 30, 'trash_auto_delete': False, 'backup_view': 'dashboard',
    'home_sort': 'worked', 'home_sort_desc': True, 'home_fav_first': False, 'home_scopes': [], 'search_exact': False,
    'search_recent_on': False, 'search_remember': False, 'work_order': [],
    'char_thumb_size': 'medium', 'char_image_ratio': '3:4',
    'toast_seconds': 5, 'sound_mute': False, 'sound_categories': {}, 'focus_hide_notices': True, 'shortcuts': {},
    'autocomplete': True, 'open_last_work': True, 'settings_last': 1,
    'char_view': 'all', 'char_recent': {}, 'char_last': {}, 'char_tab': 0, 'char_required': [], 'char_archived_autocomplete': False,
    'char_display': 'card', 'char_group': 'role', 'char_group_collapsed': [], 'role_colors': {}, 'char_table_cols': [],
    'open_target': 'last', 'work_pos': {}, 'work_open_target': {}, 'window_geom': [],
    'board_hide_empty': True, 'board_show_progress': True, 'board_sort': 'worked', 'board_hidden_states': [],
    'home_size': 'medium', 'home_fields': ['type', 'genre', 'status', 'modified'], 'shelf_fields': [], 'home_field_order': [], 'home_recent_count': 6, 'deadline_alert_days': 7, 'home_recent_hidden': {}, 'recent_opened': {},
    'editor_view': 'script', 'editor_scope': 'episode', 'editor_kind_tint': True, 'editor_line_highlight': False, 'editor_line_numbers': False,
    'editor_line_spacing': 100, 'editor_toolbar': True, 'editor_revmarks': True,
    'char_search_scope': 'name', 'char_search_exact': False, 'char_sort': 'default', 'char_sort_desc': False,
}
_HOME_FIELDS = ('type', 'genre', 'status', 'modified', 'subgenres', 'episodes', 'chars', 'created', 'author', 'tags', 'target_date', 'characters', 'favorite', 'intro', 'current')
_CHOICES = {'material_sort': ('manual', 'title', 'modified', 'created'), 'names_view': ('dict', 'card', 'table'), 'names_sort': ('name', 'work', 'role_major', 'created', 'modified', 'first_used'), 'char_display': ('card', 'list', 'table'), 'char_group': ('role', 'none'),
            'open_target': ('last', 'write', 'episodes', 'characters', 'planning', 'home', 'ask'), 'board_sort': ('worked', 'title', 'progress'),
            'home_view': ('bookshelf', 'shelf', 'gallery', 'list'), 'home_size': ('small', 'medium', 'large'), 'home_recent_count': (3, 6, 9, 12), 'deadline_alert_days': (0, 3, 7, 14),
            'char_trash_days': (7, 30, 60, 90, 180, 0), 'work_tabs_limit': (1, 3, 5, 10), 'relmap_node_name': ('name', 'display', 'short'), 'sync_label_kind': ('desktop', 'laptop'), 'relmap_grid': (10, 20, 40), 'work_tabs_restore': ('ask', 'always', 'never'), 'relmap_bg_mode': ('theme', 'light', 'dark'), 'editor_view': ('script', 'doc', 'cards'), 'editor_scope': ('scene', 'episode', 'all'), 'editor_line_spacing': (100, 130, 160, 200),
            'char_search_scope': ('name', 'all'), 'char_sort': ('default', 'name', 'display', 'role', 'age', 'lines', 'scenes', 'first', 'last', 'fill')}
_GROUP_KEYS = ('주연', '조연', '악역', '단역', '특수', '미정·기타', '임시')
ALLOWED_TYPES = {k: type(v) for k, v in DEFAULTS.items()}
_HEX = set('0123456789abcdef')


def _is_id(x):
    """작품·인물 ID(32자리 16진수)만 기기 설정에 남긴다 — 이름 같은 글자는 넣지 않는다."""
    return isinstance(x, str) and len(x) == 32 and set(x) <= _HEX


def settings_dir():
    env = os.environ.get('DRAMA_STUDIO_SETTINGS_DIR')
    if env: return Path(env)
    base = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
    return base / 'user_settings'


class DeviceSettings:
    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else settings_dir()
        self.path = self.folder / 'device.json'
        self.values = {k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
        self.load_error = False
        try:
            if self.path.is_file() and not self.path.is_symlink():
                data = json.loads(self.path.read_text(encoding='utf-8'))
                for k, v in data.items():
                    if k in DEFAULTS and isinstance(v, ALLOWED_TYPES[k]) and not (isinstance(v, int) and isinstance(v, bool) != isinstance(DEFAULTS[k], bool)):
                        if k == 'shortcuts': v = {a: q for a, q in v.items() if isinstance(a, str) and isinstance(q, str) and len(q) < 40}
                        if k == 'sound_categories': v = {a: b for a, b in v.items() if isinstance(a, str) and isinstance(b, bool)}
                        if k == 'char_recent': v = {a: [c for c in b if _is_id(c)][:10] for a, b in v.items() if _is_id(a) and isinstance(b, list)}
                        if k == 'char_last': v = {a: b for a, b in v.items() if _is_id(a) and _is_id(b)}
                        if k == 'char_required': v = [x for x in v if isinstance(x, str) and len(x) < 40]
                        if k in _CHOICES and v not in _CHOICES[k]: continue
                        if k == 'char_group_collapsed': v = [x for x in v if x in _GROUP_KEYS]
                        if k == 'role_colors': v = {a: b for a, b in v.items() if a in _GROUP_KEYS and isinstance(b, str) and len(b) == 7 and b[0] == '#' and all(c in '0123456789abcdefABCDEF' for c in b[1:])}
                        if k == 'char_table_cols': v = [x for x in v if isinstance(x, str) and len(x) < 20 and (':' in x or x in ('name', 'role', 'lines', 'scenes', 'favorite', 'temporary'))][:20]
                        if k == 'names_cols':
                            import nameview; v = nameview.clean_cols(v) if v else []
                        if k == 'names_colors':
                            from namebook import STATE_COLORS as _SC
                            v = {a: b.upper() for a, b in v.items() if a in _SC and isinstance(b, str) and len(b) == 7 and b[0] == '#' and all(c in '0123456789abcdefABCDEF' for c in b[1:])}
                        if k == 'work_state_colors':
                            from works import STATES as _WS
                            v = {a: b.upper() for a, b in v.items() if a in _WS and isinstance(b, str) and len(b) == 7 and b[0] == '#' and all(c in '0123456789abcdefABCDEF' for c in b[1:])}
                        if k == 'panel_by_page':
                            v = {a: {x: bool(y) for x, y in b.items() if x in ('detail', 'reference') and isinstance(y, bool)} for a, b in v.items() if isinstance(a, str) and len(a) < 20 and isinstance(b, dict)}
                        if k == 'panel_widths':
                            v = {a: {x: y for x, y in b.items() if x in ('detail', 'reference') and isinstance(y, int) and not isinstance(y, bool) and 120 <= y <= 1200} for a, b in v.items() if isinstance(a, str) and len(a) < 20 and isinstance(b, dict)}
                            v = {a: b for a, b in v.items() if b}
                        if k == 'fold_state':        # 접기·펼치기 상태: 고정 키 이름 → 참/거짓 또는 펼친 칸 번호 목록
                            v = {a: (b if isinstance(b, bool) else [x for x in b if isinstance(x, int) and not isinstance(x, bool) and 0 <= x < 30][:30])
                                 for a, b in v.items() if isinstance(a, str) and len(a) < 30 and a.replace('_', '').isalnum() and a.isascii() and isinstance(b, (bool, list))}
                        if k == 'work_pos': v = workpos.clean_positions(v)
                        if k == 'work_open_target': v = workpos.clean_targets(v)
                        if k == 'window_geom': v = workpos.clean_geom(v)
                        if k in ('char_summary_fields', 'char_pinned_fields'):
                            from characters import KEYS as _K; v = [x for x in dict.fromkeys(v) if x in _K][:20]
                        if k == 'relmap_view':
                            import math
                            v = {a: [float(x) for x in b] for a, b in v.items() if _is_id(a) and isinstance(b, list) and len(b) == 3
                                 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in b) and 0.02 <= b[2] <= 50}
                        if k == 'sync_port' and not 1024 <= v <= 65535: continue
                        if k == 'sync_last' and v < 0: continue
                        if k == 'editor_block_style':
                            import block_style; v = block_style.changed(v)
                        if k == 'relmap_node_fields':
                            import relmap; v = relmap.clean_node_fields(v)
                        if k == 'work_tabs':
                            import worktabs; v = worktabs.clean(v)
                        if k == 'home_card_order':
                            import dashboard; v = dashboard.clean_order(v)
                        if k in ('ui_font_family', 'title_font_family', 'editor_font_family'):     # 12-3: 글꼴 이름만(작품 글자 없음)
                            import fontprefs; v = fontprefs.clean_name(v)
                        if k == 'editor_letter_spacing':
                            import fontprefs
                            if v not in fontprefs.LETTER_SPACING: continue
                        if k == 'home_hidden': v = [x for x in v if isinstance(x, str) and len(x) < 20]
                        if k in ('home_fields', 'shelf_fields'): v = [x for x in _HOME_FIELDS if x in v]
                        if k == 'home_field_order': v = [x for i, x in enumerate(v) if x in _HOME_FIELDS and x not in v[:i]]
                        if k in ('home_recent_hidden', 'recent_opened'): v = {a: b for a, b in v.items() if _is_id(a) and isinstance(b, str) and len(b) < 40}
                        if k == 'board_hidden_states':
                            from works import STATES
                            v = [x for x in v if x in STATES]
                        self.values[k] = v
        except Exception:
            # 12-15 (30): 저장 실패 시 정상 설정 보호 — broken file is left untouched, defaults used.
            self.load_error = True

    def get(self, k): return self.values[k]

    def set(self, k, v):
        if k not in DEFAULTS or not isinstance(v, ALLOWED_TYPES[k]) or (isinstance(v, bool) != isinstance(DEFAULTS[k], bool)): raise ValueError('invalid setting')
        self.values[k] = v

    def save(self):
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.folder, prefix='.device-')
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(self.values, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
            return True
        except OSError:
            return False  # read-only program folder: keep settings in memory only

    # 2-8 다른 PC로 화면 설정 옮기기: 작품·인물·관계도 ID, 창 위치, 데이터 폴더, 동기화·기기 정보는 옮기지 않는다.
    NOT_PORTABLE = {'data_folder', 'last_work', 'work_order', 'char_recent', 'char_last', 'work_pos', 'work_open_target', 'window_geom', 'home_recent_hidden',
                    'recent_opened', 'relmap_view', 'work_tabs', 'planning_last', 'settings_last', 'sync_enabled', 'sync_port', 'sync_label_kind', 'sync_last'}
    PORTABLE_FORMAT = 'drama-studio-settings'

    def export_portable(self):
        vals = {k: v for k, v in self.values.items() if k not in self.NOT_PORTABLE}
        return json.dumps({'format': self.PORTABLE_FORMAT, 'version': 1, 'values': vals}, ensure_ascii=False, indent=1).encode('utf-8')

    def inspect_portable(self, raw):
        """가져오기 전 검사: 형식 확인 후 이 프로그램의 기기 설정 검사(load)를 그대로 거친 값만 남긴다. 반환 (값, 바뀌는 키 목록)."""
        if not isinstance(raw, (bytes, bytearray)) or len(raw) > 1_000_000: raise ValueError('설정 파일이 너무 큽니다.')
        try: data = json.loads(bytes(raw).decode('utf-8'))
        except Exception: raise ValueError('설정 파일을 읽을 수 없습니다.')
        if not isinstance(data, dict) or data.get('format') != self.PORTABLE_FORMAT or data.get('version') != 1 or not isinstance(data.get('values'), dict):
            raise ValueError('드라마 집필실 화면 설정 파일이 아닙니다.')
        vals = {k: v for k, v in data['values'].items() if k in DEFAULTS and k not in self.NOT_PORTABLE}
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / 'device.json').write_text(json.dumps(vals, ensure_ascii=False), encoding='utf-8')
            clean = DeviceSettings(td)
        out = {k: clean.values[k] for k in vals if k in clean.values and clean.values[k] == vals[k]}   # 검사에서 걸러진 값은 버림
        return out, sorted(k for k, v in out.items() if self.values.get(k) != v)

    def apply_portable(self, vals):
        """현재 설정을 device.before-import.json으로 남긴 뒤 반영한다(되돌릴 수 있게)."""
        try:
            if self.path.is_file(): self.folder.joinpath('device.before-import.json').write_bytes(self.path.read_bytes())
        except OSError: pass
        for k, v in vals.items():
            if k in DEFAULTS and k not in self.NOT_PORTABLE: self.values[k] = v
        return self.save()

    def reset_keys(self, keys):
        """분류별 초기화 (12-15 (27)). 기기 화면 설정만 되돌린다 — 작품·원고·인물·설정 자료·백업은 건드리지 않는다."""
        for k in keys:
            if k in DEFAULTS and k != 'data_folder':
                v = DEFAULTS[k]; self.values[k] = list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v

    def reset_display(self):
        """12-15 (27,28): 설정 초기화는 창작 데이터와 무관. data_folder is kept."""
        keep = self.values['data_folder']
        self.values = {k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}; self.values['data_folder'] = keep
