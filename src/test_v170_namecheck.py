"""v1.70 이름과 중복(3-3): 정확한 중복(공백·대소문자 무시, 본명·표시명·별명·약칭·영문·한자·추가 인식명)·비슷한 이름 안내,
등록 시 선택(취소·이름 바꾸기·기존 인물 휴지통 검토·동명이인), 일괄 검사(인물 안 겹침 포함), 다른 작품 검사(단역·휴지통 제외, 연결 없음). 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import namecheck


def make(r):
    id = r.create('가상 이름 작품', '웹드라마'); w = r.open(id)
    a = w.add_character('한가람', ''); b = w.add_character('서도윤', ''); c = w.add_character('Kim Hana', '')
    w.update_profile(a, {'A:표시명': '가람', 'A:별명': '한가람', 'A:역할': '주연'})
    w.update_profile(b, {'A:약칭': '도윤', 'A:역할': '조연'})
    w.add_alias(c, '하나씨', active=True); w.add_alias(c, '꺼진인식명', active=False)
    w.save(); w.close(); return id, a, b, c


class Logic(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.id, self.a, self.b, self.c = make(self.r); self.w = self.r.open(self.id)

    def tearDown(self): self.w.close()

    def test_check(self):
        R = namecheck.relation
        self.assertEqual((R('한가람', '한 가람'), R('kim hana', 'Kim Hana'), R('한가람', '한가란'), R('도윤', '서도윤'), R('김철수', '고찬순'), R('가', '나'), R('김철수', '박영희')),
                         ('exact', 'exact', 'similar', 'similar', 'similar', None, None))   # 초성 같음은 안내만
        w = self.w
        hit = lambda n, **k: [(h['cid'], h['field'], h['kind']) for h in namecheck.check(w, n, **k)]
        self.assertEqual(hit('한 가람'), [(self.a, '본명', 'exact')])
        self.assertEqual(hit('도윤'), [(self.b, '약칭', 'exact')])                                              # 본명 말고 약칭도
        self.assertEqual(hit('하나씨'), [(self.c, '추가 인식명', 'exact')]); self.assertEqual(hit('꺼진인식명'), [])   # 인식 꺼진 이름은 제외
        self.assertEqual(hit('한가란'), [(self.a, '본명', 'similar')])
        self.assertEqual(hit('한가람', exclude=self.a), [])
        w.trash_character(self.b, confirmed=True); self.assertEqual(hit('도윤'), [])                           # 휴지통 제외(기본)
        self.assertEqual(hit('도윤', include_trash=True)[0][0], self.b)

    def test_scan_internal_other(self):
        w = self.w
        self.assertEqual(namecheck.internal(w, self.a), [('본명', '별명', '한가람')])
        d = w.add_character('가람', '', allow_duplicate=True)
        groups, inside = namecheck.scan(w)
        g = [x for x in groups if x['value'] == '가람'][0]; self.assertEqual({m[0] for m in g['members']}, {self.a, d})
        self.assertEqual([x[0] for x in inside], [self.a])
        groups, _ = namecheck.scan(w, include_similar=True); self.assertTrue(any(x['kind'] == 'similar' for x in groups))
        w.save()
        # 다른 작품: 본명·표시명만, 단역 제외, 휴지통 작품 제외
        o = self.r.create('가상 다른 작품', '웹드라마'); ow = self.r.open(o)
        x = ow.add_character('한가람', ''); y = ow.add_character('엑스트라', ''); ow.update_profile(y, {'A:역할': '단역', 'A:표시명': '서도윤'})
        ow.save(); ow.close()
        hits, bad = namecheck.other_works(self.r, '한가람', self.id); self.assertEqual(([(h['title'], h['field']) for h in hits], bad), ([('가상 다른 작품', '본명')], 0))
        self.assertEqual(namecheck.other_works(self.r, '서도윤', self.id)[0], [])                              # 단역 제외
        self.assertEqual(namecheck.other_works(self.r, '한가람', o)[0][0]['title'], '가상 이름 작품')
        ow = self.r.open(o); before = [c['id'] for c in ow.characters()]; ow.close()
        self.assertEqual(set(before), {x, y})                                                                    # 다른 작품은 읽기만

    def test_no_network(self):
        for f in ('namecheck.py', 'ui_namecheck.py'):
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
        import app_main, ui_namecheck
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog, QMessageBox, QInputDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, a, b, c = make(r)
        st = DeviceSettings(); st.set('data_folder', d)
        saved = (ui_namecheck.DuplicateNameDialog.exec, QInputDialog.getText, QMessageBox.question, ui_namecheck.NameScanDialog.exec)
        plan = []; asked = []
        def ex(dlg):
            key, val = plan.pop(0); dlg.pick(key, val)
            if key == 'cancel' and not os.path.exists(os.path.join(out, 'name_duplicate.png')):
                dlg.resize(460, 380); dlg.grab().save(os.path.join(out, 'name_duplicate.png'))
            dlg._ok(); return QDialog.Accepted
        try:
            ui_namecheck.DuplicateNameDialog.exec = ex
            QMessageBox.question = staticmethod(lambda *x, **k: asked.append(x[2]) or QMessageBox.Yes)
            mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
            mw.open_work(id); mw.go('characters'); cp = mw.characters; w = mw.work
            count = lambda: len(w.characters())
            QInputDialog.getText = staticmethod(lambda *x, **k: ('도윤', True))
            plan[:] = [('cancel', None)]; cp.add(); self.assertEqual(count(), 3)                                   # 약칭과 겹침 → 취소
            plan[:] = [('rename', '도윤'), ('rename', '가상 새 이름')]; cp.add()                                   # 바꾼 이름도 다시 검사
            self.assertEqual(count(), 4); self.assertTrue(any(x['name'] == '가상 새 이름' for x in w.characters()))
            plan[:] = [('allow', None)]; cp.add(); self.assertEqual(sum(1 for x in w.characters() if x['name'] == '도윤'), 1)   # 동명이인(별도 ID)
            self.assertEqual(count(), 5)
            QInputDialog.getText = staticmethod(lambda *x, **k: ('한가람', True))
            plan[:] = [('trash', None)]; cp.add()                                                                 # 기존 인물 휴지통 검토 후 등록
            self.assertTrue(any('대사' in q and '관계선' in q for q in asked))
            self.assertIn(a, [x['id'] for x in w.characters(include_deleted=True) if x['deleted']])
            self.assertEqual(sum(1 for x in w.characters() if x['name'] == '한가람'), 1)
            # 일괄 검사 창
            def sx(dlg):
                dlg.other.setChecked(True); self.assertIn('같은 이름 묶음', dlg.summary.text())
                dlg.resize(640, 480); dlg.grab().save(os.path.join(out, 'name_scan.png')); return QDialog.Accepted
            ui_namecheck.NameScanDialog.exec = sx; cp.name_scan()
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            ui_namecheck.DuplicateNameDialog.exec, QInputDialog.getText, QMessageBox.question, ui_namecheck.NameScanDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
