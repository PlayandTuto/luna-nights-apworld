from typing import NamedTuple, Optional

from BaseClasses import Location

from .items import BASE_ID, BLUE, BOUND_KNIFE, FIRE_WARD, GAME, GREEN, PURPLE, YELLOW


class LunaLocation(Location):
    game = GAME


class LocData(NamedTuple):
    region: str
    abilities: int            # how many Progressive Ability are needed
    keys: tuple[str, ...] = ()
    flag: Optional[int] = None  # index in the save array; the game stores flag == index once collected
    shop: bool = False
    trash_can: Optional[int] = None  # instance id of the bin, stored by the game once a can was thrown in
    extra: bool = False       # only exists if the goal is in the extra stage


S1, S2, S3, S4, S5 = "Stage 1", "Stage 2", "Stage 3", "Stage 4", "Stage 5"
EX = "Extra Stage"

# region -> (previous region, abilities, key). Every stage is entered from the previous one. The blue door
# between stages 2 and 5 and the red doors in stage 1 are only shortcuts, so they are not part of the logic.
REGIONS = {
    S1: ("Menu", 0, None),
    S2: (S1, 1, None),
    S3: (S2, 2, YELLOW),
    S4: (S3, 3, GREEN),
    S5: (S4, 4, None),
    # Opens after Flandre is beaten, through the white gate in stage 1.
    EX: (S5, 4, PURPLE),
}

