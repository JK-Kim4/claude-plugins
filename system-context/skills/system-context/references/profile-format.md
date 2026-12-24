# 프로필 형식 (버전 1)

프로필은 플러그인 밖에 있는 스킬 폴더 하나다. 한 PC에서만 쓰면 `~/.claude/skills/<이름>-context/`, 팀과 같이 쓰면 그 프로젝트의 `.claude/skills/<이름>-context/`에 둔다. **공개 저장소에 올리지 않는다.** 내부 저장소 이름, 주소, 문서 ID가 들어간다.

```
<이름>-context/
├── SKILL.md       # 언제 부르는지 + 공용 스킬을 이 폴더로 부르라는 지시
├── profile.json
└── sources.md
```

## profile.json

```json
{
  "format": 1,
  "name": "acme",
  "output": "~/work/<YYMMDD>-<주제>/context.md",
  "repos": {
    "roots": ["~/work/acme"],
    "extra": ["~/docs/acme-handbook"],
    "github_orgs": ["acme"],
    "exclude": ["wiki/data/**"]
  },
  "sources": [
    {"id": "code", "name": "코드 전체 저장소", "when": "always", "checked": "2026-01-15"},
    {"id": "tickets", "name": "이슈 트래커", "when": "티켓이 있거나 전에 바뀐 영역일 때", "checked": null}
  ]
}
```

| 필드 | 뜻 |
|---|---|
| `format` | 형식 버전. 공용 스킬이 아는 버전과 다르면 검사에서 멈춘다 |
| `name` | 프로필 이름 |
| `output` | 결과 문서를 둘 곳 |
| `repos.roots` | 저장소가 모여 있는 폴더, 또는 저장소 하나의 경로. 폴더면 바로 아래만 본다 |
| `repos.extra` | 그 밖의 저장소 경로(없으면 빈 배열) |
| `repos.github_orgs` | 클론되지 않은 저장소를 찾을 GitHub 조직. 관계없는 저장소가 섞인 개인 계정이면 빈 배열 |
| `repos.exclude` | 검색에서 뺄 경로(선택). 저장소 루트 기준 git glob. 데이터 덤프처럼 결과를 덮는 것만 |
| `sources[].id` | 영문 소문자·숫자·`-`. `sources.md`에 백틱으로 감싼 같은 id가 있어야 한다 |
| `sources[].when` | `always`면 모든 작업에서 읽는다. 아니면 읽는 조건을 문장으로 |
| `sources[].checked` | 마지막으로 읽기에 성공한 날짜. 시험하지 않았으면 `null` |

`always` 원천이 하나 이상 있어야 한다.

## sources.md

제목 네 개가 있어야 한다.

| 제목 | 내용 |
|---|---|
| `## 읽는 법` | 원천마다 `` `id` ``, 무엇을 알 수 있나, 그대로 실행할 명령이나 도구 |
| `## 함정` | 이 환경에서 실제로 걸린 것. 날짜와 증거를 붙인다 |
| `## 하지 않는 호출` | 발송·결제·삭제처럼 부르면 안 되는 것, 비용이 드는 조회, 비밀값이 있는 곳 |
| `## 믿는 순서` | 원천이 서로 다를 때의 순서. 「실제 동작」과 「정책」을 따로 |

영어 프로필이면 `## How to read`, `## Traps`, `## Never call`, `## Order of trust`를 쓴다.

찾아봤지만 이 환경에 없는 종류는 `## 없는 것` 절(선택)에 적는다. 다음 사람이 다시 찾지 않고, 나중에 생기면 원천으로 옮긴다.

비밀값은 쓰지 않는다. 어디에서 관리하는지만 쓴다.

## 변경 기록

| 버전 | 바뀐 것 |
|---|---|
| 1 | 처음 |
