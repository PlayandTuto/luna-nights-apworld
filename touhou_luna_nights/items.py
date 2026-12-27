from typing import NamedTuple

from BaseClasses import Item, ItemClassification as IC

GAME = "Touhou Luna Nights"
BASE_ID = 85110000


class ItemData(NamedTuple):
    code: int
    classification: IC
    count: int


class LunaItem(Item):
    game = GAME


PROGRESSIVE = "Progressive Ability"
# In the order in which the game unlocks them
ABILITIES = ("Slide", "Double Jump", "Grip Knife", "Screw Knife", "Dash")  # Dash is from the extra stage
RED, YELLOW, GREEN, BLUE, PURPLE = "Red Key", "Yellow Key", "Green Key", "Blue Key", "Purple Key"
# Extra stage: makes the burning talismans harmless
FIRE_WARD = "Fire Ward"

# In game order: save flag 90..95
KEYS = (RED, YELLOW, GREEN, BLUE, PURPLE, FIRE_WARD)

# Game's own skill ids 1..7
SKILLS = ("Thousand Dagger", "Stun Knife", "Auto Aim", "Chainsaw", "Shield Dagger", "Lost Holy Sword", "Bound Knife")
BOUND_KNIFE = SKILLS[6]

HP_UP, MP_UP, KNIFE_UP, CLOCK_UP = "HP Up", "MP Up", "Knife Up", "Time Up"

# Fillers that are handed out once. name: amount
GOLD = {"500 Gold": 500, "1000 Gold": 1000, "3000 Gold": 3000}
EXPERIENCE = {"25 EXP": 25, "75 EXP": 75}
# name: (the game's counter, amount). Every gem raises one stat a tiny bit and can be sold to Nitori.
GEMS = {
    "50 MP Gems": ("juel01", 50),
    "50 Time Gems": ("juel02", 50),
    "25 Defense Gems": ("juel03", 25),
    "25 Attack Gems": ("juel04", 25),
    "25 HP Gems": ("juel05", 25),
}
# name: number of the consumable in the shop. They land in the skill list, as if they were bought.
CONSUMABLES = {"HP Recovery": 0, "MP Recovery": 1, "Time Recovery": 2}
GRANTS = {**GOLD, **EXPERIENCE, **GEMS, **CONSUMABLES}
FILLER_WEIGHTS = {
    "500 Gold": 3, "1000 Gold": 4, "3000 Gold": 2, "25 EXP": 3, "75 EXP": 2,
    **{name: 2 for name in GEMS}, "HP Recovery": 3, "MP Recovery": 3, "Time Recovery": 2,
}

ITEMS: dict[str, ItemData] = {
    # Slide, Double Jump, Grip Knife, Screw Knife. The game itself only stores "how many", so order is fixed.
    PROGRESSIVE: ItemData(BASE_ID + 1, IC.progression, 4),
    # The red doors are only a shortcut inside stage 1.
    **{name: ItemData(BASE_ID + 10 + i, IC.useful if name == RED else IC.progression,
                               0 if name == FIRE_WARD else 1) for i, name in enumerate(KEYS)},
    **{name: ItemData(BASE_ID + 20 + i, IC.useful, 1) for i, name in enumerate(SKILLS)},
    HP_UP: ItemData(BASE_ID + 30, IC.useful, 5),
    MP_UP: ItemData(BASE_ID + 31, IC.useful, 5),
    KNIFE_UP: ItemData(BASE_ID + 32, IC.useful, 5),
    CLOCK_UP: ItemData(BASE_ID + 33, IC.useful, 4),
    **{name: ItemData(BASE_ID + 40 + i, IC.filler, 0) for i, name in enumerate(GRANTS)},
}

ITEM_NAME_TO_ID = {name: data.code for name, data in ITEMS.items()}
ITEM_ID_TO_NAME = {data.code: name for name, data in ITEMS.items()}
