from test.bases import WorldTestBase

from ..items import GAME, ITEMS, KEYS, PROGRESSIVE
from ..locations import FLAG_TO_LOCATION, LOCATIONS


class LunaTest(WorldTestBase):
    game = GAME

    def test_counts(self) -> None:
        self.assertEqual(len(self.multiworld.itempool), len(self.multiworld.get_unfilled_locations(self.player)))

    def test_goal_needs_everything_important(self) -> None:
        self.collect_all_but([PROGRESSIVE, "Victory"])
        self.assertBeatable(False)

    def test_needed_keys(self) -> None:
        for key in KEYS:
            with self.subTest(key):
                state = self.multiworld.get_all_state(False)
                state.prog_items[self.player][key] = 0
                state.stale[self.player] = True
                state.reachable_regions[self.player].clear()
                state.blocked_connections[self.player].clear()
                needed = key in ("Yellow Key", "Green Key", "Purple Key") or key == "Fire Ward" and self.world.has_extra
                self.assertEqual(state.can_reach_location("Final Boss", self.player), not needed)

    def test_red_key_not_needed(self) -> None:
        self.collect_by_name(PROGRESSIVE)
        self.assertTrue(self.can_reach_location("Stage 1 - Boss"))
        self.assertTrue(self.can_reach_location("Stage 2 - Yellow Key"))


class ShopTest(LunaTest):
    options = {"shopsanity": True}


class NoSlideTest(LunaTest):
    options = {"start_with_slide": False}


class ShopNoSlideTest(LunaTest):
    options = {"shopsanity": True, "start_with_slide": False}


class DataTest(WorldTestBase):
    game = GAME

    def test_flags_unique(self) -> None:
        flags = [d.flag for d in LOCATIONS.values() if d.flag is not None]
        self.assertEqual(len(flags), len(set(flags)))
        self.assertEqual(len(FLAG_TO_LOCATION), len(flags))
        self.assertEqual(sum(d.count for n, d in ITEMS.items()) , 35)


class TrashOffTest(LunaTest):
    options = {"trash_cans": "off"}


class TrashAnythingTest(LunaTest):
    options = {"trash_cans": "anything", "start_with_slide": False}


class RandomBossesTest(LunaTest):
    options = {"random_bosses": True}

    def test_bosses(self) -> None:
        bosses = self.world.fill_slot_data()["bosses"]
        self.assertEqual(sorted(bosses), [0, 1, 2, 3, 4])
        self.assertNotEqual(bosses, [0, 1, 2, 3, 4])
        self.assertEqual(bosses[4], 4)


class CirnoTest(LunaTest):
    options = {"random_bosses": "with_cirno"}

    def test_bosses(self) -> None:
        self.assertEqual(sorted(self.world.bosses), [0, 1, 2, 3, 4])


class ExtraTest(LunaTest):
    options = {"goal": "extra_stage", "random_bosses": "with_cirno"}

    def test_extra_items(self) -> None:
        names = [item.name for item in self.multiworld.itempool] + ["Progressive Ability"]
        self.assertEqual(names.count("Progressive Ability"), 5)
        self.assertEqual(names.count("Fire Ward"), 1)
        for name in ("Fire Ward", "Bound Knife", PROGRESSIVE):
            with self.subTest(name):
                self.assertTrue(self.world.create_item(name).advancement)

    def test_extra_needs_flandre(self) -> None:
        self.collect_all_but(["Purple Key", "Victory"])
        self.assertFalse(self.can_reach_region("Extra Stage"))
        self.collect_by_name("Purple Key")
        self.assertTrue(self.can_reach_location("Extra Stage - Crystal 3"))


class AllBossesTest(LunaTest):
    options = {"goal": "all_bosses", "shopsanity": True, "trash_cans": "off", "start_with_slide": False}


class MainBossesTest(LunaTest):
    options = {"goal": "main_bosses", "random_bosses": "with_cirno"}

    def test_cirno_stays(self) -> None:
        self.assertEqual(self.world.bosses[4], 4)
        self.assertNotIn("Extra Stage - Boss", {loc.name for loc in self.multiworld.get_locations(self.player)})
