"""Pins Universal Tracker without a YAML (tracker.py): a seed rebuilt from its slot data alone, as the tracker does it,
has the same locations, regions and logic as the seed; a rebuild that differs, or slot data without an option, stops
with a message; and slot data carries every option of the world."""
from typing import Any, Dict, List

from BaseClasses import CollectionState, MultiWorld
from Options import PerGameCommonOptions
from test.general import setup_multiworld
from worlds.AutoWorld import World, call_all

from . import PalworldTestBase
from .. import SLOT_DATA_OPTIONS, PalworldWorld
from ..options import PalworldOptions

# The steps Universal Tracker runs when it rebuilds a seed, in its order (TrackerCore.TMain, Universal Tracker 0.3.8);
# a step World does not define is skipped there too.
TRACKER_STEPS = tuple(step for step in ("generate_early", "create_regions", "create_items", "set_rules",
                                        "connect_entrances", "generate_basic") if hasattr(World, step))
# Options far from the defaults, so a rebuild that ignored slot data would show: another Lock Size, cap, goal size,
# check spacing and Gear Logic. Test seeds set lock_size explicitly (the default is regions).
SEED_OPTIONS = {"lock_size": "areas", "tower_count": 2, "check_level": 30, "level_checks": "every_5",
                "gear_logic": True, "trap_chance": 20}
PLAYER = 1                  # a solo seed: the one player


def rebuild(slot_data: Dict[str, Any]) -> MultiWorld:
    """A seed rebuilt the way Universal Tracker does without a YAML: default options, the slot data in
    re_gen_passthrough, and generation run up to generate_basic."""
    multiworld = setup_multiworld(PalworldWorld, steps=())
    multiworld.generation_is_fake = True
    multiworld.re_gen_passthrough = {PalworldWorld.game: slot_data}
    for step in TRACKER_STEPS:
        call_all(multiworld, step)
    return multiworld


def reachable(multiworld: MultiWorld, item_names: List[str]) -> List[str]:
    """The player's locations with an id that these items (and the events they lead to) reach."""
    state = CollectionState(multiworld)
    for name in item_names:
        state.collect(multiworld.create_item(name, PLAYER), True)
    events = [location for location in multiworld.get_locations(PLAYER) if not location.address]
    state.sweep_for_advancements(locations=events)
    return sorted(location.name for location in multiworld.get_reachable_locations(state, PLAYER) if location.address)


class TestRebuildFromSlotData(PalworldTestBase):
    """A seed with options far from the defaults, rebuilt from its slot data with no YAML."""
    options = SEED_OPTIONS

    def setUp(self) -> None:
        super().setUp()
        self.slot_data = self.world.fill_slot_data()
        self.rebuilt = rebuild(self.slot_data)

    def test_same_locations_and_regions(self):
        self.assertEqual(sorted(loc.name for loc in self.multiworld.get_locations(PLAYER)),
                         sorted(loc.name for loc in self.rebuilt.get_locations(PLAYER)))
        self.assertEqual(sorted(region.name for region in self.multiworld.get_regions(PLAYER)),
                         sorted(region.name for region in self.rebuilt.get_regions(PLAYER)))

    def test_same_slot_data(self):
        """All of it but the seed's name, which belongs to the generation (the tracker's is another)."""
        rebuilt = self.rebuilt.worlds[PLAYER].fill_slot_data()
        self.assertEqual({key: value for key, value in self.slot_data.items() if key != "seed"},
                         {key: value for key, value in rebuilt.items() if key != "seed"})

    def test_same_logic_as_items_arrive(self):
        """The same locations are in logic with no items, and after each quarter of the seed's items (by name)."""
        pool = sorted(item.name for item in self.multiworld.itempool if item.player == PLAYER)
        for quarter in range(5):
            names = pool[:len(pool) * quarter // 4]
            with self.subTest(items=len(names)):
                self.assertEqual(reachable(self.multiworld, names), reachable(self.rebuilt, names))

    def test_a_rebuild_without_slot_data_differs(self):
        """Proves the tests above can fail: the defaults alone give another seed."""
        defaults = setup_multiworld(PalworldWorld, steps=TRACKER_STEPS)
        self.assertNotEqual(sorted(loc.name for loc in self.multiworld.get_locations(PLAYER)),
                            sorted(loc.name for loc in defaults.get_locations(PLAYER)))


class TestRebuildRefusesAnotherSeed(PalworldTestBase):
    """A rebuild whose plan differs from the room's, or slot data without an option, stops and names it."""
    options = SEED_OPTIONS

    def test_another_cap(self):
        slot_data = self.world.fill_slot_data()
        slot_data["check_level"] += 1
        with self.assertRaisesRegex(ValueError, "check_level"):
            rebuild(slot_data)

    def test_another_game_version(self):
        slot_data = self.world.fill_slot_data()
        slot_data["game_version"] = "0.0.0"
        with self.assertRaisesRegex(ValueError, "game_version"):
            rebuild(slot_data)

    def test_an_option_missing(self):
        slot_data = self.world.fill_slot_data()
        del slot_data["options"]["gear_logic"]
        with self.assertRaisesRegex(ValueError, "gear_logic"):
            rebuild(slot_data)


class TestSlotDataHasEveryOption(PalworldTestBase):
    """Every Palworld option (not Archipelago's common ones) goes to slot data, so a new option can't be left out of
    the rebuild."""

    def test_every_option(self):
        ours = set(PalworldOptions.type_hints) - set(PerGameCommonOptions.type_hints)
        self.assertEqual(ours, set(SLOT_DATA_OPTIONS))
