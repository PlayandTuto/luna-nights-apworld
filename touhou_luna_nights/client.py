"""Archipelago client for Touhou Luna Nights."""
import asyncio
import logging
import time
from typing import Any, Optional

from CommonClient import (ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, handle_url_arg, logger,
                          server_loop)
from MultiServer import mark_raw
from NetUtils import ClientStatus

from .bosses import BOSS_NAMES, BOSS_PLACES, BossSwap
from .game import (BOSSES, EXTRA_PICKUPS, LAST_BOSSES, OP_ARRAY, OP_GLOBAL, ROOM_GAME_OVER, ROOM_TO_STAGE,
                   SLOT_MARK, LunaGame, NotReady, Received, State, UnsupportedVersion, crystal_locations, is_fresh,
                   sync_ops)
from .items import ABILITIES, GAME, ITEM_ID_TO_NAME, ITEM_NAME_TO_ID, PROGRESSIVE
from .locations import FLAG_TO_LOCATION, LOCATION_NAME_TO_ID, TRASH_CAN_TO_LOCATION
from .memory import MemoryError32, WindowsProcess

POLL = 0.1
CLIENT_VERSION = "0.4.1"
SUPPORTED_WORLD_VERSIONS = (1, 2)    # 1 has no choice of goals and no extra stage

GOAL_FLANDRE, GOAL_EXTRA, GOAL_MAIN, GOAL_ALL = range(4)
# Bits of the beaten bosses, by their place. The first six are the main ones.
PLACES = ("Stage 1", "Stage 2", "Stage 3", "Stage 4", "Nitori", "Flandre", "Extra Stage boss", "Reimu")
ROOM_BIT = {5: 0, 6: 1, 7: 2, 8: 3, 9: 4, 10: 6}
LAST_BIT = {9: 5, 10: 7}
GOAL_BITS = {GOAL_FLANDRE: 1 << 5, GOAL_EXTRA: 1 << 7, GOAL_MAIN: 0b111111, GOAL_ALL: 0b11111111}
GOAL_TEXT = {
    GOAL_FLANDRE: "defeat Flandre in stage 5",
    GOAL_EXTRA: "defeat Reimu in the extra stage (opens after Flandre, white gate in stage 1)",
    GOAL_MAIN: "defeat the bosses of stages 1-4, Nitori and Flandre",
    GOAL_ALL: "defeat every boss, also Cirno and Reimu in the extra stage",
}


