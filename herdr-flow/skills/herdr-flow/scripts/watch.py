#!/usr/bin/env python3
"""herdr-flow 오케스트레이터 감시 — INBOX 새 줄과 하위 세션 상태(권한·질문 창 blocked 등)를 한 곳으로 모은다.

두 부분으로 나눈다. herdr 소켓은 Claude Code 샌드박스 안에서 막히고, Monitor는 샌드박스를 끌 수 없으며
30분마다 끝나기 때문이다.

  daemon  샌드박스 밖, Bash run_in_background로 한 번 켠다(만료 없음). 잠금 파일로 하나만 돈다.
          INBOX를 매번 파일 전체로 다시 읽어(덧붙이기·다시 쓰기 모두) 새 줄을 찾고,
          `herdr agent list`로 같은 워크스페이스 다른 세션의 상태 변화를 찾아
          <상태 폴더>/events.log에 한 줄씩 쌓는다.
          blocked가 오래가거나, 쌓인 알림을 아무도 읽지 않거나, [대기 재알림] 줄이 오면
          `herdr notification show`로 사용자 화면에 직접 알린다(오케스트레이터가 못 볼 때의 마지막 안전장치).
  relay   Monitor로 켠다(샌드박스 안에서 돈다. herdr를 부르지 않는다). 잠금 파일로 하나만 돈다
          (두 번째 relay는 앞 relay가 끝날 때까지 기다린다).
          events.log에서 아직 안 넘긴 줄만 내보낸다. 넘긴 위치를 파일에 남기므로
          Monitor가 만료돼 다시 켜도 그 사이 줄을 잃지 않는다. daemon이 멈추면 그것도 알린다.
  status  daemon이 도는지(잠금), 마지막 heartbeat, 안 넘긴 바이트 수를 한 번 출력.

사용:
  watch.py daemon <INBOX.md> [--interval 15] [--remind-min 3] [--stale-min 5] [--quiet-min 3] [--state-dir D]
  watch.py relay  <INBOX.md> [--state-dir D]
  watch.py status <INBOX.md> [--state-dir D]
상태 폴더 기본값: <INBOX가 있는 폴더>/.watch/
"""
import argparse
import collections
import fcntl
import json
import os
import re
import subprocess
import sys
import time

EXCERPT_LINES = 10
EXCERPT_CHARS = 600
LINE_CHARS = 600
SELF_MISS_LIMIT = 4        # 오케스트레이터 패널이 이만큼 연속으로 안 보이면 daemon 종료
REBLOCK_GRACE = 60         # blocked가 풀렸다가 이 초 안에 다시 blocked면 같은 창으로 본다


def now_kst():
    return time.strftime('%m/%d %H:%M:%S', time.localtime())


def state_dir(args):
    return args.state_dir or os.path.join(os.path.dirname(os.path.abspath(args.inbox)), '.watch')


def atomic_write(path, text):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(tmp, path)


def read_text(path, default=''):
    """깨진 UTF-8(바이트 단위로 잘린 한글 등)이 있어도 죽지 않게 replace로 읽는다."""
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read()
    except FileNotFoundError:
        return default


def try_lock(path, block=False):
    """잠금을 잡으면 파일 객체(프로세스가 끝나면 OS가 풀어 줌), 못 잡으면 None."""
    f = open(path, 'a+')
    try:
        fcntl.flock(f, fcntl.LOCK_EX | (0 if block else fcntl.LOCK_NB))
        return f
    except BlockingIOError:
        f.close()
        return None


# ---------- 순수 함수 (테스트 대상) ----------

def new_lines(old_text, new_text):
    """old에 없던 줄을 new의 순서대로 돌려준다. 같은 줄이 늘어난 횟수만큼만 센다.
    덧붙이기·다시 쓰기·중간 삽입 모두 같은 방식으로 잡는다. 빈 줄은 뺀다."""
    left = collections.Counter(old_text.splitlines())
    out = []
    for line in new_text.splitlines():
        if left[line] > 0:
            left[line] -= 1
            continue
        if line.strip():
            out.append(line)
    return out


