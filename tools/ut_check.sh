#!/usr/bin/env bash
# Universal Tracker against a real room: generates a seed with this checkout's APWorld, hosts it locally, and at each
# step (0: nothing checked; then every check in logic at the step before) runs UT's text mode (--nogui --list) and
# compares its list with the seed's own answer (ut_check.py). Exits 1 if any step differs.
#   UT_APWORLD=<tracker.apworld> tools/ut_check.sh <yaml|yamlless> [seed]
# yamlless: UT's Players folder is empty, so UT must rebuild the seed from slot data (apworld/palworld/tracker.py).
# yaml: the player's YAML is in the Players folder too. UT ignores it for a world that sets ut_can_gen_without_yaml, as
# Palworld does, so this shows a YAML there does no harm; it would test UT's reading of YAMLs only for an APWorld
# without that flag. UT_APWORLD is Universal Tracker's release file
# (github.com/FarisTheAncient/Archipelago, releases); AP_DIR as for the other tools. Archipelago's Players folder and
# custom_worlds are put back as they were. Tests: none; it is itself a test, run by hand.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=$(pwd)
mode=${1:-}
seed=${2:-1}
ap=${AP_DIR:-$(tools/ap_dir.sh)}
ut_apworld=${UT_APWORLD:?set UT_APWORLD to the tracker.apworld of a Universal Tracker release}
port=38291                  # a port of its own, so a test room on Archipelago's usual 38281 can keep running
steps=3                     # nothing checked, then two rounds of checks
ut_timeout=300              # seconds UT may take to connect, rebuild the seed and print its list
py="$ap/.venv/bin/python"
export SKIP_REQUIREMENTS_UPDATE=1

[ "$mode" = yaml ] || [ "$mode" = yamlless ] || { echo "usage: tools/ut_check.sh <yaml|yamlless> [seed]"; exit 2; }
# Both are made and removed here, so one already there would be lost.
for own in "$ap/Players" "$ap/custom_worlds/tracker.apworld"; do
  [ ! -e "$own" ] || { echo "$own exists; move it away first"; exit 2; }
done
! ss -ltn | grep -q ":$port " || { echo "port $port is in use (an old room?); stop it first"; exit 2; }
work=$(mktemp -d)
mkdir -p "$work/players" "$work/out" "$ap/custom_worlds"
installed="$ap/custom_worlds/palworld.apworld"
if [ -f "$installed" ]; then cp "$installed" "$work/palworld.apworld.before"; fi
server_pid=""
put_back() {
  [ -n "$server_pid" ] && kill "$server_pid" 2>/dev/null || true
  if [ -f "$work/palworld.apworld.before" ]; then
    cp "$work/palworld.apworld.before" "$installed"
  else
    rm -f "$installed"
  fi
  rm -f "$ap/custom_worlds/tracker.apworld" "$ap/Players/test.yaml"
  rmdir "$ap/Players" 2>/dev/null || true
  echo "logs: $work"
}
trap put_back EXIT

AP_DIR="$ap" "$py" tools/build_apworld.py "$installed" > /dev/null
cp "$ut_apworld" "$ap/custom_worlds/tracker.apworld"
# Options far from the defaults, so a rebuild that ignored slot data would show (test_tracker.py's SEED_OPTIONS).
cat > "$work/players/test.yaml" <<'EOF'
name: Tester
game: Palworld
Palworld:
  lock_size: areas
  tower_count: 2
  check_level: 30
  level_checks: every_5
  gear_logic: true
  trap_chance: 20
EOF
(cd "$ap" && "$py" "$repo/tools/ut_check.py" truth "$work/players" "$work/out" "$seed" "$steps" "$work/truth.json") \
  > "$work/generate.log" 2>&1 || { tail -20 "$work/generate.log"; exit 1; }
grep '^truth:' "$work/generate.log"

(cd "$ap" && exec "$py" MultiServer.py --host 127.0.0.1 --port "$port" "$(ls "$work"/out/*.zip)" \
   < /dev/null > "$work/server.log" 2>&1) &
server_pid=$!
for _ in $(seq 60); do ss -ltn | grep -q ":$port " && break; sleep 0.5; done
ss -ltn | grep -q ":$port " || { echo "the room did not start"; tail "$work/server.log"; exit 1; }

# UT reads its Players folder even without a YAML (a real install always has one; a missing one opens a folder picker).
mkdir -p "$ap/Players"
if [ "$mode" = yaml ]; then cp "$work/players/test.yaml" "$ap/Players/test.yaml"; fi
fails=0
for step in $(seq 0 $((steps - 1))); do
  python3 -I tools/ut_check.py send "$work/truth.json" "$step" "$work/send-$step.txt"
  if [ -s "$work/send-$step.txt" ]; then
    mapfile -t names < "$work/send-$step.txt"
    "$py" tools/send_checks.py "ws://127.0.0.1:$port" Tester "" "${names[@]}" > "$work/send-$step.log" 2>&1 \
      || { echo "step $step: sending the checks failed"; tail "$work/send-$step.log"; exit 1; }
  fi
  (cd "$ap" && timeout "$ut_timeout" "$py" -c 'import sys, ModuleUpdate, worlds
from worlds.tracker.TrackerClient import launch
launch(*sys.argv[1:])' --nogui --list --name Tester --connect "ws://127.0.0.1:$port") > "$work/ut-$step.log" 2>&1 \
    || echo "step $step: UT exited non-zero or timed out (its log: $work/ut-$step.log)"
  python3 -I tools/ut_check.py compare "$work/truth.json" "$step" "$work/ut-$step.log" || fails=$((fails + 1))
done
if [ "$fails" -eq 0 ]; then
  echo "UT ($mode) matches the seed at all $steps steps"
else
  echo "UT ($mode): $fails of $steps steps differ"
  exit 1
fi