class LunaCommands(ClientCommandProcessor):
    ctx: "LunaContext"

    def _cmd_luna(self) -> None:
        """Show the connection to the game."""
        self.output(f"Client {CLIENT_VERSION}. Game: {self.ctx.game_status}")
        if self.ctx.luna is None:
            return
        try:
            state = self.ctx.luna.read_state()
            mark = state.save.number(SLOT_MARK)
            bound = bool(mark) and mark == self.ctx.slot_data.get("save_mark")
            self.output(f"Room {state.room}, save bound to this multiworld: {'yes' if bound else 'no'}, "
                        f"abilities {state.numbers['exaction']}, skills {state.skills}, "
                        f"items received {len(self.ctx.items_received)}")
        except MemoryError32 as error:
            self.output(f"Cannot read the game: {error or type(error).__name__}")

    def _connected(self) -> bool:
        if self.ctx.server and self.ctx.slot is not None:
            return True
        self.output("Connect to a multiworld server first.")
        return False

    @mark_raw
    def _cmd_hint(self, item: str = "") -> None:
        """Ask the server where an item is, for example /hint Progressive Ability. Same as !hint."""
        if self._connected():
            asyncio.create_task(self.ctx.send_msgs([{"cmd": "Say", "text": f"!hint {item}".strip()}]))

    @mark_raw
    def _cmd_hint_location(self, location: str = "") -> None:
        """Ask the server what is at a location. Same as !hint_location."""
        if self._connected():
            asyncio.create_task(self.ctx.send_msgs([{"cmd": "Say", "text": f"!hint_location {location}".strip()}]))

    def _cmd_goal(self, action: str = "") -> None:
        """Show your goal. /goal send marks it as completed by hand, only for when the client
        missed the victory: the server may then release all your remaining items."""
        if not self._connected():
            return
        if action.lower() == "send":
            self.ctx.finished_game = True
            asyncio.create_task(self.ctx.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}]))
            self.output("Goal sent to the server.")
            return
        self.output(f"Goal: {GOAL_TEXT[self.ctx.goal]}. Completed: {'yes' if self.ctx.finished_game else 'not yet'}. "
                    f"Checks: {len(self.ctx.checked_locations)} of "
                    f"{len(self.ctx.checked_locations) + len(self.ctx.missing_locations)}.")
        if self.ctx.goal in (GOAL_MAIN, GOAL_ALL):
            left = [name for i, name in enumerate(PLACES)
                    if GOAL_BITS[self.ctx.goal] >> i & 1 and not self.ctx.beaten >> i & 1]
            self.output("Bosses left: " + (", ".join(left) or "none"))

    def _cmd_boss(self, stage: str = "", boss: str = "") -> None:
        """Test random bosses: /boss 2 patchouli puts Patchouli into stage 2, /boss extra marisa puts Marisa in
        place of Cirno, /boss off restores all."""
        order = self.ctx.swap.order
        if self.ctx.swap.active:
            self.output("Not during a boss fight.")
            return
        if stage == "off":
            order[:] = range(5)
        elif stage:
            found = [i for i, name in enumerate(BOSS_NAMES) if boss and name.lower().startswith(boss.lower())]
            places = ("1", "2", "3", "4", "extra")
            if stage.lower() not in places or not found:
                self.output("Usage: /boss <1-4|extra> <meiling|marisa|patchouli|remilia|cirno> or /boss off")
                return
            order[places.index(stage.lower())] = found[0]
        self.output(", ".join(f"{BOSS_PLACES[i]}: {BOSS_NAMES[b]}" for i, b in enumerate(order)))

    def _cmd_deathlink(self) -> None:
        """Turn DeathLink on or off."""
        enabled = "DeathLink" not in self.ctx.tags
        asyncio.create_task(self.ctx.update_death_link(enabled))
        self.output(f"DeathLink {'on' if enabled else 'off'}")


