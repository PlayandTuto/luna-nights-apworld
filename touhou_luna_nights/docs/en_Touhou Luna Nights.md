# Touhou Luna Nights

## What is randomized?

Every pickup of the main story (stages 1-5): movement abilities, skill cards, coloured keys, HP / MP / Knife / Time Ups,
the crystals and the bosses. The 15 trash cans of these stages, by default with filler
items only. Optionally the 10 upgrades sold in the shop.

* To check a trash can, buy a drink from a vending machine and throw the empty can in.
* **Progressive Ability** gives, in this order: Slide, Double Jump, Grip Knife, Screw Knife. With the extra
  stage there is a fifth one, the Dash.
* The first clock from Nitori (the time stop itself) is not randomized. Time Ups you receive before it start to count
  once you have it.
* **Random Bosses** (off by default) shuffles the bosses of stages 1-4, optionally together with Cirno. The introduction still shows the
  original boss, the other one takes over when the fight starts. Nitori, Flandre and Reimu never move.
* The extra stage has locations if the goal needs it: Cirno, the Fire Ward (makes the burning talismans harmless), the
  dash, the Bound Knife card and three crystals. It opens after Flandre is beaten, like in the normal game. Otherwise
  the *Bound Knife* is still an item in the pool. The boss rush has no locations.
* The filler items are gold, experience, gems and the recovery items from the shop. Gems raise a stat a tiny bit each
  and can be sold.

## What is the goal?

Your choice in the YAML:

* **Flandre**: defeat Flandre in stage 5.
* **Extra Stage**: defeat Reimu at the end of the extra stage.
* **Main Bosses**: defeat the bosses of stages 1-4, Nitori and Flandre.
* **All Bosses**: the main bosses, Cirno and Reimu.

With random bosses the place counts, not the character. `/goal` in the client shows which bosses are left.

## What does another world's item look like?

Skill cards and keys keep their look in the room. The window after a pickup shows the real item and its owner.
The counters in the status screen show what you received, not what you picked up.
