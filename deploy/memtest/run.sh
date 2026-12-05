#!/usr/bin/env bash
# Run one scan of the "heavy" fixture site with the worker held to 1 GB, then print the
# worker's peak memory, the scan's per-stage timings, and whether anything was OOM-killed.
#
# Big picture: the M9 D3 proof (deploy/README.md, "Memory proof"). It uses Docker only, scans
# only the local fixture site, and leaves the containers running so you can look around; stop
# them with:  docker compose -f deploy/memtest/docker-compose.yml down -v
set -euo pipefail

cd "$(dirname "$0")"
compose=(docker compose -f docker-compose.yml)
api="http://127.0.0.1:8100"

# Start fresh, so the peak we read belongs to this scan's worker only.
"${compose[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
"${compose[@]}" up -d --build

# Wait for the API (it starts after the migration step).
for _ in $(seq 1 90); do
  curl -fsS "$api/api/health" >/dev/null 2>&1 && break
  sleep 2
done
curl -fsS "$api/api/health" >/dev/null

# Ask for a scan of the fixture site, then poll until it is done or failed.
scan_id=$(curl -fsS -X POST "$api/api/scans" -H 'content-type: application/json' \
  -d '{"url":"http://heavy-site:8080/"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
echo "scan $scan_id started"
started=$(date +%s)
status=queued
while [[ "$status" == queued || "$status" == running ]]; do
  sleep 5
  status=$(curl -fsS "$api/api/scans/$scan_id" | python3 -c 'import json,sys; print(json.load(sys.stdin)["status"])')
  echo "  $(( $(date +%s) - started ))s: $status"
  if (( $(date +%s) - started > 900 )); then echo "gave up waiting"; break; fi
done

echo
echo "== scan =="
curl -fsS "$api/api/scans/$scan_id" | python3 -c '
import json, sys
scan = json.load(sys.stdin)
print("status", scan["status"], "| pages", scan["pages_scanned"], "of", scan["pages_found"], "| score", scan["score"])
if scan["error"]:
    print("note:", scan["error"])'
echo "stage timings:"
"${compose[@]}" exec -T db psql -U adrian -d adrian -At \
  -c "select jsonb_pretty(stage_timings) from scans where id = '$scan_id'"

echo
echo "== worker container memory (limit 1 GB) =="
# An OOM kill stops the worker, and `exec` needs a running container, so look first.
worker_id=$("${compose[@]}" ps -a -q worker)
if [ "$(docker inspect --format '{{.State.Running}}' "$worker_id")" = true ]; then
  # cgroup v2 keeps the container's exact high-water mark, which no sampler can miss.
  "${compose[@]}" exec -T worker sh -c '
    peak=$(cat /sys/fs/cgroup/memory.peak 2>/dev/null || echo "")
    if [ -n "$peak" ]; then echo "peak: $((peak / 1048576)) MB"; else echo "peak: unavailable (needs cgroup v2)"; fi
    echo "swap peak: $(( $(cat /sys/fs/cgroup/memory.swap.peak 2>/dev/null || echo 0) / 1048576 )) MB"
    grep -E "^(oom|oom_kill) " /sys/fs/cgroup/memory.events 2>/dev/null || true'
else
  echo "worker is not running (exit code $(docker inspect --format '{{.State.ExitCode}}' "$worker_id")), so its cgroup peak can't be read"
fi
echo "OOM-killed: $(docker inspect --format '{{.State.OOMKilled}}' "$worker_id")"
echo "video requests served by the fixture (must be 0): $("${compose[@]}" logs heavy-site | grep -c 'VIDEO REQUESTED' || true)"
