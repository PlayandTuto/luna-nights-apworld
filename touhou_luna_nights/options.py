from dataclasses import dataclass

from Options import Choice, DeathLink, DefaultOnToggle, PerGameCommonOptions, Toggle


class Goal(Choice):
    """What you have to do to finish.
    Flandre: defeat Flandre in stage 5.
    Extra Stage: defeat Reimu at the end of the extra stage. It opens when you defeat Flandre, like in the normal game.
    Main Bosses: defeat the bosses of stages 1-4, Nitori and Flandre.
    All Bosses: defeat the main bosses and also Cirno and Reimu in the extra stage.
    The extra stage only has locations if it is needed for the goal."""
    display_name = "Goal"
    option_flandre = 0
    option_extra_stage = 1
    option_main_bosses = 2
    option_all_bosses = 3
    default = 0


class StartWithSlide(DefaultOnToggle):
    """Start with the first Progressive Ability (Slide). Without it only one location is reachable at the start,
    so the first ability is then forced to be placed early in your own world."""
    display_name = "Start With Slide"


class ShopSanity(Toggle):
    """The 5 Time Ups and 5 Knife Ups sold in the shop become locations. They are expensive, expect to farm gold."""
    display_name = "Shopsanity"


class RandomBosses(Choice):
    """Off: every boss is in its own place.
    Main: shuffles the bosses of stages 1-4 (Meiling, Marisa, Patchouli, Remilia) with each other.
    With Cirno: Cirno from the extra stage is shuffled with them too. With the goal Main Bosses this is the same as Main,
    as one of the main bosses would end up in the extra stage.
    Health, attack phases, damage and experience are fitted to the stage the boss is moved to.
    Nitori, Flandre and Reimu always stay in their place."""
    display_name = "Random Bosses"
    option_off = 0
    option_main = 1
    option_with_cirno = 2
    alias_false = 0
    alias_true = 1
    default = 0


class TrashCans(Choice):
    """The 15 trash cans in stages 1-5 (throw in an empty can from a vending machine) become locations.
    Off: they are not locations.
    Filler Only: they only ever hold filler items.
    Anything: they can hold any item, also ones needed to finish the game."""
    display_name = "Trash Cans"
    option_off = 0
    option_filler_only = 1
    option_anything = 2
    default = 1


@dataclass
class LunaOptions(PerGameCommonOptions):
    goal: Goal
    start_with_slide: StartWithSlide
    shopsanity: ShopSanity
    trash_cans: TrashCans
    random_bosses: RandomBosses
    death_link: DeathLink
