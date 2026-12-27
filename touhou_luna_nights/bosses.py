"""Shuffled bosses of stages 1-4 and Cirno from the extra stage.

The original boss plays its whole introduction. When the fight starts it is deactivated, and the game's own Boss Rush
spawner (enemy_create_red) brings in the replacement. Once that one is beaten the original comes back with no health
left, so that the game runs its normal defeat scene, opens the way and saves its flags itself. If anything goes wrong
with the replacement, the original simply returns and is fought as usual.
"""
import struct
import time
from typing import NamedTuple, Optional

from .game import OP_BUILTIN, OP_ENGINE, OP_GLOBAL, OP_TEXT, OBJ_GAUGE, VAR, LunaGame, State

BOSS_NAMES = ("Meiling", "Marisa", "Patchouli", "Remilia", "Cirno")
BOSS_PLACES = ("Stage 1", "Stage 2", "Stage 3", "Stage 4", "Extra Stage")
BOSS_MUSIC = ("boss00", "boss01", "boss02", "boss03", "boss08")
CIRNO = 4
OBJ_SPAWNER = 323
SPAWN_TIMEOUT = 8.0
LOST_TIMEOUT = 6.0


class Boss(NamedTuple):
    obj: int
    health: int
    companions: tuple[int, ...]      # objects which follow the boss and cannot exist without it
    portrait: int                    # sprite that tells the spawner which boss to create
    left: int                        # addresses of the numbers in the spawner's code
    right: int
    bottom: int
    move_x: Optional[int]
    move_y: Optional[tuple[int, int]]  # address, height above the ground
    height: int                      # spawn height above the ground
    experience: int
    strength: float                  # how hard its attacks are compared to Remilia
    health_code: tuple[int, int]     # addresses: starting health, full health of the bar
    experience_code: int
    phases: tuple[tuple[int, int], ...]  # address and health at which the attacks change
    hover: int = 0                   # its "bottom" is this much above the ground


BOSSES = (
    Boss(51, 1000, (), 648, 0xBF61E2, 0xBF625B, 0xBF62D4, None, None, 32,
         100, 0.6, (0x5C3680, 0x96C445), 0x5C37E8, ((0x5CBD19, 500),)),
    Boss(55, 2000, (), 649, 0xBF66CB, 0xBF6744, 0xBF67BD, None, None, 160,
         150, 0.8, (0x5E6F6F, 0x96C519), 0x5E70E6, ((0x5F2AD9, 1500),), 32),
    Boss(72, 3500, (192,), 650, 0xBF7633, 0xBF76AC, 0xBF7725, 0xBF7810, (0xBF779E, 160), 160,
         180, 0.85, (0x646BDB, 0x96C5ED), 0x646D52, ((0x65016E, 1750),)),
    Boss(90, 6000, (91,), 651, 0xBF7D50, 0xBF7DC9, 0xBF7E42, 0xBF7F2D, (0xBF7EBB, 208), 170,
         230, 1.0, (0x6CF195, 0x96C6C1), 0x6CF30C,
         ((0x6DC373, 4000), (0x6DC513, 2000), (0x6DC5AC, 4000), (0x6DC74F, 2000))),
    # Cirno is not in the boss rush, so she uses the spawner's branch for Meiling with her own object.
    Boss(169, 6000, (), 648, 0xBF61E2, 0xBF625B, 0xBF62D4, None, None, 96,
         100, 1.6, (0x8CBE9B, 0x96CAE5), 0x8CC012, ((0x8D2430, 3000),)),
)


class Arena(NamedTuple):
    flag: int                        # save flag set when the fight starts
    left: int
    right: int
    floor: int
    spawn_x: int
    retry: int                       # value of global.notsave that belongs to this fight
    camera: tuple[int, ...]          # addresses of the boss object in the stage's camera code
    camera_check: Optional[int]      # address of the variable that code checks first


ARENAS = {
    5: Arena(204, 10896, 12144, 1696, 11900, 1, (0xA07087, 0xA07133), None),
    6: Arena(220, 2656, 3744, 1056, 3600, 2, (0xA56BD0, 0xA56C15, 0xA56CC9), 0xA56C0E),
    7: Arena(221, 7168, 8192, 1056, 7960, 3, (0xA78AFE, 0xA78B43, 0xA78BF3), 0xA78B3C),
    8: Arena(225, 672, 1888, 1408, 1000, 4, (0xAA91BA, 0xAA9203, 0xAA927D), 0xAA91FC),
    10: Arena(242, 2016, 3104, 2464, 2800, 9, (0xB7338C, 0xB733D1, 0xB73447), 0xB733CA),
}
ROOM_SLOT = {5: 0, 6: 1, 7: 2, 8: 3, 10: CIRNO}
CIRNO_RETRY = 9                  # value of global.notsave at which Cirno skips her talk
VAR_CAMERA_READY = 265
IDLE, WAITING, FIGHTING, RETURNING = range(4)


