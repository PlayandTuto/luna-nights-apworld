"""Everything that knows how Touhou Luna Nights works inside.

The game is compiled GameMaker (YYC). All progress lives in global variables:
    save_temp[1000]  the save file; index N holds N once pickup number N was collected
    skill[]          ids of owned skills (1-7) and shop consumables (10+), skill_total is its length
    exaction         number of movement abilities (slide, double jump, grip, screw)
    hpup, mpup, exitem_A (knives), exitem_B (clocks)   upgrade counters
Values are read from outside. Writes are queued and executed by a small routine hooked into the game's own frame
code, because growing arrays and creating strings has to happen in the game's thread.
"""
import struct
from dataclasses import dataclass, field
from typing import Any

from .items import (ABILITIES, CLOCK_UP, CONSUMABLES, EXPERIENCE, FIRE_WARD, GEMS, GOLD, GRANTS, HP_UP, KEYS, KNIFE_UP,
                    MP_UP, PROGRESSIVE, SKILLS)
from .memory import Backend, MemoryError32

IMAGE_BASE = 0x400000
TIMESTAMP = 0x5FE019E8
HOOK = 0x44A950                      # step event of the input object, runs every frame in every room
HOOK_BYTES = bytes.fromhex("5589e55357")
ADDR_GLOBAL, ADDR_ROOM, ADDR_ROOM_STRUCT = 0x117D930, 0x1199898, 0x1199870
FUNC_ARRAY, FUNC_FREE, FUNC_STRING, FUNC_ASSIGN = 0xD35C50, 0x4048E0, 0xD35480, 0x404790
FUNC_SET_BUILTIN = 0xD1AF30
ENGINE = {"create": 0xD158E0, "deactivate": 0xD15B50, "activate": 0xD15690}
BUILTIN = {"sprite_index": 0x10EA35C}

VAR = {"appearance": 67, "audio_name_count": 155, "audio_name_true": 156, "boss_mode": 210, "enemy_hp": 453, "experience": 472, "ex_mode": 465, "exaction": 466, "exitem_A": 468, "exitem_B": 469, "extra_array_A": 474, "gold": 578, "hp": 649, "hp_temp": 654,
       "hpup": 655, "ignore_A": 680, "item_number": 707, "juel01": 790, "juel02": 791, "juel03": 792, "juel04": 793, "juel05": 794, "mpup": 1057, "music_play": 1058, "notsave": 1084, "save_temp": 1334, "skill": 1423,
       "skill_total": 1436, "skilluse": 1463, "speed_clear": 1508, "txt": 1721}

# Address of the high half of "item_number = N" in the create event of each skill card and key: address, old, new
PICKUP_PATCHES = [(address, old, new, obj) for address, old, new, obj in (
    *((0xC043A6 + 0x320 * i, i + 1, 25 + i, 327 + i) for i in range(7)),
    *((0xC07A66 + 0x320 * i, 90 + i, 32 + i, 344 + i) for i in range(6)),
)]

ROOM_GAME_OVER, ROOMS_PLAY = 4, range(5, 11)
ROOM_TO_STAGE = {5: 1, 6: 2, 7: 3, 8: 4, 9: 5}
ROOM_EXTRA = 10
# room: (save flag set when the fight starts, boss object, object shown while the boss is being destroyed)
BOSSES = {5: (204, 51, 245), 6: (220, 55, 254), 7: (221, 72, 258), 8: (225, 90, 273), 9: (226, 103, 287),
          10: (242, 169, 318)}
# room: (object shown while the last boss is being destroyed, save flag set at the end of the ending)
LAST_BOSSES = {9: (292, 239), 10: (304, 234)}
OBJ_INPUT, OBJ_GAUGE = 2, 218
CRYSTALS = range(250, 257)
FIRST_CLOCK = 70

# Free save slots used by the client
# SLOT_GOLD counts the fillers that were already handed out.
SLOT_MARK, SLOT_GOLD, SLOT_CRYSTAL_ROOM = 290, 292, 280

