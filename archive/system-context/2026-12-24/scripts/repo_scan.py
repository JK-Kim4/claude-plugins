#!/usr/bin/env python3
"""프로필의 모든 저장소를 원격 기본 브랜치에서 검색한다.

작업 트리는 옛 브랜치에 멈춰 있을 수 있어 읽지 않는다. 비밀값이 있는
저장소도 있으므로 줄 내용은 출력하지 않고 파일 경로와 개수만 낸다.

  repo_scan.py --profile <폴더> 'cancel|취소'
  repo_scan.py --profile <폴더> --no-fetch --only api,web --files 30 'cancel'
  repo_scan.py --profile <폴더> --only api --open 'cancel'
      열린 PR이 바꾼 파일도 검색. gh로 PR을 못 읽으면 최근 60일의 합쳐지지 않은 브랜치로 대신한다
"""
import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

EXCLUDE = [f":(exclude,glob)**/{p}" for p in (
    "*.lock", "package-lock.json", "pnpm-lock.yaml", "*.min.js", "*.svg",
    "node_modules/**", "dist/**", ".yarn/**",
)]
MAX_BRANCHES = 40
BRANCH_DAYS = 60
# 짧은 목록에 실제로 도는 코드가 먼저 보이도록 뒤로 미룬다.
SECONDARY = ("test", "spec", "docs/", "fixtures", ".md", ".claude/")


def run(cmd, timeout=100):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
        return p.returncode, p.stdout, p.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", f"{timeout}초 초과"
    except FileNotFoundError:
        return 127, "", f"{cmd[0]} 명령이 없음"


def git(repo, *args):
    return run(["git", "-c", "core.quotepath=off", "-C", str(repo), *args])


def last(text):
    return (text.splitlines() or ["?"])[-1][:160]


def find_repos(profile):
    """원격 주소가 같은 클론·작업 트리는 하나로 합친다."""
    paths = []
    for root in profile["repos"]["roots"]:
        root = Path(root).expanduser()
        paths += [root] if (root / ".git").exists() else sorted(p for p in root.iterdir() if p.is_dir())
    paths += [Path(p).expanduser() for p in profile["repos"]["extra"]]
    repos = {}
    for path in paths:
        if not (path / ".git").exists():
            continue
        parts = git(path, "remote", "get-url", "origin")[1].strip().removesuffix(".git").replace(":", "/").split("/")
        name = "/".join(parts[-2:]) if len(parts) >= 2 else path.name
        if name not in repos or (path / ".git").is_dir():
            repos[name] = path
    return repos


def grep(path, pattern, ref, pathspec):
    code, out, err = git(path, "grep", "-I", "-i", "-E", "-c", "-e", pattern, ref, "--", *pathspec)
    hits = {}
    for line in out.splitlines():
        file, _, count = line.removeprefix(ref + ":").rpartition(":")
        hits[file] = int(count)
    return code, hits, err


def open_prs(name):
    """열린 PR의 브랜치 → 표시 이름. 읽지 못하면 None(없음과 구분한다)."""
    code, out, _ = run(["gh", "pr", "list", "-R", name, "--state", "open", "--limit", "200",
                        "--json", "number,title,headRefName,isCrossRepository"])
    if code:
        return None
    return {f"origin/{p['headRefName']}": f"PR #{p['number']} {p['title'][:60]}" for p in json.loads(out) if not p["isCrossRepository"]}


def scan_open(name, path, pattern, base, exclude):
    """열린 PR(못 읽으면 합쳐지지 않은 브랜치)마다, 바꾼 파일 중 걸린 것."""
    found, notes = [], []
    prs = open_prs(name)
    code, out, err = git(path, "for-each-ref", "refs/remotes/origin", f"--no-merged={base}", "--sort=-committerdate",
                         "--format=%(refname:short)\t%(committerdate:unix)\t%(committerdate:short)")
    if code:
        return found, ["브랜치 목록 실패: " + last(err)]
    recent = [l.split("\t") for l in out.splitlines()]
    recent = [b for b in recent if len(b) == 3]
    if prs is None:
        recent = [b for b in recent if time.time() - int(b[1]) < BRANCH_DAYS * 86400]
        notes.append(f"열린 PR을 읽지 못해 최근 {BRANCH_DAYS}일의 합쳐지지 않은 브랜치로 대신함(이미 배포된 것이 섞일 수 있음)")
    else:
        absent = set(prs) - {b[0] for b in recent}
        if absent:
            notes.append("브랜치가 없어 검색하지 못한 열린 PR: " + ", ".join(sorted(prs[r] for r in absent)[:5]))
        recent = [b for b in recent if b[0] in prs]
    if len(recent) > MAX_BRANCHES:
        notes.append(f"열린 변경 {len(recent)}개 중 최근 {MAX_BRANCHES}개만 검색")
    for ref, _, day in recent[:MAX_BRANCHES]:
        code, out, err = git(path, "diff", "--name-only", "--no-renames", "--diff-filter=d", f"{base}...{ref}", "--", ".", *exclude)
        if code:
            notes.append(f"{ref}: 비교 실패: {last(err)}")
            continue
        files = out.splitlines()
        hits = {}
        for i in range(0, len(files), 500):
            code, part, err = grep(path, pattern, ref, [f":(literal){f}" for f in files[i:i + 500]])
            if code > 1:
                notes.append(f"{ref}: 검색 실패: {last(err)}")
            hits.update(part)
        if hits:
            found.append(((prs or {}).get(ref, "") + f" [{ref}]", day, hits))
    return found, notes