class LunaContext(CommonContext):
    game = GAME
    command_processor = LunaCommands
    items_handling = 0b111

    def __init__(self, server_address: Optional[str], password: Optional[str]):
        super().__init__(server_address, password)
        self.luna: Optional[LunaGame] = None
        self.game_status = "not connected"
        self.slot_data: dict[str, Any] = {}
        self.found: set[str] = set()
        self.pending_death = False
        self.own_death_ignored = False
        self.was_playing = False
        self.boss_gone_since: Optional[float] = None
        self.last_save_problem = False
        self.items_settled_at = 0.0
        self.swap = BossSwap()
        self.abilities_shown = -1
        self.stage2_clear_since: Optional[float] = None
        self.beaten_here = 0

    async def server_auth(self, password_requested: bool = False) -> None:
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()

    def make_gui(self):
        ui = super().make_gui()
        ui.base_title = "Touhou Luna Nights Client"
        return ui

    def on_package(self, cmd: str, args: dict) -> None:
        if cmd == "Connected":
            self.slot_data = args.get("slot_data") or {}
            self.found.clear()
            self.beaten_here = 0
            self.finished_game = False
            self.abilities_shown = -1
            self.pending_death = False
            self.items_settled_at = time.monotonic() + 1  # the item list arrives right after this packet
            if self.slot_data.get("world_version") not in SUPPORTED_WORLD_VERSIONS:
                logger.error("This seed was generated with a different version of the apworld. Use the same version.")
                self.slot_data = {}
                return
            if not self.swap.active:
                order = list(self.slot_data.get("bosses") or ())
                self.swap.order[:] = order + list(range(len(order), 5))
            self.set_notify(self.beaten_key)
            asyncio.create_task(self.update_death_link(bool(self.slot_data.get("death_link"))))
            asyncio.create_task(self.send_msgs([{"cmd": "LocationScouts", "create_as_hint": 0,
                                                 "locations": sorted(self.missing_locations | self.checked_locations)}]))

        elif cmd == "ReceivedItems":
            owned = min(self.received().count(PROGRESSIVE), self.ability_count)
            if owned != self.abilities_shown:
                self.abilities_shown = owned
                logger.info("Your abilities: " + (", ".join(ABILITIES[:owned]) or "none"))

    async def disconnect(self, *args, **kwargs) -> None:
        self.slot_data = {}
        await super().disconnect(*args, **kwargs)

    def on_deathlink(self, data: dict[str, Any]) -> None:
        super().on_deathlink(data)
        self.pending_death = True

    def set_status(self, text: str) -> None:
        if text != self.game_status:
            self.game_status = text
            logger.info(f"Game: {text}")

    @property
    def goal(self) -> int:
        return self.slot_data.get("goal", GOAL_FLANDRE)

    @property
    def has_extra(self) -> bool:
        return self.goal in (GOAL_EXTRA, GOAL_ALL)

    @property
    def ability_count(self) -> int:
        return len(ABILITIES) if self.has_extra else len(ABILITIES) - 1

    @property
    def beaten_key(self) -> str:
        return f"touhou_luna_nights_bosses_{self.team}_{self.slot}"

    @property
    def beaten(self) -> int:
        """Beaten bosses. The server keeps them too, so an old save or a restarted client loses none."""
        return self.beaten_here | (self.stored_data.get(self.beaten_key) or 0)

    # --- game -------------------------------------------------------------------------------------------------------
    def received(self) -> Received:
        return Received([ITEM_ID_TO_NAME[i.item] for i in self.items_received if i.item in ITEM_ID_TO_NAME])

    def popup_for(self, location: str) -> tuple[str, str]:
        info = self.locations_info.get(LOCATION_NAME_TO_ID[location])
        if info is None:
            return "Archipelago Item", "Sent to the multiworld"
        name = self.item_names.lookup_in_slot(info.item, info.player)
        if info.player == self.slot and info.item == ITEM_NAME_TO_ID[PROGRESSIVE]:
            # The server has not answered yet, so this one is not counted among the received items.
            owned = self.received().count(PROGRESSIVE)
            if owned < self.ability_count:
                return ABILITIES[owned], f"Progressive Ability {owned + 1} of {self.ability_count}"
        if info.player == self.slot:
            return name, "Your own item"
        return name, f"For {self.player_names.get(info.player, 'another player')}"

    async def poll_game(self) -> None:
        luna = self.luna
        state = luna.read_state()
        await self.handle_deaths(state)
        if not state.playing:
            self.boss_gone_since = None
            self.swap.leave(luna)
            luna.set_pickups_patched(True)  # before a room creates its pickups
            luna.allow_nitori_scene(False)
            self.stage2_clear_since = None
            return
        if luna.busy or time.monotonic() < self.items_settled_at:
            return

        mark = self.slot_data["save_mark"]
        if state.save.number(SLOT_MARK) != mark:
            if state.save.number(SLOT_MARK) or not is_fresh(state, set(FLAG_TO_LOCATION)):
                luna.set_pickups_patched(False)
                luna.allow_nitori_scene(True)
                luna.send(luna.fix_live_pickups(state, False))
                if not self.last_save_problem:
                    self.last_save_problem = True
                    logger.warning("This save file does not belong to this multiworld. Nothing is sent or received. "
                                   "Start a New Game in an empty save slot.")
                return
            luna.send([(OP_ARRAY, "save_temp", SLOT_MARK, mark)])
            logger.info("New save file connected to this multiworld.")
            return
        self.last_save_problem = False
        self.was_playing = True

        luna.set_pickups_patched(True)
        ops = luna.fix_live_pickups(state, True)
        ops += await self.check_locations_in(state)
        ops += sync_ops(state, self.received(), bool(self.slot_data.get("shopsanity")), self.has_extra)
        boss_ops, message = self.swap.poll(luna, state)
        ops += boss_ops
        luna.allow_nitori_scene(self.stage2_clear(state))
        if message:
            logger.info(message)
        if self.pending_death and state.numbers["hp"] >= 1 and not luna.controls_locked(state):
            self.pending_death = False
            self.own_death_ignored = True
            ops.append((OP_GLOBAL, "hp", 0, 0))
        luna.send(ops)

    async def handle_deaths(self, state: State) -> None:
        if state.room == ROOM_GAME_OVER and self.was_playing:
            self.was_playing = False
            if self.own_death_ignored:
                self.own_death_ignored = False
            elif "DeathLink" in self.tags:
                await self.send_death(f"{self.player_names.get(self.slot, 'Sakuya')} ran out of time.")
            self.pending_death = False
        elif not state.playing and state.room != ROOM_GAME_OVER:
            self.was_playing = False
            self.own_death_ignored = False

    def stage2_clear(self, state: State) -> bool:
        """The boss of stage 2 is beaten and its defeat scene is over."""
        flag, boss, destroyed = BOSSES[6]
        if state.room != 6 or state.save.number(flag) != 1 or state.boss_mode or self.swap.active \
                or boss in state.instances or destroyed in state.instances:
            self.stage2_clear_since = None
            return False
        if self.stage2_clear_since is None:
            if not state.complete:
                return False
            self.stage2_clear_since = time.monotonic()
        return time.monotonic() - self.stage2_clear_since > 2

    def boss_defeated(self, state: State) -> bool:
        if state.room not in BOSSES:
            return False
        flag, boss, destroyed = BOSSES[state.room]
        if self.swap.active and destroyed not in state.instances:
            return False
        if destroyed in state.instances:
            return True
        # Also covers a boss beaten while the client was not running: the flag is only saved after a won fight.
        if state.save.number(flag) == 1 and boss not in state.instances and not state.boss_mode \
                and state.complete:
            self.boss_gone_since = self.boss_gone_since or time.monotonic()
            return time.monotonic() - self.boss_gone_since > 5
        self.boss_gone_since = None
        return False

    def beaten_bosses(self, state: State) -> int:
        bits = 0
        for room, bit in ROOM_BIT.items():
            # The flag is set when a fight starts, so inside that stage it is not enough.
            if self.boss_defeated(state) if state.room == room else state.save.number(BOSSES[room][0]) == 1:
                bits |= 1 << bit
        for room, bit in LAST_BIT.items():
            destroyed, flag = LAST_BOSSES[room]
            if state.save.number(flag) == 1 or (state.room == room and destroyed in state.instances):
                bits |= 1 << bit
        return bits

    async def check_locations_in(self, state: State) -> list[tuple]:
        found, ops = set(), []
        for flag, location in FLAG_TO_LOCATION.items():
            if state.save.collected(flag):
                found.add(location)
                location_id = LOCATION_NAME_TO_ID[location]
                if location_id not in self.server_locations:
                    if location not in self.found and flag in EXTRA_PICKUPS:
                        ops += self.luna.popup_text(flag, EXTRA_PICKUPS[flag], "Extra stage")
                elif location not in self.found and location_id not in self.checked_locations:
                    ops += self.luna.popup_text(flag, *self.popup_for(location))
        beaten = self.beaten_bosses(state)
        for room, bit in ROOM_BIT.items():
            if state.room == room and beaten >> bit & 1:
                stage = ROOM_TO_STAGE.get(room)
                found.add("Extra Stage - Boss" if stage is None else
                          "Stage 5 - First Boss" if stage == 5 else f"Stage {stage} - Boss")
        if beaten >> LAST_BIT[9] & 1:
            found.add("Stage 5 - Final Boss")
        names, crystal_ops = crystal_locations(state)
        found.update(names)
        ops += crystal_ops
        found.update(name for can, name in TRASH_CAN_TO_LOCATION.items() if can in state.trash_cans)
        if self.slot_data.get("shopsanity"):
            found.update(f"Shop - Time Up {n + 1}" for n in range(min(state.save.number(134), 5)))
            found.update(f"Shop - Knife Up {n + 1}" for n in range(min(state.save.number(135), 5)))
        if found - self.found:
            self.found |= found
            await self.check_locations({LOCATION_NAME_TO_ID[name] for name in self.found} & self.server_locations)

        if beaten & ~self.beaten:
            self.beaten_here |= beaten
            await self.send_msgs([{"cmd": "Set", "key": self.beaten_key, "default": 0, "want_reply": True,
                                   "operations": [{"operation": "or", "value": self.beaten_here}]}])
            wanted = GOAL_BITS[self.goal]
            if self.goal in (GOAL_MAIN, GOAL_ALL):
                logger.info(f"Bosses beaten: {(self.beaten & wanted).bit_count()} of {wanted.bit_count()}")
        if self.beaten & GOAL_BITS[self.goal] == GOAL_BITS[self.goal] and not self.finished_game:
            self.finished_game = True
            await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
        return ops


