# archive — 스킬 이전 버전 보관

플러그인의 `skills/` 아래에는 **최신 버전만** 둔다. 스킬을 고쳐 이전 버전이 밀려나면, 그 이전 버전을 여기에 통째로 옮겨 보관한다. 이전 버전을 찾을 때 git 이력을 뒤지지 않고 이 디렉터리에서 바로 꺼내 쓰기 위한 것이다.

## 구조

```
archive/<스킬명>/<YYYY-MM-DD>/   교체되기 직전의 스킬 디렉터리 전체(SKILL.md·references·scripts·tests)
```

- `<YYYY-MM-DD>`는 그 버전이 **교체된 날**(교체 PR 병합일)이다. 같은 날 두 번 교체되면 `2026-09-13-2`처럼 순번을 붙인다.
- 스킬 디렉터리는 내용을 고치지 않고 그대로 옮긴다. `__pycache__` 같은 실행 산출물은 넣지 않는다.

## 보관 절차

1. 스킬을 고치는 PR에서, 수정 전에 현재 스킬 디렉터리를 `archive/<스킬명>/<교체일>/`로 복사한다.
2. 아래 목록에 한 줄 추가한다.
3. 같은 PR에서 스킬을 고치고 플러그인 버전(`plugin.json`)을 올린다.

## 목록

| 스킬 | 보관 디렉터리 | 플러그인·버전 | 교체한 변경 |
|---|---|---|---|
| `wiki-lint` | [`wiki-lint/2026-09-13/`](wiki-lint/2026-09-13/) | llm-wiki 0.2.1 | #6 — 깨진 링크에 「외부(위키 밖)」 분류 추가(llm-wiki 0.2.4) |
| `document-generator` | [`document-generator/2026-11-02/`](document-generator/2026-11-02/) | document-generator 1.5.0 | #11 — 스킬을 `doc-writing`으로 교체(document-generator 2.0.0) |
| `herdr-flow`(공용 묶음) | [`herdr-flow/2026-11-18/`](herdr-flow/2026-11-18/) | herdr-flow 0.2.0 | 페르소나·체크리스트 기록 주체 변경, 진입점 SKILL.md 추가(herdr-flow 0.3.0) |
| `herdr-flow-brief` | [`herdr-flow-brief/2026-11-18/`](herdr-flow-brief/2026-11-18/) | herdr-flow 0.2.0 | 모델 대신 페르소나로 세션 기동, 하위 세션은 체크리스트에 쓰지 않음(herdr-flow 0.3.0) |
| `herdr-flow-verify` | [`herdr-flow-verify/2026-11-18/`](herdr-flow-verify/2026-11-18/) | herdr-flow 0.2.0 | 오케스트레이터가 done 기록, 약속한 후속 예약·운영 세션 화면 확인(herdr-flow 0.3.0) |
| `herdr-handoff` | [`herdr-handoff/2026-11-18/`](herdr-handoff/2026-11-18/) | herdr-flow 0.2.0 | 공용 디렉터리 설명 문구만 변경(herdr-flow 0.3.0) |
| `herdr-handoff` | [`herdr-handoff/2026-12-02/`](herdr-handoff/2026-12-02/) | herdr-flow 0.3.0 | 인계가 끝나면 앞 세션 탭과 역할을 다한 하위 세션을 기본으로 닫음(herdr-flow 0.3.1) |
| `herdr-flow`(공용 묶음) | [`herdr-flow/2026-12-07/`](herdr-flow/2026-12-07/) | herdr-flow 0.3.2 | 감시를 `watch.py`(daemon·relay, blocked 감지, 화면 알림)로 교체, 하위 세션 AskUserQuestion 금지·[대기 재알림](herdr-flow 0.4.0) |
| `herdr-flow-verify` | [`herdr-flow-verify/2026-12-07/`](herdr-flow-verify/2026-12-07/) | herdr-flow 0.3.2 | 감시 켜는 법·유지 기준·BLOCKED 처리 표(herdr-flow 0.4.0) |
| `herdr-flow-brief` | [`herdr-flow-brief/2026-12-07/`](herdr-flow-brief/2026-12-07/) | herdr-flow 0.3.2 | 기동 턴에 감시 켜기, 지시서 고정 절에 질문 금지·재알림·확인 창 피하기(herdr-flow 0.4.0) |
| `herdr-flow-close` | [`herdr-flow-close/2026-12-07/`](herdr-flow-close/2026-12-07/) | herdr-flow 0.3.2 | 감시는 하위 세션을 모두 닫은 뒤 멈춤(herdr-flow 0.4.0) |
| `herdr-handoff` | [`herdr-handoff/2026-12-07/`](herdr-handoff/2026-12-07/) | herdr-flow 0.3.2 | 인계 때 감시 daemon 넘기는 순서(herdr-flow 0.4.0) |
| `herdr-flow`(공용 묶음) | [`herdr-flow/2026-12-02/`](herdr-flow/2026-12-02/) | herdr-flow 0.3.0 | 공용 규칙: 인계를 끝낸 세션은 자기 탭도 닫음, 유지는 프롬프트로 지정한 것만(herdr-flow 0.3.1) |
| `herdr-flow-close` | [`herdr-flow-close/2026-12-02/`](herdr-flow-close/2026-12-02/) | herdr-flow 0.3.0 | 역할을 다한 하위 세션은 묻지 않고 닫는다는 문구(herdr-flow 0.3.1) |
| `herdr-flow-plan` | [`herdr-flow-plan/2026-12-24/`](herdr-flow-plan/2026-12-24/) | herdr-flow 0.4.1 | 인터뷰 앞에 「컨텍스트 모으기」 절 추가, 절 번호 하나씩 밀림(herdr-flow 0.5.0) |
| `herdr-flow`(공용 묶음) | [`herdr-flow/2026-12-24/`](herdr-flow/2026-12-24/) | herdr-flow 0.4.1 | 작업 폴더에 `context.md`, 계획 틀에서 사실 번호 참조(herdr-flow 0.5.0) |
| `system-context` | [`system-context/2026-12-24/`](system-context/2026-12-24/) | system-context 0.1.0 | 다른 스킬의 한 단계로 불렸을 때의 결과 위치·규모 확인·돌아가기, 「진행 중인 변경」 절(system-context 0.1.1) |
| `system-context-init` | [`system-context-init/2026-12-24/`](system-context-init/2026-12-24/) | system-context 0.1.0 | 프로필 스킬 템플릿이 받은 인자를 모두 넘김(system-context 0.1.1) |

## 주의

- 여기 있는 `SKILL.md`는 마켓플레이스에 등록되지 않는다. `marketplace.json`은 플러그인 디렉터리만 가리킨다.
- `npx skills add JK-Kim4/claude-plugins`는 저장소 전체에서 `SKILL.md`를 찾는다. skills CLI 1.5.26에서는 같은 이름이 둘이어도 목록에 하나만 나오고 `--skill wiki-lint` 설치 시 플러그인 쪽 최신 버전이 설치됐다(2026-09-14 실측). 이 선택 규칙은 문서화된 계약이 아니므로 CLI 버전이 바뀌면 다시 확인한다.
