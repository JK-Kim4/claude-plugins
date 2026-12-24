# system-context

설계·구현·버그 분석을 시작하기 전에, 그 작업이 건드리는 시스템이 **지금 어떻게 동작하는지** 조사해 `context.md` 한 장으로 남긴다.

- 프로필에 적힌 원천(코드, 문서, 운영 데이터, 로그, 티켓…)마다 읽음 / 해당 없음 / 못 읽음 판정을 남긴다. 빠진 원천이 있으면 검사 스크립트가 오류를 낸다.
- 읽기는 서브 에이전트에 나눠 맡긴다. 보고된 주장은 메인 에이전트가 원천을 직접 연 뒤에만 사실로 쓴다.
- 조사만 한다. 계획·설계 제안·코드 수정은 하지 않는다.

## 공용과 회사별

| | 어디에 | 담는 것 |
|---|---|---|
| 공용 스킬 | 이 플러그인 | 절차, 지시서, 템플릿, 검사·검색 스크립트 |
| 프로필 스킬 `<이름>-context` | `~/.claude/skills/` 또는 비공개 프로젝트의 `.claude/skills/` | 원천 목록, 읽는 명령, 함정, 하지 않는 호출, 믿는 순서 |

플러그인은 업데이트하면 새 버전으로 바뀌므로 회사별 내용을 여기에 쓰지 않는다. **프로필에는 내부 저장소 이름·주소·문서 ID가 들어가므로 공개 저장소에 올리지 않는다.**

## 시작하기

```bash
/plugin marketplace add JK-Kim4/claude-plugins
/plugin install system-context@jongwan-plugins
```

1. `/system-context:system-context-init <회사 이름>`: 연결된 도구와 저장소를 찾아 원천 후보를 제안하고, 읽기를 시험하고, 고른 원천으로 프로필을 만든다.
2. 작업을 시작할 때 "컨텍스트 모아줘", "사전 조사", 또는 `/<이름>-context <작업>`.

프로필 형식은 [`profile-format.md`](skills/system-context/references/profile-format.md).

## 전제

- `git`, `python3`(3.9 이상, 표준 라이브러리만). 클론되지 않은 저장소 목록은 `gh`가 있을 때만 나온다.
- 저장소 검색은 `git fetch`를 한다(원격 참조만 갱신, 작업 트리는 그대로).

## 알아 둘 것

- 프로필 스킬이 공용 스킬을 부르는 것은 지시문이다. 코드의 상속처럼 강제되지 않는다. 대신 프로필 형식 버전과 빠진 항목을 `context_tool.py check-profile`이, 결과 문서의 빈칸과 빠진 원천을 `check-context`가 잡는다.
- 메인 에이전트가 정말 원천을 열었는지는 스크립트가 알 수 없다. 「직접 한 일」 칸을 사람이 본다.
- 서브 에이전트를 쓰는 조사는 토큰을 많이 쓴다. 첫 시험(4개)에서 합계 약 180만 토큰이었다.

## 테스트

```bash
cd system-context/skills/system-context && python3 -m unittest discover -s tests
claude plugin validate ./system-context   # 클론 루트에서
```
