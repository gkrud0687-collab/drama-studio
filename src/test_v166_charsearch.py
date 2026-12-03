"""v1.66 인물 검색·필터·정렬(3-5): 검색 범위(이름/상세 프로필)·정확히·초성·여러 낱말, 필터(AND/OR·나이·이미지·대사·회차),
정렬(빈 값 아래·내림차순), 설정 기억. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import charsearch


def make(r):
    id = r.create('가상 작품', '웹드라마'); w = r.open(id)
    a = w.add_character('한가람', ''); b = w.add_character('서도윤', ''); c = w.add_character('나무리', '')
    w.update_profile(a, {'A:역할': '주연', 'A:성별': '여', 'A:나이': '27세', 'C:직업': '가상 수의사', 'J:생존 상태': '생존'})
    w.update_profile(b, {'A:역할': '조연', 'A:성별': '남', 'A:나이': '35', 'A:표시명': '도윤', 'D:성격': '느긋한 가상 성격'})
    w.update_profile(c, {'A:역할': '악역', 'J:생존 상태': '사망'})
    e1 = w.add_episode('1회'); e2 = w.add_episode('2회'); s1 = w.add_scene(e1, 'S#1'); s2 = w.add_scene(e2, 'S#2')
    w.sync_scene(s1, [{'kind': 'dialogue', 'speaker': a, 'body': '가상 대사 하나'}, {'kind': 'dialogue', 'speaker': a, 'body': '가상 대사 둘'}])
    w.sync_scene(s2, [{'kind': 'dialogue', 'speaker': b, 'body': '가상 대사 셋'}])
    w.save(); w.close(); return id, a, b, c


class Logic(unittest.TestCase):
    def test_match_filters_sort(self):
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, a, b, c = make(r); w = r.open(id)
        try:
            P = {x: w.profile(x) for x in (a, b, c)}
            self.assertEqual(charsearch.match(P[a], [], 'ㅎㄱㄹ'), ['이름'])                                   # 초성
            self.assertEqual(charsearch.match(P[a], [], '수의사'), [])                                        # 이름 범위 밖
            self.assertEqual(charsearch.match(P[a], [], '수의사', 'all'), ['직업'])                           # 상세 범위
            self.assertEqual(charsearch.match(P[b], [], '도윤 느긋', 'all'), ['이름', '표시명', '성격'])      # 여러 낱말 AND
            self.assertEqual(charsearch.match(P[b], [], '도윤 수의사', 'all'), [])
            self.assertEqual(charsearch.match(P[b], [], '도윤', exact=True), ['표시명'])                      # 정확히
            self.assertEqual(charsearch.match(P[b], [], '서도', exact=True), [])
            self.assertEqual(charsearch.match(P[c], ['가상별칭'], '가상별'), ['추가 인식명'])
            self.assertIsNone(charsearch.match(P[a], [], '  '))
            ap = charsearch.appearance(w)
            self.assertEqual((ap[a]['lines'], ap[a]['scenes'], ap[a]['first'], ap[b]['first']), (2, 1, 1, 2)); self.assertNotIn(c, ap)
            chars = {x['id']: x for x in w.characters()}; fl = w.char_flags()
            def run(**f):
                F = dict(charsearch.EMPTY_FILTERS, **f)
                return {x for x in (a, b, c) if charsearch.passes(chars[x], P[x], fl.get(x, {}), fl, False, ap.get(x), F)}
            self.assertEqual(run(), {a, b, c})
            self.assertEqual(run(roles=['주연', '악역']), {a, c})                                             # 같은 영역 OR
            self.assertEqual(run(roles=['주연', '악역'], genders=['여']), {a})                                 # 영역 사이 AND
            self.assertEqual(run(genders=['미입력']), {c}); self.assertEqual(run(alive=['사망']), {c})
            self.assertEqual(run(age_min=30), {b}); self.assertEqual(run(age_max=30), {a})                    # '27세'도 숫자로
            self.assertEqual(run(lines='no'), {c}); self.assertEqual(run(episode='2'), {b}); self.assertEqual(run(image='yes'), set())
            self.assertEqual(run(flags=['regular']), {a, b, c}); self.assertEqual(run(flags=['favorite']), set())
            items = [(charsearch.sort_key('age', chars[x], P[x], {}, ap.get(x)), chars[x]['name'], x) for x in (a, b, c)]
            self.assertEqual(charsearch.order(items, 'age', False), [a, b, c]); self.assertEqual(charsearch.order(items, 'age', True), [b, a, c])   # 빈 값 아래
            items = [(charsearch.sort_key('lines', chars[x], P[x], {}, ap.get(x)), chars[x]['name'], x) for x in (a, b, c)]
            self.assertEqual(charsearch.order(items, 'lines', True), [a, b, c])
            self.assertEqual(charsearch.sort_key('role', chars[c], P[c], {}, None), 2)
        finally: w.close()

    def test_no_network(self):
        for f in ('charsearch.py', 'ui_charsearch.py'):
            src = (Path(__file__).parent / f).read_text(encoding='utf-8')
            for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_page(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_charsearch
        from device_settings import DeviceSettings
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QDialog
        app = app_main.make_app(['x']); saved = ui_charsearch.CharFilterDialog.exec
        try:
            d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
            id, a, b, c = make(r)
            st = DeviceSettings(); st.set('data_folder', d); st.set('char_display', 'list'); st.set('char_group', 'none')
            mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
            mw.open_work(id); mw.go('characters'); cp = mw.characters
            ids = lambda: [cp.list.item(i).data(Qt.UserRole) for i in range(cp.list.count()) if cp.list.item(i).data(Qt.UserRole)]
            self.assertEqual(set(ids()), {a, b, c})
            cp.search.setText('수의사'); self.assertEqual(ids(), [])
            cp.scope.setCurrentIndex(cp.scope.findData('all')); self.assertEqual(ids(), [a]); self.assertIn('[일치: 직업]', cp.list.item(0).text())
            cp.search.setText('도윤'); cp.exact.setChecked(True); self.assertEqual(ids(), [b])
            cp.search.setText(''); cp.exact.setChecked(False)
            cp.sort.setCurrentIndex(cp.sort.findData('lines')); cp.desc.setChecked(True); self.assertEqual(ids(), [a, b, c])
            cp.sort.setCurrentIndex(cp.sort.findData('age')); cp.desc.setChecked(False); self.assertEqual(ids(), [a, b, c])
            self.assertEqual((st.get('char_search_scope'), st.get('char_sort'), st.get('char_sort_desc')), ('all', 'age', False))   # 기억
            def ex(dlg):
                dlg.boxes['roles']['주연'].setChecked(True); dlg.boxes['roles']['조연'].setChecked(True); dlg.age_min.setValue(30)
                dlg.resize(560, 520); dlg.grab().save(os.path.join(out, 'character_filter.png')); return QDialog.Accepted
            ui_charsearch.CharFilterDialog.exec = ex
            cp.edit_filters(); self.assertEqual(ids(), [b]); self.assertEqual(cp.filter_btn.text(), '필터(2)…')
            cp.set_filters(); self.assertEqual(len(ids()), 3); self.assertEqual(cp.filter_btn.text(), '필터…')
            mw.grab().save(os.path.join(out, 'characters_search_sort.png'))
            mw.flush_all(); mw.close(); st.save()
            text = (Path(sdir) / 'device.json').read_text(encoding='utf-8')
            for bad in ('가상', '수의사', '도윤', '주연'): self.assertNotIn(bad, text)                           # 검색어·필터 값은 평문 설정에 없음
        finally:
            ui_charsearch.CharFilterDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
