"""v1.68 관계도 관계 정보·필터·자동 배치·잠금·이력(3-7): 관계 유형 40(대분류 6), 직접 입력 정보(상호·예정/확정·공개/실제/위장·
감정·친밀도·신뢰·시작/종료·사건·공개 시점·관련 회차), 수정 이력·복원, 보기 필터, 자동 배치 미리보기/확정/취소/되돌리기. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import relmap


def make(r):
    id = r.create('가상 관계 작품', '웹드라마'); w = r.open(id)
    cs = [w.add_character(n, '') for n in ('가상갑', '가상을', '가상병', '가상정')]
    w.update_profile(cs[0], {'A:역할': '주연'}); w.update_profile(cs[1], {'A:역할': '주연'}); w.update_profile(cs[2], {'A:역할': '악역'})
    e1 = w.add_episode('1회'); e2 = w.add_episode('2회')
    m = w.add_rel_map('가상 관계도', '전체')
    for i, c in enumerate(cs): w.add_node(m, c, 100.0 * i, 0.0)
    a = w.add_edge(m, cs[0], cs[1], rtype='연애', rsub='연인', mutual=True, intimacy=8, trust=7, episodes=[e1])
    b = w.add_edge(m, cs[0], cs[2], rtype='부정', rsub='라이벌', truth='disguise', state='planned', episodes=[e2])
    w.save(); w.close(); return id, m, cs, (a, b), (e1, e2)


class Data(unittest.TestCase):
    def test_types_info_history(self):
        self.assertEqual(sum(len(s) for _, s in relmap.REL_TYPES), 40); self.assertEqual(len(relmap.REL_MAJORS), 6)
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, m, cs, (a, b), (e1, e2) = make(r); w = r.open(id)
        try:
            ed = {e['id']: e for e in w.edges(m)}
            self.assertEqual((ed[a]['rtype'], ed[a]['rsub'], ed[a]['mutual'], ed[a]['intimacy'], ed[a]['episodes']), ('연애', '연인', True, 8, [e1]))
            self.assertIsNone(ed[b]['trust'])                                                            # 미입력은 비워 둠(추론 없음)
            for bad in ({'rtype': '없는분류'}, {'intimacy': 11}, {'trust': True}, {'state': 'x'}, {'truth': 'x'}, {'episodes': ['../x']}, {'desc': 'x' * 2001}):
                with self.assertRaises(ValueError): w.update_edge(a, **bad)
            self.assertEqual(w.edge_history(a), [])
            w.update_edge(a, emotion='가상 애틋함'); w.update_edge(a, intimacy=3); w.update_edge(a, intimacy=3)   # 같은 값은 이력 안 남김
            h = w.edge_history(a); self.assertEqual(len(h), 2); self.assertEqual(h[0]['data']['intimacy'], 8); self.assertEqual(h[1]['data']['emotion'], '')
            w.restore_edge(a, h[1]['n']); e = next(x for x in w.edges(m) if x['id'] == a)
            self.assertEqual((e['emotion'], e['intimacy']), ('', 8)); self.assertEqual(len(w.edge_history(a)), 3)   # 복원도 이력에 남음
            for i in range(40): w.update_edge(a, emotion=f'가상 {i}')
            self.assertEqual(len(w.edge_history(a)), relmap.EDGE_HIST_MAX)
            self.assertIn('연애', relmap.edge_summary(e)); self.assertIn('친밀도 8', relmap.edge_summary(e))
            # 옛 관계선(정보 없음)도 기본값으로 읽힘
            import json
            w.db.execute('UPDATE rel_edge SET data=? WHERE id=?', (json.dumps({'line': 'straight'}), b))
            e = next(x for x in w.edges(m) if x['id'] == b); self.assertEqual((e['rtype'], e['state'], e['truth']), ('', 'confirmed', 'public'))
            # 작품 복제에 이력 포함
            import dupwork
            w.save(); w.close(); w = None
            nid = dupwork.duplicate_work(r, id, '가상 복제'); w2 = r.open(nid)
            m2 = w2.rel_maps()[0]['id']; a2 = next(x['id'] for x in w2.edges(m2) if x['a'] == cs[0] and x['b'] == cs[1])
            self.assertTrue(w2.edge_history(a2)); w2.close()
        finally:
            if w: w.close()

    def test_filter_and_layout(self):
        chars = {'1': {'name': '가상갑', 'role': '주연'}, '2': {'name': '가상을', 'role': '주연'}, '3': {'name': '가상병', 'role': '악역'}, '4': {'name': '가상정', 'role': '조연'}}
        E = [{'id': 'a', 'a': '1', 'b': '2', 'rtype': '연애', 'secret': False, 'truth': 'public', 'state': 'confirmed', 'episodes': ['e1']},
             {'id': 'b', 'a': '1', 'b': '3', 'rtype': '부정', 'secret': False, 'truth': 'disguise', 'state': 'planned', 'episodes': ['e2']}]
        f = relmap.filter_map
        self.assertEqual(f(list(chars), E, chars, {}), ({'1', '2', '3', '4'}, {'a', 'b'}))
        self.assertEqual(f(list(chars), E, chars, {'types': ['연애']}), ({'1', '2'}, {'a'}))
        self.assertEqual(f(list(chars), E, chars, {'show_secret': False})[1], {'a'})
        self.assertEqual(f(list(chars), E, chars, {'show_planned': False})[1], {'a'})
        self.assertEqual(f(list(chars), E, chars, {'roles': ['주연']}), ({'1', '2'}, {'a'}))
        self.assertEqual(f(list(chars), E, chars, {'text': '병'}), ({'3'}, set()))
        self.assertEqual(f(list(chars), E, chars, {'only_unlinked': True})[0], {'4'})
        self.assertEqual(f(list(chars), E, chars, {'episode': 'e2'}), ({'1', '3'}, {'b'}))
        N = [{'cid': c, 'x': 0.0, 'y': 0.0, 'locked': c == '4'} for c in chars]
        for mode, _ in relmap.LAYOUTS:
            pos = relmap.auto_layout(N, E, mode)
            self.assertNotIn('4', pos); self.assertEqual(set(pos), {'1', '2', '3'})                     # 잠긴 노드는 그대로
            pts = list(pos.values()); self.assertEqual(len(set(pts)), len(pts), mode)                    # 겹치지 않음
        pos = relmap.auto_layout(N, E, 'center', center='3'); self.assertEqual(pos['3'], (0.0, 0.0))
        pos = relmap.auto_layout(N, E, 'hierarchy'); self.assertLess(pos['1'][1], pos['2'][1])          # 연결 많은 인물이 위
        self.assertEqual(relmap.auto_layout([dict(n, locked=True) for n in N], E, 'grid'), {})

    def test_no_network(self):
        for fn in ('relmap.py', 'ui_relmap.py'):
            src = (Path(__file__).parent / fn).read_text(encoding='utf-8')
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
        import app_main, ui_relmap
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog, QMessageBox
        from PySide6.QtCore import Qt
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, m, cs, (a, b), (e1, e2) = make(r)
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
        mw.open_work(id); mw.go('relations'); pg = mw.relations; app.processEvents()
        self.assertEqual(len(pg.nodes), 4); self.assertEqual(len(pg.edge_items), 2)
        # 필터: 연애만 → 을·갑만 진하게, 라이벌 선 숨김
        pg.f_type.setCurrentIndex(pg.f_type.findData('연애'))
        self.assertEqual(pg.visible_edges, {a}); self.assertLess(pg.nodes[cs[2]].opacity(), 0.5); self.assertFalse(pg.edge_items[b].isVisible())
        pg.reset_filter(); self.assertEqual(pg.visible_edges, {a, b})
        pg.f_secret.setChecked(False); self.assertEqual(pg.visible_edges, {a}); pg.f_secret.setChecked(True)   # 위장 관계 숨김
        pg.f_ep.setCurrentIndex(pg.f_ep.findData(e2)); self.assertEqual(pg.visible_edges, {b}); pg.reset_filter()
        # 자동 배치: 미리보기는 저장 안 함 → 취소 → 미리보기 → 확정 → 되돌리기
        orig = {n['cid']: (n['x'], n['y']) for n in mw.work.nodes(m)}
        pg.layout_mode.setCurrentIndex(pg.layout_mode.findData('balanced')); pg.preview_layout()
        self.assertTrue(pg.apply_btn.isEnabled()); self.assertEqual({n['cid']: (n['x'], n['y']) for n in mw.work.nodes(m)}, orig)
        pg.cancel_layout(); self.assertEqual({c: (it.pos().x(), it.pos().y()) for c, it in pg.nodes.items()}, orig)
        pg.scene.clearSelection(); pg.nodes[cs[3]].setSelected(True); pg.toggle_lock()                 # 정 잠금
        self.assertTrue(next(n for n in mw.work.nodes(m) if n['cid'] == cs[3])['locked'])
        pg.preview_layout(); pg.commit_layout(); now = {n['cid']: (n['x'], n['y']) for n in mw.work.nodes(m)}
        self.assertNotEqual(now[cs[0]], orig[cs[0]]); self.assertEqual(now[cs[3]], orig[cs[3]])          # 잠긴 노드는 그대로
        app.processEvents(); pg.fit(); mw.grab().save(os.path.join(out, 'relmap_filter_layout.png'))
        pg.undo_layout(); self.assertEqual({n['cid']: (n['x'], n['y']) for n in mw.work.nodes(m)}, orig)
        # 관계 정보 창: 유형·소분류·수치·회차 입력
        dlg = ui_relmap.EdgeDialog(None, next(e for e in mw.work.edges(m) if e['id'] == a), pg._episodes())
        self.assertEqual((dlg.rtype.currentData(), dlg.rsub.currentText(), dlg.intimacy.value(), dlg.trust.value()), ('연애', '연인', 8, 7))
        dlg.rtype.setCurrentIndex(dlg.rtype.findData('사회')); self.assertGreaterEqual(dlg.rsub.findText('동료'), 0)
        dlg.rsub.setEditText('가상 직접 입력 관계'); dlg.trust.setValue(-1); dlg.eps.item(1).setCheckState(Qt.Checked)
        v = dlg.values(); self.assertEqual((v['rtype'], v['rsub'], v['trust'], v['episodes']), ('사회', '가상 직접 입력 관계', None, [e1, e2]))
        dlg.resize(520, 720); dlg.grab().save(os.path.join(out, 'relmap_edge_info.png'))
        mw.work.update_edge(a, **v)
        # 이력 창에서 복원
        hd = ui_relmap.EdgeHistoryDialog(None, mw.work, a); self.assertEqual(hd.list.count(), 1)
        hd.list.setCurrentRow(0); hd.restore()
        self.assertEqual(next(e for e in mw.work.edges(m) if e['id'] == a)['rtype'], '연애')
        mw.flush_all(); mw.close(); st.save()
        self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
