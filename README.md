# Touhou Luna Nights for Archipelago

[Polska wersja](README_PL.md)

An unofficial [Archipelago](https://archipelago.gg) world and client for **Touhou Luna Nights**.

> **Beta.** Played and tested in the real game, but not in every combination of options.
> Please [report](../../issues) what works and what does not.

## What is randomized

| Items | Checks |
|---|---|
| Slide, Double Jump, Grip Knife, Screw Knife (Progressive Ability) | Every pickup of stages 1 to 5 |
| Skill cards and coloured keys | Bosses and crystals |
| HP, MP, Knife and Time Ups | 15 trash cans: throw in an empty can from a vending machine |
| Gold, EXP, gems and recovery items as filler | Optional: 10 upgrades in Nitori's shop |

That is 58 checks by default and up to 76 with the extra stage and the shop.

## Goals

| `goal` | What you have to do |
|---|---|
| `flandre` | Defeat Flandre |
| `extra_stage` | Defeat Reimu at the end of the extra stage |
| `main_bosses` | Defeat the bosses of stages 1 to 4, Nitori and Flandre |
| `all_bosses` | The same, and also Cirno and Reimu |

The extra stage opens after Flandre, like in the normal game. It only has checks if the goal needs it.

## Random bosses

`random_bosses` shuffles Meiling, Marisa, Patchouli and Remilia, and with `with_cirno` also Cirno. Health, attacks,
damage and experience are fitted to the stage, and the music follows the boss. Nitori, Flandre and Reimu never move.
The introduction still shows the original boss; the other one takes over when the fight starts.

## Setup

You need Windows, [Archipelago](https://github.com/ArchipelagoMW/Archipelago/releases) 0.6.4 or newer,
and your own copy of Touhou Luna Nights for PC. The game is not included. The client checks the exe and refuses
versions it does not know.

1. Download `touhou_luna_nights.apworld` and `TouhouLunaNights.yaml` from [Releases](../../releases).
2. Double-click `touhou_luna_nights.apworld` and restart the Archipelago Launcher.
3. Edit the YAML (at least `name`), put it in the `Players` folder and click **Generate**.
4. Upload the zip from the `output` folder to [archipelago.gg/uploads](https://archipelago.gg/uploads)
   and create a room.
5. Open **Touhou Luna Nights Client** in the Launcher and connect to the room.
6. Start the game, wait for `Game: connected` and start a **New Game** in an empty save slot.

That save now belongs to the room. Always have the client connected while you play it. Other saves are left alone.

## Client commands

| Command | What it does |
|---|---|
| `/luna` | Shows the connection to the game |
| `/goal` | Shows your goal and progress |
| `/goal send` | Completes the goal by hand. The server may then release all your remaining items |
| `/hint Progressive Ability` | Asks the server where an item is |
| `/hint_location Stage 1 - Boss` | Asks the server what is at a location |
| `/boss 2 patchouli`, `/boss off` | Changes a boss, for testing |
| `/deathlink` | Switches DeathLink |

## Known limits

- The first clock from Nitori is not randomized. Time Ups count once you have it.
- With a goal of several bosses the place counts, not the character.
- After updating the apworld, restart the client and the game.
- When another player finishes, the server may collect their items from your world. Those checks are then done, and
  the pickups there give nothing.

## Building

`python build.py` creates `touhou_luna_nights.apworld`.

## Credits

- Team Ladybug, the makers of Touhou Luna Nights
- The [Archipelago](https://github.com/ArchipelagoMW/Archipelago) team

Touhou Project belongs to Team Shanghai Alice (ZUN). This is a fan project, not affiliated with or endorsed by them
or the makers and publisher of the game. The code is under the [MIT License](LICENSE).
