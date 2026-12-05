"""v1.99 글꼴·작품 목록 표시(12-3, 12-5): 화면·제목·편집기 글꼴은 설치된 글꼴만, 없으면 기본 후보로.
편집기 자간(표시 전용), 기기 설정 검사, 홈 표시 항목(등장인물 수·즐겨찾기·작품 소개). 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import fontprefs as fp


class Data(unittest.TestCase):
    def test_pick(self):
        fams = {'Malgun Gothic', 'MaruBuri', 'Nanum Myeongjo'}
        self.assertEqual(fp.pick('', fp.UI_DEFAULTS, fams), ('Malgun Gothic', False))
        self.assertEqual(fp.pick('Nanum Myeongjo', fp.UI_DEFAULTS, fams), ('Nanum Myeongjo', False))
        self.assertEqual(fp.pick('없는 글꼴', fp.UI_DEFAULTS, fams), ('Malgun Gothic', True))     # 다른 PC에서 옮긴 설정
        self.assertEqual(fp.pick('', fp.TITLE_DEFAULTS, fams)[0], 'MaruBuri')
        self.assertEqual(fp.pick('', fp.TITLE_DEFAULTS, {'Malgun Gothic'})[0], '')                # 마루부리 없으면 화면 글꼴 그대로
        self.assertEqual(fp.pick('', (), fams)[0], '')
        self.assertEqual(fp.clean_name('a' * 65), ''); self.assertEqual(fp.clean_name('x\ny'), ''); self.assertEqual(fp.clean_name(3), '')
        self.assertEqual(fp.spacing({'editor_letter_spacing': 105}), 105); self.assertEqual(fp.spacing({'editor_letter_spacing': 101}), 100)

    def test_stylesheet(self):
        from ui_theme import palette, stylesheet
        p = palette()
        css = stylesheet(p, 14, False, 'MaruBuri', 'Pretendard')
        self.assertIn('font-family: "MaruBuri"', css); self.assertIn('font-family: "Pretendard"', css)
        self.assertNotIn('font-family', stylesheet(p))                                             # 없으면 넣지 않음
        self.assertNotIn('"x"y"', stylesheet(p, 14, False, 'x"y'))                                 # 따옴표 제거

    def test_device_settings(self):
        from device_settings import DeviceSettings
        d = tempfile.mkdtemp()
        Path(d, 'device.json').write_text(json.dumps({'ui_font_family': 'Pretendard', 'title_font_family': 'a' * 100, 'editor_font_family': 'Nanum Myeongjo',
                                                       'editor_letter_spacing': 999, 'home_fields': ['intro', 'characters', 'bad', 'favorite']}), encoding='utf-8')
        s = DeviceSettings(d)
        self.assertEqual((s.get('ui_font_family'), s.get('title_font_family'), s.get('editor_font_family'), s.get('editor_letter_spacing')), ('Pretendard', '', 'Nanum Myeongjo', 100))
        self.assertEqual(s.get('home_fields'), ['characters', 'favorite', 'intro'])


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_settings_and_home(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtGui import QFont
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 글꼴 작품', '웹드라마'); w = r.open(wid); w.update_info({'introduction': '가상 작품 소개 글입니다'}); w.add_character('가상 하나'); w.add_character('가상 둘')
        e = w.add_episode('1회'); w.add_scene(e, 'S#1. 가상'); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.show(); app.processEvents()
        shot = os.environ.get('DRAMA_SHOT_DIR')
        try:
            fams = sorted(fp.korean_families())
            if not fams:      # Windows 화면 없는 시험(offscreen)은 글꼴 목록이 비어 있다. 실제 Windows 화면에서는 설치 글꼴이 보인다.
                mw.go('settings'); app.processEvents(); sp = mw.settings_page
                self.assertEqual((sp.ui_family.count(), sp.ed_family.count()), (1, 1)); self.assertTrue(sp.ui_family.itemText(0).startswith('기본'))
                st.set('editor_font_family', '없는 가상 글꼴'); mw.apply_editor_settings(); self.assertNotIn('font-family', mw.editor.editor.styleSheet())
            else:
                other = fams[-1]
                # 편집기 글꼴·자간: 화면 표시만
                st.set('editor_font_family', other); st.set('editor_letter_spacing', 110); mw.apply_editor_settings(); app.processEvents()
                ed = mw.editor.editor
                self.assertEqual(ed.font().letterSpacing(), 110.0); self.assertEqual(ed.font().letterSpacingType(), QFont.PercentageSpacing)
                self.assertIn(f'font-family: "{other}"', ed.styleSheet())
                st.set('editor_font_family', '없는 가상 글꼴'); mw.apply_editor_settings(); self.assertNotIn('font-family', ed.styleSheet())   # 없으면 기본
                # 화면·제목 글꼴
                st.set('title_font_family', other); mw.apply_theme(); self.assertIn(f'font-family: "{other}"', app.styleSheet())
                st.set('title_font_family', ''); st.set('ui_font_family', '')
                # 설정 화면
                mw.go('settings'); app.processEvents(); sp = mw.settings_page
                self.assertTrue(sp.ui_family.itemText(0).startswith('기본')); self.assertEqual(sp.ed_family.count(), len(fams) + 1)
                sp.ed_spacing.setCurrentIndex(sp.ed_spacing.findData(115)); self.assertEqual(st.get('editor_letter_spacing'), 115); self.assertEqual(ed.font().letterSpacing(), 115.0)
                sp.title_family.setCurrentIndex(sp.title_family.findData(other)); self.assertEqual(st.get('title_font_family'), other)
                sp.title_family.setCurrentIndex(0); self.assertEqual(st.get('title_font_family'), '')
            # 홈 표시 항목
            st.set('home_fields', ['characters', 'favorite', 'intro']); mw.go('home'); hv = mw.home.view_mode; hv.setCurrentIndex(hv.findData('gallery')); mw.home.refresh(); app.processEvents()
            text = mw.home.works.item(0).text()
            self.assertIn('인물 2명', text); self.assertIn('가상 작품 소개', text); self.assertNotIn('즐겨찾기', text)
            mw.home.set_hidden(True); self.assertNotIn('가상 작품 소개', mw.home.works.item(0).text()); mw.home.set_hidden(False)   # 숨김 모드에서는 소개도 가림
            if shot: mw.grab().save(os.path.join(shot, 'v199_home_fields.png'))
            dj = Path(os.environ['DRAMA_STUDIO_SETTINGS_DIR'], 'device.json')
            st.save(); self.assertNotIn('가상 작품 소개', dj.read_text(encoding='utf-8'))
        finally:
            mw.close()


if __name__ == '__main__':
    unittest.main()
