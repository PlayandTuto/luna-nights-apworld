from typing import Any, TextIO

from BaseClasses import ItemClassification, LocationProgressType, Region, Tutorial
from worlds.AutoWorld import WebWorld, World
from worlds.LauncherComponents import Component, Type, components, launch as launch_component

from .bosses import BOSS_NAMES, BOSS_PLACES
from .items import (BOUND_KNIFE, CLOCK_UP, FILLER_WEIGHTS, FIRE_WARD, GAME, GEMS, ITEM_NAME_TO_ID, ITEMS, KEYS, KNIFE_UP,
                    PROGRESSIVE, SKILLS, LunaItem)
from .locations import EX, EXTRA_GOAL_RULE, GOAL_RULE, LOCATION_NAME_TO_ID, LOCATIONS, REGIONS, LocData, LunaLocation
from .options import LunaOptions


def launch_client(*args: str) -> None:
    from .client import launch
    launch_component(launch, name="Touhou Luna Nights Client", args=args)


components.append(Component("Touhou Luna Nights Client", func=launch_client, component_type=Type.CLIENT,
                            game_name=GAME, supports_uri=True))


class LunaWeb(WebWorld):
    theme = "stone"
    tutorials = [
        Tutorial("Multiworld Setup Guide", "How to play Touhou Luna Nights with Archipelago.",
                 "English", "setup_en.md", "setup/en", ["PlayandTuto"]),
        Tutorial("Instrukcja", "Jak grać w Touhou Luna Nights z Archipelago.",
                 "Polski", "setup_pl.md", "setup/pl", ["PlayandTuto"]),
    ]


class LunaWorld(World):
    """Touhou Luna Nights is a metroidvania by Team Ladybug. Sakuya, stripped of her powers, has to explore
    a twisted copy of the Scarlet Devil Mansion using knives and the ability to stop time."""
    game = GAME
    web = LunaWeb()
    options_dataclass = LunaOptions
    options: LunaOptions
    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = LOCATION_NAME_TO_ID
    item_name_groups = {"Keys": set(KEYS), "Skills": set(SKILLS), "Gems": set(GEMS)}
    location_name_groups = {
        **{region: {n for n, d in LOCATIONS.items() if d.region == region and not d.shop
                    and d.trash_can is None} for region in REGIONS},
        "Shop": {n for n, d in LOCATIONS.items() if d.shop},
        "Trash Cans": {n for n, d in LOCATIONS.items() if d.trash_can is not None},
        "Bosses": {n for n in LOCATIONS if n.endswith(" Boss")},
        "Crystals": {n for n in LOCATIONS if "Crystal" in n},
    }

    def rule(self, abilities: int, keys: tuple[str, ...]):
        player = self.player
        return lambda state: state.has(PROGRESSIVE, player, abilities) and state.has_all(keys, player)

    @property
    def has_extra(self) -> bool:
        return self.options.goal in ("extra_stage", "all_bosses")

    def generate_early(self) -> None:
        # Boss of stage 1, 2, 3, 4 and of the extra stage (Cirno)
        normal = list(range(5))
        self.bosses = normal[:]
        if self.options.random_bosses:
            count = 5 if self.options.random_bosses == "with_cirno" and self.options.goal != "main_bosses" else 4
            while self.bosses == normal:
                moved = normal[:count]
                self.random.shuffle(moved)
                self.bosses = moved + normal[count:]

    def write_spoiler(self, spoiler_handle: TextIO) -> None:
        if self.options.random_bosses:
            names = ", ".join(f"{BOSS_PLACES[i]}: {BOSS_NAMES[b]}" for i, b in enumerate(self.bosses))
            spoiler_handle.write(f"\nTouhou Luna Nights bosses ({self.player_name}): {names}\n")

    def create_regions(self) -> None:
        regions = {"Menu": Region("Menu", self.player, self.multiworld)}
        used = {name: data for name, data in REGIONS.items() if name != EX or self.has_extra}
        for name in used:
            regions[name] = Region(name, self.player, self.multiworld)
        for name, (previous, abilities, key) in used.items():
            regions[previous].connect(regions[name], f"{previous} -> {name}",
                                      self.rule(abilities, (key,) if key else ()))
        for name, data in LOCATIONS.items():
            if data.shop and not self.options.shopsanity:
                continue
            if data.trash_can is not None and self.options.trash_cans == "off":
                continue
            if data.extra and not self.has_extra:
                continue
            region = regions[data.region]
            location = LunaLocation(self.player, name, LOCATION_NAME_TO_ID[name], region)
            location.access_rule = self.rule(data.abilities, data.keys)
            if data.trash_can is not None and self.options.trash_cans == "filler_only":
                location.progress_type = LocationProgressType.EXCLUDED
            region.locations.append(location)

        goal: LocData = EXTRA_GOAL_RULE if self.has_extra else GOAL_RULE
        victory = LunaLocation(self.player, "Final Boss", None, regions[goal.region])
        victory.access_rule = self.rule(goal.abilities, goal.keys)
        victory.place_locked_item(LunaItem("Victory", ItemClassification.progression, None, self.player))
        regions[goal.region].locations.append(victory)
        self.multiworld.regions += regions.values()

    def create_item(self, name: str) -> LunaItem:
        data = ITEMS[name]
        # Only the logic of the extra stage asks for the Bound Knife.
        classification = ItemClassification.progression if name == BOUND_KNIFE and self.has_extra else data.classification
        return LunaItem(name, classification, data.code, self.player)

    def create_items(self) -> None:
        counts = {name: data.count for name, data in ITEMS.items()}
        if self.has_extra:
            counts[PROGRESSIVE] += 1
            counts[FIRE_WARD] += 1
        if self.options.shopsanity:
            counts[CLOCK_UP] += 5
            counts[KNIFE_UP] += 5
        if self.options.start_with_slide:
            counts[PROGRESSIVE] -= 1
            self.push_precollected(self.create_item(PROGRESSIVE))
        else:
            self.multiworld.local_early_items[self.player][PROGRESSIVE] = 1
        pool = [self.create_item(name) for name, count in counts.items() for _ in range(count)]
        missing = len(self.multiworld.get_unfilled_locations(self.player)) - len(pool)
        pool += [self.create_filler() for _ in range(missing)]
        self.multiworld.itempool += pool

    def get_filler_item_name(self) -> str:
        return self.random.choices(tuple(FILLER_WEIGHTS), weights=tuple(FILLER_WEIGHTS.values()))[0]

    def set_rules(self) -> None:
        self.multiworld.completion_condition[self.player] = lambda state: state.has("Victory", self.player)

    def fill_slot_data(self) -> dict[str, Any]:
        return {
            "world_version": 2,
            "goal": self.options.goal.value,
            # Written into the save file, so that a save from another seed is never mixed in.
            "save_mark": self.random.randint(100000, 999999),
            "bosses": self.bosses,
            **self.options.as_dict("shopsanity", "trash_cans", "death_link"),
        }