# Flags 25-36 are not used by the original game. The client renumbers the skill cards (1-7 -> 25-31) and the keys
# (90-95 -> 32-37), so that "collected this pickup" and "owns this skill/key" become two separate things.
LOCATIONS: dict[str, LocData] = {
    "Stage 1 - Slide Knife": LocData(S1, 0, flag=80),
    "Stage 1 - Stun Knife Card": LocData(S1, 1, flag=26),
    "Stage 1 - Auto Aim Card": LocData(S1, 1, flag=27),
    "Stage 1 - Red Key": LocData(S1, 1, flag=32),
    "Stage 1 - MP Up": LocData(S1, 1, flag=40),
    "Stage 1 - HP Up": LocData(S1, 1, flag=20),
    "Stage 1 - Knife Up": LocData(S1, 2, flag=60),
    "Stage 1 - Crystal": LocData(S1, 4),
    "Stage 1 - Boss": LocData(S1, 1),

    "Stage 2 - Double Jump Knife": LocData(S2, 1, flag=81),
    "Stage 2 - Chainsaw Card": LocData(S2, 2, flag=28),
    "Stage 2 - Yellow Key": LocData(S2, 2, flag=33),
    "Stage 2 - Time Up": LocData(S2, 2, flag=71),
    "Stage 2 - HP Up": LocData(S2, 3, flag=21),
    "Stage 2 - Knife Up": LocData(S2, 3, flag=61),
    "Stage 2 - MP Up": LocData(S2, 4, flag=41),
    "Stage 2 - Boss": LocData(S2, 2),

    "Stage 3 - Grip Knife": LocData(S3, 2, flag=82),
    "Stage 3 - Thousand Dagger Card": LocData(S3, 3, flag=25),
    "Stage 3 - Green Key": LocData(S3, 3, flag=34),
    "Stage 3 - HP Up": LocData(S3, 3, flag=22),
    "Stage 3 - MP Up": LocData(S3, 3, flag=42),
    "Stage 3 - Time Up": LocData(S3, 3, flag=72),
    "Stage 3 - Knife Up": LocData(S3, 4, flag=62),
    "Stage 3 - Crystal": LocData(S3, 4, (BLUE,)),
    "Stage 3 - Boss": LocData(S3, 3),

    "Stage 4 - Screw Knife": LocData(S4, 3, flag=83),
    "Stage 4 - Shield Dagger Card": LocData(S4, 4, flag=29),
    "Stage 4 - HP Up": LocData(S4, 4, flag=23),
    "Stage 4 - MP Up": LocData(S4, 4, flag=43),
    "Stage 4 - Knife Up": LocData(S4, 4, flag=63),
    "Stage 4 - Time Up": LocData(S4, 4, flag=73),
    "Stage 4 - Boss": LocData(S4, 4),

    "Stage 5 - Blue Key": LocData(S5, 4, flag=35),
    "Stage 5 - Purple Key": LocData(S5, 4, flag=36),
    "Stage 5 - Lost Holy Sword Card": LocData(S5, 4, flag=30),
    "Stage 5 - HP Up": LocData(S5, 4, flag=24),
    "Stage 5 - MP Up": LocData(S5, 4, (PURPLE,), flag=44),
    "Stage 5 - Knife Up": LocData(S5, 4, flag=64),
    "Stage 5 - Time Up": LocData(S5, 4, (PURPLE,), flag=74),
    "Stage 5 - Crystal 1": LocData(S5, 4, (PURPLE,)),
    "Stage 5 - Crystal 2": LocData(S5, 4, (PURPLE,)),
    "Stage 5 - First Boss": LocData(S5, 4, (PURPLE,)),

    # Shop upgrades cost a lot of gold, so they are only expected from stage 3 on.
    **{f"Shop - Time Up {n}": LocData(S3, 2, shop=True) for n in range(1, 6)},
    **{f"Shop - Knife Up {n}": LocData(S3, 2, shop=True) for n in range(1, 6)},

    # New locations have to stay at the end, the ids are given in this order.
    "Stage 1 - Trash Can Near Warp Gate": LocData(S1, 1, trash_can=100220),
    "Stage 1 - Trash Can Above Nitori": LocData(S1, 1, trash_can=100221),
    "Stage 1 - Trash Can Before Boss": LocData(S1, 1, trash_can=100219),
    "Stage 2 - Trash Can Above Warp Gate": LocData(S2, 2, trash_can=100273),
    "Stage 2 - Trash Can Before Boss": LocData(S2, 2, trash_can=100275),
    "Stage 2 - Trash Can In Lower Cave": LocData(S2, 2, trash_can=100272),
    "Stage 3 - Trash Can Near Warp Gate": LocData(S3, 3, trash_can=100468),
    "Stage 3 - Trash Can Near Grip Knife": LocData(S3, 3, trash_can=100594),
    "Stage 3 - Trash Can Before Boss": LocData(S3, 3, trash_can=100472),
    "Stage 4 - Trash Can Before Boss": LocData(S4, 4, trash_can=100684),
    "Stage 4 - Trash Can In Upper Right Room": LocData(S4, 4, trash_can=100619),
    "Stage 4 - Trash Can Behind Upper Right Wall": LocData(S4, 4, trash_can=100782),
    "Stage 5 - Trash Can In Middle Room": LocData(S5, 4, trash_can=100818),
    "Stage 5 - Trash Can Above Warp Gate": LocData(S5, 4, trash_can=100816),
    "Stage 5 - Trash Can Behind Purple Door": LocData(S5, 4, (PURPLE,), trash_can=100814),

    "Stage 5 - Final Boss": LocData(S5, 4, (PURPLE,), extra=True),
    # In the normal game the Fire Ward comes first, then the dash and the Bound Knife. Everything behind the Fire Ward
    # asks for all of them, so that nothing is ever expected too early.
    "Extra Stage - Boss": LocData(EX, 4, extra=True),
    "Extra Stage - Fire Ward": LocData(EX, 4, flag=37, extra=True),
    "Extra Stage - Dash Knife": LocData(EX, 4, (FIRE_WARD, BOUND_KNIFE), flag=84, extra=True),
    "Extra Stage - Bound Knife Card": LocData(EX, 5, (FIRE_WARD,), flag=31, extra=True),
    "Extra Stage - Crystal 1": LocData(EX, 5, (FIRE_WARD, BOUND_KNIFE), extra=True),
    "Extra Stage - Crystal 2": LocData(EX, 5, (FIRE_WARD, BOUND_KNIFE), extra=True),
    "Extra Stage - Crystal 3": LocData(EX, 5, (FIRE_WARD, BOUND_KNIFE), extra=True),
}

GOAL_RULE = LocData(S5, 4, (PURPLE,))
EXTRA_GOAL_RULE = LocData(EX, 5, (FIRE_WARD, BOUND_KNIFE))

LOCATION_NAME_TO_ID = {name: BASE_ID + 100 + i for i, name in enumerate(LOCATIONS)}
LOCATION_ID_TO_NAME = {v: k for k, v in LOCATION_NAME_TO_ID.items()}
FLAG_TO_LOCATION = {data.flag: name for name, data in LOCATIONS.items() if data.flag is not None}
TRASH_CAN_TO_LOCATION = {data.trash_can: name for name, data in LOCATIONS.items() if data.trash_can is not None}