FIRST_TAG = re.compile(r'\[([^\]]+)\]')


def line_author(line):
    """보고 줄 형식 「… KST [이름] …」에서 쓴 세션. 앞에 붙은 [대기]·[대기 재알림]·[인계 필요] 표시는 건너뛴다."""
    for tag in FIRST_TAG.findall(line):
        if not (tag.startswith('대기') or tag.startswith('인계')):
            return tag
    return ''


def is_self_line(line, self_name):
    return bool(self_name) and line_author(line) == self_name


SECRET_PATTERNS = [
    re.compile(r'(?i)\b(bearer\s+)[A-Za-z0-9._\-]{10,}'),
    re.compile(r'(?i)\b(password|passwd|secret|token|api[_-]?key)(\s*[:=]\s*"?)[^\s"\']{6,}'),
    re.compile(r'\b()(?:ghp|gho|ghs|github_pat|sk|xox[abp])[_-][A-Za-z0-9_\-]{10,}'),
    re.compile(r'()(?<![/\w.\-])[A-Za-z0-9+_\-]{40,}={0,2}'),   # 경로(/로 이어진 글자)는 가리지 않는다
]


def mask_secrets(text):
    """화면 발췌에 비밀값처럼 보이는 문자열을 가린다(events.log와 화면 알림에 남지 않게). 완전하지 않다."""
    for p in SECRET_PATTERNS:
        text = p.sub(lambda m: ''.join(g or '' for g in m.groups()) + '***', text)
    return text


# ---------- herdr ----------

def herdr(*argv, timeout=20):
    return subprocess.run(['herdr', *argv], capture_output=True, text=True, timeout=timeout)


def list_agents():
    """(agents, 오류 문장). 실패하면 agents는 None."""
    try:
        r = herdr('agent', 'list')
    except Exception as e:  # 실행 파일 없음·시간 초과
        return None, f'{type(e).__name__}: {e}'
    if r.returncode != 0 or not r.stdout.strip():
        return None, (r.stderr or r.stdout or f'exit {r.returncode}').strip()[:300]
    try:
        return json.loads(r.stdout)['result']['agents'], None
    except Exception as e:
        return None, f'JSON 해석 실패: {e}'


def screen_excerpt(pane):
    try:
        r = herdr('agent', 'read', pane, '--source', 'visible', '--lines', '40')
    except Exception as e:
        return f'(화면 읽기 실패: {e})'
    lines = []
    for raw in r.stdout.splitlines():
        s = ' '.join(raw.split())
        if not s or not re.search(r'[0-9A-Za-z가-힣]', s):
            continue  # 빈 줄·테두리 줄
        lines.append(s)
    return mask_secrets(' | '.join(lines[-EXCERPT_LINES:]))[:EXCERPT_CHARS]


def notify(title, body):
    try:
        herdr('notification', 'show', title, '--body', body[:300], '--sound', 'request', timeout=10)
    except Exception:
        pass


def label(a):
    return a.get('name') or a.get('pane_id')


# ---------- daemon 한 주기의 판단 (테스트 대상) ----------

