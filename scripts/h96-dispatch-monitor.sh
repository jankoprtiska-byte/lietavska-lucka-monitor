#!/usr/bin/env bash
set -Eeuo pipefail

REPO="jankoprtiska-byte/lietavska-lucka-monitor"
WORKFLOW="${WORKFLOW_FILE:?WORKFLOW_FILE is required}"
TIMEOUT_SECONDS="${TIMEOUT_SECONDS:-1800}"
MAX_ATTEMPTS="${MAX_ATTEMPTS:-3}"
POLL_SECONDS="${POLL_SECONDS:-15}"

log() { printf '[%s] %s\n' "$(date --iso-8601=seconds)" "$*"; }
command -v gh >/dev/null || { log "ERROR: GitHub CLI (gh) is not installed."; exit 2; }
gh auth status >/dev/null 2>&1 || { log "ERROR: gh is not authenticated for this service user."; exit 2; }

for attempt in $(seq 1 "$MAX_ATTEMPTS"); do
  dispatched_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  log "Dispatching $WORKFLOW (attempt $attempt/$MAX_ATTEMPTS)."
  gh workflow run "$WORKFLOW" --repo "$REPO" --ref main

  run_id=""
  for _ in $(seq 1 24); do
    run_id="$(gh run list --repo "$REPO" --workflow "$WORKFLOW" --event workflow_dispatch --limit 20 --json databaseId,createdAt --jq '.[] | select(.createdAt >= "'"$dispatched_at"'") | .databaseId' | head -n 1 || true)"
    [ -n "$run_id" ] && break
    sleep 5
  done

  if [ -z "$run_id" ]; then
    log "ERROR: GitHub did not expose a run for this dispatch within 120 seconds."
  else
    log "GitHub accepted dispatch as run $run_id; waiting up to $TIMEOUT_SECONDS seconds."
    deadline=$(( $(date +%s) + TIMEOUT_SECONDS ))
    while [ "$(date +%s)" -lt "$deadline" ]; do
      state="$(gh run view "$run_id" --repo "$REPO" --json status,conclusion --jq '[.status,.conclusion] | @tsv' 2>/dev/null || true)"
      status="${state%%$'\t'*}"
      conclusion="${state#*$'\t'}"
      if [ "$status" = "completed" ]; then
        if [ "$conclusion" = "success" ]; then
          log "SUCCESS: workflow run $run_id completed successfully."
          exit 0
        fi
        log "ERROR: workflow run $run_id completed with conclusion '$conclusion'."
        break
      fi
      sleep "$POLL_SECONDS"
    done
    if [ "$status" != "completed" ]; then
      log "ERROR: workflow run $run_id did not complete before timeout."
    fi
  fi

  if [ "$attempt" -lt "$MAX_ATTEMPTS" ]; then
    log "Retrying in 60 seconds."
    sleep 60
  fi
done

log "FAILED: $WORKFLOW did not complete successfully after $MAX_ATTEMPTS attempts."
exit 1
