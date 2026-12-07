#!/usr/bin/env bash
# [대기]를 남긴 하위 세션이 스스로 깨어나기 위한 타이머. N분 기다렸다가 한 줄을 출력하고 끝난다.
# Bash run_in_background로 건다(샌드박스 안에서 돈다). 끝나면 그 세션이 깨어난다.
# 사용: remind-after.sh <분> <깨울 때 할 일 한 줄>
set -euo pipefail
min=${1:?분}; msg=${2:?할 일}
[[ "$min" =~ ^[0-9]+$ ]] || { echo "분은 정수: $min"; exit 1; }
/bin/sleep $(( 10#$min * 60 ))
echo "$(date '+%m/%d %H:%M') KST — ${min}분 지남: ${msg}"
