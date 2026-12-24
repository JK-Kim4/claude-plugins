#!/usr/bin/env python3
"""프로필과 결과 문서를 검사한다.

  context_tool.py check-profile <프로필 폴더>
  context_tool.py table <프로필 폴더>                 결과 문서의 원천 표 행을 출력
  context_tool.py check-context <프로필 폴더> <context.md>

오류가 있으면 종료 코드 1.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

FORMAT = 1
HEADINGS = {
    "읽는 법": "How to read",
    "함정": "Traps",
    "하지 않는 호출": "Never call",
    "믿는 순서": "Order of trust",
}
VERDICTS = ("읽음", "해당 없음", "못 읽음")
STALE_DAYS = 90


def expand(p):
    return Path(p).expanduser()


def load_profile(folder):
    path = expand(folder) / "profile.json"
    if not path.is_file():
        sys.exit(f"오류: {path} 없음. system-context-init으로 프로필을 만든다")
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        sys.exit(f"오류: {path} JSON 형식이 틀림: {e}")
    if not isinstance(profile, dict):
        sys.exit(f"오류: {path} 맨 바깥은 객체여야 함")
    return profile


def check_profile(folder, profile):
    errors, warnings = [], []
    if profile.get("format") != FORMAT:
        errors.append(f"format이 {profile.get('format')!r}. 이 스킬은 {FORMAT}만 안다(references/profile-format.md 변경 기록)")
    for key in ("name", "output"):
        if not isinstance(profile.get(key), str) or not profile[key].strip():
            errors.append(f"{key}가 비어 있음")

    repos = profile.get("repos")
    if not isinstance(repos, dict):
        errors.append("repos가 없음")
        repos = {}
    for key in ("roots", "extra", "github_orgs"):
        if not isinstance(repos.get(key), list):
            errors.append(f"repos.{key}는 배열이어야 함(없으면 [])")
    for key in ("roots", "extra"):
        for p in repos.get(key) or []:
            if not expand(p).is_dir():
                errors.append(f"repos.{key}: {p} 폴더 없음")

    if not isinstance(repos.get("exclude", []), list):
        errors.append("repos.exclude는 배열이어야 함")

    notes_path = expand(folder) / "sources.md"
    notes = notes_path.read_text(encoding="utf-8") if notes_path.is_file() else ""
    if not notes:
        errors.append("sources.md가 없거나 비어 있음")
    for ko, en in HEADINGS.items():
        m = re.search(rf"^## (?:{ko}|{en})\s*$(.*?)(?=^## |\Z)", notes, re.M | re.S)
        if notes and (not m or not m.group(1).strip()):
            errors.append(f"sources.md에 「## {ko}」(또는 「## {en}」) 절이 없거나 비어 있음")

    sources = profile.get("sources")
    if not isinstance(sources, list) or not sources:
        return errors + ["sources가 비어 있음"], warnings
    seen_ids, seen_names = set(), set()
    for i, s in enumerate(sources, 1):
        sid, name = str(s.get("id", "")), str(s.get("name", "")).strip()
        label = sid or f"{i}번째 원천"
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", sid):
            errors.append(f"{label}: id는 영문 소문자·숫자·-만")
        if sid in seen_ids or name in seen_names:
            errors.append(f"{label}: id나 name이 겹침")
        seen_ids.add(sid)
        seen_names.add(name)
        if not name or "|" in name:
            errors.append(f"{label}: name이 비었거나 |가 들어 있음")
        if not str(s.get("when", "")).strip():
            errors.append(f"{label}: when이 비어 있음(always 또는 조건 문장)")
        if notes and f"`{sid}`" not in notes:
            errors.append(f"{label}: sources.md에 `{sid}` 읽는 법이 없음")
        checked = s.get("checked")
        if checked is None:
            warnings.append(f"{label}: 읽기를 시험한 적 없음")
        else:
            try:
                age = (date.today() - date.fromisoformat(checked)).days
                if age > STALE_DAYS:
                    warnings.append(f"{label}: 마지막 시험이 {age}일 전")
            except (TypeError, ValueError):
                errors.append(f"{label}: checked는 YYYY-MM-DD 또는 null")
    if not any(s.get("when") == "always" for s in sources):
        errors.append("when이 always인 원천이 하나도 없음")
    return errors, warnings


def cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def section(text, title):
    # 앞에 번호를 붙인 제목(「## 4. 확인한 사실」)도 받는다.
    m = re.search(rf"^## (?:\d+\. )?{re.escape(title)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1) if m else None


def rows(block):
    lines = [l for l in block.splitlines() if l.strip().startswith("|")]
    table = [cells(l) for l in lines]
    return [r for r in table if r and not all(re.fullmatch(r":?-+:?", c) for c in r)]


def check_context(profile, text):
    errors = []
    bare = re.sub(r"<!--.*?-->|`[^`]*`", "", text, flags=re.S)
    left = sorted(set(re.findall(r"<[^<>\n]*[가-힣][^<>\n]*>", bare)))
    if left:
        errors.append("템플릿 빈칸이 남음: " + ", ".join(left[:5]))

    scope = section(text, "찾아본 범위")
    if scope is None:
        errors.append("「## 찾아본 범위」 절이 없음")
    else:
        by_name = {re.sub(r"^\d+\s+", "", r[0]): r for r in rows(scope)}
        for s in profile["sources"]:
            r = by_name.get(s["name"])
            if r is None:
                errors.append(f"원천 「{s['name']}」 행이 없음")
                continue
            verdict = r[1] if len(r) > 1 else ""
            if verdict not in VERDICTS:
                errors.append(f"원천 「{s['name']}」 판정이 {verdict or '빈칸'}({' / '.join(VERDICTS)} 중 하나)")
            elif len(r) < 3 or not r[2]:
                errors.append(f"원천 「{s['name']}」 {verdict}: 읽은 것이나 이유가 비어 있음")

    facts = section(text, "확인한 사실")
    fact_rows = [r for r in rows(facts or "") if r[0] != "번호"]
    if not fact_rows:
        errors.append("「확인한 사실」이 비어 있음")
    for r in fact_rows:
        if len(r) < 4 or not all(r[:4]):
            errors.append(f"사실 {r[0] or '?'}: 근거나 직접 한 일이 비어 있음")

    unknown = section(text, "미확인")
    if unknown is None:
        errors.append("「## 미확인」 절이 없음")
    for r in rows(unknown or ""):
        if r[0] != "무엇" and (len(r) < 3 or not r[2]):
            errors.append(f"미확인 「{r[0][:30]}」: 확인하는 방법이 비어 있음")
    return errors


def report(errors, warnings=()):
    for w in warnings:
        print(f"경고: {w}")
    for e in errors:
        print(f"오류: {e}")
    print(f"오류 {len(errors)}개, 경고 {len(warnings)}개")
    return 1 if errors else 0


def main(argv):
    want = {"check-profile": 2, "table": 2, "check-context": 3}
    if not argv or want.get(argv[0]) != len(argv):
        print(__doc__)
        return 2
    profile = load_profile(argv[1])
    if argv[0] == "check-profile":
        return report(*check_profile(argv[1], profile))
    errors, _ = check_profile(argv[1], profile)
    if errors:
        print("프로필부터 고친다")
        return report(errors)
    if argv[0] == "table":
        for s in profile["sources"]:
            hint = "" if s["when"] == "always" else f"<읽는 조건: {s['when']}>"
            print(f"| {s['name']} |  | {hint} |  |")
        return 0
    path = expand(argv[2])
    if not path.is_file():
        sys.exit(f"오류: {path} 없음")
    return report(check_context(profile, path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
