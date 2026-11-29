"""Universal Tracker without a YAML: the tracker rebuilds the player's seed from the seed's slot data (the options
fill_slot_data sends, in __init__.py). With ut_can_gen_without_yaml set it never reads a Palworld YAML, even one in its
Players folder. A real generation never reads this. PalworldWorld takes these from TrackerRebuild.
Tests: test_tracker.py (TestRebuildFromSlotData, TestRebuildRefusesAnotherSeed, TestSlotDataHasEveryOption)."""
from typing import Any, Dict, Iterable, Optional


class TrackerRebuild:
    """PalworldWorld's Universal Tracker hooks (one of its base classes). Universal Tracker sees
    ut_can_gen_without_yaml, calls interpret_slot_data with the room's slot data, then runs generation again from an
    empty YAML with that slot data in multiworld.re_gen_passthrough; generate_early calls take_tracker_options first."""
    ut_can_gen_without_yaml = True

    @staticmethod
    def interpret_slot_data(slot_data: Dict[str, Any]) -> Dict[str, Any]:
        """Universal Tracker's hook: the slot data to rebuild the seed from, unchanged (all of it is needed)."""
        return slot_data

    def tracker_slot_data(self) -> Optional[Dict[str, Any]]:
        """The seed's slot data when Universal Tracker is rebuilding it without a YAML, else None."""
        return getattr(self.multiworld, "re_gen_passthrough", {}).get(self.game)

    def take_tracker_options(self, option_names: Iterable[str]) -> None:
        """Inside Universal Tracker without a YAML: sets each named option to the seed's value from slot data, in place
        of the empty YAML's defaults. A seed whose slot data lacks one (made by an older APWorld) stops the rebuild
        with the option's name, as a guess would show the player the wrong checks. (That older APWorld, installed,
        doesn't rebuild from slot data, so Universal Tracker reads the player's YAML again.)"""
        slot_data = self.tracker_slot_data()
        if slot_data is None:
            return
        sent = slot_data["options"]
        for name in option_names:
            if name not in sent:
                raise ValueError(f"Palworld: the seed's slot data has no option {name}, so Universal Tracker can't "
                                 f"rebuild it; install the Palworld APWorld the seed was made with")
            getattr(self.options, name).value = sent[name]

    def check_tracker_rebuild(self) -> None:
        """Inside Universal Tracker without a YAML: stops the rebuild if it worked out a different seed plan from the
        one the room was made with (another Palworld version's tables, or another APWorld's logic), naming what
        differs, as it would show the player the wrong checks. Only plan_in_slot_data's keys can be compared: a
        change of logic that leaves them alone goes unseen."""
        slot_data = self.tracker_slot_data()
        if slot_data is None:
            return
        ours = self.plan_in_slot_data()
        differ = [key for key, value in ours.items() if slot_data.get(key) != value]
        if differ:
            raise ValueError("Palworld: Universal Tracker's rebuild of this seed differs from the room's in "
                             + ", ".join(f"{key} (room {slot_data.get(key)!r}, rebuild {ours[key]!r})"
                                         for key in differ)
                             + "; install the Palworld APWorld the seed was made with")