CODE = bytes.fromhex(
    "609cbd11111111837d10010f85a901000083ec408b5d148dbd0008000085db0f848b0100008b0783f8050f84ff000000"
    "83f8060f84b300000083f8070f84d00000008b0d3333333385c90f84600100008b410485c0740a8b7704c1e60401c6eb"
    "12ff77048b11ff520489c685f60f84340100008b0783f801744583f8040f84d400000083f8080f84da0000008b4e0c81"
    "e1ffffff0083f9020f8509010000ff770856b844444444ffd083c40885c00f84f300000089c6833f030f84a70000008b"
    "460c48a9fcffff00750b56b855555555ffd083c404c7460c000000008b471089068b4714894604e9bb0000008b4c2468"
    "8b54246cc7452c05000000ff770cff770852518d452050ff570483c414e9950000008d47105068000000808b4704ff30"
    "ff7708b888888888ffd083c410eb788b770c8b460c85c0740a83f807740583f80d7564c7460c000000008b471089068b"
    "4714894604eb50837e0c00754add06dc4710dd1eeb418d4520c7400c05000000c7400800000000ff770c50b866666666"
    "ffd083c4088d45205089f1b877777777ffd08d452050b855555555ffd083c404c7452c0500000083c7204be96dfeffff"
    "83c440c74510020000009d615589e553576822222222c3")
# Scales the damage Sakuya takes. Called instead of max() where the game calculates it.
DAMAGE_CODE = bytes.fromhex(
    "8f0511111111b822222222ffd0813d444444440000f03f7415f7400cffffff00750cdd00dc0d33333333d9fcdd18ff35"
    "11111111c3")
DAMAGE_CALLS = (0x4C40D5, 0x4C43CD, 0x4D0DA5, 0x4D108E)
FUNC_MAX = 0xD562B0
NITORI_SCENE_KEY = 0xA56E1B
MAGIC = b"TLNAP006"
STATIC_MEILING = 0x10E4A90           # the constant 51.0, number of her object
OFF_CODE, OFF_OPS, OFF_ARGS, OFF_TEXT, REGION_SIZE = 0x100, 0x800, 0x2800, 0x3000, 0x8000
OFF_FACTOR, OFF_RETURN, OFF_OBJECT, OFF_DAMAGE = 0x30, 0x38, 0x40, 0x780
OP_GLOBAL, OP_ARRAY, OP_ARRAY_TEXT, OP_ADD, OP_ADDRESS, OP_ENGINE, OP_BUILTIN, OP_TEXT = 1, 2, 3, 4, 5, 6, 7, 8
MAX_OPS = 256
MAX_ARGS = 0x80


class UnsupportedVersion(Exception):
    pass


class _FlatTable(dict):
    """Variables stored one after another instead of in a map."""

    def __init__(self, address: int):
        super().__init__()
        self.address = address

    def __contains__(self, key: object) -> bool:
        return True

    def get(self, key, default=None):
        return self.address + key * 16


@dataclass
class State:
    """Snapshot of one poll."""
    room: int
    ex_mode: int
    save: "SaveArray"
    skills: list[int]
    numbers: dict[str, float]
    instances: dict[int, list[int]]
    boss_mode: bool
    trash_cans: set[int]
    complete: bool               # False if the list of instances may lack some

    @property
    def playing(self) -> bool:
        return self.room in ROOMS_PLAY and self.ex_mode == 0


@dataclass
class Received:
    """What the multiworld gave to the player so far."""
    names: list[str] = field(default_factory=list)

    def count(self, name: str) -> int:
        return self.names.count(name)

    @property
    def grants(self) -> list[str]:
        """Everything that is handed out once, in the order in which it was received."""
        return [name for name in self.names if name in GRANTS]


class SaveArray:
    def __init__(self, game: "LunaGame", raw: bytes):
        self._game, self._raw = game, raw

    def __len__(self) -> int:
        return len(self._raw) // 16

    def value(self, index: int) -> Any:
        if index >= len(self):
            return 0.0
        return self._game.decode(self._raw[index * 16:index * 16 + 16])

    def number(self, index: int) -> int:
        return to_int(self.value(index))

    def collected(self, index: int) -> bool:
        return self.number(index) == index