class Watcher:
    """daemon의 판단만 담는다. 입출력(herdr·파일)은 밖에서 넣어 준다.
    emit(kind, text), notify(title, body), excerpt(pane)를 받는다."""

    def __init__(self, my_pane, self_name, args, emit, notify, excerpt, snapshot=''):
        self.snapshot = snapshot       # 지난 INBOX 내용. 파일 쓰기가 실패해도 같은 줄을 다시 내지 않게 메모리가 기준
        self.my_pane = my_pane
        self.my_ws = my_pane.split(':')[0]
        self.self_name = self_name
        self.a = args
        self.emit, self.notify, self.excerpt = emit, notify, excerpt
        self.status, self.names = {}, {}
        self.blocked_since, self.blocked_notified, self.released_at = {}, {}, {}
        self.quiet_since = {}          # pane -> working에서 멈춘 시각(그 뒤 그 이름의 INBOX 줄이 없으면 알림)
        self.realerted = set()         # 이미 화면 알림을 낸 [대기 재알림] 줄
        self.last_line_at = {}         # 쓴 세션 이름 -> 마지막 INBOX 줄을 받은 시각
        self.last_line = {}            # 쓴 세션 이름 -> 마지막 INBOX 줄
        self.last_excerpt = {}         # pane -> 마지막 BLOCKED 때 화면 발췌
        self.self_miss = 0
        self.first = True
        self.herdr_fail = False
        self.pending_shrink = None     # 직전 주기에 짧아진 INBOX(다시 쓰는 도중일 수 있음)
        self.prev_events_size = None
        self.behind_since = None
        self.behind_notified = 0.0

    def inbox_step(self, cur, t):
        """새 snapshot과 내보낸 줄. snapshot을 바꾸지 않을 때는 (None, [])."""
        prev = self.snapshot
        if not cur.strip() and prev.strip():
            return None, []            # 파일이 없거나 비었음 — 지웠다 다시 만드는 중일 수 있어 기준을 바꾸지 않는다
        if cur == prev:
            self.pending_shrink = None
            return None, []
        if len(cur) < len(prev) and cur != self.pending_shrink:
            # 비우고 다시 쓰는 도중에 읽었을 수 있다. 다음 주기에도 같은 내용이면 받아들인다.
            self.pending_shrink = cur
            return None, []
        self.pending_shrink = None
        self.snapshot = cur
        out = []
        for line in new_lines(prev, cur):
            if is_self_line(line, self.self_name):
                continue
            out.append(line)
            self.emit('INBOX', line[:LINE_CHARS])
            author = line_author(line)
            if author:
                self.last_line_at[author] = t
                self.last_line[author] = line
            for pane, name in self.names.items():
                if author and author == name:
                    self.quiet_since.pop(pane, None)
            if '[대기 재알림]' in line and line not in self.realerted:
                self.realerted.add(line)
                self.emit('재알림', '답 없는 [대기] — 사용자 화면에도 알림')
                self.notify('herdr-flow: 답 없는 [대기]', line[:300])
        return cur, out

    def agents_step(self, agents, err, t):
        """하위 세션 상태 변화. False면 daemon을 끝낸다."""
        if agents is None:
            if not self.herdr_fail:
                self.emit('감시오류', f'herdr agent list 실패: {err}')
                self.herdr_fail = True
            return True
        if self.herdr_fail:
            self.emit('감시복구', 'herdr agent list 다시 됨')
            self.herdr_fail = False
        if any(a.get('pane_id') == self.my_pane for a in agents):
            self.self_miss = 0
        else:
            self.self_miss += 1
            if self.self_miss >= SELF_MISS_LIMIT:
                self.emit('감시끝', f'오케스트레이터 패널 {self.my_pane}이 {SELF_MISS_LIMIT}회 연속 목록에 없음 — daemon 종료')
                return False
        seen = set()
        for a in agents:
            pane = a.get('pane_id')
            if not pane or pane == self.my_pane or a.get('workspace_id') != self.my_ws:
                continue
            seen.add(pane)
            st = a.get('agent_status')
            old = self.status.get(pane)
            name = label(a)
            self.names[pane] = name
            if old is None and not self.first:
                self.emit('새세션', f'{name}({pane}) {st}')
            if st == 'blocked' and old != 'blocked':
                rel = self.released_at.pop(pane, None)
                ex = self.excerpt(pane)
                flap = rel is not None and pane in self.blocked_since and ex == self.last_excerpt.get(pane)
                if not flap:
                    # 처음 막혔거나, 풀린 뒤 다른 창이 떴다(승인 직후 다음 창) — 오케스트레이터를 깨운다
                    self.blocked_since[pane] = t
                    self.blocked_notified[pane] = 0.0
                    self.emit('BLOCKED', f'{name}({pane}) 권한·질문 창에서 멈춤 — 화면: {ex}')
                self.last_excerpt[pane] = ex
                # 같은 화면으로 REBLOCK_GRACE 안에 다시 blocked면 감지가 흔들린 것 — 처음 멈춘 시각을 그대로 둔다
            elif old == 'blocked':
                self.released_at[pane] = (t, st)   # 풀림은 REBLOCK_GRACE 동안 다시 안 막히면 알린다
            if st == 'blocked':
                mins = (t - self.blocked_since[pane]) / 60
                if mins >= self.a.remind_min and t - self.blocked_notified[pane] >= self.a.remind_min * 60:
                    self.blocked_notified[pane] = t
                    self.emit('BLOCKED지속', f'{name}({pane}) {int(mins)}분째 멈춤 — 사용자 화면에도 알림')
                    self.notify(f'herdr-flow: {name} {int(mins)}분째 창에서 멈춤', self.excerpt(pane))
            # 보고 없이 멈춘 세션: working → idle/done 뒤 quiet_min 동안 그 이름의 INBOX 줄이 없음
            if old == 'working' and st in ('idle', 'done') and name in self.last_line:
                waiting = '[대기' in self.last_line[name]    # [대기]를 쓰고 답을 기다리는 세션은 멈춘 게 정상
                if not waiting and self.last_line_at[name] < t - self.a.quiet_min * 60:
                    self.quiet_since[pane] = t   # 멈추기 직전 quiet_min 안에 보고 줄이 있었으면 세지 않는다
            elif st != old and st not in ('idle', 'done'):
                self.quiet_since.pop(pane, None)
            qs = self.quiet_since.get(pane)
            if qs is not None and t - qs >= self.a.quiet_min * 60:
                self.quiet_since.pop(pane)
                self.emit('보고없이멈춤', f'{name}({pane}) {st} — 일을 멈춘 뒤 {int(self.a.quiet_min)}분 동안 그 이름의 INBOX 줄 없음. 화면을 볼 것')
            self.status[pane] = st
        for pane in list(self.status):
            if pane not in seen:
                self.emit('사라짐', f'{self.names.get(pane, pane)}({pane}) 탭 닫힘·세션 끝')
                for d in (self.status, self.blocked_since, self.released_at, self.quiet_since):
                    d.pop(pane, None)
        for pane, (rel, st_then) in list(self.released_at.items()):
            if t - rel >= REBLOCK_GRACE:  # 풀린 채로 충분히 지났다 — 이제 풀림으로 알린다
                self.released_at.pop(pane)
                self.blocked_since.pop(pane, None)
                self.emit('풀림', f'{self.names.get(pane, pane)}({pane}) blocked → {st_then}')
        self.first = False
        return True

    def relay_step(self, events_size, delivered, t, events_path):
        """relay가 안 읽는지. 직전 주기까지 쌓인 크기만 본다(이번 주기에 쓴 줄은 아직 못 읽었을 수 있음)."""
        prev = self.prev_events_size
        self.prev_events_size = events_size
        if prev is None or delivered >= prev:
            self.behind_since = None
            return
        self.behind_since = self.behind_since or t
        if t - self.behind_since >= self.a.stale_min * 60 and t - self.behind_notified >= self.a.stale_min * 60:
            self.behind_notified = t
            mins = int((t - self.behind_since) / 60)
            self.emit('relay미수신', f'{mins}분째 안 읽힘 — 사용자 화면에 알림')
            self.notify('herdr-flow: 오케스트레이터가 감시 알림을 안 읽음',
                        f'{mins}분째 쌓임 — 오케스트레이터 탭에서 relay(Monitor)를 다시 켜야 함. {events_path}')


