# jongwan-plugins 마켓플레이스

jongwan의 Claude Code 플러그인 마켓플레이스. 열한 개의 플러그인을 제공한다. 목록의 정본은 `.claude-plugin/marketplace.json`이다.

| 플러그인 | 버전 | 구성 | 설명 |
|----------|------|------|------|
| **document-generator** | 2.0.0 | 스킬 1 | doc-writing 스킬. 서비스 설계 문서 묶음(개요·기능 정의·도메인 정의·ERD·핵심 흐름)과 분석·비교·계획·리뷰·절차 문서를 쉬운 말 규칙·시각 스타일·생성기·검토 단계로 작성. 아티팩트·Notion·docs/ 출력. |
| **pr-reviewer** | 1.1.0 | 스킬 1 | 지정한 GitHub PR을 컨벤션·코드(보안·동시성·로직) 두 축으로 분석해 Pn 룰(P1~P5) 우선순위 라벨을 단 단일 PR Review로 게시. `craft:code-reviewer` 페르소나 연동. 리뷰 기준 컨벤션 레포당 1회 확정·저장. |
| **architecture-reviewer** | 1.0.0 | 스킬 1 | APoSD·DDD 관점으로 코드의 아키텍처 품질(복잡도·모듈 깊이·정보 은닉·결합도)을 7축 루브릭으로 진단하거나, 제안한 아키텍처 방향을 현 코드 기준으로 검증. 지적마다 P0~P2 + 개선 스케치. |
| **craft** | 0.2.0 | 에이전트 4 · 스킬 11 | 개발 파이프라인 페르소나 sub agent 4종(verifier·interface-designer·tdd-implementer·code-reviewer)과 오케스트레이션 스킬(triage·diagnosing-bugs·design-it-twice·tdd·implement·test-audit), 마케팅·PM 스킬(marketing-strategy·pm-breakdown·retention-playbook·acquisition-playbook·prd-ticket-writing). |
| **llm-wiki** | 0.2.4 | 스킬 4 | 흩어진 마크다운·AI 세션 기록을 하나의 LLM wiki로 통합(wiki-bootstrap)·가공(wiki-digest)·점검(wiki-lint)·조회(wiki-recall). python3 stdlib만 사용. |
| **agent-workflow** | 0.1.0 | 스킬 2 | 에이전트 작업 위생 — 토큰 낭비를 줄이는 규율(token-efficiency), 최신 `origin/develop` 기준 격리 Git worktree 생성과 작업 경로 고정(worktree). |
| **dlc** | 0.1.0 | 스킬 10 | AI-DLC 방법론의 명시 호출형 생명주기 스킬셋. 라우터(dlc) + 스테이지 9개(init·analyze·intent·practices·requirements·design·plan·build·verify), 프로파일 3개(full·express·bugfix). 산출물·진행 상태를 `docs/dlc/`에 남기고 python3 stdlib 스크립트가 상태 전이·다음 단계 판정·산출물 검사를 맡는다. |
| **ezpz** | 0.1.0 | 스킬 1 | 이지피지. 조건·규칙·흐름이 실제 화면이나 결과에 어떻게 나타나는지 목업·칸 격자·흐름·시간표 그림으로 한 장면씩 보여 주는 그림책 형식 설명 문서(HTML). 표지에 확인할 것, 마지막 장에 조직이 정할 것. 게시 전 점검 스크립트 포함. |
| **breach-watch** | 0.2.0 | 스킬 3 | 최근 국내·해외 해킹 사고(AI 관여 포함)를 근본 원인별로 분류한 버전 관리 카탈로그(사건 85·점검 57)로 현재 시스템을 읽기 전용 점검(breach-audit), 쉬운 HTML 보고서 생성(breach-report), 새 사고 조사·카탈로그 버전 갱신(breach-update). 증분 점검 지원. |
| **herdr-flow** | 0.5.0 | 스킬 8 · agent 7 | Herdr 위에서 오케스트레이터 세션이 계획·지시·대조를, 하위 세션이 구현을 맡는 작업 방식. 진입점(herdr-flow)·계획(herdr-flow-plan, 조사 스킬로 컨텍스트 모으기 포함)·지시서(herdr-flow-brief)·대조(herdr-flow-verify)·승인 게이트(herdr-flow-gate)·설계 토론(herdr-flow-debate)·마무리(herdr-flow-close)·인계(herdr-handoff). 일 종류마다 모델을 정해 둔 페르소나 agent 7개를 새 탭 세션과 서브에이전트에 같이 쓴다. |
| **system-context** | 0.1.1 | 스킬 2 | 설계·구현·버그 분석 전 시스템 조사. 모든 원천에 판정을 남기고 메인 에이전트가 직접 대조한 사실만 `context.md`에 쓴다(system-context). 회사별 원천 목록·읽는 법은 플러그인 밖 프로필에 두고 초기 설정(system-context-init)이 만든다. |

## 구성

