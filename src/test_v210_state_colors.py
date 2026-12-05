"""v2.10 작품 진행 상태 색(2-6): 기기 설정 검증, 대화상자, 홈 목록 배경. 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication
from device_settings import DeviceSettings
from ui_statecolors import StateColorDialog


class StateColors(unittest.TestCase):
    def setUp(self):
        self.qapp = QApplication.instance() or QApplication([]); self.t = tempfile.TemporaryDirectory()

    def tearDown(self): self.t.cleanup()

    def test_validation_and_dialog(self):
        p = Path(self.t.name) / 'device.json'
        p.write_text(json.dumps({'work_state_colors': {'집필 중': '#abcdef', '가짜 상태': '#123456', '보류': 'red', '중단': '#12'}}), encoding='utf-8')
        s = DeviceSettings(self.t.name)
        self.assertEqual(s.get('work_state_colors'), {'집필 중': '#ABCDEF'})
        d = StateColorDialog(s); self.assertEqual(d.values(), {'집필 중': '#ABCDEF'})
        d.clear('집필 중'); self.assertEqual(d.values(), {})
        d.colors['보류'] = '#112233'; s.set('work_state_colors', d.values()); s.save()
        self.assertEqual(DeviceSettings(self.t.name).get('work_state_colors'), {'보류': '#112233'})
        raw = p.read_text(encoding='utf-8'); self.assertNotIn('가상', raw)


if __name__ == '__main__': unittest.main()
