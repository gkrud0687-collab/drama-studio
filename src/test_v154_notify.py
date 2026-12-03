"""v1.54 알림 규칙·단축키·기기 설정 (12-15). 화면 없이 판단만 시험."""
import json, os, tempfile, unittest
from pathlib import Path
import notify, shortcuts as sc
from device_settings import DeviceSettings, DEFAULTS


class Clock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t


class NotifyRules(unittest.TestCase):
    def setUp(self):
        self.s = DeviceSettings(tempfile.mkdtemp()); self.c = Clock(); self.n = notify.Notifier(self.s, clock=self.c, wall=lambda: 0)

    def test_dedup_and_log(self):
        a = self.n.post('success', '수동 백업 완료', 'toast', 'backup'); self.assertIsNotNone(a)
        self.assertIsNone(self.n.post('success', '수동 백업 완료', 'toast', 'backup')); self.assertEqual(a.count, 2)
        self.c.t += notify.DEDUP_SECONDS + 1
        self.assertIsNotNone(self.n.post('success', '수동 백업 완료', 'toast', 'backup'))
        self.assertEqual(len(self.n.log), 2)
        self.n.resolve(self.n.log[-1]); self.assertIsNotNone(self.n.post('success', '수동 백업 완료', 'toast'))   # 해결된 것은 다시 보임
        self.n.clear_log(); self.assertEqual(self.n.log, [])

    def test_focus_mode(self):
        self.assertIsNone(self.n.post('info', '일반', 'toast', focus_mode=True))
        self.assertIsNone(self.n.post('warn', '배너', 'banner', focus_mode=True))
        self.assertIsNotNone(self.n.post('error', '저장 실패', 'critical', 'error', focus_mode=True))   # (19) 중요 오류는 표시
        self.assertEqual(len(self.n.log), 3)                                                            # 기록에는 남음
        self.s.set('focus_hide_notices', False); self.assertIsNotNone(self.n.post('info', '다른 일반', 'toast', focus_mode=True))

    def test_sound_defaults(self):
        self.assertTrue(self.n.sound_on('error'))
        for k in ('manual_save', 'backup', 'sync', 'todo', 'goal', None): self.assertFalse(self.n.sound_on(k))
        self.s.set('sound_categories', {'backup': True}); self.assertTrue(self.n.sound_on('backup'))
        self.s.set('sound_mute', True); self.assertFalse(self.n.sound_on('error'))

    def test_levels_have_icon_color_word(self):
        from ui_theme import icon_file
        for lv, (ic, color, word) in notify.LEVELS.items():
            self.assertTrue(icon_file(ic, 'light'), lv); self.assertTrue(color.startswith('#')); self.assertTrue(word)
        self.s.set('toast_seconds', 12); self.assertEqual(self.n.duration_ms(), 12000)


class Shortcuts(unittest.TestCase):
    def test_defaults_free_of_conflict(self):
        self.assertEqual(sc.conflicts(sc.DEFAULTS), [])

    def test_conflicts(self):
        m = dict(sc.DEFAULTS, memo='Ctrl+S'); self.assertEqual(sc.conflicts(m), [('memo', '저장')])
        m = dict(sc.DEFAULTS, memo='Ctrl+C'); self.assertIn('복사', sc.conflicts(m)[0][1])
        m = dict(sc.DEFAULTS, memo='', notices=''); self.assertEqual(sc.conflicts(m), [])
        self.assertEqual(sc.effective({'memo': 'F9', 'bogus': 'F1', 'save': 3})['memo'], 'F9')
        self.assertNotIn('bogus', sc.effective({'bogus': 'F1'})); self.assertEqual(sc.effective({'save': 3})['save'], 'Ctrl+S')


class DeviceKeys(unittest.TestCase):
    def test_reset_keys_and_sanitize(self):
        d = tempfile.mkdtemp(); s = DeviceSettings(d)
        s.set('data_folder', '/가상/폴더'); s.set('theme', 'x'); s.set('shortcuts', {'memo': 'F9'}); s.set('toast_seconds', 12)
        s.reset_keys(['theme', 'shortcuts', 'data_folder', 'nope'])
        self.assertEqual(s.get('theme'), DEFAULTS['theme']); self.assertEqual(s.get('shortcuts'), {}); self.assertEqual(s.get('data_folder'), '/가상/폴더')
        self.assertEqual(s.get('toast_seconds'), 12)
        s.get('shortcuts')['x'] = 'y'; self.assertEqual(DEFAULTS['shortcuts'], {})          # 기본값이 오염되지 않음
        with self.assertRaises(ValueError): s.set('sound_mute', 1)
        with self.assertRaises(ValueError): s.set('toast_seconds', True)
        Path(d, 'device.json').write_text(json.dumps({'shortcuts': {'memo': 'F9', 'save': 5, 'x': 'A' * 80}, 'sound_categories': {'error': False, 'backup': 'yes'},
                                                      'toast_seconds': True}), encoding='utf-8')
        t = DeviceSettings(d)
        self.assertEqual(t.get('shortcuts'), {'memo': 'F9'}); self.assertEqual(t.get('sound_categories'), {'error': False}); self.assertEqual(t.get('toast_seconds'), 5)

    def test_broken_file_kept(self):
        d = tempfile.mkdtemp(); p = Path(d, 'device.json'); p.write_text('{깨진', encoding='utf-8')
        s = DeviceSettings(d); self.assertTrue(s.load_error); self.assertEqual(p.read_text(encoding='utf-8'), '{깨진')


if __name__ == '__main__':
    unittest.main()