```
claude-plugins/
├── .claude-plugin/
│   └── marketplace.json          # 마켓플레이스 카탈로그 (플러그인 11개)
├── document-generator/
│   ├── .claude-plugin/plugin.json
│   └── skills/doc-writing/         # SKILL.md · reference/ · templates/docset/
├── pr-reviewer/
│   ├── .claude-plugin/plugin.json
│   └── skills/pr-reviewer/         # SKILL.md · references/(컨벤션·코드리뷰 기준·게시 형식) · evals/
├── architecture-reviewer/
│   ├── .claude-plugin/plugin.json
│   └── skills/architecture-reviewer/  # SKILL.md · references/(7축 루브릭·red flags·출처) · evals/
├── craft/
│   ├── .claude-plugin/plugin.json
│   ├── README.md
│   ├── agents/                   # verifier · interface-designer · tdd-implementer · code-reviewer
│   └── skills/                   # triage · diagnosing-bugs · design-it-twice · tdd · implement · test-audit
│                                 # marketing-strategy · pm-breakdown · retention-playbook · acquisition-playbook · prd-ticket-writing
├── llm-wiki/
│   ├── .claude-plugin/plugin.json
│   ├── README.md
│   └── skills/                   # wiki-bootstrap · wiki-digest · wiki-lint · wiki-recall (형제로 함께 설치)
├── agent-workflow/
│   ├── .claude-plugin/plugin.json
│   ├── README.md
│   └── skills/                   # token-efficiency · worktree
├── dlc/
│   ├── .claude-plugin/plugin.json
│   ├── README.md
│   ├── evals/                    # claude plugin eval 케이스 8개 + run.sh
│   └── skills/
│       ├── dlc/                  # 라우터 + 공유 스파인(references/, scripts/dlc.py, tests/)
│       ├── dlc-init/  dlc-analyze/  dlc-intent/  dlc-practices/  dlc-requirements/
│       └── dlc-design/  dlc-plan/  dlc-build/  dlc-verify/
├── ezpz/
│   ├── .claude-plugin/plugin.json
│   └── skills/ezpz/                # SKILL.md · templates/book.html · reference/pictures.md · check/check.py · examples/
├── breach-watch/
│   ├── .claude-plugin/plugin.json
│   ├── README.md
│   └── skills/
│       ├── breach-audit/           # SKILL.md · catalog/(사건·점검·버전) · scripts/catalog.py · tests/
│       ├── breach-report/          # SKILL.md · templates/report.html · reference/plain-words.md · check/check.py
│       └── breach-update/          # SKILL.md · references/(출처·채택 기준·스키마)
├── herdr-flow/
│   ├── .claude-plugin/plugin.json
│   ├── README.md
│   ├── agents/                     # 페르소나 7개(implementer·investigator·operator·writer·debater·clerk·watcher)
│   └── skills/
│       ├── herdr-flow/             # 진입점 SKILL.md · shared/(rules·folder-layout·templates) · scripts/(spawn·latest-codex-model·send·ctx·watch·remind-after·wake-at·close)
│       ├── herdr-flow-plan/        # SKILL.md
│       ├── herdr-flow-brief/       # SKILL.md · reference/brief-template.md
│       ├── herdr-flow-verify/      # SKILL.md
│       ├── herdr-flow-gate/        # SKILL.md
│       ├── herdr-flow-debate/      # SKILL.md
│       ├── herdr-flow-close/       # SKILL.md
│       └── herdr-handoff/          # SKILL.md · scripts/context.sh
├── system-context/
│   ├── .claude-plugin/plugin.json
│   ├── README.md
│   └── skills/
│       ├── system-context/         # SKILL.md · references/(프로필 형식·함정·지시서) · assets/context.md · scripts/(context_tool·repo_scan) · tests/
│       └── system-context-init/    # SKILL.md · assets/SKILL.template.md
├── archive/                      # 스킬 이전 버전 보관 — archive/<스킬명>/<교체일>/
├── docs/                         # design/(플러그인 설계) · research/ · review/(설계·구현 리뷰 기록)
└── pr-automator/                 # 마켓플레이스 목록에 없음 — 설치 대상 아님
```

- `pr-automator/`는 폴더와 `plugin.json`이 남아 있지만 craft 플러그인을 추가한 커밋(`d6084d8`)에서 `marketplace.json` 목록에서 빠졌다. `/plugin install`로 설치할 수 없다.
- 로컬에만 두고 커밋하지 않는 것(`.gitignore`): `docs/handoff/`(사내 경로·이메일 포함), `*/evals/results/`(eval 실행 결과), `.omc/`(세션 상태).

## 설치 (다른 PC 포함)

```bash
# 1. 마켓플레이스 추가
/plugin marketplace add JK-Kim4/claude-plugins

# 2. 원하는 플러그인 설치
/plugin install document-generator@jongwan-plugins
/plugin install pr-reviewer@jongwan-plugins
/plugin install architecture-reviewer@jongwan-plugins
/plugin install craft@jongwan-plugins
/plugin install llm-wiki@jongwan-plugins
/plugin install agent-workflow@jongwan-plugins
/plugin install dlc@jongwan-plugins
/plugin install ezpz@jongwan-plugins
/plugin install breach-watch@jongwan-plugins
/plugin install system-context@jongwan-plugins
```