async def game_loop(ctx: LunaContext) -> None:
    last_success = time.monotonic()
    reported = False

    def report(problem: Exception) -> None:
        """Short read errors are normal while the game loads. Lasting ones must not stay hidden."""
        nonlocal reported
        if not reported and time.monotonic() - last_success > 10:
            reported = True
            logger.error(f"The client is attached but cannot read the game: {problem or type(problem).__name__}. "
                         "Please report this message.")

    while not ctx.exit_event.is_set():
        delay = POLL
        try:
            if ctx.luna is None:
                ctx.luna = LunaGame(WindowsProcess("touhou_luna_nights"))
                ctx.set_status("connected")
            if ctx.slot_data and ctx.slot is not None and ctx.server and not ctx.server.socket.closed:
                await ctx.poll_game()
            last_success, reported = time.monotonic(), False
        except NotReady as error:
            report(error)
            delay = 0.5
        except UnsupportedVersion as error:
            ctx.set_status(str(error))
            delay = 5
        except MemoryError32 as error:
            if ctx.luna is not None:
                # A single failed read can happen while the game changes rooms, so check if the game still exists.
                try:
                    ctx.luna.busy
                    report(error)
                    delay = 0.2
                except MemoryError32:
                    ctx.luna.m.close()
                    ctx.luna = None
                    ctx.set_status("closed")
            else:
                ctx.set_status(str(error))
                last_success = time.monotonic()
                delay = 2
        except Exception:
            logging.getLogger("Client").exception("Unexpected error in the game loop")
            delay = 2
        try:
            await asyncio.wait_for(ctx.exit_event.wait(), delay)
        except asyncio.TimeoutError:
            pass


async def main(args) -> None:
    ctx = LunaContext(args.connect, args.password)
    ctx.auth = args.name
    ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
    if gui_enabled:
        ctx.run_gui()
    ctx.run_cli()
    loop = asyncio.create_task(game_loop(ctx), name="game loop")
    await ctx.exit_event.wait()
    await loop
    await ctx.shutdown()


def launch(*argv: str) -> None:
    import colorama
    import Utils
    Utils.init_logging("TouhouLunaNightsClient", exception_logger="Client")
    parser = get_base_parser(description="Touhou Luna Nights Archipelago Client")
    parser.add_argument("--name", default=None, help="Slot name to connect as.")
    parser.add_argument("url", nargs="?", help="Archipelago connection url")
    args = handle_url_arg(parser.parse_args(argv))
    colorama.just_fix_windows_console()
    asyncio.run(main(args))
    colorama.deinit()
