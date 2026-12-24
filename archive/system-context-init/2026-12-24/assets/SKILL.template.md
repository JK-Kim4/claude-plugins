---
name: <이름>-context
description: <회사·프로젝트> 시스템이 지금 어떻게 동작하는지 설계·구현·버그 분석 전에 조사한다. <주요 원천 나열>을 모두 확인하고, 확인한 사실만 context.md 한 장에 남긴다. "컨텍스트 모아줘", "사전 조사", "어떻게 동작하는지 파악", "영향 범위 조사", <이 회사에서 쓰는 말>이라고 하거나, 아직 읽지 않은 동작을 건드리는 작업을 시작할 때 쓴다. 한 가지만 찾는 조회나 끝난 변경의 리뷰에는 쓰지 않는다.
argument-hint: "[작업 설명·티켓·작업 폴더]"
---

# <이름>-context

<회사·프로젝트>용 프로필이다. 절차는 공용 스킬에 있다.

1. Skill 도구로 `system-context:system-context`를 부른다. 인자는 이 SKILL.md가 있는 폴더의 절대 경로와 사용자의 요청 원문이다.
2. 없다고 나오면 설치 명령을 알려 주고 멈춘다. 절차를 짐작해서 대신하지 않는다.
   ```
   /plugin marketplace add JK-Kim4/claude-plugins
   /plugin install system-context@jongwan-plugins
   ```

## 이 환경에서만 지키는 것

- <공용 절차에 더하거나 바꾸는 것. 없으면 이 절을 지운다>