> 로컬 개발·테스트: `/plugin marketplace add <이 저장소를 클론한 경로>`

업데이트:

```bash
/plugin marketplace update jongwan-plugins
claude plugin update <플러그인>@jongwan-plugins   # 설치된 플러그인을 새 버전으로. 재시작 후 적용
```

Codex·Gemini CLI 등 다른 에이전트는 스킬만 `npx skills add JK-Kim4/claude-plugins --skill <스킬명> --agent <에이전트>`로 설치한다. 플러그인별 절차와 제약은 `craft/README.md`, `dlc/README.md`.

## 사용

- **document-generator**: "문서 만들어줘", "설계 문서", "ERD", "보고서", "상세 버전" 등으로 자동 트리거. 직접 호출: `/document-generator:doc-writing`
  - 2.0.0에서 스킬을 `document-generator`에서 `doc-writing`으로 교체했다. 이전 버전은 `archive/document-generator/2026-11-02/`.
- **pr-reviewer**: "이 PR 리뷰해줘", "PR #123 코드리뷰 코멘트 달아줘", "PR 컨벤션 점검" 등으로 트리거. 직접 호출: `/pr-reviewer:pr-reviewer`
  - 전제: git 레포 + `gh` 설치·인증. 대상 PR 번호/URL이 필요하다.
- **architecture-reviewer**: "이 모듈 아키텍처 리뷰해줘", "이 디렉터리 구조 점검", "이런 구조로 바꾸려는데 괜찮아?" 등으로 트리거. 직접 호출: `/architecture-reviewer:architecture-reviewer`
  - 진단 모드(지정 대상의 현 구조)와 방향 검증 모드(제안을 현 코드 기준으로 검증)를 지원한다.
- **craft**: 스킬이 상황에 맞는 페르소나 agent(`craft:verifier` 등)를 스폰한다. `triage`·`implement`는 자동 트리거 없이 `/craft:triage`·`/craft:implement`로 부른다. 나머지 스킬은 "진단해줘", "TDD로", "리텐션 전략 세워줘" 등으로 트리거. 페르소나·스킬 표는 `craft/README.md`.
- **llm-wiki**: "지식베이스 만들어줘", "이 세션 정리해줘", "위키 점검", "전에 어떻게 했더라" 등으로 트리거. 연산별 설명은 `llm-wiki/README.md`.
- **agent-workflow**: `token-efficiency`는 도구를 쓰는 모든 작업에 적용된다. `worktree`는 사용자가 명시적으로 호출했을 때만 동작한다.
- **dlc**: 자동 트리거 없음. `/dlc:dlc`(안내), `/dlc:dlc --all`(전체 진행), `/dlc:dlc-init` 등 스테이지 스킬을 이름으로 부른다. Codex CLI는 `$dlc-init`. 설치·호출·제약 표는 `dlc/README.md`.

- **ezpz**: 자동 트리거를 좁혀 두었다. 프롬프트에 "ezpz", "이지피지", "그림책"을 적거나 `/ezpz:ezpz`로 부를 때만 동작하고, 일반 문서 요청은 document-generator가 맡는다. 게시 전 `python3 -I <스킬 경로>/check/check.py <파일>`이 0건이어야 한다.

- **herdr-flow**: 하위 세션 기동·감시는 Herdr 패널 안에서만 동작한다. 스킬은 "작업 이어서", "계획 세워줘", "하위 세션 만들어서 맡겨", "결과 대조해", "머지해", "둘이 논의해서", "마무리하자" 등으로 트리거, `herdr-handoff`는 `/herdr-flow:herdr-handoff`로 직접 부른다. 페르소나는 `cc --agent herdr-flow:<페르소나>`(새 탭)나 Agent 도구 `herdr-flow:<페르소나>`(서브에이전트)로 쓴다. 구성·전제는 `herdr-flow/README.md`.

- **system-context**: 회사·프로젝트마다 처음 한 번 "이 회사에서 쓸 수 있게 해줘" 또는 `/system-context:system-context-init`으로 프로필 스킬(`<이름>-context`)을 만든다. 그다음부터는 "컨텍스트 모아줘", "사전 조사", "영향 범위 조사"로 프로필 스킬이 불린다. 프로필에는 내부 정보가 들어가므로 공개 저장소에 올리지 않는다. 설명은 `system-context/README.md`.

## 스킬 버전 관리

플러그인의 `skills/` 아래에는 최신 버전만 둔다. 스킬을 고치는 PR에서 이전 버전을 `archive/<스킬명>/<YYYY-MM-DD>/`로 옮기고 `plugin.json` 버전을 올린다. 절차와 보관 목록은 [`archive/README.md`](archive/README.md).

## 검증

```bash
claude plugin validate .   # 클론 루트에서
```

스크립트가 있는 플러그인은 테스트도 돌린다. 명령은 `llm-wiki/README.md`의 테스트 절, `dlc/README.md`의 검증 절.
