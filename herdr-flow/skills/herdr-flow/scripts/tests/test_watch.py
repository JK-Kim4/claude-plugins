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
        # 하위 세션이 오케스트레이터 이름을 본문에 인용해도 버리지 않는다
        self.assertFalse(watch.is_self_line('- 10:00 KST [ks-s1] 끝 → [ks-orch-1] 답 부탁', 'ks-orch-1'))
        self.assertEqual(watch.line_author('- [대기] 2026-12-07 15:42 KST [ks-s1] x'), 'ks-s1')
        self.assertEqual(watch.line_author('- 10:00 KST [ks-s1] [대기 재알림] x'), 'ks-s1')

    def test_broken_utf8_does_not_raise(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'INBOX.md')
            with open(f, 'wb') as fh:
                fh.write('- 한글'.encode()[:-1])
            self.assertTrue(watch.read_text(f).startswith('- '))

    def test_mask_secrets(self):
        m = watch.mask_secrets('curl -H "Authorization: Bearer abcdefghijklmnop" token=supersecretvalue ghp_ABCDEFGHIJKLMNOP1234')
        for leak in ('abcdefghijklmnop', 'supersecretvalue', 'ABCDEFGHIJKLMNOP1234'):
            self.assertNotIn(leak, m)
        self.assertEqual(watch.mask_secrets('rm -f $B/$dst'), 'rm -f $B/$dst')
        path = '/private/tmp/claude-501/s/545901007764/scratchpad/wtest2/reports'
        self.assertEqual(watch.mask_secrets(path), path)
        self.assertNotIn('Zm9vYmFyYmF6cXV4cXV1eHh5enp5eHh5enp5eHh5eno', watch.mask_secrets('x Zm9vYmFyYmF6cXV4cXV1eHh5enp5eHh5enp5eHh5eno y'))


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


class Args:
    remind_min = 3
    stale_min = 5
    quiet_min = 3


def ag(name, pane, st, ws='w1'):
    return {'name': name, 'pane_id': pane, 'agent_status': st, 'workspace_id': ws}