def to_int(value: Any) -> int:
    try:
        return round(float(value))
    except (TypeError, ValueError, OverflowError):
        return 0


def ascii_text(text: str, limit: int) -> str:
    """The game's font only has these characters. '*' would be a line break."""
    replace = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789./= _|%!#?&[]{}()'")
    return "".join(c if c in allowed else " " for c in text.translate(replace))[:limit].strip() or "?"


def popup_key(number: int) -> str:
    """Text entry which the game's 'item found' window uses for a pickup number."""
    for start, end in ((20, 40), (40, 60), (60, 70), (71, 80)):
        if start <= number < end:
            number = start
            break
    return f"@{number - 1:02d}"


class LunaGame:
    def __init__(self, memory: Backend):
        self.m = memory
        self.delta = memory.base - IMAGE_BASE
        self._text_index: dict[str, int] = {}
        self._global_instance = 0
        self._global_vars: dict[int, int] = {}
        try:
            header = memory.base + self._u32(memory.base + 0x3C)
            if self._u32(header) != 0x4550 or self._u32(header + 8) != TIMESTAMP:
                raise UnsupportedVersion("This version of touhou_luna_nights.exe is not supported.")
            self._install()
        except BaseException:
            memory.close()
            raise

    # --- raw access -------------------------------------------------------------------------------------------------
    def _u32(self, address: int) -> int:
        return struct.unpack("<I", self.m.read(address, 4))[0]

    def _addr(self, static: int) -> int:
        return static + self.delta

    def _install(self) -> None:
        hook = self._addr(HOOK)
        current = self.m.read(hook, 5)
        if current[0] == 0xE9:  # the client was restarted while the game kept running
            code = (hook + 5 + struct.unpack("<i", current[1:])[0]) & 0xFFFFFFFF
            if self.m.read(code - OFF_CODE, 8) != MAGIC:
                raise UnsupportedVersion("The game was already modified by another tool.")
            self.region = code - OFF_CODE
            return
        if current != HOOK_BYTES:
            raise UnsupportedVersion("Unexpected game code, the exe seems to be modified.")
        for address, old, new, _ in PICKUP_PATCHES:
            if self.m.read(self._addr(address), 4) not in (_high(old), _high(new)):
                raise UnsupportedVersion("Unexpected game code, the exe seems to be modified.")
        for call in DAMAGE_CALLS:
            if self.m.read(self._addr(call), 5) != b"\xE8" + struct.pack("<i", FUNC_MAX - call - 5):
                raise UnsupportedVersion("Unexpected game code, the exe seems to be modified.")
        self.region = self.m.alloc(REGION_SIZE)
        code = CODE
        for marker, value in ((0x11111111, self.region), (0x22222222, hook + 5),
                              (0x33333333, self._addr(ADDR_GLOBAL)), (0x44444444, self._addr(FUNC_ARRAY)),
                              (0x55555555, self._addr(FUNC_FREE)), (0x66666666, self._addr(FUNC_STRING)),
                              (0x77777777, self._addr(FUNC_ASSIGN)),
                              (0x88888888, self._addr(FUNC_SET_BUILTIN))):
            code = code.replace(struct.pack("<I", marker), struct.pack("<I", value))
        self.m.write(self.region, MAGIC)
        self.m.write(self.region + OFF_CODE, code)
        damage = DAMAGE_CODE
        for marker, value in ((0x11111111, self.region + OFF_RETURN), (0x22222222, self._addr(FUNC_MAX)),
                              (0x33333333, self.region + OFF_FACTOR), (0x44444444, self.region + OFF_FACTOR + 4)):
            damage = damage.replace(struct.pack("<I", marker), struct.pack("<I", value))
        self.m.write(self.region + OFF_DAMAGE, damage)
        self.set_damage_taken(1.0)
        for call in DAMAGE_CALLS:
            address = self._addr(call)
            self.m.write_code(address, b"\xE8" + struct.pack("<i", _signed(self.region + OFF_DAMAGE - address - 5)))
        self.m.write_code(hook, b"\xE9" + struct.pack("<i", _signed(self.region + OFF_CODE - hook - 5)))

    def decode(self, raw: bytes) -> Any:
        kind = struct.unpack_from("<I", raw, 12)[0] & 0xFFFFFF
        if kind in (0, 13):
            return struct.unpack_from("<d", raw)[0]
        if kind == 7:
            return struct.unpack_from("<i", raw)[0]
        if kind == 10:
            return struct.unpack_from("<q", raw)[0]
        if kind == 1:
            ref = struct.unpack_from("<I", raw)[0]
            if not ref:
                return ""
            text, _, size = struct.unpack("<III", self.m.read(ref, 12))
            return self.m.read(text, size).decode("utf-8", "replace") if text and 0 < size < 4096 else ""
        return None

    def _variables(self, instance: int) -> dict[int, int]:
        """variable id -> address of its value. Variables live in a hash map of (value, id, hash) entries."""
        flat, table = self._u32(instance + 4), self._u32(instance + 0x2C)
        if flat:
            return _FlatTable(flat)
        if not table:
            return {}
        capacity, _, _, _, entries = struct.unpack("<IIIII", self.m.read(table, 20))
        if not entries or not 0 < capacity <= 0x10000:
            return {}
        raw = self.m.read(entries, capacity * 12)
        return {key: value for value, key, used in struct.iter_unpack("<III", raw) if used and value}

    def _global_address(self, name: str) -> int:
        instance = self._u32(self._addr(ADDR_GLOBAL))
        if instance != self._global_instance:
            self._global_instance, self._global_vars = instance, {}
        if VAR[name] not in self._global_vars and instance:
            # The value of a variable never moves once it exists, so the map is only read again for new names.
            self._global_vars = self._variables(instance)
        address = self._global_vars.get(VAR[name])
        if not address:
            raise NotReady(f"variable {name} does not exist yet")
        return address

    def _read_global(self, name: str) -> Any:
        return self.decode(self.m.read(self._global_address(name), 16))

    def _read_array(self, name: str) -> bytes:
        ref, _, _, kind = struct.unpack("<IIII", self.m.read(self._global_address(name), 16))
        if kind & 0xFFFFFF != 2:
            raise NotReady(f"{name} is not an array yet")
        if not ref:
            return b""
        rows, _, _, count = struct.unpack("<IIII", self.m.read(ref + 4, 16))
        if not rows or count < 1:
            return b""
        length, data = struct.unpack("<II", self.m.read(rows, 8))
        return self.m.read(data, min(length, 20000) * 16) if length and data else b""

    def _instances(self) -> tuple[dict[int, list[int]], bool]:
        """object index -> addresses of its instances, and whether the list was read completely.

        The list changes while it is being read: a removed instance no longer points to the next one, which cuts the
        rest off. The room knows how many there are and which one is the last, so a cut list is noticed.
        """
        found: dict[int, list[int]] = {}
        for _ in range(6):
            attempt: dict[int, list[int]] = {}
            room = self._u32(self._addr(ADDR_ROOM_STRUCT))
            if not room:
                return {}, False
            current, last, count = struct.unpack("<III", self.m.read(room + 0x80, 12))
            visited, previous = 0, 0
            try:
                while current and visited <= count + 50:
                    raw = self.m.read(current, 0x134)
                    if not raw[0x74] & 3:
                        attempt.setdefault(struct.unpack_from("<i", raw, 0x7C)[0], []).append(current)
                    previous, current = current, struct.unpack_from("<I", raw, 0x130)[0]
                    visited += 1
                unchanged = struct.unpack("<III", self.m.read(room + 0x80, 12))[1:] == (last, count)
            except MemoryError32:
                continue
            if visited == count and previous == last and unchanged:
                return attempt, True
            if len(attempt) > len(found):
                found = attempt
        return found, False

    def is_alive(self, instance: int, obj: int) -> bool:
        """Looks at one known instance directly, without the list."""
        try:
            raw = self.m.read(instance, 0x134)
        except MemoryError32:
            return False
        return struct.unpack_from("<i", raw, 0x7C)[0] == obj and not raw[0x74] & 3

    def _instance_var(self, instances: dict[int, list[int]], obj: int, name: str) -> Any:
        found = instances.get(obj)
        address = self._variables(found[0]).get(VAR[name]) if found else None
        return self.decode(self.m.read(address, 16)) if address else 0

    # --- reading ----------------------------------------------------------------------------------------------------
    def read_state(self) -> State:
        room = self._u32(self._addr(ADDR_ROOM))
        numbers = {n: to_int(self._read_global(n))
                   for n in ("exaction", "hpup", "mpup", "exitem_A", "exitem_B", "skill_total", "hp")}
        numbers["hp"] = self._read_global("hp") or 0
        save = SaveArray(self, self._read_array("save_temp"))
        raw = self._read_array("skill")
        skills = [to_int(self.decode(raw[i:i + 16])) for i in range(0, len(raw), 16)][:numbers["skill_total"]]
        try:
            raw = self._read_array("extra_array_A")
        except NotReady:
            raw = b""
        trash_cans = {to_int(self.decode(raw[i:i + 16])) for i in range(0, len(raw), 16)}
        instances, complete = self._instances() if room in ROOMS_PLAY else ({}, True)
        complete = complete and (OBJ_GAUGE in instances or room not in ROOMS_PLAY)
        return State(room, to_int(self._read_global("ex_mode")), save, skills, numbers, instances,
                     bool(to_int(self._instance_var(instances, OBJ_GAUGE, "boss_mode"))), trash_cans, complete)

    def controls_locked(self, state: State) -> bool:
        return not state.complete or bool(to_int(self._instance_var(state.instances, OBJ_INPUT, "ignore_A")))

    # --- writing ----------------------------------------------------------------------------------------------------
    @property
    def busy(self) -> bool:
        return self._u32(self.region + 0x10) == 1

    def send(self, ops: list[tuple]) -> bool:
        """ops: (kind, variable, index, value). Executed by the game in its next frame, all of them at once.
        For OP_ENGINE the variable is a function name and the value its arguments. For OP_BUILTIN the variable is
        a built-in variable and the index the address of the instance."""
        if not ops:
            return True
        if self.busy or len(ops) > MAX_OPS:
            return False
        table, texts, args = b"", b"", b""
        for kind, variable, index, value in ops:
            pointer, number = 0, 0.0
            if kind == OP_ENGINE:
                pointer = self.region + OFF_ARGS + len(args)
                args += b"".join(struct.pack("<dII", float(v), 0, 0) for v in value)
                table += struct.pack("<IIIIdQ", kind, self._addr(ENGINE[variable]), len(value), pointer, 0.0, 0)
                continue
            if kind == OP_BUILTIN:
                table += struct.pack("<IIIIdQ", kind, self._addr(BUILTIN[variable]), index, 0, float(value), 0)
                continue
            if kind in (OP_ARRAY_TEXT, OP_TEXT):
                pointer = self.region + OFF_TEXT + len(texts)
                texts += value.encode("ascii") + b"\0"
            else:
                number = float(value)
            if kind == OP_ADDRESS:
                pointer = index
                index = 0
            table += struct.pack("<IIIIdQ", kind, VAR.get(variable, 0), index, pointer, number, 0)
        if len(texts) > REGION_SIZE - OFF_TEXT or len(args) > MAX_ARGS * 16:
            return False
        self.m.write(self.region + OFF_OPS, table)
        if args:
            self.m.write(self.region + OFF_ARGS, args)
        if texts:
            self.m.write(self.region + OFF_TEXT, texts)
        self.m.write(self.region + 0x14, struct.pack("<I", len(ops)))
        self.m.write(self.region + 0x10, struct.pack("<I", 1))
        return True

    def set_var(self, instance: int, name: str, value: float) -> list[tuple]:
        """Operation that sets a numeric variable of an instance, empty if the variable does not exist."""
        address = self._variables(instance).get(VAR[name])
        return [(OP_ADDRESS, "", address, value)] if address else []

    def get_var(self, instance: int, name: str) -> Any:
        address = self._variables(instance).get(VAR[name])
        return self.decode(self.m.read(address, 16)) if address else None

    def patch(self, address: int, data: bytes) -> None:
        """Write game code, address as in the exe."""
        if self.m.read(self._addr(address), len(data)) != data:
            self.m.write_code(self._addr(address), data)

    def patch_number(self, address: int, value: float) -> None:
        """Replace the upper half of a whole number (below 2^20) in the game's code."""
        self.patch(address, struct.pack("<d", value)[4:])

    def patch_object(self, address: int, obj: Any) -> None:
        """Let a create call in the boss rush spawner use another object, None for the original one."""
        if obj is not None:
            self.m.write(self.region + OFF_OBJECT, struct.pack("<dII", obj, 0, 0))
        self.patch(address, struct.pack("<I", self._addr(STATIC_MEILING) if obj is None else self.region + OFF_OBJECT))

    def set_damage_taken(self, factor: float) -> None:
        self.m.write(self.region + OFF_FACTOR, struct.pack("<d", factor))

    def allow_nitori_scene(self, allowed: bool) -> None:
        """Nitori comes to the boss arena of stage 2 as soon as the Yellow Key is owned, which lies behind the boss in
        the normal game. Until the boss is beaten the game checks a flag that can never hold that key."""
        self.patch(NITORI_SCENE_KEY, struct.pack("<I", 91 if allowed else 220))

    def set_pickups_patched(self, patched: bool) -> None:
        """Give skill cards and keys their own 'collected' flags (see locations.py)."""
        for address, old, new, _ in PICKUP_PATCHES:
            wanted = _high(new if patched else old)
            if self.m.read(self._addr(address), 4) != wanted:
                self.m.write_code(self._addr(address), wanted)

    def fix_live_pickups(self, state: State, patched: bool) -> list[tuple]:
        """Pickups which were created before the patch was switched."""
        ops = []
        for _, old, new, obj in PICKUP_PATCHES:
            source, target = (old, new) if patched else (new, old)
            for instance in state.instances.get(obj, ()):
                address = self._variables(instance).get(VAR["item_number"])
                if address and to_int(self.decode(self.m.read(address, 16))) == source:
                    ops.append((OP_ADDRESS, "", address, target))
        return ops

    def popup_text(self, number: int, title: str, description: str) -> list[tuple]:
        key = popup_key(number)
        index = self._text_index.get(key)
        ref = self._read_array("txt")
        if index is None or index * 16 >= len(ref) or self.decode(ref[index * 16:index * 16 + 16]) != key:
            index = None
            for i in range(0, len(ref), 16):
                if struct.unpack_from("<I", ref, i + 12)[0] & 0xFFFFFF == 1 and self.decode(ref[i:i + 16]) == key:
                    index = self._text_index[key] = i // 16
                    break
        if index is None or (index + 2) * 16 >= len(ref):
            return []
        return [(OP_ARRAY_TEXT, "txt", index + 1, ascii_text(title, 28)),
                (OP_ARRAY_TEXT, "txt", index + 2, ascii_text(description, 40))]


