#!/usr/bin/env bash

set -euo pipefail

if ! command -v curl >/dev/null 2>&1; then
  echo "Error: curl is required"
  exit 1
fi

if ! command -v jq >/dev/null 2>&1; then
  echo "Error: jq is required"
  exit 1
fi

: "${GITEA_BASE_URL:?Set GITEA_BASE_URL, e.g. https://gitea.example.com}"
: "${GITEA_TOKEN:?Set GITEA_TOKEN}"
: "${GITEA_OWNER:?Set GITEA_OWNER, e.g. sunhanwu}"
: "${GITEA_REPO:?Set GITEA_REPO, e.g. TimeAssistant}"

API_BASE="${GITEA_BASE_URL%/}/api/v1/repos/${GITEA_OWNER}/${GITEA_REPO}/labels"

create_label() {
  local name="$1"
  local color="$2"
  local description="$3"

  local exists
  exists=$(curl -sS -H "Authorization: token ${GITEA_TOKEN}" "${API_BASE}" | jq -r --arg name "$name" '.[] | select(.name == $name) | .name')

  if [[ "$exists" == "$name" ]]; then
    echo "skip: ${name} (already exists)"
    return
  fi

  curl -sS -X POST "${API_BASE}" \
    -H "Authorization: token ${GITEA_TOKEN}" \
    -H "Content-Type: application/json" \
    -d "$(jq -nc --arg n "$name" --arg c "$color" --arg d "$description" '{name:$n,color:$c,description:$d}')" >/dev/null

  echo "create: ${name}"
}

create_label "type/requirement" "#0052CC" "Requirement issue"
create_label "type/design" "#1D76DB" "Feature design issue"
create_label "type/task" "#0E8A16" "Development task issue"
create_label "type/bug" "#D73A4A" "Bug issue"
create_label "type/release" "#5319E7" "Release tracking issue"

create_label "status/triage" "#FBCA04" "In triage"
create_label "status/design" "#FFD580" "In design"
create_label "status/dev" "#C2E0FF" "In development"
create_label "status/code-review" "#BFDADC" "In code review"
create_label "status/testing" "#BFE5BF" "In testing"
create_label "status/released" "#0E8A16" "Released"
create_label "status/blocked" "#B60205" "Blocked"

create_label "priority/P0" "#B60205" "Highest priority"
create_label "priority/P1" "#D93F0B" "High priority"
create_label "priority/P2" "#FBCA04" "Medium priority"
create_label "priority/P3" "#0E8A16" "Low priority"

create_label "severity/S0" "#B60205" "Critical severity"
create_label "severity/S1" "#D93F0B" "High severity"
create_label "severity/S2" "#FBCA04" "Medium severity"
create_label "severity/S3" "#0E8A16" "Low severity"

create_label "kind/hotfix" "#E99695" "Hotfix change"
create_label "kind/refactor" "#C5DEF5" "Refactor change"
create_label "risk/high" "#B60205" "High risk"
create_label "risk/low" "#0E8A16" "Low risk"

echo "Done."