class BossSwap:
    def __init__(self) -> None:
        self.order: list[int] = [0, 1, 2, 3, 4]
        self.spawner_changed = False
        self.reset()

    def reset(self) -> None:
        self.phase = IDLE
        self.room = 0
        self.since = 0.0
        self.health_set = False
        self.entered = False         # Cirno has finished her entrance
        self.fighter = 0             # address of the replacement
        self.gone = 0                # polls in a row without it
        self.failed = False          # fight the original boss for the rest of this visit
        self.recovered = False

    def leave(self, luna: LunaGame) -> None:
        """Not in a stage any more (menu, game over, boss rush): undo everything."""
        if self.room in ARENAS:
            self._camera(luna, self.room, None)
        if self.spawner_changed:
            restore_boss_rush(luna)
            self._rebalance(luna, None, None)
            self.spawner_changed = False
        self.reset()

    @property
    def active(self) -> bool:
        return self.phase != IDLE

    def poll(self, luna: LunaGame, state: State) -> tuple[list[tuple], Optional[str]]:
        """Returns operations for the game and a message for the player."""
        if state.room != self.room:
            self.leave(luna)
            self.room = state.room
        arena = ARENAS.get(state.room)
        if arena is None or self.failed:
            return [], None
        slot = ROOM_SLOT[state.room]
        original, new = BOSSES[slot], BOSSES[self.order[slot]]
        started = state.save.number(arena.flag) == 1
        here = state.instances.get(original.obj)
        replacement = state.instances.get(new.obj)
        spawner = state.instances.get(OBJ_SPAWNER)
        now = time.monotonic()

        if self.phase == IDLE:
            if new is original or not started:
                return [], None
            if here and state.boss_mode and to_number(luna.get_var(here[0], "enemy_hp")) > 0:
                self.spawner_changed = True
                self._prepare_spawner(luna, new, arena)
                self._rebalance(luna, new, original)
                self._camera(luna, state.room, new)
                self.phase, self.since, self.health_set, self.entered = WAITING, now, False, False
                ops = [(OP_ENGINE, "deactivate", 0, (obj,)) for obj in (original.obj, *original.companions)]
                ops.append((OP_ENGINE, "create", 0, (arena.spawn_x, arena.floor - new.hover - new.height, 300, OBJ_SPAWNER)))
                ops += self._music(luna, state, self.order[slot])
                if new is BOSSES[CIRNO]:
                    ops.append((OP_GLOBAL, "notsave", 0, CIRNO_RETRY))
                return ops, f"{BOSS_PLACES[slot]}: the boss is {BOSS_NAMES[self.order[slot]]}!"
            if not self.recovered and state.complete and not here:
                # The client was restarted in the middle of a fight.
                self.recovered = True
                if replacement:
                    self.phase, self.health_set, self.fighter = FIGHTING, True, replacement[0]
                    self._camera(luna, state.room, new)
                    self.spawner_changed = True
                    self._rebalance(luna, new, original)
            return [], None

        if self.phase == WAITING:
            if replacement:
                self.phase, self.fighter = FIGHTING, replacement[0]
            elif spawner:
                self.since = now
                return [(OP_BUILTIN, "sprite_index", spawner[0], new.portrait)], None
            elif state.complete and now - self.since > SPAWN_TIMEOUT:
                self.failed = True
                self.phase = IDLE
                self._camera(luna, state.room, None)
                self._rebalance(luna, None, None)
                return self._bring_back(original) + self._music(luna, state, slot), "The replacement boss did not appear, so you fight the original one."
            else:
                return [], None

        if self.phase == FIGHTING:
            if luna.is_alive(self.fighter, new.obj):
                self.gone = 0
                if self.health_set:
                    if new is BOSSES[CIRNO] and not self.entered and \
                            to_number(luna.get_var(self.fighter, "appearance")) == 1:
                        # She has just marked her own fight as the one to retry.
                        self.entered = True
                        return [(OP_GLOBAL, "notsave", 0, arena.retry)], None
                    return [], None
                self.health_set = True
                return (luna.set_var(self.fighter, "enemy_hp", original.health)
                        + luna.set_var(self.fighter, "hp_temp", original.health)), None
            if replacement:
                self.fighter = replacement[0]
                return [], None
            # Only a real defeat ends the boss mode. Anything else has to last before it counts.
            if not self.gone:
                self.since = now
            self.gone += 1
            beaten = state.complete and not state.boss_mode and self.gone >= 3
            if not beaten and (not state.complete or now - self.since < LOST_TIMEOUT):
                return [], None
            self.phase, self.since = RETURNING, now
            self._camera(luna, state.room, None)
            self._rebalance(luna, None, None)
            return self._bring_back(original), None

        # RETURNING: the original boss is back for a moment, let it lose.
        leftover = [(OP_ENGINE, "deactivate", 0, (new.obj,))] if replacement else []
        if here:
            # The replacement already gave the experience of this stage.
            # speed_clear counts the length of the fight; a low value would unlock an achievement.
            return (luna.set_var(here[0], "experience", 0)
                    + luna.set_var(here[0], "speed_clear", 100000) + luna.set_var(here[0], "enemy_hp", 0)
                    + [(OP_GLOBAL, "notsave", 0, arena.retry)] + leftover), None
        if now - self.since > 3:
            self.phase, self.failed = IDLE, True
        return leftover, None

    @staticmethod
    def _music(luna: LunaGame, state: State, boss: int) -> list[tuple]:
        """Play the theme of a boss and show its title again."""
        ops = [(OP_TEXT, "music_play", 0, BOSS_MUSIC[boss])]
        for gauge in state.instances.get(OBJ_GAUGE, ())[:1]:
            ops += luna.set_var(gauge, "audio_name_count", 0) + luna.set_var(gauge, "audio_name_true", 1)
        return ops

    @staticmethod
    def _bring_back(original: Boss) -> list[tuple]:
        return [(OP_ENGINE, "activate", 0, (obj,)) for obj in (original.obj, *original.companions)]

    @staticmethod
    def _prepare_spawner(luna: LunaGame, boss: Boss, arena: Arena) -> None:
        def number(address: int, value: float) -> None:
            luna.patch(address + 7, struct.pack("<d", value)[4:])

        # Patchouli attacks at once here, not after her entrance as in the boss rush. Without her books the game
        # crashes when she shoots from them after 106 frames, so let them appear after 2 and 32 instead of 81 and 111.
        number(PATCHOULI_ENTRANCE, 138)
        # Cirno appears by herself, the others are visible from the start.
        cirno = boss is BOSSES[CIRNO]
        number(MEILING_APPEARED, 0 if cirno else 1)
        luna.patch_object(MEILING_OBJECT, boss.obj if cirno else None)
        number(boss.left, arena.left)
        number(boss.right, arena.right)
        number(boss.bottom, arena.floor - boss.hover)
        if boss.move_x:
            number(boss.move_x, (arena.left + arena.right) // 2)
        if boss.move_y:
            number(boss.move_y[0], arena.floor - boss.move_y[1])

    @staticmethod
    def _rebalance(luna: LunaGame, boss: Optional[Boss], original: Optional[Boss]) -> None:
        """Fit a boss to the stage of another one. Without a boss everything goes back to normal."""
        for other in BOSSES:
            health, experience = other.health, other.experience
            if other is boss:
                health, experience = original.health, original.experience
            for address in other.health_code:
                luna.patch_number(address, health)
            luna.patch_number(other.experience_code, experience)
            for address, limit in other.phases:
                luna.patch_number(address, round(limit * health / other.health))
        luna.set_damage_taken(original.strength / boss.strength if boss else 1.0)

    @staticmethod
    def _camera(luna: LunaGame, room: int, boss: Optional[Boss]) -> None:
        """Let the stage's camera follow the given boss instead of its own one."""
        arena, original = ARENAS[room], BOSSES[ROOM_SLOT[room]]
        for address in arena.camera:
            luna.patch(address, struct.pack("<I", (boss or original).obj))
        if arena.camera_check:
            # Meiling has no such variable, for her the code looks at one that is always set.
            name = VAR["appearance"] if boss is BOSSES[0] else VAR_CAMERA_READY
            luna.patch(arena.camera_check, struct.pack("<I", name))


PATCHOULI_ENTRANCE = 0xBF75BA    # frame of her entrance at which the spawner starts it
MEILING_APPEARED = 0xBF6169      # the spawner sets appearance = 1 for Meiling
MEILING_OBJECT = 0xBF60E1        # address of the pointer to the number of Meiling's object
SPAWNER_NUMBERS = {  # original numbers of the Boss Rush
    MEILING_APPEARED: 1,
    PATCHOULI_ENTRANCE: 59,
    0xBF61E2: 1312, 0xBF625B: 2528, 0xBF62D4: 672, 0xBF66CB: 2592, 0xBF6744: 3808, 0xBF67BD: 640,
    0xBF7633: 3872, 0xBF76AC: 5088, 0xBF7725: 672, 0xBF779E: 512, 0xBF7810: 4480,
    0xBF7D50: 5152, 0xBF7DC9: 6368, 0xBF7E42: 672, 0xBF7EBB: 464, 0xBF7F2D: 5760,
}


def restore_boss_rush(luna: LunaGame) -> None:
    for address, value in SPAWNER_NUMBERS.items():
        luna.patch(address + 7, struct.pack("<d", value)[4:])
    luna.patch_object(MEILING_OBJECT, None)


def to_number(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