def scan(name, path, pattern, fetch, exclude, want_open):
    r = {"name": name, "path": path, "hits": {}, "branches": [], "error": "", "warn": []}
    has_remote = git(path, "remote", "get-url", "origin")[0] == 0
    if has_remote and fetch:
        code, _, err = git(path, "fetch", "-q", "origin")
        if code:
            r["warn"].append("fetch 실패, 전에 받은 내용으로 검색: " + last(err))
    code, out, _ = git(path, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if code and has_remote and fetch:
        git(path, "remote", "set-head", "origin", "--auto")
        code, out, _ = git(path, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    r["ref"] = out.strip() if code == 0 else "HEAD"
    if code:
        r["warn"].append("원격 기본 브랜치를 몰라 로컬 HEAD를 검색")
    code, out, _ = git(path, "log", "-1", "--format=%h %cs", r["ref"])
    if code:
        r["error"] = "커밋이 없음"
        return r
    r["head"] = out.strip()
    # 부분 클론에서는 grep이 빠진 파일을 하나씩 받는다. diff로 한 번에 받아 둔다.
    if r["ref"] != "HEAD":
        git(path, "diff", "--no-ext-diff", "HEAD", r["ref"])
    code, r["hits"], err = grep(path, pattern, r["ref"], [".", *exclude])
    if code > 1:
        r["error"] = "검색 실패: " + last(err)
        return r
    if err:
        r["warn"].append("grep: " + last(err))
    if want_open and r["ref"] != "HEAD":
        r["branches"], notes = scan_open(name, path, pattern, r["ref"], exclude)
        r["warn"] += notes
    return r


def org_repos(orgs):
    names, errors = {}, []
    for org in orgs:
        code, out, err = run(["gh", "repo", "list", org, "--limit", "400", "--no-archived", "--json", "nameWithOwner,pushedAt"])
        if code:
            errors.append(f"{org}: {last(err)}")
        else:
            names.update({x["nameWithOwner"]: x["pushedAt"][:10] for x in json.loads(out)})
    return names, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", required=True, help="프로필 폴더")
    ap.add_argument("pattern", help="확장 정규식, 대소문자 무시")
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--files", type=int, default=6, help="저장소마다 보여 줄 파일 수(기본 6)")
    ap.add_argument("--only", default="", help="저장소 이름, 쉼표로 구분")
    ap.add_argument("--open", action="store_true", help="열린 PR이 바꾼 파일도 검색")
    a = ap.parse_args()

    profile = json.loads((Path(a.profile).expanduser() / "profile.json").read_text(encoding="utf-8"))
    repos = find_repos(profile)
    short = lambda n: n.split("/")[-1]
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    unknown = only - {short(n) for n in repos}
    if unknown:
        sys.exit(f"--only에 없는 저장소: {', '.join(sorted(unknown))}")
    targets = {n: p for n, p in repos.items() if not only or short(n) in only}
    if not targets:
        sys.exit("프로필의 repos에서 git 저장소를 찾지 못함")

    exclude = EXCLUDE + [f":(exclude,glob){p}" for p in profile["repos"].get("exclude", [])]
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(lambda kv: scan(*kv, a.pattern, not a.no_fetch, exclude, a.open), targets.items()))
    hit = sorted((r for r in results if r["hits"]), key=lambda r: -len(r["hits"]))
    failed = [r for r in results if r["error"]]
    empty = [r for r in results if not r["hits"] and not r["error"]]

    print(f"검색어: {a.pattern}\n로컬 저장소 {len(targets)}개 중 {len(results) - len(failed)}개를 검색함\n")
    print(f"## 걸린 저장소 ({len(hit)})")
    for r in hit:
        print(f"\n{r['name']}  {r['ref']} @ {r['head']}  파일 {len(r['hits'])}  줄 {sum(r['hits'].values())}\n  {r['path']}")
        top = sorted(r["hits"].items(), key=lambda kv: (any(s in kv[0].lower() for s in SECONDARY), -kv[1]))
        for file, count in top[: a.files]:
            print(f"    {count:>4}  {file}")
        if len(top) > a.files:
            print(f"    ... {len(top) - a.files}개 더 (--only {short(r['name'])} --files {len(top)})")
    print(f"\n## 안 걸린 저장소 ({len(empty)})\n" + (", ".join(short(r["name"]) for r in empty) or "없음"))
    if a.open:
        print("\n## 열린 변경에서 걸린 것 (바꾼 파일만. 지금 동작이 아니다)")
        for r in results:
            for ref, day, hits in r["branches"]:
                print(f"  {r['name']}  {ref.strip()} ({day})  파일 {len(hits)}: " + ", ".join(sorted(hits)[: a.files]) + (" ..." if len(hits) > a.files else ""))
        if not any(r["branches"] for r in results):
            print("  없음")
    if failed:
        print("\n## 검색 못 함")
        for r in failed:
            print(f"  {r['name']}: {r['error']}")
    if any(r["warn"] for r in results):
        print("\n## 경고")
        for r in results:
            for w in r["warn"]:
                print(f"  {r['name']}: {w}")
    orgs = profile["repos"]["github_orgs"]
    if orgs and not only:
        names, errors = org_repos(orgs)
        absent = sorted(((d, n) for n, d in names.items() if n not in repos), reverse=True)
        print(f"\n## GitHub에 있지만 클론되지 않은 저장소 ({len(absent)}), 최근 push 순. `gh search code`로 찾는다")
        print(", ".join(f"{n} ({d})" for d, n in absent[:25]) + (" ..." if len(absent) > 25 else ""))
        for e in errors:
            print(f"  조회 실패, 이 목록은 완전하지 않음: {e}")
    return 1 if len(failed) == len(results) else 0


if __name__ == "__main__":
    sys.exit(main())
