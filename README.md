# Dungeon Quest Guide for Polestar

A community addon for [Polestar](https://polestar.guide) on World of Warcraft: Forever:
**one guide per dungeon and faction** that takes you through everything the dungeon's
quests need, in order:

1. the **prerequisite chains**: pick-up, objectives (with the place on the map) and hand-in,
   step by step, as deep as the chain goes,
2. **picking up** the dungeon's quests,
3. the **run**: Polestar's arrow to the entrance, then the objectives inside,
4. the **hand-ins**, and a second run where a follow-up quest needs one.

All of Forever's dungeons and raids with quests are covered, the new ones included
(The Hall of Thanes, Ruins of Lordaeron, Excavation Site: Wetlands, City of Dalaran,
The Drowned City, Krol'dok Stronghold, Alcaz Prison, Blackmaw Hold, The Shaper's Terrace,
Hyjal Summit, The Barrow Deeps). Class- and race-only quests show only for those characters.

## Install

Needs Polestar.

- **WoWDeck (Steam Deck):** Decky → WoWDeck → "From a link" →
  `https://github.com/PatrickLaabs/polestar-dungeon-quests`
- **By hand:** download the zip from the
  [latest release](https://github.com/PatrickLaabs/polestar-dungeon-quests/releases/latest)
  and unzip it into `Interface/AddOns`, next to the Polestar folders.

In game: `/polestar guides` → **Community guides** → Dungeon Quest Guide, or Polestar's
Dungeons page.

## Where the data comes from

The guides are generated, not written by hand: `tools/generate.py` builds them from
[QuestieDB](https://github.com/Questie/QuestieDB)'s Forever data (quests, prerequisites,
objective places, entrances) and leaves out every quest Questie's blacklist marks as not on
Forever (Season of Discovery, removed, duplicates). Quest titles, givers and their
coordinates are filled in by Polestar's compiler from its own data. Polestar's curated
dungeon entrances are used where it has them.

```sh
tools/update.sh        # clones/updates QuestieDB, Questie and Polestar into ./build, regenerates guides/
```

Raise `version` in `pack.json`, commit, and tag `vX.Y.Z`: the workflow lints, playtests and
builds the release zip.

## Problems

This is not Polestar's own pack: report wrong or stuck steps here, in this repository's
issues, with Polestar's **Copy report** text (Options → Community guides).

## Licence

GPL-3.0-or-later (see `LICENSE`), as the QuestieDB data it is generated from.