# ---------- daemon ----------

def daemon(args):
    sd = state_dir(args)
    os.makedirs(sd, exist_ok=True)
    lock = try_lock(os.path.join(sd, 'daemon.lock'))  # noqa: F841 — 프로세스가 사는 동안 잡고 있는다
    if lock is None:  # status가 잠깐 잡고 있었을 수 있어 1초 뒤 한 번 더
        time.sleep(1)
        lock = try_lock(os.path.join(sd, 'daemon.lock'))
    if lock is None:
        print(f'이미 실행 중(잠금 {sd}/daemon.lock). 새로 켜지 않는다.', flush=True)
        return 0

    my_pane = os.environ.get('HERDR_PANE_ID', '')
    if os.environ.get('HERDR_ENV') != '1' or not my_pane:
        print('herdr_env=0 — Herdr 패널 안에서 켜야 한다', flush=True)
        return 1
    agents, err = list_agents()
    if agents is None:
        print(f'herdr agent list 실패: {err} — 샌드박스 밖에서 켰는지 볼 것(Bash dangerouslyDisableSandbox)', flush=True)
        return 3
    me = next((a for a in agents if a.get('pane_id') == my_pane), None)
    if me is None:
        print(f'이 패널({my_pane})이 herdr agent list에 없음 — 오케스트레이터 Claude Code 패널 안에서 켤 것', flush=True)
        return 1
    self_name = args.self_name or me.get('name') or ''

    atomic_write(os.path.join(sd, 'daemon.pid'), str(os.getpid()))
    events = os.path.join(sd, 'events.log')
    snap_path = os.path.join(sd, 'inbox.snapshot')
    cursor_path = os.path.join(sd, 'relay.cursor')
    hb_path = os.path.join(sd, 'heartbeat')

    def emit(kind, text):
        line = f'{now_kst()} {kind} {text}'.replace('\n', ' ')[:LINE_CHARS + 40]
        with open(events, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
        print(line, flush=True)

    if not os.path.exists(snap_path):
        atomic_write(snap_path, read_text(args.inbox))
        emit('감시시작', f'INBOX 기준 {len(read_text(args.inbox).splitlines())}줄, 오케스트레이터 {self_name or my_pane}, 워크스페이스 {my_pane.split(":")[0]}')
    else:
        emit('감시시작', f'지난 기준 이후 INBOX 새 줄부터 이어서, 오케스트레이터 {self_name or my_pane}')

    w = Watcher(my_pane, self_name, args, emit, notify, screen_excerpt, snapshot=read_text(snap_path))
    loop_fail = False
    while True:
        t = time.time()
        try:
            atomic_write(hb_path, str(int(t)))
            snap, _ = w.inbox_step(read_text(args.inbox), t)
            if snap is not None:
                atomic_write(snap_path, snap)
            agents, err = list_agents()
            if not w.agents_step(agents, err, t):
                return 0
            size = os.path.getsize(events) if os.path.exists(events) else 0
            delivered = int(read_text(cursor_path, '0').strip() or 0)
            w.relay_step(size, delivered, t, events)
            if loop_fail:
                emit('감시복구', 'daemon 주기 오류가 풀림')
                loop_fail = False
        except Exception as e:  # 한 주기 오류로 daemon이 죽지 않게
            if not loop_fail:
                try:
                    emit('감시오류', f'daemon 주기 오류 {type(e).__name__}: {e}')
                except Exception:
                    pass
                loop_fail = True
        time.sleep(args.interval)


# ---------- relay ----------

def relay(args):
    sd = state_dir(args)
    os.makedirs(sd, exist_ok=True)
    lock_path = os.path.join(sd, 'relay.lock')
    lock = try_lock(lock_path)
    if lock is None:
        print(f'{now_kst()} relay대기 다른 relay가 돌고 있음(인계 중이거나 Monitor가 두 개) — 그 relay가 끝나면 이어받음', flush=True)
        lock = try_lock(lock_path, block=True)  # noqa: F841
        print(f'{now_kst()} relay시작 앞 relay가 끝나 이어받음', flush=True)
    events = os.path.join(sd, 'events.log')
    cursor_path = os.path.join(sd, 'relay.cursor')
    hb_path = os.path.join(sd, 'heartbeat')
    stale_sec = max(60, args.hb_stale)
    hb_bad = None  # None=모름, True=멈춤 알림 냄, False=정상
    if not os.path.exists(cursor_path) and os.path.exists(events):
        # 처음 켠 relay: 옛 알림 전체 대신 마지막 20줄부터
        with open(events, 'rb') as f:
            data = f.read()
        starts = [0] + [i + 1 for i, b in enumerate(data) if b == 10]
        starts = [i for i in starts if i < len(data)]
        skip = starts[-20] if len(starts) > 20 else 0
        if skip:
            print(f'{now_kst()} 이전알림 {len(starts) - 20}줄은 건너뜀(전체: {events})', flush=True)
        atomic_write(cursor_path, str(skip))
    while True:
        cur = int(read_text(cursor_path, '0').strip() or 0)
        size = os.path.getsize(events) if os.path.exists(events) else 0
        if size < cur:
            cur = 0  # 파일이 새로 만들어짐
        if size > cur:
            with open(events, 'rb') as f:
                f.seek(cur)
                chunk = f.read(size - cur)
            end = chunk.rfind(b'\n')
            if end >= 0:
                for line in chunk[:end].decode('utf-8', 'replace').split('\n'):
                    print(line, flush=True)
                cur += end + 1
                atomic_write(cursor_path, str(cur))
        hb = read_text(hb_path).strip()
        age = time.time() - int(hb) if hb.isdigit() else None
        bad = age is None or age > stale_sec
        if bad and hb_bad is not True:
            what = '없음' if age is None else f'{int(age)}초 전'
            print(f'{now_kst()} 감시멈춤 daemon heartbeat {what} — daemon을 샌드박스 밖 run_in_background로 다시 켤 것', flush=True)
            hb_bad = True
        elif not bad and hb_bad is True:
            print(f'{now_kst()} 감시재개 daemon heartbeat 정상', flush=True)
            hb_bad = False
        elif not bad:
            hb_bad = False
        time.sleep(2)


def status_cmd(args):
    sd = state_dir(args)
    os.makedirs(sd, exist_ok=True)
    probe = try_lock(os.path.join(sd, 'daemon.lock'))
    running = probe is None          # 잠금을 못 잡으면 daemon이 잡고 있다
    if probe is not None:
        probe.close()
    hb = read_text(os.path.join(sd, 'heartbeat')).strip()
    events = os.path.join(sd, 'events.log')
    size = os.path.getsize(events) if os.path.exists(events) else 0
    cur = int(read_text(os.path.join(sd, 'relay.cursor'), '0').strip() or 0)
    age = f'{int(time.time() - int(hb))}초 전' if hb.isdigit() else '없음'
    print(f'state={sd} daemon={"실행 중" if running else "없음"} heartbeat={age} 안넘긴바이트={max(0, size - cur)}')
    return 0 if running else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=['daemon', 'relay', 'status'])
    p.add_argument('inbox')
    p.add_argument('--state-dir')
    p.add_argument('--interval', type=float, default=15, help='daemon 주기(초)')
    p.add_argument('--remind-min', type=float, default=3, help='blocked가 이 분 넘게 가면 사용자 화면 알림, 같은 간격으로 반복')
    p.add_argument('--stale-min', type=float, default=5, help='relay가 이 분 넘게 안 읽으면 사용자 화면 알림')
    p.add_argument('--quiet-min', type=float, default=3, help='working에서 멈춘 세션이 이 분 동안 그 이름의 INBOX 줄이 없으면 알림')
    p.add_argument('--hb-stale', type=float, default=90, help='relay: heartbeat가 이 초보다 오래되면 감시멈춤')
    p.add_argument('--self-name', help='오케스트레이터 이름(기본: 이 패널의 herdr 이름). 이 이름이 쓴 INBOX 줄은 내보내지 않음')
    args = p.parse_args()
    if not os.path.isfile(args.inbox):
        print(f'없음: {args.inbox}')
        return 1
    return {'daemon': daemon, 'relay': relay, 'status': status_cmd}[args.mode](args)


if __name__ == '__main__':
    sys.exit(main())