class WatcherCycle(unittest.TestCase):
    def setUp(self):
        self.ev, self.notes = [], []
        self.w = watch.Watcher('w1:p0', 'orch', Args(), lambda k, x: self.ev.append((k, x)),
                               lambda t, b: self.notes.append(t), lambda p: '화면')
        self.me = ag('orch', 'w1:p0', 'working')

    def kinds(self):
        return [k for k, _ in self.ev]

    def test_blocked_then_persist_then_release(self):
        w, me = self.w, self.me
        w.agents_step([me, ag('s1', 'w1:p1', 'working')], None, 0)
        w.agents_step([me, ag('s1', 'w1:p1', 'blocked')], None, 10)
        w.agents_step([me, ag('s1', 'w1:p1', 'blocked')], None, 10 + 181)
        w.agents_step([me, ag('s1', 'w1:p1', 'working')], None, 200)
        self.assertEqual(self.kinds(), ['BLOCKED', 'BLOCKED지속'])   # 풀림은 60초 동안 다시 안 막혀야
        w.agents_step([me, ag('s1', 'w1:p1', 'working')], None, 260)
        self.assertEqual(self.kinds(), ['BLOCKED', 'BLOCKED지속', '풀림'])
        self.assertEqual(len(self.notes), 1)

    def test_blocked_at_first_cycle_is_reported(self):
        self.w.agents_step([self.me, ag('s1', 'w1:p1', 'blocked')], None, 0)
        self.assertEqual(self.kinds(), ['BLOCKED'])

    def test_flapping_keeps_original_since(self):
        w, me = self.w, self.me
        w.agents_step([me, ag('s1', 'w1:p1', 'blocked')], None, 0)
        for t in range(15, 200, 15):  # blocked/unknown이 번갈아 나와도
            w.agents_step([me, ag('s1', 'w1:p1', 'unknown' if t % 30 else 'blocked')], None, t)
        self.assertEqual(self.kinds().count('BLOCKED'), 1)
        self.assertIn('BLOCKED지속', self.kinds())
        self.assertNotIn('풀림', self.kinds())

    def test_other_workspace_and_self_ignored(self):
        self.w.agents_step([self.me, ag('x', 'w2:p1', 'blocked', ws='w2')], None, 0)
        self.assertEqual(self.ev, [])

    def test_self_missing_needs_consecutive_misses(self):
        w = self.w
        for t in range(3):
            self.assertTrue(w.agents_step([ag('s1', 'w1:p1', 'idle')], None, t))
        self.assertTrue(w.agents_step([self.me], None, 3))  # 다시 보이면 세기를 처음부터
        for t in range(4, 7):
            self.assertTrue(w.agents_step([], None, t))
        self.assertFalse(w.agents_step([], None, 7))

    def test_new_and_gone(self):
        w, me = self.w, self.me
        w.agents_step([me], None, 0)
        w.agents_step([me, ag('s2', 'w1:p2', 'idle')], None, 1)
        w.agents_step([me], None, 2)
        self.assertEqual(self.kinds(), ['새세션', '사라짐'])

    def test_stopped_without_report(self):
        w, me = self.w, self.me
        w.inbox_step('- 09:00 KST [s1] P1 시작\n', 0)
        w.agents_step([me, ag('s1', 'w1:p1', 'working')], None, 0)
        w.agents_step([me, ag('s1', 'w1:p1', 'idle')], None, 1000)
        w.agents_step([me, ag('s1', 'w1:p1', 'idle')], None, 1000 + 181)
        self.assertEqual(self.kinds(), ['INBOX', '보고없이멈춤'])

    def test_quiet_not_for_unknown_session(self):
        # INBOX에 쓴 적 없는 세션(사용자 탭, 리뷰어)은 턴이 끝나도 알리지 않는다
        w, me = self.w, self.me
        w.agents_step([me, ag(None, 'w1:p9', 'working')], None, 0)
        w.agents_step([me, ag(None, 'w1:p9', 'idle')], None, 10)
        w.agents_step([me, ag(None, 'w1:p9', 'idle')], None, 400)
        self.assertEqual(self.kinds(), [])

    def test_quiet_not_while_waiting(self):
        # [대기]를 쓴 세션이 [대기 접수]에 짧게 답하고 멈춘 것은 정상
        w, me = self.w, self.me
        w.inbox_step('- [대기] 2026-12-07 09:00 KST [s1] 승인 요청\n', 0)
        w.agents_step([me, ag('s1', 'w1:p1', 'idle')], None, 0)
        w.agents_step([me, ag('s1', 'w1:p1', 'working')], None, 600)
        w.agents_step([me, ag('s1', 'w1:p1', 'idle')], None, 615)
        w.agents_step([me, ag('s1', 'w1:p1', 'idle')], None, 1000)
        self.assertNotIn('보고없이멈춤', self.kinds())

    def test_next_dialog_after_approval_wakes_orchestrator(self):
        screens = iter(['창 A: rm 확인', '창 B: 다른 질문'])
        w = watch.Watcher('w1:p0', 'orch', Args(), lambda k, x: self.ev.append((k, x)),
                          lambda t, b: self.notes.append(t), lambda p: next(screens))
        me = self.me
        w.agents_step([me, ag('s1', 'w1:p1', 'blocked')], None, 0)
        w.agents_step([me, ag('s1', 'w1:p1', 'working')], None, 15)
        w.agents_step([me, ag('s1', 'w1:p1', 'blocked')], None, 30)
        self.assertEqual(self.kinds(), ['BLOCKED', 'BLOCKED'])

    def test_inbox_missing_keeps_baseline(self):
        w = self.w
        w.inbox_step('- a [s1] 1\n', 0)
        self.ev.clear()
        for t in (15, 30, 45):
            self.assertEqual(w.inbox_step('', t), (None, []))   # 파일이 사라지거나 비어도
        w.inbox_step('- a [s1] 1\n- b [s1] 2\n', 60)
        self.assertEqual([x for _, x in self.ev], ['- b [s1] 2'])

    def test_report_line_just_before_idle_is_not_silent(self):
        w, me = self.w, self.me
        w.agents_step([me, ag('s1', 'w1:p1', 'working')], None, 0)
        w.inbox_step('- 10:00 KST [s1] P1 끝\n', 990)
        w.agents_step([me, ag('s1', 'w1:p1', 'idle')], None, 1000)
        w.agents_step([me, ag('s1', 'w1:p1', 'idle')], None, 1000 + 400)
        self.assertNotIn('보고없이멈춤', self.kinds())

    def test_partial_rewrite_waits_one_cycle(self):
        full = '- a [s1] 1\n- b [s1] [대기 재알림] x\n- c [s1] 3\n'
        w = self.w
        w.snapshot = full
        self.assertEqual(w.inbox_step(full[:10], 0), (None, []))   # 다시 쓰는 도중
        snap, out = w.inbox_step(full, 15)                          # 다음 주기엔 원래대로
        self.assertEqual(out, [])
        self.assertEqual(self.notes, [])

    def test_realert_notifies_once(self):
        w = self.w
        line = '- b [s1] [대기 재알림] x\n'
        w.inbox_step(line, 0)
        w.snapshot = ''             # 기준이 사라져 같은 줄을 다시 받더라도
        w.inbox_step(line, 15)
        self.assertEqual(len(self.notes), 1)

    def test_relay_unread_only_counts_previous_cycles(self):
        w = self.w
        for t in range(0, 600, 15):          # relay가 매 주기 직전까지 다 읽음, daemon은 매 주기 새 줄을 씀
            w.relay_step(events_size=t + 100, delivered=t + 85, t=t, events_path='e')
        self.assertNotIn('relay미수신', self.kinds())
        for t in range(600, 1000, 15):       # relay가 멈춤
            w.relay_step(events_size=t + 100, delivered=685, t=t, events_path='e')
        self.assertIn('relay미수신', self.kinds())


class Locks(unittest.TestCase):
    def test_daemon_lock_and_status(self):
        with tempfile.TemporaryDirectory() as d:
            inbox = os.path.join(d, 'INBOX.md'); open(inbox, 'w').close()
            sd = os.path.join(d, '.watch'); os.makedirs(sd)
            st = lambda: subprocess.run([sys.executable, WATCH, 'status', inbox], capture_output=True, text=True)
            self.assertEqual(st().returncode, 1)          # daemon 없음(남은 pid 파일과 무관)
            with open(os.path.join(sd, 'daemon.pid'), 'w') as f:
                f.write(str(os.getpid()))                # 살아 있는 남의 pid가 남아 있어도
            self.assertEqual(st().returncode, 1)
            held = watch.try_lock(os.path.join(sd, 'daemon.lock'))
            self.assertIsNotNone(held)
            self.assertEqual(st().returncode, 0)          # 잠금을 잡고 있으면 실행 중
            held.close()


if __name__ == '__main__':
    unittest.main()
