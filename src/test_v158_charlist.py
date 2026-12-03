"""v1.58 인물 목록 보기(3-4·12-8): 카드형·목록형·표형, 대역할 묶기·접기·임시 분리, 역할 색, 표 열. 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


class Settings(unittest.TestCase):
    def test_sanitize(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = d = tempfile.mkdtemp()
        from device_settings import DeviceSettings
        s = DeviceSettings(); self.assertEqual((s.get('char_display'), s.get('char_group')), ('card', 'role'))     # 원문: 카드형 기본·대역할 묶기 기본
        (Path(d) / 'device.json').write_text(json.dumps({'char_display': 'web', 'char_group': 'role', 'char_group_collapsed': ['주연', '가상 이름'],
                                                         'role_colors': {'주연': '#112233', '악역': 'red', '가상': '#000000'}, 'char_table_cols': ['name', 'A:나이', 'x' * 50]}), encoding='utf-8')
        s = DeviceSettings()
        self.assertEqual(s.get('char_display'), 'card'); self.assertEqual(s.get('char_group_collapsed'), ['주연'])
        self.assertEqual(s.get('role_colors'), {'주연': '#112233'}); self.assertEqual(s.get('char_table_cols'), ['name', 'A:나이'])


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class ListViews(unittest.TestCase):
    def test_views(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_charlist
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog, QListWidget
        from PySide6.QtCore import Qt
        app = app_main.make_app(['x'])
        saved = ui_charlist.RoleColorDialog.exec
        try:
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic'); r = StudioCatalog(data, 'pw-synthetic')
            wid = r.create('가상 목록 작품', '웹드라마'); w = r.open(wid)
            ids = {}
            for name, role, age, job in (('가상 가람', '주연', '29', '가상 작가'), ('가상 가온', '주연', '31', ''), ('가상 나래', '조연', '', '가상 기자'),
                                         ('가상 다솜', '악역', '40', ''), ('가상 라온', '단역', '', '')):
                c = w.add_character(name); w.update_profile(c, {'A:역할': role, 'A:나이': age, 'C:직업': job}); ids[name] = c
            w.set_char_flags([ids['가상 라온']], temporary=True)
            e = w.add_episode('1회'); s = w.add_scene(e, 'S#1')
            w.sync_scene(s, [{'kind': 'dialogue', 'body': '가상 대사', 'speaker': ids['가상 가람']}, {'kind': 'dialogue', 'body': '가상 대사 둘', 'speaker': ids['가상 가람']}])
            w.save(); w.close()
            st = DeviceSettings(); st.set('data_folder', data); st.set('last_work', wid)
            mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.go('characters'); pg = mw.characters; app.processEvents()
            heads = lambda: [pg.list.item(i).text() for i in range(pg.list.count()) if pg.list.item(i).data(Qt.UserRole + 1)]
            chars = lambda: [pg.list.item(i).data(Qt.UserRole) for i in range(pg.list.count()) if pg.list.item(i).data(Qt.UserRole)]
            # 기본: 카드형 + 대역할 묶음 (빈 묶음 숨김, 임시 분리)
            self.assertEqual(pg.list.viewMode(), QListWidget.IconMode)
            self.assertEqual([h.split('  ')[1] for h in heads()], ['주연', '조연', '악역', '임시'])
            self.assertIn('(2)', heads()[0]); self.assertEqual(len(chars()), 5); self.assertIn('인물 5명', pg.count.text())
            card = next(pg.list.item(i) for i in range(pg.list.count()) if pg.list.item(i).data(Qt.UserRole) == ids['가상 가람'])
            self.assertEqual(card.text().split('\n'), ['가상 가람', '주연 · 29 · 가상 작가'])
            # 묶음 제목은 선택되지 않음, 눌러서 접기·펼치기 (기억)
            h0 = pg.list.item(0); pg.list.setCurrentItem(card); self.assertEqual(pg.cid, ids['가상 가람'])
            pg.list.setCurrentItem(h0); self.assertEqual(pg.cid, ids['가상 가람'])
            pg._header_clicked(pg.list.item(0)); self.assertEqual(len(chars()), 3); self.assertEqual(st.get('char_group_collapsed'), ['주연'])
            self.assertIn('인물 5명', pg.count.text())
            app.processEvents(); mw.grab().save(os.path.join(out, 'characters_card_grouped.png'))
            pg._header_clicked(pg.list.item(0)); self.assertEqual(len(chars()), 5)
            # 역할 색 바꾸기 (기기 설정에는 역할 이름·색 코드만)
            def col_exec(d): d.colors['악역'] = '#123456'; return QDialog.Accepted
            ui_charlist.RoleColorDialog.exec = col_exec; pg.edit_role_colors()
            self.assertEqual(st.get('role_colors'), {'악역': '#123456'}); self.assertEqual(ui_charlist.role_color(st, '악역').name(), '#123456')
            # 목록형 · 묶지 않음
            pg.group.setCurrentIndex(pg.group.findData('none')); self.assertEqual(heads(), [])
            pg.display.setCurrentIndex(pg.display.findData('list')); self.assertEqual(pg.list.viewMode(), QListWidget.ListMode)
            self.assertTrue(pg.list.item(0).text().startswith('가상 가람   ·  주연'))
            # 표형: 정렬·열 선택·선택 연동
            pg.display.setCurrentIndex(pg.display.findData('table')); app.processEvents()
            t = pg.table; self.assertIs(pg.list_stack.currentWidget(), t); self.assertEqual(t.rowCount(), 5)
            hdr = [t.horizontalHeaderItem(c).text() for c in range(t.columnCount())]
            self.assertEqual(hdr, ['이름', '표시명', '역할', '나이', '직업', '즐겨찾기', '정식·임시'])
            pg.set_table_col('lines', True); hdr = [t.horizontalHeaderItem(c).text() for c in range(t.columnCount())]; self.assertIn('대사 수', hdr)
            li = hdr.index('대사 수'); t.sortItems(li, Qt.DescendingOrder); self.assertEqual(t.item(0, 0).data(Qt.UserRole), ids['가상 가람']); self.assertEqual(t.item(0, li).text(), '2')
            t.clearSelection(); t.selectRow(2); app.processEvents(); sel = t.item(2, 0).data(Qt.UserRole)
            self.assertEqual(pg.cid, sel); self.assertEqual(pg.selected_ids(), [sel])
            app.processEvents(); mw.grab().save(os.path.join(out, 'characters_table.png'))
            pg.set_table_col('name', False); self.assertIn('이름', [t.horizontalHeaderItem(c).text() for c in range(t.columnCount())])   # 이름 열은 항상
            # 마지막 보기 기억
            mw.flush_all(); mw.close(); st.save()
            st2 = DeviceSettings(); self.assertEqual((st2.get('char_display'), st2.get('char_group')), ('table', 'none'))
            mw2 = app_main.MainWindow(r, st2); mw2.go('characters'); self.assertEqual(mw2.characters.display.currentData(), 'table'); mw2.close()
            dev = (Path(sdir) / 'device.json').read_text(encoding='utf-8')
            for x in ('가상', '작가'): self.assertNotIn(x, dev)
        finally:
            ui_charlist.RoleColorDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
