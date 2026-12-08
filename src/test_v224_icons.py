"""v2.0 2차: 승인 SVG 선 아이콘 50종과 승인 이미지 에셋(표지·배경 조각·로고·빈 화면) 반입 확인."""
import os, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path

V2 = Path(__file__).resolve().parent / 'assets' / 'v2'


class Icons(unittest.TestCase):
    def test_all_svg_render_and_tint(self):
        import app_main, ui_icons
        app = app_main.make_app(['x'])
        self.assertTrue(ui_icons.available())
        names = ui_icons.names(); self.assertEqual(len(names), 50)
        for n in names:
            pm = ui_icons.pixmap(n, '#3C3B30', 24); self.assertIsNotNone(pm, n); self.assertEqual((pm.width(), pm.height()), (24, 24))
        img = ui_icons.pixmap('menu_writing', '#FF0000', 48).toImage()
        reds = [img.pixelColor(x, y) for x in range(48) for y in range(48) if img.pixelColor(x, y).alpha() > 200]
        self.assertTrue(reds); self.assertTrue(all(c.red() > 200 and c.green() < 60 for c in reds))     # 색이 테마색으로 바뀜(원본 검정 아님)
        self.assertIsNone(ui_icons.pixmap('없는_아이콘', '#000000')); self.assertIsNone(ui_icons.pixmap('menu_writing', 'red'))

    def test_assets_present(self):
        want = {'cover': [f'cover_{i}{s}.png' for i in (1, 2, 3, 4) for s in ('', '_dark')] + ['cover_placeholder.png', 'cover_placeholder_dark.png'],
                'deco': ['shelf_board.png', 'shelf_board_dark.png', 'deco_window.png', 'deco_window_dark.png', 'deco_lamp.png', 'deco_lamp_dark.png',
                         'deco_plant_left.png', 'deco_plant_left_dark.png', 'deco_plant_right.png', 'deco_plant_right_dark.png'],
                'logo': ['app_logo.png', 'app_logo_dark.png', 'app_logo_small.png', 'app_logo_small_dark.png'],
                'empty': [f'empty_{k}{s}.png' for k in ('works', 'episodes', 'characters', 'search') for s in ('', '_dark')]}
        for d, files in want.items():
            for f in files: self.assertTrue((V2 / d / f).is_file(), f'{d}/{f}')


if __name__ == '__main__':
    unittest.main()