class NotReady(MemoryError32):
    """The game is still starting."""


def _high(number: int) -> bytes:
    return struct.pack("<d", number)[4:]


def _signed(value: int) -> int:
    value &= 0xFFFFFFFF
    return value - (1 << 32) if value & 0x80000000 else value


def sync_ops(state: State, received: Received, shopsanity: bool, extra: bool = True) -> list[tuple]:
    """Operations that bring the game in line with the received items. Empty if nothing has to change."""
    if not extra:
        # The extra stage is not part of this multiworld, so whatever was found there simply belongs to the player.
        found = [name for flag, name in EXTRA_PICKUPS.items() if state.save.collected(flag)]
        received = Received(received.names + [PROGRESSIVE if name == ABILITIES[4] else name for name in found])
    save, ops = state.save, []
    bought_clocks, bought_knives = (0, 0) if shopsanity else (save.number(134), save.number(135))
    # Before the first clock is picked up from Nitori the counter has to stay 0, or she would never give it.
    has_clock = save.collected(FIRST_CLOCK)
    wanted = {
        "exaction": min(received.count(PROGRESSIVE), len(ABILITIES)),
        "hpup": received.count(HP_UP),
        "mpup": received.count(MP_UP),
        "exitem_A": received.count(KNIFE_UP) + bought_knives,
        "exitem_B": 1 + received.count(CLOCK_UP) + bought_clocks if has_clock else 0,
    }
    ops += [(OP_GLOBAL, name, 0, value) for name, value in wanted.items() if state.numbers[name] != value]

    for i, key in enumerate(KEYS):
        index = 90 + i
        if received.count(key):
            if save.value(index) != str(index):
                ops.append((OP_ARRAY_TEXT, "save_temp", index, str(index)))
        elif save.collected(index):
            ops.append((OP_ARRAY, "save_temp", index, 0))

    owned = {i + 1 for i, name in enumerate(SKILLS) if received.count(name)}
    skills = list(dict.fromkeys(s for s in state.skills if s in owned or s >= 10))
    skills += sorted(owned.difference(skills))
    grants = received.grants
    paid = save.number(SLOT_GOLD)
    grants, total = grants[paid:], len(grants)
    for name, number in CONSUMABLES.items():
        count = grants.count(name)
        if count:
            ops.append((OP_ARRAY_TEXT, "save_temp", 130 + number, str(save.number(130 + number) + count)))
            if 10 + number not in skills:
                skills.append(10 + number)
    if skills != state.skills:
        ops += [(OP_ARRAY, "skill", i, value) for i, value in enumerate(skills)]
        ops.append((OP_GLOBAL, "skill_total", 0, len(skills)))
        ops.append((OP_GLOBAL, "skilluse", 0, 0))

    if grants:
        added: dict[str, int] = {}
        for name in grants:
            if name in GOLD:
                added["gold"] = added.get("gold", 0) + GOLD[name]
            elif name in EXPERIENCE:
                added["experience"] = added.get("experience", 0) + EXPERIENCE[name]
            elif name in GEMS:
                gem, amount = GEMS[name]
                added[gem] = added.get(gem, 0) + amount
        ops += [(OP_ADD, name, 0, amount) for name, amount in added.items()]
        ops.append((OP_ARRAY, "save_temp", SLOT_GOLD, total))
    return ops


