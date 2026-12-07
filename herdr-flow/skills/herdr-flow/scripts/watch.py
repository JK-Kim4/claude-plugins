#!/usr/bin/env python3
"""herdr-flow 오케스트레이터 감시 — INBOX 새 줄과 하위 세션 blocked(권한·질문 창)를 한 곳으로 모은다.

두 부분으로 나눈다. herdr 소켓은 Claude Code 샌드박스 안에서 막히고, Monitor는 샌드박스를 끌 수 없으며
30분마다 끝나기 때문이다.

  daemon  샌드박스 밖, Bash run_in_background로 한 번 켠다(만료 없음).
          INBOX를 매번 파일 전체로 다시 읽어(덧붙이기·다시 쓰기 모두) 새 줄을 찾고,
          `herdr agent list`로 같은 워크스페이스 하위 세션의 상태 변화(blocked 등)를 찾아
          <상태 폴더>/events.log에 한 줄씩 쌓는다.
          blocked가 오래가거나, 쌓인 알림을 아무도 읽지 않거나, [대기 재알림] 줄이 오면
          `herdr notification show`로 사용자 화면에 직접 알린다(오케스트레이터가 못 볼 때의 마지막 안전장치).
  relay   Monitor로 켠다(샌드박스 안에서 돈다. herdr를 부르지 않는다).
          events.log에서 아직 안 넘긴 줄만 내보낸다. 넘긴 위치를 파일에 남기므로
          Monitor가 만료돼 다시 켜도 그 사이 줄을 잃지 않는다. daemon이 멈추면 그것도 알린다.
  status  daemon 살아 있는지, 마지막 heartbeat, 안 넘긴 알림 수를 한 번 출력.

사용:
  watch.py daemon <INBOX.md> [--interval 15] [--remind-min 3] [--stale-min 5] [--state-dir D]
  watch.py relay  <INBOX.md> [--state-dir D]
  watch.py status <INBOX.md> [--state-dir D]
상태 폴더 기본값: <INBOX가 있는 폴더>/.watch/
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
import time

EXCERPT_LINES = 10
EXCERPT_CHARS = 600
LINE_CHARS = 600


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
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return default


# ---------- INBOX 새 줄 찾기 (테스트 대상) ----------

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


def is_self_line(line, self_name):
    return bool(self_name) and f'[{self_name}]' in line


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
    text = ' | '.join(lines[-EXCERPT_LINES:])
    return text[:EXCERPT_CHARS]


def notify(title, body):
    try:
        herdr('notification', 'show', title, '--body', body[:300], '--sound', 'request', timeout=10)
    except Exception:
        pass


def label(a):
    return a.get('name') or a.get('pane_id')


# ---------- daemon ----------

def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def daemon(args):
    sd = state_dir(args)
    os.makedirs(sd, exist_ok=True)
    pidf = os.path.join(sd, 'daemon.pid')
    old = read_text(pidf).strip()
    if old.isdigit() and int(old) != os.getpid() and pid_alive(int(old)):
        print(f'이미 실행 중 pid={old} (상태 폴더 {sd}). 새로 켜지 않는다.', flush=True)
        return 0

    my_pane = os.environ.get('HERDR_PANE_ID', '')
    my_ws = my_pane.split(':')[0] if my_pane else ''
    if os.environ.get('HERDR_ENV') != '1' or not my_pane:
        print('herdr_env=0 — Herdr 패널 안에서 켜야 한다', flush=True)
        return 1

    agents, err = list_agents()
    if agents is None:
        print(f'herdr agent list 실패: {err} — 샌드박스 밖에서 켰는지 볼 것(Bash dangerouslyDisableSandbox)', flush=True)
        return 3
    me = next((a for a in agents if a.get('pane_id') == my_pane), {})
    self_name = args.self_name or me.get('name') or ''

    atomic_write(pidf, str(os.getpid()))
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
        emit('감시시작', f'INBOX 기준 {len(read_text(args.inbox).splitlines())}줄, 오케스트레이터 {self_name or my_pane}, 워크스페이스 {my_ws}')
    else:
        emit('감시시작', f'지난 기준 이후 INBOX 새 줄부터 이어서, 오케스트레이터 {self_name or my_pane}')

    status = {}            # pane -> agent_status
    names = {}             # pane -> 표시 이름
    blocked_since = {}     # pane -> 시각
    blocked_notified = {}  # pane -> 마지막 알림 시각
    herdr_fail = False
    behind_since = None
    behind_notified = 0.0
    first = True

    while True:
        t = time.time()
        atomic_write(hb_path, str(int(t)))

        # 1) INBOX — 파일 전체를 다시 읽어 지난 내용과 비교
        cur = read_text(args.inbox)
        prev = read_text(snap_path)
        if cur != prev:
            for line in new_lines(prev, cur):
                if is_self_line(line, self_name):
                    continue
                emit('INBOX', line[:LINE_CHARS])
                if '[대기 재알림]' in line:
                    emit('재알림', '답 없는 [대기] — 사용자 화면에도 알림')
                    notify('herdr-flow: 답 없는 [대기]', line[:300])
            atomic_write(snap_path, cur)

        # 2) 하위 세션 상태
        agents, err = list_agents()
        if agents is None:
            if not herdr_fail:
                emit('감시오류', f'herdr agent list 실패: {err}')
                herdr_fail = True
        else:
            if herdr_fail:
                emit('감시복구', 'herdr agent list 다시 됨')
                herdr_fail = False
            if not any(a.get('pane_id') == my_pane for a in agents):
                emit('감시끝', '오케스트레이터 패널이 사라짐 — daemon 종료')
                return 0
            seen = set()
            for a in agents:
                pane = a.get('pane_id')
                if not pane or pane == my_pane or a.get('workspace_id') != my_ws:
                    continue
                seen.add(pane)
                st = a.get('agent_status')
                old_st = status.get(pane)
                names[pane] = label(a)
                if old_st is None and not first:
                    emit('새세션', f'{label(a)}({pane}) {st}')
                if st == 'blocked' and old_st != 'blocked':
                    blocked_since[pane] = t
                    blocked_notified[pane] = 0.0
                    emit('BLOCKED', f'{label(a)}({pane}) 권한·질문 창에서 멈춤 — 화면: {screen_excerpt(pane)}')
                elif st == 'blocked':
                    mins = (t - blocked_since[pane]) / 60
                    if mins >= args.remind_min and t - blocked_notified[pane] >= args.remind_min * 60:
                        blocked_notified[pane] = t
                        emit('BLOCKED지속', f'{label(a)}({pane}) {int(mins)}분째 멈춤 — 사용자 화면에도 알림')
                        notify(f'herdr-flow: {label(a)} {int(mins)}분째 창에서 멈춤', screen_excerpt(pane))
                elif old_st == 'blocked':
                    blocked_since.pop(pane, None)
                    emit('풀림', f'{label(a)}({pane}) blocked → {st}')
                status[pane] = st
            for pane in list(status):
                if pane not in seen:
                    emit('사라짐', f'{names.get(pane, pane)}({pane}) 탭 닫힘·세션 끝')
                    status.pop(pane)
                    blocked_since.pop(pane, None)
            first = False

        # 3) 쌓인 알림을 아무도 안 읽으면(relay가 꺼짐) 사용자에게 직접 알림
        try:
            size = os.path.getsize(events)
        except FileNotFoundError:
            size = 0
        delivered = int(read_text(cursor_path, '0').strip() or 0)
        if delivered < size:
            behind_since = behind_since or t
            if t - behind_since >= args.stale_min * 60 and t - behind_notified >= args.stale_min * 60:
                behind_notified = t
                emit('relay미수신', f'{int((t - behind_since) / 60)}분째 안 읽힘 — 사용자 화면에 알림')
                notify('herdr-flow: 오케스트레이터가 감시 알림을 안 읽음',
                       f'{int((t - behind_since) / 60)}분째 쌓임 — 오케스트레이터 탭에서 relay(Monitor)를 다시 켜야 함. {events}')
        else:
            behind_since = None

        time.sleep(args.interval)


# ---------- relay ----------

def relay(args):
    sd = state_dir(args)
    os.makedirs(sd, exist_ok=True)
    events = os.path.join(sd, 'events.log')
    cursor_path = os.path.join(sd, 'relay.cursor')
    hb_path = os.path.join(sd, 'heartbeat')
    stale_sec = max(60, args.hb_stale)
    hb_bad = None  # None=모름, True=멈춤 알림 냄, False=정상
    if not os.path.exists(cursor_path) and os.path.exists(events):
        # 처음 켠 relay(인계받은 새 오케스트레이터 등): 옛 알림 전체 대신 마지막 20줄부터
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
        try:
            size = os.path.getsize(events)
        except FileNotFoundError:
            size = 0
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
    pid = read_text(os.path.join(sd, 'daemon.pid')).strip()
    hb = read_text(os.path.join(sd, 'heartbeat')).strip()
    events = os.path.join(sd, 'events.log')
    size = os.path.getsize(events) if os.path.exists(events) else 0
    cur = int(read_text(os.path.join(sd, 'relay.cursor'), '0').strip() or 0)
    alive = pid.isdigit() and pid_alive(int(pid))
    age = f'{int(time.time() - int(hb))}초 전' if hb.isdigit() else '없음'
    print(f'state={sd} daemon_pid={pid or "없음"} alive={alive} heartbeat={age} 안넘긴바이트={max(0, size - cur)}')
    return 0 if alive else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=['daemon', 'relay', 'status'])
    p.add_argument('inbox')
    p.add_argument('--state-dir')
    p.add_argument('--interval', type=float, default=15, help='daemon 주기(초)')
    p.add_argument('--remind-min', type=float, default=3, help='blocked가 이 분 넘게 가면 사용자 화면 알림, 같은 간격으로 반복')
    p.add_argument('--stale-min', type=float, default=5, help='relay가 이 분 넘게 안 읽으면 사용자 화면 알림')
    p.add_argument('--hb-stale', type=float, default=90, help='relay: heartbeat가 이 초보다 오래되면 감시멈춤')
    p.add_argument('--self-name', help='오케스트레이터 이름(기본: 이 패널의 herdr 이름). 이 이름의 INBOX 줄은 내보내지 않음')
    args = p.parse_args()
    if not os.path.isfile(args.inbox):
        print(f'없음: {args.inbox}')
        return 1
    return {'daemon': daemon, 'relay': relay, 'status': status_cmd}[args.mode](args)


if __name__ == '__main__':
    sys.exit(main())
