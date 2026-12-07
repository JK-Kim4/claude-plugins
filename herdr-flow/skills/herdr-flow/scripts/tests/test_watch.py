"""watch.py의 INBOX 새 줄 찾기와 relay 이어 읽기 단위 테스트. 실행: python3 -m unittest discover -s <scripts>/tests"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WATCH = os.path.join(HERE, '..', 'watch.py')
spec = importlib.util.spec_from_file_location('watch', WATCH)
watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watch)


class NewLines(unittest.TestCase):
    def test_append(self):
        self.assertEqual(watch.new_lines('a\nb\n', 'a\nb\nc\n'), ['c'])

    def test_line_without_dash_prefix(self):
        # 옛 inbox-watch.sh는 「- 」로 시작하는 줄만 냈다. 하위 세션이 「- 」 없이 쓴 줄도 잡아야 한다.
        old = '- 2026-12-07 15:24 KST [a] 끝\n'
        new = old + '2026-12-07 15:42 KST [ks-thumbfix] P8 [대기] 승인 요청\n'
        self.assertEqual(watch.new_lines(old, new), ['2026-12-07 15:42 KST [ks-thumbfix] P8 [대기] 승인 요청'])

    def test_rewrite_whole_file(self):
        # 다시 쓰기(Edit·sed -i)로 중간에 끼워도, 기존 줄은 다시 내지 않는다
        self.assertEqual(watch.new_lines('a\nb\n', 'a\nx\nb\n'), ['x'])

    def test_duplicate_line_counts(self):
        self.assertEqual(watch.new_lines('a\n', 'a\na\n'), ['a'])

    def test_blank_and_removed(self):
        self.assertEqual(watch.new_lines('a\nb\n', 'a\n\n'), [])

    def test_self_line(self):
        self.assertTrue(watch.is_self_line('- 12:00 KST [ks-watch-d] 닫음', 'ks-watch-d'))
        self.assertFalse(watch.is_self_line('- 12:00 KST [ks-watch-dd] 끝', 'ks-watch-d'))
        self.assertFalse(watch.is_self_line('- [x] 끝', ''))


class Relay(unittest.TestCase):
    def run_relay(self, sd, inbox, secs=3):
        p = subprocess.Popen([sys.executable, WATCH, 'relay', inbox, '--state-dir', sd],
                             stdout=subprocess.PIPE, text=True)
        time.sleep(secs)
        p.terminate()
        return p.communicate()[0].splitlines()

    def test_resume_after_expiry_without_loss(self):
        with tempfile.TemporaryDirectory() as d:
            inbox = os.path.join(d, 'INBOX.md'); open(inbox, 'w').close()
            sd = os.path.join(d, '.watch'); os.makedirs(sd)
            ev = os.path.join(sd, 'events.log')
            with open(os.path.join(sd, 'heartbeat'), 'w') as f:
                f.write(str(int(time.time())))
            with open(ev, 'w') as f:
                f.write('e1\ne2\n')
            out1 = self.run_relay(sd, inbox)
            self.assertEqual(out1, ['e1', 'e2'])
            with open(ev, 'a') as f:   # relay가 꺼진 사이(Monitor 만료) 쌓인 줄
                f.write('e3\npartial')
            with open(os.path.join(sd, 'heartbeat'), 'w') as f:
                f.write(str(int(time.time())))
            out2 = self.run_relay(sd, inbox)
            self.assertEqual(out2, ['e3'])  # 끝나지 않은 줄은 다음에

    def test_stale_heartbeat_reported(self):
        with tempfile.TemporaryDirectory() as d:
            inbox = os.path.join(d, 'INBOX.md'); open(inbox, 'w').close()
            sd = os.path.join(d, '.watch'); os.makedirs(sd)
            with open(os.path.join(sd, 'heartbeat'), 'w') as f:
                f.write(str(int(time.time()) - 600))
            out = self.run_relay(sd, inbox)
            self.assertEqual(len(out), 1)
            self.assertIn('감시멈춤', out[0])


if __name__ == '__main__':
    unittest.main()
