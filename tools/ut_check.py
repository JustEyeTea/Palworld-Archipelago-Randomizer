"""The Python half of ut_check.sh, which tests Universal Tracker against a real room: works out the right answer from
the seed itself, lists each step's checks to send, and compares Universal Tracker's list with the answer.
    <AP venv python> tools/ut_check.py truth <players folder> <output folder> <seed> <steps> <truth.json>
        (from the Archipelago folder) generates the seed and writes, for each step, the locations in logic
    python3 tools/ut_check.py send <truth.json> <step> <names.txt>     the checks step <step> adds, one per line
    python3 tools/ut_check.py compare <truth.json> <step> <UT log>     exits 1 unless UT listed exactly the answer
Step 0 checks nothing; each later step also checks every location that was in logic at the step before.
Tests: none; it is itself a test tool, run by ut_check.sh by hand."""
import json
import os
import sys

PLAYER = 1                              # a solo seed: the one player
UT_LINE_PREFIX = "ERROR:Client:"        # UT --list prints each location through its logger at the ERROR level

# truth.json, written by write_truth and read by the other two commands:
#   {"all_locations": [every location name with an id],
#    "steps": [{"checked": [names checked before this step], "in_logic": [names UT should list]}, ...]}


def in_logic(multiworld, checked_names):
    """The player's unchecked locations (with an id) reachable with the items of the checked ones, after the events
    are swept: what Universal Tracker computes (TrackerCore.updateTracker, Universal Tracker 0.3.8)."""
    from BaseClasses import CollectionState
    state = CollectionState(multiworld)
    for name in checked_names:
        location = multiworld.get_location(name, PLAYER)
        state.collect(location.item, True, location)
    events = [location for location in multiworld.get_locations(PLAYER) if not location.address]
    state.sweep_for_advancements(locations=events)
    return sorted(location.name for location in multiworld.get_reachable_locations(state, PLAYER)
                  if location.address and location.name not in checked_names)


def write_truth(players, output, seed, steps, truth_path):
    """Generates the seed into the output folder (run from the Archipelago folder) and writes truth.json."""
    os.environ.setdefault("SKIP_REQUIREMENTS_UPDATE", "1")
    sys.path.insert(0, os.getcwd())
    sys.argv = ["Generate.py", "--player_files_path", players, "--outputpath", output, "--seed", seed,
                "--spoiler", "1"]
    import Generate
    import Main
    multiworld = Main.main(*Generate.main())
    checked, result = [], []
    for _ in range(int(steps)):
        reachable = in_logic(multiworld, set(checked))
        result.append({"checked": list(checked), "in_logic": reachable})
        checked += reachable
    all_names = sorted(location.name for location in multiworld.get_locations(PLAYER) if location.address)
    with open(truth_path, "w", encoding="utf-8") as out:
        json.dump({"all_locations": all_names, "steps": result}, out, indent=1)
    print("truth: " + ", ".join(f"step {i}: {len(step['in_logic'])} in logic after {len(step['checked'])} checked"
                                for i, step in enumerate(result)))


def read_steps(truth_path):
    """truth.json's contents."""
    with open(truth_path, encoding="utf-8") as truth_file:
        return json.load(truth_file)


def write_send_list(truth_path, step, names_path):
    """Writes the checks that step <step> adds to the ones before it, one name per line (none for step 0)."""
    steps = read_steps(truth_path)["steps"]
    step = int(step)
    new = steps[step]["checked"][len(steps[step - 1]["checked"]):] if step else []
    with open(names_path, "w", encoding="utf-8") as out:
        out.write("\n".join(new))


def listed_lines(log_path):
    """The lines UT's client logger printed, without the logger's prefix."""
    with open(log_path, encoding="utf-8") as log:
        return [line.strip()[len(UT_LINE_PREFIX):] for line in log if line.startswith(UT_LINE_PREFIX)]


def compare(truth_path, step, log_path):
    """Prints the step's verdict; returns whether UT listed exactly the locations in logic."""
    truth_file = read_steps(truth_path)
    truth = truth_file["steps"][int(step)]["in_logic"]
    known = set(truth_file["all_locations"])
    lines = listed_lines(log_path)
    listed = sorted({line for line in lines if line in known})
    missing, extra = sorted(set(truth) - set(listed)), sorted(set(listed) - set(truth))
    ok = not missing and not extra
    print(f"step {step}: truth {len(truth)}, UT listed {len(listed)}, missing {len(missing)}, extra {len(extra)}"
          f" -> {'MATCH' if ok else 'DIFFERENT'}")
    if not ok:
        print("  missing: " + ", ".join(missing[:15]))
        print("  extra: " + ", ".join(extra[:15]))
        print("  UT's other lines: " + " | ".join(line for line in lines if line not in known)[:600])
    return ok


COMMANDS = {"truth": (write_truth, 5), "send": (write_send_list, 3), "compare": (compare, 3)}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS or len(sys.argv) - 2 != COMMANDS[sys.argv[1]][1]:
        sys.exit(__doc__)
    command, _ = COMMANDS[sys.argv[1]]
    answer = command(*sys.argv[2:])
    sys.exit(1 if answer is False else 0)