# save flag: pickup of the extra stage
EXTRA_PICKUPS = {84: ABILITIES[4], 31: SKILLS[6], 37: FIRE_WARD}


def is_fresh(state: State, flags: "set[int]") -> bool:
    """A new game in which nothing was picked up yet."""
    return not state.skills and not state.trash_cans and not any(state.save.collected(i) for i in flags | set(CRYSTALS) | set(range(90, 96)))


def crystal_locations(state: State) -> tuple[list[str], list[tuple]]:
    """Which crystals were broken. The stage is remembered in the save, as the game only knows the colour."""
    rooms, ops = [], []
    for i in CRYSTALS:
        if not state.save.collected(i):
            continue
        slot = SLOT_CRYSTAL_ROOM + i - CRYSTALS.start
        room = state.save.number(slot)
        if not room:
            room = state.room
            ops.append((OP_ARRAY, "save_temp", slot, room))
        rooms.append(room)
    names = [f"Stage {ROOM_TO_STAGE[r]} - Crystal" for r in (5, 7) if r in rooms]
    names += [f"Stage 5 - Crystal {n + 1}" for n in range(min(rooms.count(9), 2))]
    names += [f"Extra Stage - Crystal {n + 1}" for n in range(min(rooms.count(ROOM_EXTRA), 3))]
    return names, ops
