# Polished Crystal -> pokeemerald-expansion Port

This branch ports the complete Polished Crystal game onto pokeemerald-expansion.
Polished Crystal is the source of truth for gameplay, Pokemon data, graphics,
sprite metadata, presentation and content. pokeemerald-expansion supplies the
GBA runtime and implementation framework.

## Intended deliverable

The baseline is **Polished Crystal running in a GBA engine**, with its complete
data and identity migrated. Expansion's added capacity and capabilities remain
available for later hack customization.

| Responsibility | Target |
| --- | --- |
| Default playable game | Polished Crystal's roster, data, balance, battle behavior, art, UI, maps, events and progression |
| Engine capacity | Retain Expansion's support for more Pokemon, more moves, larger map data and other extensions |
| Future customization | Additional content and mechanics stay available for deliberate use after the source baseline is established |

Source fidelity does not require GBC memory banking, narrow identifiers, table
limits or identical binary records. Preserve the GBA engine's extensible data
structures and use explicit source-to-target mappings. Conversely, retained
Expansion content must not silently enter the source campaign through default
species data, encounters, trainer parties, learnsets, evolutions, rewards or
battle rules. Unused optional content can remain in the repository; its presence
does not make it part of the Polished Crystal baseline.

## Engine base

- Repository: PKMN2K/pokeemerald-expansion
- Branch: polished-crystal-port
- Base release: pokeemerald-expansion 1.17.0
- Base commit: e8bd1cd7b03fc032ea37e3ecd38b379b5d01a1e7

## Polished Crystal source pin

- Repository: Rangi42/polishedcrystal
- Release: v3.2.3
- Source commit: 3fa43192379df5c3e7b09a08e4d5d79af4f02f42
- Source variant: default release build (`FAITHFUL` undefined), including the
  hack's own rebalanced data; other optional source build modifiers are off.

Do not silently advance this source pin. Any future source upgrade should be deliberate and recorded here.

### Supplemental asset pins

Some authentic Polished Crystal assets were added after v3.2.3. When one is deliberately imported, pin it separately rather than silently moving the whole project baseline.

- Chris running sprite:
  - Repository: Rangi42/polishedcrystal
  - Development commit: 9dfcd39459a505f2cd0901de2d878cb93f9e4773
  - Source: `gfx/sprites/chris_run.png`
  - Reason: dedicated PLAYER_RUN / SPRITE_CHRIS_RUN artwork is not present in v3.2.3.

## Porting rule

The user's scope clarification on 2026-11-05 explicitly includes the battle
engine, all Pokemon data and sprites, and all supporting sprite data. This
applies to ordinary mechanics as well as Polished Crystal-specific changes.

Port or reproduce the pinned source in the GBA runtime. RGBDS assembly cannot
run directly on the GBA; implement its required behavior in C and native
scripts/data. Reuse an Expansion implementation only when its behavior matches
Polished Crystal. A matching move/species name or a generation preset is not
evidence of parity, and `GEN_LATEST` is not the port's target specification.

| Area | Required source coverage |
| --- | --- |
| Battle engine | Damage/stat calculations, turn order, RNG/probabilities, status, move effects, abilities, held items, weather, AI, capture and battle rewards |
| Pokemon data | Species/forms, stats, types, abilities, evolutions, level/egg/TM/tutor learnsets, growth, breeding, catch/EXP/EV data, held items and Pokedex data |
| Pokemon graphics | Front/back sprites, icons, overworld art, normal/shiny palettes and supported form/gender variants |
| Sprite data | Dimensions, frame/tile mappings, animation sequences and timing, palette selection, positioning/anchors and visible effects |
| Other graphics and presentation | Trainer/player/NPC art, tilesets, maps, collision, UI, battle presentation and source audio |
| Game content | Trainer parties and AI, encounter tables, items, scripts/events, progression and the complete Johto/Kanto campaign |

Conversions may change binary layout, compression, numeric IDs and canvas
padding where required by the GBA. Preserve the source pixels, colors and
observable behavior; record the source-to-target mapping. Target storage
differences such as DV/IV representation must also preserve the intended
source behavior rather than silently changing balance.

Existing separately requested additions retain their documented scope. In
particular, the standalone HGSS music backups are not authorized for live
integration by this clarification.

### Battle and Pokemon parity: current gaps

The campaign through Falkner is playable, but this full scope is **not yet
implemented**. The [baseline audit](tools/polished_port/PARITY_AUDIT.md) records
the inherited assumptions and the work still required after the learnset
import described below:

- `include/config/battle.h` still selects many Expansion generation defaults.
  They need comparison with Polished Crystal's actual battle implementation.
- Source base stats, types, ability slots and level-up/evolution-move tables now
  use shared accessors in the Johto build. Expansion still supplies ability
  effects and sprite/animation bindings. Egg/teaching data and evolution rules are
  imported separately below, including default mid-trainer timing; hidden-form
  and optional-setting gaps remain explicit.
- Pokemon battle sprites, palettes, icons and animation metadata still need
  the comprehensive source import. Imported trainer and overworld artwork does
  not establish completion of Pokemon battle graphics.
- Native ability/nature selection, trainer AI and the current DV-to-IV/EV
  adaptations need a source-parity audit. Earlier phase descriptions identify
  the current implementation, not an accepted final substitution.
- The 16 generic battle-test repairs in `d6911800` maintain the runtime. Their
  passing tests do not verify Polished Crystal rules or approve extra mechanics
  absent from the source.

The next battle/data work must use the pinned source inventory and current live
bindings to import remaining data/assets and adapt mechanics with source-based tests.
Every temporary native fallback for Polished Crystal content remains an open
parity gap. Unused Expansion content retained for later customization is not a
gap. Retain the existing campaign replay as regression coverage when changing
the battle foundation.

### Source level-up data and species identities

`build_pokemon_learnsets.py` imports the pinned default release's level-up and
evolution moves through its species/form pointer tables. It resolves source
conditionals explicitly and retains blob hashes for all inputs. All **391**
source species/form identities now resolve: **361** bind to existing Expansion
species IDs and **30** have new, separate IDs. These include Armored Mewtwo,
the source red Gyarados form, and cosmetic Arbok, Pikachu and Magikarp variants.
Their original art remains pending; registering data does not complete artwork.

`P_POLISHED_LEVEL_UP_LEARNSETS` is enabled in the Johto demo build. The shared
accessor now supplies source moves for new starters, gifts, eggs, trades and
wild Pokemon, subsequent level-up, evolution moves and relearning. Source
examples include Cyndaquil learning Ember at level 10, Chikorita learning
HealingLight at level 12 and both screens at level 17, and Togepi learning
Fresh Snack at level 29. Extra Expansion species keep their own tables.
Existing saved moves are not rewritten.

Fury Strikes, HealingLight and Fresh Snack have distinct new ordinary move IDs,
with generated source names, descriptions and basic data. Their native battle
adapters preserve the source six-slot multi-hit distribution, floor-before-
doubling sun healing, Utility Umbrella's rain/sun limits and rounded-down
half-HP healing. Existing ordinary move IDs remain unchanged. Their original
battle animations and Fresh Snack's field use are still pending, as are other
source move data/effects. Evolution rules are imported in the separate phase below.

Checks include deterministic regeneration, all source identity counts and
variant handling, native construction/learning/form/capacity tests, custom-move
battle tests, and player starter-move assertions in the real-input emulator
campaign. Passing these checks completes this data import for the currently
mapped identities; it does not complete the broader Pokemon or battle port.

### Source species base data

`build_pokemon_base_data.py` joins the pinned `BaseData` INCLUDE order to the
source species/form indices. Default-release conditionals are resolved before
conversion, and all inputs have Git blob hashes. The resulting 391 mappings
cover base stats, both types, all three ability slots, growth, catch rate, base
experience, EV yields, gender, egg groups, egg-cycle counts and initial happiness.

`P_POLISHED_SPECIES_DATA` defaults to the Johto demo profile. A shared accessor
selects compact source records for all gameplay consumers: Pokemon/trainer
creation, battle typing/stats/rewards/capture, growth, breeding and stat displays.
Other Expansion species and the native profile retain their existing values.
Examples include Bug/Psychic Butterfree with 110 Special Attack and Special
Defense, Ghost/Flying Noctowl, Chikorita's second ability Natural Cure, and
Armored Mewtwo's Psychic/Steel typing and distinct stats/EV yields.

Source female fractions map exactly to GBA personality thresholds: each eighth
uses 32 of the 256 possible low-byte values. Fixed-gender species retain the
native female-only and genderless sentinels. Source hatch nibbles
become `(n + 1) * 5` cycles, including literal nibble 4 for Galarian Mr. Mime;
`HATCH_UNKNOWN` becomes 80. Step timing and breeding rules still need their own
source parity work. Initial happiness uses source `BASE_HAPPINESS` (70).

All existing Pokemon IDs 1..1572 remain unchanged; new forms occupy 1573..1602.
The non-saved Egg graphics sentinel moves to 1603. Saved eggs contain their
actual species and an Egg flag, not that sentinel. Existing form-table indices
are retained by appending the new entries. A saved Pokemon's species, moves,
experience and EVs are not rewritten. Its derived stats and level calculations
use the selected profile when recalculated; use a fresh save to evaluate source
progression, especially when a species changes growth curve.

The form registrations still use temporary native art and metadata. The later
evolution phase overrides their native rules. Egg/teaching lists and held-item
tables/probabilities are imported in the later phases below. Ability effects,
remaining item mechanics and trainer/battle rules remain open.
See `tools/polished_port/PARITY_AUDIT.md`; this is a base-data import, not a
claim that the full Pokemon or battle-engine migration is complete.

Regenerate and check with:

```sh
python3 tools/polished_port/scripts/build_pokemon_learnsets.py --check
python3 tools/polished_port/scripts/build_pokemon_base_data.py --check
python3 tools/polished_port/scripts/test_pokemon_learnsets.py
python3 tools/polished_port/scripts/test_pokemon_base_data.py
python3 tools/polished_port/scripts/build_pokemon_evolutions.py --check
python3 tools/polished_port/scripts/test_pokemon_evolutions.py
```


### Source evolution rules

`build_pokemon_evolutions.py` imports all 190 ordered evolution rows and binds
all 391 registered source identities. `P_POLISHED_EVOLUTIONS` selects them in
the Johto build through the shared evolution accessor and source rule adapter.
It covers source level/stone/trade-held-item conditions, 160 friendship,
morning/day versus evening/night, move/stat/party/location requirements and
three critical hits. Terminal aliases and spiky-eared Pichu cannot inherit a
native evolution. Held evolution items are consumed after animation success,
so checks and cancellation preserve them. Odd Souvenir has stable appended
item ID 879 and the source's three regional evolution uses.

The default source timing is now active: after all levels/moves from an EXP
award, a party member can evolve before a trainer's next Pokemon. This includes
bench recipients. Wild battles and the final trainer opponent still defer
evolution until after battle. The ordinary evolution UI supports cancellation
and learning evolution moves, then restores the battlefield and music. An
active evolved Pokemon reloads its stats/types/moves/ability without resetting
stat stages or volatile battle state, and runs its source entry-ability timing.
Consumed evolution items cannot be restored by native trainer-battle cleanup.

The [baseline audit](tools/polished_port/PARITY_AUDIT.md#evolution-data-and-rule-adapter)
records the remaining work: unported landmark maps, optional initial options
(including disabling mid-battle
evolution and EV-disabled stat comparison), and source animation/item artwork.
No Hoenn location substitutes for an unported source landmark. These phases
do not claim complete evolution or battle-mechanic parity.

## Hidden-form lifecycle

The Johto profile now preserves source form values for Ekans/Arbok,
Dunsparce/Dudunsparce and Magikarp/Gyarados through wild creation, evolution,
breeding, hatching, capture and PC/save storage. Wild Magikarp uses all 20
patterns, and the three-segment chance is the source's 1 in 25. Explicit
encounter forms bypass random generation, including explicitly plain forms.

The adapter uses five unused encrypted Pokemon bits; existing species IDs and
boxed/party record sizes remain unchanged. Older zero-field saves retain their
registered visible identity without rerolling. Evolution previews and B
cancellation preserve the saved value. Daycare follows the source parent/form
selection and its pinned special-form inheritance quirk, documented in the
[baseline audit](tools/polished_port/PARITY_AUDIT.md#hidden-forms-and-inheritance).
Original form art and the remaining breeding/creation rules are still pending.

## Egg moves and teaching compatibility

`P_POLISHED_LEARNING_DATA` selects pinned egg moves and compatibility with
Polished Crystal's 75 TMs, six HMs and 31 tutors for all 391 source identities.
The shared accessors cover daycare, move teaching and the Dex's move lists.
Source lists can be explicitly empty; they never fall through to Expansion
data. Expansion-only species retain their native lists. Existing species,
move and item IDs, saved moves and Pokemon record sizes are unchanged.

The source egg-move sequence is live: level-one defaults, shared level-up moves
in physical parent-one order, father egg moves, then mother/non-Ditto egg moves.
Duplicates retain their slot and overflow removes the oldest move. Source eggs
do not inherit arbitrary TM moves or gain Volt Tackle from a Light Ball.
The pinned plain Slowpoke table's extra `dp` is preserved as the two bytes the
source engine reads: Sleep Powder and Double Slap. This is documented in the
generated learning manifest rather than silently correcting the source.

Traded eggs also retain their encrypted payload and shiny state when ownership
changes on hatching. The shared OT setter now changes the encryption key safely;
new-record initialization remains separate. A native daycare loop-counter error
that could overrun the shared-move scan is corrected as well.

The source TM item catalog/numbering, tutor locations, reminder UI, remaining
breeding attributes and regional offspring selection are still open. Ordinary
move PP and effects remain native pending the move-data phase. See the
[baseline audit](tools/polished_port/PARITY_AUDIT.md#egg-moves-and-teaching-compatibility)
for scope and verification.

## Source wild held items

`build_pokemon_held_items.py` joins all 391 source species/form identities to
pinned held-item pairs. The manifest records explicit mappings for 70 actual
items plus `NO_ITEM`, source item IDs and attributes, and the separate
`ALWAYS_ITEM_2` sentinel. `P_POLISHED_WILD_HELD_ITEMS` enables this data/rule
adapter by default in the Johto build. Unmapped Expansion species retain their
native tables, and explicitly assigned nonzero encounter items are preserved.

The source guarantee sentinel takes priority over the legendary encounter
flag. Legendary encounters otherwise take item one without rolling; this is
an encounter flag, not a species classification. Ordinary encounters make two
independent, short-circuited byte rolls. The RGBDS `percent` macro multiplies
by 255: ordinary thresholds are 127/25, boosted thresholds 153/127. Even empty
or equal-item pairs follow these rolls. Compound Eyes, Super Luck or an Amulet
Coin on physical party slot zero provide the one boosted profile. A fainted
lead still counts; an Egg cannot supply an ability. The default source checks
the Amulet Coin independently. Native Altering Cave tables cannot override
mapped source data. Optional DexNav uses the same generator and preserves its
already-rolled empty result; it remains disabled in the baseline.

Pink Bow, Silver Leaf and Gold Leaf have appended stable IDs 880..882 with
source singular/plural names, prices, descriptions and original 24x24 Bag
icons/RGB555 palettes.
Pink Bow boosts **Fairy**, not Normal, using the native 20% type-power adapter.
The leaves' tutor exchanges remain part of the unported source map services.
Existing item IDs and Pokemon/save record layouts are unchanged.

Source hash/regeneration checks cover all mappings, the 131,072 ordinary and
boosted byte pairs, and exact icon pixels/colors. Native tests cover lead
selection, boundaries, guaranteed/legendary ordering, equal/empty pairs,
short-circuited RNG consumption, doubles, explicit items, native isolation,
Altering Cave/DexNav bypasses, capture/PC flash saves, live item-icon loading,
wild battle initialization and Pink Bow's type-specific damage adapter.
All 71 focused Polished tests pass; the full native suite passes 5,293 tests
with nine expected failures and 586 existing TODOs. The final Johto ROM passes
all 100 campaign checks, 19 warp checks and 12 visual demo checks. See the
parity audit for the final ROM hash and validation sequence.

This does not complete the item catalog or battle profile: existing mapped
items still need source price/description/art/effect audits; source damage
order and rounding, TM inventory/numbering, tutor placements and general item
mechanics remain explicit gaps. The GBA RNG supplies the byte draws; its
sequence is not a reproduction of the GBC RNG.

## First milestone

Boot the clean expansion engine into a test map that uses:
1. an authentic Polished Crystal player overworld sprite,
2. an authentic Polished Crystal outdoor tileset and palette,
3. one NPC,
4. grass, water, a sign, and a door,
5. correct movement/collision.

No broader game-content port begins until this vertical slice is working.

## Playable visual slice

The first milestone now has an opt-in ROM build:

```sh
make -j4 POLISHED_JOHTO_DEMO=1
```

Open `pokeemerald-johto-demo.gba` and select **NEW GAME**. Chris starts in a
24-by-20 Johto garden with Totodile, Surf, an Old Rod and a Mach Bike. The sign
and NPC have working dialogue; the laboratory door leads into the original
10-by-12 Elm's Lab block layout and returns outside. The pond's southern opening
supports native Surf entry and exit. The lab NPC heals the party.

The garden is a demonstration arrangement of unchanged source blocks, **not a
replacement for New Bark Town or a claim that its story has been ported**. Its
roof uses New Bark's nine source roof tiles and palette group 24. The interior
uses the source's fixed daytime indoor palette. Existing Hoenn startup and saves
remain available in ordinary builds; the two maps occupy a newly appended group.
FireRed and LeafGreen retain their own region filtering and do not offer this
Emerald demo mode. Prism mining assets and rewards are unchanged.

The live integration includes:

- Source-authentic outdoor graphics, roof replacement, laboratory tiles and NPC.
- All four outdoor RGB555 periods for backgrounds, Chris and the NPC, explicit
  roof routing, and animated water. Source-colored OBJ tags bypass the engine's
  extra time tint only on the registered outdoor map; indoors they use day colors.
- Source-backed wall, grass and water behavior; land elevation 3 and water 1.
- Separate map-grid collision and tile behavior, with unsupported unused tile
  attributes left invalid. This is not permission to register every source block.
- Fixed horizontal-frame packing for Chris walking/running and the imported NPC.

`build_johto_demo.py --check` reproduces the binary assets from pinned fixtures.
GBA regression tests check real map dispatch, reciprocal warps, palette opt-in
guards, and complete visible sprite frames. `test_johto_demo_emulator.py` boots a
fresh ROM and uses real button input to verify movement, interaction, doors,
Surf, bike mounting/dismounting, and separate land/surf fishing poses and their
return to the prior movement state. All four casting directions retain the same
body anchor, including the native Surf bob. It checks live palette RAM against
the pinned source and animated water
in VRAM, including nighttime transitions to and from the fixed-palette lab.
CI builds the demo and uploads its ROM, screenshots and validation JSON.
The emulator probe uses libmgba; it does not patch game RAM or inject scripts.

## Whole-port completion status

### New Bark Town geography

The opt-in demo now also reaches the original **20-by-18 New Bark Town** and
all seven connected interiors: Elm's Lab, both floors of the player's home,
the neighbors' house, both floors of Lyra's home, and Elm's house. Speak to the
second guide on the east side of the demonstration garden to visit; the town
teacher offers a return trip. These two travel prompts are demo navigation.

The maps use the v3.2.3 block layouts, original door/stair coordinates and
source collision permissions. The neighbors' house correctly uses the shared
`JohtoHouse4.ablk` source layout. All 19 warp events retain their source
destinations, including wide door exits and Elm's sideways entrance. House
tiles, palettes and 21 static sign/furnishing interactions are imported from
the same pin. Elm's healing machine invokes Expansion's native party healing.
The town opts into New Bark's four outdoor/roof palettes; all seven interiors
use the source's fixed daytime colors. Existing map/layout IDs stay unchanged.

This completes the town's **geography and traversal phase**. The ambient
resident phase below populates the source's unconditional dialogue NPCs.
The window rival, opening starter sequence and Mom's opening are covered below.
Later story-dependent NPCs, hidden items, room decorations and Route 27
are still pending. Route 29 is connected in the phase described below.
The remaining unconnected town boundaries remain closed
by source border collision. No Headbutt source-map assignments are invented.
New Bark's original `TREEMON_SET_CITY` encounter data remains in the dormant
selector. Registering its geography does not enable that data in live play;
the audit checks that the selector still has no production caller. The seven
interiors have no source tree encounter sets.

`build_new_bark.py --check` reproduces the maps, tilesets, static scripts and
source manifest. `test_new_bark_emulator.py` follows all 19 directed warps with
real input from a fresh demo game, checks the destination and landing cell,
compares live day/night palette RAM, exercises reading/healing interactions,
and returns to the garden. CI includes both this check and the original demo
movement/fishing checks. Fixtures and outputs are recorded in
`tools/polished_port/manifests/new_bark.json`.

### New Bark ambient residents

Six source residents are now live: the green-clothed man and daytime schoolboy
in town, the neighbors' daughter and evening/night husband, and Elm's wife and
son. Their source dialogue, positions, walking axes/radii and facing directions
are preserved using Expansion's native NPC scripts and movement. The existing
town teacher now looks around, while retaining the demo's return-trip prompt.

The four additional walking sheets are converted directly from pinned source
pixels; Elm's wife reuses the existing Pokefan F frames with her original green
palette. Red, blue, green and brown source colors remain distinct. Outdoor
actors use the imported time palettes; interiors retain source daytime colors.
New graphics IDs and palette tags are appended without renumbering old IDs.

As in source `LoadObjectMasks`/`CheckObjectTime`, schedules are evaluated when
loading a map. The schoolboy appears from **05:00 through 16:59**; the husband
appears from **17:00 through 04:59**. Map-local temporary flags are recomputed
from RTC hours, independent of Expansion's configurable time-period cutoffs.
Returning from an ordinary menu keeps the current mask. Save/Continue computes
a fresh mask and reconciles the restored actor, so a saved daytime/nighttime
presence cannot override the clock. A clock change never removes a speaker in
the middle of a conversation. No persistent story flags are assigned.

`build_new_bark.py --check` also reproduces these sprites, palettes, events and
scripts from the pinned fixtures. The mGBA check exercises all six conversations
and walking bounds, verifies outdoor period colors and indoor daytime colors,
checks both schedules around all four source time boundaries and midnight, and
tests native Save/reset/Continue with visibility changes in both directions.
The source schoolboy's Pokégear dialogue is retained; it does not add Pokégear
functionality. Further story-dependent cast members remain pending.

### Rival at Elm's lab window

The first New Bark rival encounter is live at the original `(3,2)` window
position, with the pinned Rival walking sheet and source red time palettes.
The map permits only the original west approach at `(2,2)`. Both source text
passages play in order: the rival initially watches the window, then turns
toward the player before the shove.

The player faces north, backs down one cell to `(2,3)`, and jumps two cells to
`(2,5)` without turning around. The rival moves left into the vacated cell,
faces down, and returns right to `(3,2)`. Crystal's `jump_step_down` performs
both a jump and a landing step, so the port uses native `jump_2_down`, not a
one-cell hop. The short source follow sequence is expressed as two simultaneous
scripted movements; it does not replace the global follower. `SFX_TACKLE` maps
to Expansion's own Tackle impact, `SE_M_COMET_PUNCH`.

`FLAG_HIDE_POLISHED_NEW_BARK_RIVAL` reserves previously unused persistent bit
`0x20` in both Emerald and FRLG without changing save size or existing IDs.
It corresponds to source `EVENT_RIVAL_NEW_BARK_TOWN`. The window encounter
repeats until the Mystery Egg visit at Mr. Pokémon's house, whose source setter
now makes the rival leave town.

The real-input emulator suite verifies the two exact dialogue buffers, all
four source sprite palettes, intermediate positions/facings, jump height,
native impact playback, input locking and control restoration. It repeats the
scene immediately, after leaving/re-entering town, after native Save/Continue,
and while riding the demo's Mach Bike. Frame traces and screenshots accompany
the validation report. Later rival progression remains a separate unfinished
phase; Mom's opening is described below.

### Elm and Lyra's introduction and starter choice

Walk to the lab entrance at `(6,4)` in New Bark Town. Lyra approaches from her
source position and leads the player inside. Elm's full release dialogue,
refusal loop, email reaction and request play before choosing a starter.
Elm and Lyra follow their original paths and finish at the source positions.
Trying to leave before choosing triggers Elm's original reminder.

All three choices use the pinned colored ball artwork, a species preview and
cry, confirmation, native gift/nickname handling, and Lyra's matching choice:

| Player's Lv5 starter | Held item | Lyra's choice | Lyra's nickname |
| --- | --- | --- | --- |
| Cyndaquil | Oran Berry | Chikorita | Chicory |
| Totodile | Oran Berry | Cyndaquil | Cinder |
| Chikorita | Oran Berry | Totodile | Toto |

The existing demo Totodile and equipment remain available. The gift uses the
normal party/PC transfer behavior; if neither has space, the choice is not
committed and no ball disappears. Declining a starter leaves every choice
available. Elm gives directions and registers his contact, then the lab reaches
source scene 6. The remaining ball is descriptive and cannot grant another gift.
The real lab's healing machine becomes usable after the gift; the garden lab's
testing facilities remain available independently.

Elm, Lyra, the aide and the three balls use exact v3.2.3 source pixels and
daytime indoor palettes. Lyra uses the existing red time palette outdoors.
Ball frames use only the source standing ball, not its cut-tree/fruit frames.
`new_bark_intro.py` translates the selected source movement and dialogue labels;
`build_new_bark.py --check` reproduces all 106 products, including the battle
and home assets described below.

Three previously unused vars shared by Emerald and FRLG hold town scene
(`0x40DB`), lab scene (`0x40DC`) and starter choice (`0x40E5`). Contact bit `0x21`
is also unused by both base games. Save sizes and existing IDs are unchanged.
Ball visibility derives from the saved choice on entry/Continue. Native menu
returns retain the current cutscene state, including the nickname-screen return.
Use NEW GAME for this expanded demo; old exploratory saves predate these actors
and scenes.

The mGBA suite takes all three starter branches using real button input. It
checks refusal and decline, both Cyndaquil approach directions, the healing gate,
actor positions and palettes, nickname entry, the
actual encrypted Pokémon's species/level/item/checksum, preservation of the demo
party, duplicate-gift prevention, and native Save/reset/Continue plus reentry.
Snapshots include cartridge savedata and are taken only through gameplay.

Starter selection hands off to the first Lyra battle below, followed by the
Route 29, Cherrygrove and Mr. Pokémon journey described in the later sections.
The usable Pokégear phone interface remains pending.
Elm's contact is stored for that later interface. Sound cues and Pokémon battle
art currently use Expansion's assets; this does not claim a Polished Crystal
soundtrack or a complete battle-art migration.

### Lyra's first battle and the aide's Potion

The original `(4,6)` lab trigger now starts Lyra's first battle. Her corresponding
Lv5 Chikorita (Chicory), Cyndaquil (Cinder), or Totodile (Toto) retains its source
nickname and two starting moves. The native trainer parties use no held item,
zero EVs and IV 22 to represent the source class's DV 11 stat contribution.
Expansion supplies its ordinary abilities, natures, AI and battle rules.
The party and learnset excerpts record the v3.2.3 source blob hashes and line
numbers in `lyra_battle_excerpts.json`.

Lyra's original 56×56 trainer portrait is centered horizontally and aligned to
the bottom of a native 64×64 canvas without scaling. Its original two colors,
white and black are preserved as RGB555; only the source background index is
transparent. The portrait ID and three trainer IDs are appended, leaving all
existing IDs and the maximum trainer-flag allocation unchanged. The remaining
six Emerald slots are used by Mikey, Don, the three first-rival teams and Joey
in the Route 30 and return phases. FireRed/LeafGreen retain their own roster.

Both winning and losing return to the lab. Lyra uses her original dialogue,
walks five steps down and leaves; the entire party is healed before source
scene 5 becomes active. Crossing `(4,8)` or `(5,8)` brings the aide over by the
corresponding source path. He gives **one Potion**, returns to `(2,9)`, and
advances to source scene 2. A failed native Bag insertion leaves scene 5 pending
so the player can retry; a successful gift cannot repeat.

Lyra's visibility derives from the existing saved lab scene and a map-local
flag. No permanent flag or save field was added. Save/Continue before and after
the Potion retains her departure and the correct pending/completed handoff.
The native battle helper needed one correction: `RIVAL_BATTLE_TUTORIAL` is a
composite value containing `RIVAL_BATTLE_HEAL_AFTER`. Testing any overlapping
bit incorrectly activated Emerald's Birch/Zigzagoon tutorial for a healing-only
rival battle. The check now requires the complete tutorial value, preserving
FRLG's explicit tutorial mode. A native setup regression exercises all three
flag configurations.

The mGBA suite checks the live portrait pixels/palette, nicknames and moves for
all three opponents, an actual full-party defeat, both aide approaches, native
Save/Continue, reentry and duplicate-gift guards.
The resident movement probe also observes walking lanes from nearby and allows
bounded native random pauses while still requiring displacement and checking
source movement bounds. This addresses the prior CI #1438 movement assertion.
Mom's opening and Route 29 are now covered below. Later campaign scenes and the
phone interface remain unported.

### Mom's opening, home schedule and weekday setup

The player's downstairs home now contains the authentic Mom and Matron sprites,
using the source's red daytime indoor palette. All four original coordinate
triggers and direct interaction start Mom's release introduction. The two
eastern approaches finish at `(10,4)`; the northern approaches finish at `(9,3)`.
The slow steps, facing changes, exclamation and final left-facing pose are
preserved. The release-text importer correctly excludes Mom's DEBUG-only text.

The one-time handoff records Pokégear ownership, the Phone Card and Mom's
contact. It then offers all seven weekdays with confirmation and retry,
the source's DST yes/no and confirmation loop, and both Running Shoes answers.
The weekday picker uses Expansion's native multichoice interface. A saved
weekday offset follows the actual RTC without changing its date, time or daily
event counters. `PolishedJohtoGetWeekday` exposes that chosen weekday for later
Johto events. Initial DST selection records a flag without adding an hour,
exactly as the source's `Special_InitialSetDSTFlag` does.

Mom's opening explains the hold-B Running Shoes controls and invites the player
home for a later daylight-saving adjustment. That adjustment becomes available
through her post-errand conversation. The always-run option and general
Pokégear screens remain future UI work.

After a map reload, Mom uses her source positions: morning `(3,2)` at 05:00,
day `(9,4)` at 09:00, evening `(6,3)` at 17:00 and night `(1,2)` at 21:00.
She remains at the opening position until that visit ends, including after
menu returns. Save/Continue recomputes the correct visibility without showing
multiple Moms. The visiting neighbor gives all three source greetings and
returns to face right. Mom's repeat text changes from Elm's waiting message to
the errand conversation after the starter. Delivering the Mystery Egg unlocks her bank.

Four unused shared flags (`0x22`–`0x25`) and two unused vars (`0x40F7`–`0x40F8`)
hold ownership/contact/DST, home scene and weekday offset. Save sizes and all
existing IDs are unchanged. The source RTC routine and clock-text excerpts
retain the same v3.2.3 pin and blob hashes.

The native tests cover all weekday values, invalid choices, preservation of
the original clock and rollover through eight subsequent days. Real-input
mGBA checks exercise every approach and weekday, both retry loops, DST choices,
Running Shoes answers, schedule boundaries, neighbor dialogue, pre/post-starter
repeat interactions, and Save/Continue before and after the event. Screenshots
include the native weekday picker and live clock confirmation.

The emulator now fixes its hardware RTC before New Game seeds the RNG. Its
deliberate-loss input switches while both Pokémon are healthy, then uses the
remaining Pokémon's status move with an explicit PP check. This removes the
observed exhausted-Leer loop without changing production battle behavior.

### Route 29 first visit and gatehouse

Route 29's 60×18-cell geography now connects seamlessly to New Bark. Its four
first-visit residents, three signs, Potion, two Cut trees and daily Oran Berry
tree use the pinned coordinates and source sprites. The 10×8-cell gatehouse
includes both residents, including native interaction across the officer's
counter. Source gate warps 3/4 map to native 0/1; both northern door cells stay
blocked until Route 46 is imported. There are now ten source maps and 22
reciprocal door/stair events, in addition to the two garden demo maps.

The original teacher safeguard runs at both town exit approaches until the
player receives an Elm starter. New Bark records a native blackout destination
at (6,5), where the engine restores the party without entering a Hoenn scene.
The route shares the town's traditional tile banks, roof group and four time
palettes. Its ledges use Crystal's standing-tile jump rule, with a walkable,
unoccupied two-cell landing. Other maps retain Emerald's next-tile ledge rule.

All three source grass tables preserve species, levels and combined weights.
The duplicate final slots allow exact species/level probabilities in twelve
native slots. Evening selects the day table on 153/256 rolls and the night
table otherwise, matching the source byte threshold. Native rate 18 gives a
10% unmodified check; Expansion's encounter cooldowns, abilities and Repels
remain in effect. Only this route opts into these clock rules.

Berry harvests give one to three Oran Berries, fall back to an amount that
fits, and record the RTC day only after successful Bag insertion. Same-day
reuse and clock reversal cannot duplicate berries; Save/Continue persists the
harvest and the next RTC day replenishes it. Cut uses native field-move
requirements, source tree pixels/background green colors, persistent removal,
and a one-frame native removal animation rather than unimported GBC particles.
The Advanced Tips sign replaces unsupported GBC title shortcuts with encounter
time advice. Mulch, Lyra and Tuscany become available through the later story events below. Route 46 and source music remain pending.

Shared unused flags `0x26`, `0x27`, `0xE9` hold the Potion and two Cut trees;
unused var `0x40F9` holds the last successful berry day plus one. Existing IDs
and save sizes are unchanged. Reproducible checks cover all live encounter
weights, source connections, gate remapping and flag allocation. Native tests
cover clock boundaries/evening rolls, Bag-full fallback, daily clock reversal,
blackout routing and real-map ledge landings. Real-input mGBA checks cover the
opening guard, connection, source residents, gate, pickups, Save/Continue,
daily regrowth, native nighttime battles and complete traversal back to town.

### Cherrygrove first visit, Town Map and services

Cherrygrove's original 40×22 city connects to Route 29's western edge. Its Mart,
Pokémon Center, Guide Gent's house and both speech houses retain their source
layouts and fifteen reciprocal door events. This brings the port to sixteen
source maps and 37 door/stair events, plus the two garden demonstration maps.
Route 30 is connected in the next phase below; the bay remains closed. The Center communication floor is blocked
until its story requirements and destination are imported.

The automatic east-entry trigger and direct Guide Gent conversation follow
all six original tour stops. He grants one native Town Map key item, then goes
home. If the Bag cannot accept it, the gift remains available at his house.
The Map Card ownership flag and completed scene persist through Save/Continue.
The portable map and Center wall map display the pinned Johto artwork, original
tile flips and palettes, and all 67 Johto landmark names/coordinates. Direction
buttons select landmarks; A or B returns to play. This is a usable map adapter;
the complete Pokégear clock/phone/radio interface remains pending.

The Mart sells the four original first-visit items through Expansion's native
shop: Potion, Antidote, Paralyze Heal and Awakening. The Center nurse uses the
four source greetings, Yes/No prompt, left/bowing sprite poses, native healing
fanfare and full-party healing. Its PC opens native storage, the journal records
the original Red article flag, and entering sets a Johto blackout destination
at (5,3). Native whiteout recovery heals the party there without a Hoenn NPC.
The original healing-machine ball animation and source music remain pending.

All first-visit residents use source sprites, positions, colors and dialogue,
including the animated Pidgey. The two children retain their conversation
facings. Signs, shelves and ordinary furniture use source text. The hidden
Nugget and Fisher's Mystic Water use native Bag handling and persistent flags;
the Fisher records completion only after successful insertion.
The Nugget's northeastern ledge requires the northern water approach through
Route 30; the land-route tests audit its event encoding.

The city registers source roof group 26. Its time refresh cannot be skipped
when another clock reader has already updated the shared time variable. The
Center copies the source red bank into its Johto floor bank, and the generic
Mart uses its original blue override. Interiors retain their fixed day colors.
The water table preserves the original Tentacool/Tentacruel levels and 60/30/10
weights. Native encounter rate 11 is the closest integer to the source's 6%
base probability; Expansion cooldowns, abilities and Repels remain active.
Fishing encounter tables and later story-dependent events are still pending.

Five unused flags shared by Emerald and FRLG (`0x4A7`–`0x4AB`) hold guide-home,
Map Card, Nugget, Mystic Water and journal state; unused var `0x40FA` holds the
city scene. Existing IDs and save sizes stay unchanged. Deterministic generation
now reproduces 163 source-map products. Host audits compare the guide's route,
doors, source encounters and special palettes. Native tests check reciprocal
landings, blackout routing and map/palette isolation. The real-input mGBA
campaign exercises the tour, map viewer, services, residents and saved state.

### Route 30, Mulch and Mr. Pokémon's first visit

The original 26×54 Route 30 connects north of Cherrygrove with the source's
five-block offset, translated to ten native cells. Both 8×8 houses and all six
reciprocal door events are live. The port now contains nineteen source maps and
43 directed door/stair events, plus the two garden maps. Route 31 stays closed.
Original signs, the Antidote, hidden Potion, Cut tree and two fruit trees retain
their coordinates. Joey's Rattata/Pidgey battle blocks the first-visit western
path; his two attack movements return both Pokémon to their source positions.
Mikey and Don have native trainer battles, source portraits, species, levels
and early learnsets. Gen II DV 6 contributes native IV 12, matching the earlier
Lyra conversion convention. Joey becomes a trainer after the Egg is delivered;
trainer rematches remain pending. Battles use Expansion's mechanics and music.

All three grass tables preserve the source species/level probabilities. The
same source clock boundaries and evening mixture used by Route 29 now apply to
Route 30 as well. Its water tables retain Poliwag/Poliwhirl and 60/30/10
weights; native rate 4 is the closest integer to the source's 2% base check.
Native encounter cooldowns, modifiers and Repels remain active. The route uses
roof group 26, including time-dependent purple Rattata and pink Pecha colors.
Indoor colors remain fixed. The Town Map identifies these three maps as Route 30.

The Berry Master gives one original Mulch item, recording the gift only after
successful Bag insertion. Mulch has its original item pixels and palette. When
talking to a picked tree, No preserves the item; Yes consumes one and replenishes
only that tree, exactly as the source's FertilizedFruitTree flag reset does.
The shared interaction supports Route 29's Oran tree and both Route 30 trees.
Each keeps its own saved daily harvest; full-pocket fallback and clock-reversal
protection remain active. Using Mulch from the Bag is unavailable in the source
as well. Both Mulch and Mystery Egg append new item IDs without changing any
existing item's ID.

Mr. Pokémon's first-entry scene grants the Mystery Egg key item, preserves the
release dialogue and Oak's movements, removes the source Pokédex prop and Oak,
and heals the full party. The first-frame scene starts before the native doorway
step, so the original right/up approach is preserved. A full key pocket leaves
the quest pending for another visit. Oak unlocks Expansion's usable
National Pokédex so the Johto Pokémon can be viewed; original Johto ordering and
Pokédex presentation remain pending. Saving and returning preserve the handoff
and prevent repeat gifts. The source rival leaves New Bark's window, the remaining
lab ball disappears, and the visiting neighbor returns home.

Four formerly unused shared flags (`0x4AC`–`0x4AF`) store the route's pickups,
Cut tree and Mulch gift. Four unused vars (`0x40FB`–`0x40FE`) store independent
fruit dates, Mr. Pokémon's scene and the return-errand stage. Oak and the prop
use temporary visibility flags derived from the saved scene. The return stage
queues Elm's call; the city and lab scenes independently arm the rival and
theft investigation. Fishing tables and source music remain pending.

Deterministic generation reproduces 196 source-map products. Host checks compare
connections, source encounter weights, item pixels/palettes, safe flag allocation
and walkable scene paths. Native tests exercise independent harvests, conditional
Mulch consumption, clock reversal and reciprocal door landings. The real-input
emulator campaign exercises the outbound trip, gifts, choices, Oak, the native
Pokédex, healing, Save/Continue, repeat visits and the return connection.

### Return to Elm: stolen starter and the Mystery Egg

On the first exit from Mr. Pokémon's house, Elm calls about the disaster at his
lab. The source call text is displayed once using an Expansion message box and
notification sound. Saving, resetting and re-entering the house do not repeat
it. There is no general-purpose Pokégear phone interface yet.

Returning east through Cherrygrove at `(33,6)` or `(33,7)` starts the first
rival battle. All three source parties lead with a male Lv4 Rattata; the
second Pokémon is Lv5 and holds an Oran Berry:

| Player's starter | Rival's stolen starter |
| --- | --- |
| Cyndaquil | Totodile |
| Totodile | Chikorita |
| Chikorita | Cyndaquil |

The portrait uses the original 56×56 pixels and RGB555 colors, padded to the
64×64 native canvas. Trainer moves come from the pinned learnsets. A win or
loss continues the ID-card scene in town, heals the full party, and permanently
clears the encounter. No whiteout or repeat battle is required.

At Elm's lab, either aisle leads to the officer's accusation and Lyra's
intervention. The native naming screen shows the rival's overworld sprite.
Confirming an empty name retains the source default `Silver`; the officer
uses the chosen name in his dialogue. The name occupies eight previously
reserved bytes in SaveBlock2. The following clock field and save size do not
move. The Egg is removed once, Elm recoils and returns to his original tile,
and subsequent conversations use his studying-the-Egg text. The broken window,
New Bark teacher and Route 30 youngster also respond to the quest state.

Returning to Route 30 now reveals Joey at `(2,28)` in place of his staged
Rattata/Pidgey fight. His first trainer battle uses his source Lv5 male
Rattata with Guts, Adamant nature, Tackle, Leer and Quick Attack. His number
exchange and later rematches remain part of the phone migration.

Three previously unused flags shared with FRLG (`0x4BD`–`0x4BF`) record the
rival encounter, theft investigation and Egg delivery. The four trainer IDs
`860`–`863` fill the existing Emerald allocation. Before adding more trainers,
extend trainer tracking deliberately; an additional ID would cross that limit.

`test_return.py` checks source parties, choreography, flags and trainer capacity.
The campaign emulator uses normal controller input to reach all three rival
variants, both battle outcomes, both lab approaches, name entry, saved Egg
delivery and Joey's battle.

### Leaving New Bark after the errand

After the Egg delivery, Mom offers to save money. Either reply opens the bank.
Saying Yes sends one quarter of subsequent trainer prizes to Mom after prize
multipliers. Pay Day earnings and money lost in a whiteout follow Expansion's
normal rules. Like the source, the bank saturates at ¥9,999,999. Once it is
full, the entire next prize goes to the wallet. The native wallet uses its
existing ¥999,999 cap.

On the first visit, Mom encourages the player if spoken to again. Leave the
house for New Bark and return to access Get, Save, Change or Cancel. The native
seven-digit amount picker displays both balances, uses left/right to select a
place and up/down to change the amount. Zero and B cancel. An overdraft or an
amount that would overflow its destination leaves both accounts intact and
lets the player retry. Selecting No when Mom asks about money opens the source
daylight-saving conversation. Changing the clock moves exactly one hour and
is blocked if it would change the date.

At either of the two original Route 29 triggers, Lyra offers to demonstrate
catching a Lv5 Pidgey. Accepting follows her into the grass and starts the
native throw-only tutorial. The 48×48 Crystal back sprite and its two original
colors appear over a 64×64 native canvas. Its throw cue holds the same source
pixels across both animation commands. The native Bag opens directly to
Lyra's ten Poké Balls and one Premier Ball. The demonstration catches Pidgey
for Lyra, restores the player's Bag and party, and returns to her dialogue.
Declining skips the demonstration and records the source refusal flag. Either
choice gives five Poké Balls once. Lyra waits if the Bag lacks space.

After the player first discusses savings with Mom, Tuscany appears on Route 29
on the chosen Tuesday and gives one Silk Scarf. The New Bark teacher directs
the player to visit Mom while outbound Pokégear calls await their UI phase.
Mom's phone shopping and gift deliveries are deferred with that phone system.

The bank uses two unused native vars, 0x4091 and 0x409B, for the low and high
words of the balance. Flags 0x4C0–0x4C6 hold the opening, saving choice,
first visit, tutorial result and Tuscany events. These assignments use existing
save space. The source fixture audit checks both movement paths, portrait pixels
and allocations. The emulator campaign checks actual deposits and withdrawals,
Joey's prize, Lyra's accepted/declined branches from both rows, party and Ball
preservation, Tuesday's gift, and native Save/Continue.

### Route 31 and the Violet gate

Walk north from Route 30 after returning the Mystery Egg. Route 31 uses the
original 44×18 layout, group 26 outdoor colors, standing-tile ledges, and the
morning, day and night grass and pond encounter tables. Both rows of the gate connect Route 31 to Violet City. The Dark Cave
entrance awaits its map.

The route has its Potion, Poké Ball, both Cut trees, daily Persim tree, three
signs and two residents. If the player left home without opening the bank,
Mom calls on arrival and offers to save prize money. Either answer opens the
account and persists. The sleepy man's later mail exchange needs Goldenrod.
Wade's phone registration and rematches await the Pokégear phone interface.

Bug Catcher Wade uses his four source Pokémon. After Joey, Mikey, Don and
Wade have all been defeated, Finch offers a battle. His Geodude and Mareep
each hold an Air Balloon and use their source moves, natures, abilities and
stat investments. Their starting levels are 8 and 9. Badge-based levels feed
team creation, the battle transition and the prize calculation. A win grants
one Air Balloon. A full pocket leaves the reward available on the next visit.

Emerald's original trainer flags end at 0x85F. The two new trainers use
IDs 866/867 and independent saved bits 0x4CC/0x4CD. The partner IDs between
Joey and Wade remain available to older recorded battles. Item, obstacle,
reward and introduction flags occupy the other reserved slots in 0x4C7–0x4CE.
The Persim harvest uses var 0x40FF. Var 0x409D stores the 16 earned Johto
and Kanto badges, separately from the demo's starting Surf permission. Older
cartridge saves enter Route 31 with zero earned badges.

### Violet City and its Pokémon Center

Continue west through the Route 31 gate to reach Violet City. Either row
lands at its original city tile. A cartridge save made inside the previous
gate opens both western doors on Continue. The city uses its original 40×36
layout, group 10 roof tiles, Violet/Ecruteak colors and source priority masks.
The imported outdoor maps change colors at 05:00, 09:00, 17:00 and 21:00.
The two trainers who share a street corner take turns at 05:00 and 17:00.

The city has its signs, seven ambient residents, two hidden items, PP Up,
Rare Candy, Cut tree and daily Cheri tree. Its pond has the original Poliwag
and Poliwhirl encounter levels and weights. Entering the city records the
visit for future Fly integration. The Town Map selects Violet City here and
inside its Center.

The Center offers healing, PC storage, a wall map and Falkner's journal.
Visiting makes it the blackout destination. The city entrance, both Center
exit tiles, journal and berry harvest support cartridge Save/Continue.

### Earl’s Pokémon Academy and Type Chart

Speak to Earl by the Violet Gym at (13,16). Answer Yes to his question
about beating Falkner and he stays there. Answer No and he spins, leads
you to the Academy and gives you the Type Chart. His movement follows
the original route from any of the four adjacent squares. Afterward Earl
teaches inside. If the Key Items pocket was full, speak to him there after
making room to receive the chart. His location and the chart survive saving
and reloading.

Open the chart from Key Items in the field or during a battle. The original
160×144 diagram is centered on the GBA screen. A and B both return to the
same Bag pocket. During a battle you can then choose your action for the
current turn. The chart uses the original picture, palettes and object overlays.

Both Academy exits return to the same Violet doorway. Inside, Earl teaches
about party order and experience. The blackboard covers five status conditions,
the notebook has four pages, the four students retain their conversations,
and reading Walker’s journal sets its saved flag. You can enter before Earl
takes his tour. A cartridge save from the previous Violet release can also
open the formerly blocked Academy door on Continue.

### Violet Mart and Flower Mail

The Mart opens at its original Violet City doorway at (9,17). Both interior
exit tiles return there. The source clerk, Granny and male Ace Trainer use
their original artwork, positions, movement and dialogue. Its shared Mart
tileset uses the original blue palette and interactive merchandise shelves.

The native shop sells all eleven source stock entries. Flower Mail has its
original item icon, colors and stationery tiles arranged for the GBA screen.
It uses native Easy Chat, held mail, reading and PC mailbox handling. The
consumable Escape Rope is a separate item in the Items pocket, priced at
1,000 and removed after a successful escape. Both new items have appended
IDs for cartridge-save compatibility. Escape destinations become available
as the campaign's caves and dungeons are imported.

The Johto profile now applies the pinned source's Violet Mart price
corrections through the shared item-price accessor: Paralyze Heal costs 300,
Awakening costs 100 and X Defense costs 2,000. The other eight stock prices
already agree. The Johto profile also restores half-price resale (including
Flower Mail at 25), while ordinary Expansion builds retain their native
prices and resale configuration. This is an initial source shop-economy
correction, **not** a complete item metadata/effect parity audit.

The item catalog now imports **81 source prices and descriptions**:
70 held-item mappings plus all eleven Violet Mart stock entries. This includes
the original Paralyze Heal, Awakening and X Defense corrections, along with the
Poké Balls, Potion, Antidote, X items, Escape Rope and Flower Mail. Their mappings
and prices are checked against the pinned Polished Crystal v3.2.3 item catalog.
Both tables are deterministically generated, and the native Expansion price
and description remain available for unmapped items and non-Johto builds.

The original source wording and line breaks are preserved. The GBC `#mon`
abbreviation is rendered as `POKéMON`, and the bold PP glyphs become regular
`PP` because their text encodings differ. CI checks regeneration and the
source-profile adapters.

The first item-effect parity correction restores the source **one-stage**
boost for all six X items in the Johto profile. Polished Crystal's pinned item
attribute parameters are `$10 | ATTACK`, `DEFENSE`, `SPEED`, `SP_ATTACK`,
`SP_DEFENSE` and `ACCURACY`, and its X-item battle handler forwards that
parameter to the stat-change routine. The Expansion build ordinarily chooses
two stages under its modern battle setting; the source-profile adapter instead
uses one. Non-Johto builds retain their existing configuration. A source
fixture test guards all six parameter identities and runtime definitions.

The next item-effect phase explicitly imports all **14 Bag HP-recovery items**
from the pinned source dispatch/attribute tables. `P_POLISHED_ITEM_HEALING`
selects those amounts for party use, both battle sides and native AI healing
estimates. Fixed healing values no longer depend on Expansion's generation
preset. Sitrus restores one quarter and Figy one third of maximum HP, rounded
down with a minimum of one; Max Potion follows the source's 999-HP amount.
Figy can now be used from the party menu and battle Bag as in Polished Crystal.
Native builds retain their prior item handling, and saved IDs stay unchanged.

The generator checks the existing hashed source fixtures and menu/effect
dispatch, and CI checks deterministic regeneration. Native tests cover all
14 party and battle amounts, caps, fainted/full-health rejection, fractional
rounding, bench healing and profile isolation. The held Figy adapter below
extends this work. The bitter-medicine phase below imports herb happiness;
revival/status/PP effects and source trainer item AI remain separate gaps.

Held Figy now follows the pinned source's `HELD_BERRY` behavior: it restores
one third of maximum HP, rounded down with a one-HP minimum, without
flavor/nature confusion. Normal consumption requires HP at or below one
quarter, or one half with Gluttony; both thresholds round down with a one-HP
minimum. Bug Bite and Cud Chew bypass the pinch check but reject full HP, as
the source's steal/reconsume routines specify. The native switch-in AI's
Figy estimate uses the same source threshold and capped amount.

Eight new native tests exercise all 25 natures, threshold boundaries, damage
crossing the threshold, repeated consumption, Unnerve/Klutz, forced use,
rounding and native-profile isolation. A pinned-source guard runs in CI.
Native builds retain Figy's flavor behavior, and the other Expansion flavor
berries remain available unchanged. Existing item and save IDs are preserved.
The adapter uses the engine's existing berry dispatch and consumption scripts;
it does not certify source event timing, animations, broader ability rules,
other held healing items or the source trainer AI.

Energy Powder, Energy Root, Heal Powder and Revival Herb now use the pinned
source's happiness penalties under `P_POLISHED_ITEM_HEALING`. The generated
table retains the source's 100/160 thresholds: Powder/Heal Powder subtract
5 below 160 and 10 from 160 onward, Energy Root subtracts 10/15, and Revival
Herb subtracts 15/20. Losses stop at zero and receive no Soothe Bell, Luxury
Ball or capture-location bonus. They apply only after a successful item
effect; the happiness adapter excludes eggs.

Both stored party happiness and the treated active battler's value update
together. Benched targets do not alter another active Pokemon; additional
Expansion battle slots remain supported. Native profiles and optional
Expansion medicines keep their existing rules. Source fixtures and CI
regeneration cover the table, negative-value handler and item dispatch.
This imports these four happiness penalties, not the complete source
friendship system, medicine UI or status/revival rules. Existing saved happiness
values and identifiers are preserved.

Return now uses pinned source happiness scaling under `B_POLISHED_RETURN`,
enabled by default in the Johto build: `min(102, floor(happiness * 102 / 160))`.
Live battles and AI estimates share the rule, including immediate changes
after bitter medicine. At happiness 0 or 1 the raw power is zero, but the
source's later damage floor yields one HP for a successful non-immune hit;
boosts and resistance do not turn that into a one-power damage calculation.
Verified source fixtures and `build_return_power.py --check` cover its
constants, cap and command sequence. Native profiles, optional shared-effect
moves and fixed/Z/Max power paths are retained. Frustration is absent from
the source and remains optional Expansion content. Broader source move data,
damage/ability rules, trainer creation/AI and animations remain separate work;
see `tools/polished_port/PARITY_AUDIT.md` for the exact coverage.

All 255 pinned default move PP records now use explicit target IDs under
`B_POLISHED_MOVE_PP`, enabled in the Johto build. Initial/learned moves,
PP displays and refill paths share these values. PP Ups add the source's
per-use increment, capped at seven: source 40-PP moves reach 61 PP after
three PP Ups. Optional Expansion moves retain native maxima and capacities.
`build_move_pp.py --check` reproduces the table, constants and provenance
manifest. Save IDs and PP storage layouts remain unchanged; existing current
PP is not rewritten on load. Broader move effects, positive item friendship
changes and presentation remain separate work. The audit also records an
earlier default-variant Rock Smash/Brick Break alias defect in learning data
for the next identity correction.

Price and description parity still do not imply full item icon, field use,
other held effects, battle mechanic or source-layout parity. The original GBC text
glyph styling is not claimed to be pixel-identical on the GBA.


The city map-load script refreshes the Mart entrance in earlier saved maps.
Its new warp is appended after the Center, eastern gate and Academy warps.
The emulator campaign exercises both exits, customer and shelf dialogue,
every stock entry, cancellation, insufficient funds, selling, mail reading
and cartridge Save/Continue. All eleven live purchases are now compared
against prices independently read from the pinned Polished Crystal catalog,
so a matching native GBA price is still source-verified rather than assumed. Native tests cover held mail, the PC mailbox,
full item pockets and existing warp identities.

### Violet's nickname and trade houses

The houses at (3,15) and (21,29) use the source Traditional House tiles,
layout, furniture and residents. Strawberry wanders and plays Eevee's cry.
Gramps appears from 17:00 through 04:59, including when continuing a save;
ordinary menu returns retain the schedule established for the current visit.
Both exit tiles in each house return to its original city doorway. Existing
map, layout and doorway IDs remain unchanged, and city loading refreshes the
two new entrances for earlier saves.

The source map is named `VioletOnixTradeHouse`, but its actual Kyle trade in
the pinned Polished Crystal revision is **Poliwag for Voltorb**, nicknamed
Mimic. It keeps Kyle's trainer ID 48926, Hasty nature, Aftermath hidden
ability, Premier Ball and Persim Berry. All six source DVs of 14 become IVs
of 28, preserving their base stat contribution. Mimic matches the offered
Poliwag's level. The trade uses Expansion's party/PC selector, moves, stat
calculation and animation. Its persistent completion flag prevents a second
trade and restores Kyle's source follow-up dialogue after Save/Continue.

### Sprout Tower first visit

The north door at (23,1) now opens all three original 16-by-16 floors. Their
tiles, palettes, collision, stair destinations, statues, painting, residents
and four item balls come from the pinned source. The central pillar uses
all ten source tile strips and the original 16-command animation order,
including the five-frame forward/backward sway. Existing map and warp IDs
remain unchanged; loading Violet refreshes the new door in older saves.

Sages Chow, Nico, Edmond, Jin, Troy and Neal and Elder Li use their source
parties, levels and learned moves, with authentic Sage/Elder battle art.
The class DVs become doubled native IVs; the source modern-EV conversion
gives 16 EVs per stat for Sages and 18 for Li. Li retains his Super Potion.
Expansion supplies the battle AI, ability selection, battle effects and
prize-money calculation. Each trainer has an independent persistent flag
outside the original trainer/partner ranges.

The upstairs encounters retain all seven source species/level probabilities
for morning, day and night, including the distinct 3% and 2% Bellsprout
levels. A native slot selector shared with Dark Cave preserves that distinction.
The native encounter rate is 4 (about 2.22% before native cooldowns and
modifiers); the source rate is 2%. The first floor has no wild encounters.

The summit coordinate scene retains the Elder's lecture, the player's and
Rival's paths, and the Rival's Escape Rope departure. His visibility and
the completed scene survive saving and loading. Defeating Li awards Flash
once. If the Bag cannot accept it, his next interaction retries the gift
without requiring another battle. The reward now uses reusable ITEM_TM70 with
source numbering, description, icon and teaching behavior; older saves retain
HM05 and its field access. Dark Cave uses source press-A-without-teaching
eligibility, no badge requirement and full-map illumination; Elder Li gives his
source instructions. Broader machine identities and native UI remain separate work. The actual
Escape Rope item works from the tower and returns to its Violet entrance.

Mako has her original first-visit conversation. Her later challenge and Rare
Candy still require the five Ecruteak Kimono Girl victories and will be
connected with that campaign phase. Source music remains a separate phase.
Granny uses the imperial source text, matching the current engine setting.

### Dark Cave, Violet Gym and the Togepi Egg

The Route 31 cave entrance and Violet Gym now open their original source
maps. Dark Cave retains the source night palettes, collision, four pickups,
hidden Elixir and four smashable rocks. Its morning/day/night land slots
preserve all seven source species/level probabilities, and its Magikarp
water slots preserve the 60/30/10 level distribution. Native base rates are
7/180 for land and 4/180 for water, approximating the source 4% and 2% before
native movement, ability and encounter modifiers. The Blackthorn and Route
46 exits remain closed until those destinations are ported.

The Gym guide turns the player away until Falkner returns. At Dark Cave's
source trigger, he warns and steps the player back before Flash is obtained.
After the Sprout Tower reward, the original darkness branch allows the
rescue: Pidgeotto attacks Ursaring, both Pokémon leave, and Falkner follows
the source exit path. This does not require teaching Flash before the badge.
Flash field use now follows the source's badge-free rules on this map. The rescue
and all three actors' departure persist through Save/Continue.

Abe, Rod and Falkner use authentic overworld and battle graphics. Abe has
Spearow at level 9; Rod has Pidgey 7 and Hoothoot 8. Falkner has Natu 10,
Hoothoot 11 and Pidgeotto 13, their explicit source moves, 32 HP EVs, doubled
class DVs (22 IVs), Pidgeotto's Pecha Berry and his Super Potion. Bird Keepers
use doubled class DVs (16 IVs) and the source modern conversion of 5 EVs per
stat. Native Expansion AI, ability selection and prizes still apply.

Victory grants the Zephyr Badge in the native first badge slot, updates
Johto's earned-badge bitmask and awards reusable TM51 Roost. The reserved
TM51 item ID is activated without renumbering old TMs or HMs. Retries after a
failed reward do not repeat the battle or badge. The old demonstration-only
fifth badge is removed when entering Violet/Gym; demonstration Surf access
is now separate from badge progress. The native Trainer Card still uses
Emerald badge art; Johto badge graphics belong to the presentation phase.

On leaving the Gym, Elm's one-time call sends his aide to Violet Center and
removes him from the lab. The source offer and refusal lead to one native
Togepi Egg, sent to the PC if the party is full. Full party and PC leave the
gift pending; success alone records it and returns the aide to the lab.
Egg creation and hatching use Expansion's native engine. The later hatch
report, Odd Souvenir reward, Elm battles and outbound phone interface are
still later campaign work. Source music remains a separate phase.

The campaign now covers 32 source maps and 82 reciprocal door/stair events,
plus the two garden maps. Existing map, warp, trainer, item and save IDs are
preserved. Shared save flags are allocated only from unused Emerald/FRLG
slots. Native tests cover reward idempotence, TM compatibility and all Egg
storage boundaries; controller-driven tests exercise the playable sequence.

The playable visual slice and dormant Headbutt encounter selection are complete
parts of the port. **The whole Polished Crystal migration is not complete.**
Remaining areas include the full battle engine behavior and AI, Pokemon data,
Pokemon sprites and their animation metadata, broader tileset/map and NPC
conversion, live field interactions (including Headbutt), Crystal UI and battle
presentation, and all remaining game content and scripts. No complete
Johto/Kanto campaign, Pokégear, Wing Case, or source story progression is
claimed by this demo.

## Dormant Headbutt encounter phase

The encounter-data and selection phase now has one compiled path from an
original Polished Crystal map identity to an Expansion species/form and level:

- 43 original map group/number assignments select nine tree groups.
- City shares Canyon's data; the eight distinct groups contain 16 normal/rare
  distributions and 54 original rows. Rock Smash remains separate.
- All 22 tree species resolve to Expansion IDs. The audit also preserves the
  three separate Rock Smash species, for 25 candidate species total.
- Hisuian Voltorb and Electrode resolve to their dedicated Expansion species IDs.
  Original form value 4 is never used as an Expansion form-table index. The
  implementation now uses source base data when `P_POLISHED_SPECIES_DATA` is
  enabled and source level-up moves with `P_POLISHED_LEVEL_UP_LEARNSETS`.
  Graphics and ability implementations remain pending source parity work.
- Tree score, 10/50/80 percent battle gates, weighted selection, and all 17 badge
  counts compose into `JohtoHeadbuttSelectEncounterFromSourceMap`.
- Missing sets, unsuccessful rolls, invalid inputs and configured-out species
  return distinct results. Only a valid encounter writes the output; no rerolls,
  base-form substitutions, RNG consumption or save changes occur.

Validation covers 2,193,000 map/score/roll/badge combinations, 655,360 coordinate
cases, all 562 source maps without a Headbutt set, and 271 disabled-species row
cases in compiled production C. ROM regression tests check the real species
data and creation of Hisuian Pokemon, badge levels and RNG preservation. CI also
checks that the generated C tables match the pinned source fixtures.

Regenerate or check the tables with:

```sh
python3 tools/polished_port/scripts/export_johto_headbutt_encounter_tables.py
python3 tools/polished_port/scripts/export_johto_headbutt_encounter_tables.py --check
python3 tools/polished_port/scripts/test_johto_headbutt_encounters.py
```

The API deliberately accepts **source** coordinates and map IDs. Live Emerald
maps must receive an explicit mapping when they are registered; matching map
numbers or names is not a valid bridge. The demonstration maps above have no
Headbutt encounter mapping: a custom garden must not silently inherit a source
route's encounter set. Headbutt field-move entries, tree animation, Wing Case
inventory, rewards and battle scripts remain deferred to their own live
interaction phase. Prism mining assets and rewards are outside this work.

Additional fixtures retain the same v3.2.3 pin: `data/wild/badge_base_levels.asm`,
the `SetBadgeBaseLevel`/`AdjustLevelForBadges` excerpt from
`engine/overworld/wildmons.asm`, and `data/pokemon/base_stats/voltorb_hisuian.asm`
and `electrode_hisuian.asm`. The global base-data importer now imports these
species' source stats as well; battle-effect parity remains separate work.

## Dark Cave Brick Break field interactions

The four breakable rocks use the pinned default Polished Crystal rules: known
Brick Break or owned TM31 plus source compatibility, no badge/HP gate, first-use
confirmation and automatic repeats with a fresh eligibility check. Party-menu
use requires the selected Pokemon to know the move. Broken rocks and repeat-use
state survive battles and Save/Continue and reset on entering a new map.

Source battle probability is 40%, with level-15 Krabby/Geodude/Shuckle at
70/25/5. A no-battle result rolls the source item table, including the newly
imported Brick Piece (stable appended item ID 883). Full inventory still removes
the rock. The original Brick Piece pixels/palette and source event text are
generated from hash-verified fixtures. Native Pokemon pictures, cries, audio
and message-window styling remain recorded presentation gaps.

Regenerate and verify with `build_rock_smash.py`, `test_rock_smash.py` and the
`Polished rocks` native tests. `test_rock_smash_emulator.py` links an isolated
test boot fixture against production Johto objects for controller checks; it
does not add test parties or debug events to the playable ROM.

## Flash field-rule suite

Dark Cave now supports the source A-button Flash interaction: first a non-Egg
knower, otherwise a source-compatible non-Egg while the Flash machine is owned.
Fainted Pokemon and zero PP qualify. The player can decline; accepting consumes
neither the machine nor PP and requires no badge or teaching. Party-menu use
selects a knower directly. Existing objects and Surf interactions retain priority.

The source message and Elder Li's instructions are generated from pinned text.
Flash fades to white, lights the whole map, persists through battles and saves,
and resets outdoors. Older saves with an active native Flash circle are restored
to full brightness on the registered Dark Cave map. Existing save IDs are kept.

Run `build_flash.py --check`, the `Polished Flash` native tests, and
`test_flash_emulator.py` for this suite. Controller fixtures cover eligibility,
refusal, party-menu use, no item/PP consumption, interaction priority, battle
return, Save/Continue, outdoor reset and legacy-save normalization. They use
explicit test parties; the ordinary campaign replay remains separate evidence.

The subsequent TM70 suite below replaces the HM05 reward adapter and Flash's
HM forgetting restriction. Pre-use darkness, Pokemon pictures/cries, audio,
message style and exact fade timing remain recorded gaps. The unported
Aerodactyl chamber exception is deferred with its map.

Validation: both production builds, 5,345 native tests, 39 source/asset checks,
eleven ARM layout probes, twelve demo checks, all seven Flash fixtures and the
complete 100-check campaign with 19 warp traversals pass using GCC 13.2.1.
The native suite retains nine expected failures and 586 existing TODOs. Tested
Johto ROM SHA-256: `d19ed9b9b950810fe55d7d8c952cab754136ee316b7369e1d78202bcc5788d1d`.

### Source TM70 Flash identity and teaching

Elder Li now awards source TM70 using the existing unused ITEM_TM70 ID (651).
The source 24x24 machine icon, Normal-type RGB555 palette and move description
are converted deterministically from the established pin. The Bag displays
number 70 and Flash, uses TM boot text, and treats the item as reusable and
nontradable. Machine lookup position, visible number and HM category are now
separate; native IDs and lookup positions remain unchanged. No bag/save layout
or capacity changes are introduced. Old HM05 (686) items remain readable and
usable for field Flash without a save rewrite; new rewards do not issue HM05.

Source compatibility tables govern teaching. Flash is no longer HM-protected
in the Johto profile, so ordinary learning can replace it. A successful TM70
lesson gives source friendship +1 below 160 and +0 otherwise, with the original
100/160 tiers and additive Soothe Bell/Luxury Ball bonuses, including at zero
base gain; the result saturates at 255. Rejection, cancellation and an already
known move do not change friendship or consume the item.

Following the complete pinned Bag call chain reveals that AskTeachTMHM clears
LEARNING_TM before TeachTMHM calls LearnMove. Consequently the conditional
"TMs won't give free PP" branch is inactive in this version's normal Bag flow.
The port preserves the actual behavior: both empty and replacement slots get
base PP; replacement clears that slot's PP Ups. It does not activate the
unreachable intended behavior described by the source comment.

`build_tm70.py --check` verifies source blobs and generated identity, palette,
art and lesson rules. Native tests exercise all 1,024 friendship/bonus cases,
Egg/empty guards and native machine mappings. Separate controller fixtures
cover live Bag presentation and icon VRAM/palette, empty/full movesets, reuse,
incompatibility, already-known moves, Eggs, cancellation, ordinary forgetting
and Save/Continue. Fixture parties/items are supplied at boot; Elder Li's
actual reward remains covered by the separate complete campaign replay.

Broader source machines/tutors, Bag/party layout, learning dialogue/audio and
animation remain incomplete. Legacy HM05 retains native item presentation and
lesson friendship. Source owned bits use a reusable GBA bag item; importance
and zero price prevent giving, tossing and selling it. Expansion content and
capacities remain available for later customization.

Validation with GCC 13.2.1: both production ROMs build; 5,348 native tests pass
(nine expected failures and 586 existing TODOs; 5,943 total). All 40 source/asset
checks, twelve standalone ARM probes, twelve demo checks, eight Flash field
fixtures and six TM70 teaching fixtures pass. The same final Johto ROM passes
the complete 100-check campaign and 19 warp traversals, including Elder Li's
TM70 reward, Falkner and Togepi. ROM SHA-256:
`b1b96ab1c4c6150d2e557bebdab93137edd5ffedb795ea9990dfd333fe8f10a1`.
The campaign still uses the documented demo start, not the authentic opening.

### Source TM31 Brick Break and TM51 Roost

The existing TM31 (612) and TM51 (632) save IDs now use Polished Crystal's
item descriptions, original shared 24x24 machine artwork and source Fighting
and Flying palettes in the Johto profile. The default source's ROCK_SMASH
constant resolves to Brick Break; Falkner's instruction awards TM_ROOST, which
is TM51 despite the source's older event flag still mentioning TM31.

These two machines now share TM70's source lesson friendship and reusable,
nontradable ownership adapter. The native profile and other machines keep
their existing definitions. Successful lessons use imported compatibility and
base PP (Brick Break 15, Roost 5), reset replaced-slot PP Ups and apply the
source additive friendship bonuses once. Rejection, cancellation and attempts
to give an owned machine leave party/inventory unchanged.

`build_source_tms.py --check` verifies the pinned source identity, descriptions
and palettes. Production-linked controller fixtures cover both machines;
the campaign additionally checks the original icon and item definition on
Falkner's actual reward. No new TM31 acquisition event is claimed. Broader
machine/tutor inventory, source ownership-bit storage, learning UI/audio and
move battle-effect parity retain their separate audit boundaries. See the
[parity audit](tools/polished_port/PARITY_AUDIT.md) for final validation evidence.

### Source move-balance corrections

Twelve ordinary move rows now match pinned default-source power, accuracy, type
and category. Seventeen changed power/accuracy/type fields are selected directly
in the ROM move table; matching native fields are verified and retained.
`B_POLISHED_MOVE_BALANCE`
defaults to the Johto profile; the native profile and all other move rows retain
their existing data. Stable move/species/item IDs and save layout are unchanged.
The affected moves are Cut, Fly, Take Down, Sing, Supersonic, Strength, Fire Spin,
Dig, Scald, Crabhammer, Octazooka and Whirlpool.

Cut is now Steel-type with 60 power and 100 accuracy; Strength is Fighting-type.
The generated source constants also supply the other ten moves' balance values.
Battle damage, accuracy, type effectiveness, AI estimates and menu information
all use these accessors. Effects, flags, secondary chances, priority, source RNG,
damage rounding and original animations remain separately audited work.

Six test groups run in separate native and source-balance ROMs and cover the
imported rows, ordinary and two-turn damage, hit thresholds, Cut/Strength
effectiveness, Ghost immunity and AI move selection. Both ROMs run the existing
AI timing benchmarks without relaxing their limits. Compile-time data selection
keeps the normal move getters unchanged and adds no runtime lookup overhead. The production-linked audit confirms all twelve rows;
it rejects reintroduction of any of the seventeen repaired field differences.
The remaining ten differing rows include variable/fixed damage and typeless or
accuracy-bypass representations that require separate behavioral review.
See the [parity audit](tools/polished_port/PARITY_AUDIT.md) for validation evidence.

### Source Hidden Power

Hidden Power now uses the pinned default source's fixed 70 power, listed unknown
type and six-DV type selection, including Fairy. `B_POLISHED_HIDDEN_POWER` selects
these rules for Johto and the isolated source-move test profile. Native Expansion
keeps its configured power and sixteen-type IV calculation.

The explicit storage adapter projects each saved IV to `DV = IV >> 1`, consistent
with the port's existing trainer conversion `IV = DV * 2`. It preserves all
0..31 saved IV values and does not change their stat calculation or save layout.
Source parity bits are ordered HP, Attack, Defense, Speed, SpAttack, SpDefense:
patterns 0..59 select Fighting through Dragon, 60..62 select Dark, and 63 selects
Fairy. A generated 64-entry table preserves source type order despite differing
target type IDs. Battle and AI calculations share this accessor.

Anticipation checks the source's listed unknown type for Hidden Power. Optional
dynamic move display uses party data safely outside battle; the baseline keeps
its existing static-type display setting. Source animations, the Hidden Power
guru/UI, general damage/accuracy rules and broader DV/stat generation remain
separate migration work. The pinned fixture generator and eight native/source
test groups cover the data, all 64 type patterns, 4,096 relevant IV combinations,
effectiveness, immunity, AI choice and Anticipation. See the
[parity audit](tools/polished_port/PARITY_AUDIT.md) for validation evidence.

### Source Pain Split

Pain Split now uses the pinned default source's Ghost type and target rules in
Johto. It bypasses Substitute and Protect, while its explicit Fly/Dig guard
still rejects targets hidden by those moves even with No Guard or Lock-On.
These behaviors follow the source effect script and command implementation;
its recorded hit-failure flag is not consumed by the HP-sharing command.

The existing integer average matches the source's rounded HP difference after
maximum-HP clamping. The source profile now removes HP from the healthier
battler before restoring the other, with both battle and party HP updated.
Normal/Ghost damage immunities do not block sharing, and the native profile
retains its own rules. Move IDs, save layout and engine capacities are unchanged.

Pinned fixtures generate independent HP expectations and ten test groups cover
rounding, caps, both user sides, update order, PP, target gates and retaliation.
Source animation/dialogue, broader item/ability timing, smart-AI scoring and
UI remain separate work. See the [parity audit](tools/polished_port/PARITY_AUDIT.md)
for the exact scope and validation evidence.

### Source Sonic Boom and Dragon Rage

The pinned source deals exactly 20 HP with Sonic Boom and 40 HP with Dragon
Rage. The source effect preserves type immunities while removing other type
multipliers; level, offensive/defensive stats, STAB, critical hits and normal
damage modifiers do not scale the fixed HP amount.

`B_POLISHED_FIXED_DAMAGE` selects imported payload constants for Johto and the
isolated source-move test profile. Expansion's existing fixed-HP effect is
retained with runtime power 1 and `argument.fixedDamage` 20/40. This explicit
representation adapter preserves engine decisions that depend on the sentinel;
changing ordinary base power to 20/40 would not represent the source effect.
The production audit verifies the sentinel, effect, payload and display value.

`GetMoveDisplayPower` exposes the source's numeric 20/40 in the summary, move
relearner, TM information, battle description and optional HGSS Pokédex displays.
The native profile retains its existing display. A controller-driven summary
fixture compares both moves' rendered glyphs with ordinary 20/40-power moves in
both production profiles; the other presentation paths have accessor wiring
and data coverage, not individual controller replays. Original source UI art,
layout, move animations, general accuracy RNG, ability/item timing and smart-AI
scoring remain separate work. Stable IDs, saves and engine capacities remain
unchanged. See the [parity audit](tools/polished_port/PARITY_AUDIT.md) for evidence.


### Source Counter and Mirror Coat accuracy

Counter and Mirror Coat now bypass the ordinary accuracy roll in the Johto
profile, matching the pinned source's -1 accuracy and explicit EFFECT_COUNTER
checkhit exemption. `B_POLISHED_RETALIATION_ACCURACY` selects target accuracy 0
at compile time. Native Expansion retains accuracy 100. Move IDs, save data,
retaliation category masks, damage multiplier and engine capacities are unchanged.

`build_retaliation_accuracy.py` verifies the source rows, hit-check exemption,
counter command and summary/field move-menu dash display against pinned blobs.
The production summary fixture compares both moves with Swift's dashes in Johto
and Water Gun's numeric 100 in native mode. It links unchanged production objects
with a separate test boot and does not alter either shipping ROM.

Battle regression cases cover accuracy drops, evasion boosts, Bright Powder,
both user sides, nonzero type matchups, category/turn requirements, Ghost/Dark
immunity and damage absorbed by the user's Substitute. This suite certifies the
accuracy correction and these ordinary singles cases. Multi-hit/Parental Bond,
damage saturation, full source damage-state/target/protection semantics, smart AI,
original animation and UI layout remain separate audits. Expansion-only battle
formats and moves keep their existing behavior. See the parity audit for results.

Validation: both production builds, all seven new groups in each profile,
5,389 native regression tests, 46 source/asset checks and 12 ARM probes pass.
The same Johto ROM passes 101 campaign checks and 19 warp traversals. The nine
existing expected failures and 585 TODOs are unchanged. Four basic move-data
rows remain in the audit, alongside the previously documented machine gaps.


### Source Dragon Dance and Sleep Talk listed accuracy

The Johto move table now lists 100 accuracy for Dragon Dance and Sleep Talk,
matching the pinned default source. Native Expansion keeps its zero/dash values.
The existing source move-balance profile selects these constants at compile time;
there is no runtime table lookup and no change to move IDs or saved data.

Both source effect scripts omit checkhit for the parent move. Dragon Dance
raises the user's Attack and Speed directly. Sleep Talk loads the selected
move's data and restarts execution, so the called move supplies its own accuracy
and target rules. The retained GBA paths reproduce these tested cases even with
100 in the parent rows: no new parent accuracy check is introduced. A small AI
adapter preserves the existing accuracy-bypass estimate for these two parent
effects while ordinary called moves retain their own estimates.

`build_self_move_accuracy.py` pins the rows, effect scripts, Sleep Talk command
and numeric accuracy display. Nine native/source test groups cover data,
accuracy/evasion and item modifiers, Dragon Dance stat caps, opponent protection
and hiding, Sleep Talk calling Dragon Dance or damaging moves, hit/miss and
always-hit behavior, protection/immunity, PP, awake and no-candidate failures,
and AI estimates under extreme accuracy/evasion stages.
The production-linked controller fixture compares actual summary glyphs against
Water Gun's 100 in Johto and Swift's dashes in native mode.

This is the listed-accuracy suite, not a complete Sleep Talk port. Its eligible
move pool, Disable/Encore interactions, source random selection, sleep timing,
move-calling bookkeeping, smart AI, original animation and source UI layout/art
remain separate audits. See the parity audit for final validation evidence.

Validation: both production builds, all nine new groups in each profile,
5,398 native regression tests, 47 source/asset checks and 12 ARM probes pass.
The final Johto ROM passes 101 campaign checks and 19 warp traversals. Nine
existing expected failures and 585 TODOs remain unchanged. The basic move-data
audit now has only the Metronome and Struggle type rows left; broader effect
and machine gaps remain documented separately.

### Source Metronome and Struggle type suite

Both default-source move rows use UNKNOWN_T (???), now explicitly mapped to
TYPE_MYSTERY in the Johto and isolated source move-balance profiles. Native
Expansion retains Normal. Existing Struggle type/STAB bypass and Metronome
called-move dispatch receive focused regression coverage. The live summary
fixture checks the type icons in both production profiles. IDs and save layouts
are unchanged, and Expansion's extra capacity remains available.

This closes the final two currently audited basic move-data discrepancies;
matching those fields does not establish complete move behavior. The source
Metronome candidate/exclusion rules and RNG, Struggle recoil rounding and wider
battle rules, source UI/art/animations and machine identity/lesson gaps remain
open. See the parity audit for the precise scope and validation evidence.

Validation: both production builds, all eight new groups in native and source
profiles, earlier source move regressions, six AI timing checks, 48 source
checks, 12 ARM probes and both live icon comparisons pass. The same Johto ROM
passes all 101 campaign checks and 19 warp traversals. The production audit now
reports zero differences in its audited basic move fields; broader behavior,
secondary-effect probabilities and machine gaps remain open.

### Source Metronome selection and Struggle recoil suite

The source move-balance profile now draws Metronome candidates from the pinned
source's 256 byte values. Its twelve exceptions and all four current battle
move slots are rejected, including moves with zero PP and moves copied by
Transform. The 244 base candidates map to stable Expansion IDs; source aliases
include Brick Break at draw 249 and the three custom source moves. Native
Metronome bans do not replace the source list. Native Expansion keeps its own
selection behavior and its full optional move capacity.

Struggle now uses the source's `max(1, floor(maximum HP / 4))` recoil in that
profile. Other profiles retain their configured rounding. Focused battles
exercise both sides, HP boundaries, Rock Head/Magic Guard, a target knockout,
substitute damage and recoil fainting. The preceding typeless suite continues
to check Protect without recoil and called-move type/STAB behavior.

`build_metronome_struggle.py` verifies pinned selection/recoil assembly and
generates the adapter data and provenance manifest. An independent fixture
links production Johto objects and compares all 256 source draws plus every
eligible move in each of four known slots. CI runs both this fixture and the
source-profile battle suite. See the parity audit for final validation.

The engine PRNG remains in use: the source draw domain and rejection rules are
imported, not its hardware/link random stream or global RNG call timing.
Individual called-move effects/probabilities, general damage and AI, broader
move-calling bookkeeping, PP-exhaustion selection, original UI and animations
remain separate audits. This supersedes the candidate-pool and recoil-rounding
gaps in the preceding type-suite entry without closing those broader gaps.

Validation: both production builds, 12 new native/source test groups, 5,418
native regression tests, the earlier source move and six AI timing groups,
49 source checks, 12 ARM probes and 12 demo checks pass. The independent
production adapter matches all 256 source draws and 976 known-slot cases.
The same Johto ROM passes 101 campaign checks and 19 warp traversals; the
move/machine audit reports no new gaps. Nine expected native test failures
and 585 pre-existing TODOs remain unchanged.

### Source secondary stat-drop suite

The source profile now pins secondary chances, target stats and one-stage
amounts for all 18 default-source damaging target stat-drop moves. Octazooka's
Accuracy-drop chance is corrected from native 50% to source 30% (60% with
Serene Grace). Acid targets Special Defense and Crunch targets Defense in the
source profile independently of native generation switches. Native Expansion
keeps its configured data; move IDs, saves and optional capacities are unchanged.

`build_secondary_stat_drops.py` derives the records from the pinned move table
and verifies the effect scripts, chance routine and stat-change encoding.
The production move/machine audit now checks these 18 secondary records as well
as the existing basic fields. Eight native/source test groups cover the data,
actual target stat and stage on both sides, probabilistic activation, Serene
Grace, defensive abilities/items, Sheer Force, Mold Breaker, substitutes,
miss/protection/immunity/knockout gates, the stat floor and parent PP.

This closes the selected secondary-data gap, not all secondary-effect behavior.
Other secondary families, complete source ability/item/stat-change rules,
damage/accuracy/AI, the source random stream and global RNG call order, original
animations and source UI remain separate work. See the parity audit for final
validation and the exact production ROM used.

Validation: both production builds, all eight new groups in both profiles,
5,426 native regressions, earlier source move suites and all six AI timing
checks pass. All 50 source checks, 12 ARM probes, 12 demo checks, 101 campaign
checks and 19 warp traversals pass. The production audit matches all 18
secondary records with no new gaps; nine expected failures and 585 existing
native TODOs remain unchanged.

### Source Sleep Talk selection and last-move history

The pinned source clears both last-move records at the beginning of Sleep Talk,
before checking sleep or candidate availability. Called moves run with the
source charging marker and skip recording those fields again. Consequently a
following Disable or Encore fails, including after an awake/no-candidate failure.
The source profile now clears the GBA last-move record at PP deduction and
move end, including failed called attacks. Disable explicitly rejects the
cleared record before it can match an empty move slot. Native Expansion
retains its own recording behavior. The effective-move record used
by other engine consumers remains available. IDs and save layouts are unchanged.

`build_sleep_talk_selection.py` verifies the complete pinned call chain and
imports test expectations for all 254 ordinary source move entries. Their
static eligibility agrees with the source effect exclusions: Metronome, Sketch,
Sleep Talk, Solar Beam, Fly and Dig are excluded. A separate cartridge replay
covers all 255 move IDs as short-list partners, including copied Struggle.
With an eligible two-move list, the release reads an empty slot and announces
Sleep Talk again. The No Guard battles deal one HP, and ordinary accuracy misses. The production-linked move audit checks
every ordinary entry independently of the battle regressions.

With three known moves, Sleep Talk checks eligibility in the occupied slots and
reads one slot past the chosen candidate. The GBA replay compares 6,120 slot
reads with Sleep Talk, Scratch and each of the 255 release move IDs in all six
arrangements. It exercises both random ranks with and without Disable. Forty-four trainer turns also match the release on
called moves, PP, sleep, damage and revealed moves. Four more turns exercise
the deliberate escape from a forced Sleep Talk loop. On the release, Tackle /
Sleep Talk / Dig called Sleep Talk on eight consecutive selections. On GBA it
fails on the first recursive call and the next turn is playable.
[Cartridge observations](tools/polished_port/fixtures/battle_logic/three_move_sleep_talk.json).

With four moves, Sleep Talk selects an eligible slot from right to left.
A disabled move loses every copy in the list. When three slots are eligible,
the release rejects 255 before taking the remainder modulo three. The port
matches the cartridge on 77,280 slot and random-draw comparisons and 76 live
trainer turns, including repeated draws and zero-PP partners.
[Four-move cartridge results](tools/polished_port/fixtures/battle_logic/four_move_sleep_talk.json).

Before a move begins, confusion stops the user on battle RNG bytes 0–84,
attraction on 128–255, and paralysis on 0–63. The GBA now uses the same
confusion and paralysis cutoffs as the original cartridge. All 255 moves
were interrupted under each status. In 56 additional Sleep Talk turns, the
first interruption preserves PP and leaves an unannounced player move out
of the trainer’s history. [Action and RNG evidence](tools/polished_port/BATTLE_PARITY_PLAN.md#status-checks-before-a-selected-move).

Sing, Sleep Powder, Hypnosis and Spore now discard a battle RNG byte of 255
and retry before choosing the duration. Effect Spore uses the same draw with a
shorter stored counter. Rest uses its fixed counter. The original and GBA
trainer battles compare 1,294 inflictions and Rest turns, plus one sleeping
attempt for each of the 255 moves. [Sleep duration results](tools/polished_port/BATTLE_PARITY_PLAN.md#sleep-duration-and-moves-selected-while-asleep).

Sleep Talk displays the sleep animation and fast-asleep message before checking
confusion or attraction. Early Bird announces its activation before the wake-up
message. The GBC and GBA replays check these events across 1,140 trainer turns,
including both battle scene settings. [Sleep and wake results](tools/polished_port/BATTLE_PARITY_PLAN.md#sleep-and-wake-messages-during-a-move).

The ice animation now plays behind Substitute and stays hidden during Fly or
Dig. A Pokémon that thaws at the start of its move gets the original “was
defrosted!” message. The cartridge and GBA replays compare all 255 moves and
all 256 natural-thaw rolls. [Freeze and thaw results](tools/polished_port/BATTLE_PARITY_PLAN.md#freeze-and-thaw-during-a-move).

A confused Pokémon now gets its message and animation before the self-hit
roll. When the counter expires, it “is confused no more!” and skips that roll.
The cartridge and GBA replays cover all 255 moves and all 256 roll values.
[Confusion turn results](tools/polished_port/BATTLE_PARITY_PLAN.md#confusion-before-a-move).

The existing GBA self-hit damage calculation matched the cartridge on 8,112 inputs
for each battler. The GBA now carries large damage values through to the HP
write without changing their sign. Another 460 self-hits checked HP loss,
including lethal hits through Substitute and Focus Sash. [Confusion damage results](tools/polished_port/BATTLE_PARITY_PLAN.md#confusion-self-hit-damage).

An infatuated Pokémon now sees the message and hearts before the attraction
roll. If it can act, the game checks Disable before full paralysis. The GBA
matches the release's messages and animation visibility behind Substitute and
during Fly or Dig. [Attraction, Disable and paralysis results](tools/polished_port/BATTLE_PARITY_PLAN.md#attraction-disable-and-full-paralysis).

The GBA now clears recharge and flinch before their respective messages.
Inner Focus lets the Pokémon continue. Steadfast stays silent at maximum
Speed and its animation follows the battle scene setting. The cartridge and
GBA comparison covers all 255 selected moves and all 13 Speed stages.
[Flinch and recharge results](tools/polished_port/BATTLE_PARITY_PLAN.md#flinch-recharge-and-steadfast).

Thrash, Petal Dance and Outrage now draw their duration before the hit check.
The GBA uses the release's low bits for both the attack length and fatigue
confusion, and shows the fatigue animation behind Substitute. The comparison
covers 2,214 turns, including interrupted attacks and first-turn Protect.
[Rampage results](tools/polished_port/BATTLE_PARITY_PLAN.md#rampage-length-and-fatigue).

All ten moves that confuse a target use the release's two-to-five-turn
counter. Direct confusion checks Safeguard before Own Tempo and names the
protected target. Swagger retains its Attack boost when Own Tempo blocks
confusion silently. The comparison covers 2,828 trainer turns.
[Move-inflicted confusion results](tools/polished_port/BATTLE_PARITY_PLAN.md#move-inflicted-confusion).

The 66 moves that check for a secondary effect now use the release's
percentage roll and skip it when the command is blocked. A guaranteed
effect still consumes a roll. Bug Buzz, Hyper Voice and Disarming Voice
damage a Substitute before the Pokémon behind it. The comparison covers
2,740 trainer turns.
[Secondary-effect results](tools/polished_port/BATTLE_PARITY_PLAN.md#secondary-effect-rolls).

Focused battles cover both sides, subsequent Disable/Encore, failed calls,
misses/protection, existing Disable, Choice locks, zero-PP called moves in every
slot, self targets and restoration of ordinary history on the next move. The
parent pays the PP cost. Other interruptions, global called-move bookkeeping,
battle-wide RNG timing, smart AI,
original animation and UI remain separate audits. This suite does not certify
artificial pre-encored Sleep Talk states or all optional Expansion interactions.

Both production ROM builds pass. All nine focused groups pass in native and
source profiles, along with every earlier source move suite, six AI timing
checks, 51 source checks and 12 ARM probes. The full native suite passes 5,435
tests, with the same nine expected failures and 585 existing TODOs. The linked
production audit matches all 254 eligibility entries, all 255 basic move/PP
records and all 43,792 teaching combinations, with no new or changed gaps.
The same rebuilt Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including Falkner's battle and post-battle rewards.

### Source Disable and Encore duration

The pinned source initializes Disable to five ticks. `PerformMove` then applies
a one-time 5-to-4 tick after the affected battler's action, even when the action
is blocked; the ordinary end-turn handler decrements the timer thereafter.
This preserves four affected action opportunities whether Disable lands before
or after the target acts. Native Expansion's unconditional four-tick start
previously expired one turn early when Disable landed after the target's action.

Encore always starts at four source ticks. Native Expansion subtracts a tick
when Encore lands before the target acts; the source profile now retains all
four. The existing forced-move selection, PP-exhaustion release and end-turn
cleanup remain in use. The native profile keeps its configurable generation
rules. No IDs, counter fields or save layouts change.

`build_move_restrictions.py` pins the shared command, post-action call site,
end-turn countdown and exit rules, with source Git blob provenance. Eight
battle groups cover both sides and action orders, expiration and resumed move
selection, active reapplication, missing history/PP, early Encore exhaustion,
Mental Herb clearing, switching and a paralysis-interrupted action. Mental Herb
tests select the already-matching move: the source's prewritten same-turn move
after curing Encore and Unnerve interactions are covered by the next suite below.
Full called-move eligibility/history, disobedience, move replacement, Cursed
Body application gates, global turn ordering, AI and presentation remain
separate audits. Passing these tests does not certify every Encore/Disable
interaction or optional Expansion format.

Both production ROMs build. All eight focused groups (30 battle cases per
profile), earlier source move suites and six AI timing checks pass, along with
52 source checks and 12 ARM probes. The full native suite passes 5,443 tests;
the nine expected failures and 585 existing TODOs are unchanged. The production
move/machine audit has no new or changed gaps. The same rebuilt Johto ROM
passes all 12 demo checks, 101 campaign checks and 19 directed warp traversals,
including Falkner and the post-battle rewards.

### Source Encore commitment through Mental Herb

Source Encore writes the target's pending move before checking Mental Herb.
The item clears Encore but does not restore the original selection. When the
slower target acts, `DoTurn` reloads that pending move and resolves its known
move slot for PP consumption. Native Expansion instead resumed the original
selection after the cure. The source profile now commits the pending ordinary
move slot before item resolution, so the forced move still runs on that turn.
Normal action selection restores free choice next turn. Already-acted targets
are unaffected. No new state, IDs or save fields are introduced.

`build_encore_commitment.py` verifies the complete pinned command, battle-variable
mapping, cure, execution and PP path. It also checks that source Unnerve only
suppresses edible berries; Mental Herb remains usable. The native implementation
already matches that rule and is retained with live regression coverage.

Seven battle groups (56 cases per profile) cover both sides, every remembered
move slot, damaging and self-target moves, correct PP consumption, next-turn
choice, already-acted targets, active Encore without a herb, rejected Encore,
full paralysis, switching/reentry, and Encore/Disable/Attract cures with and
without Unnerve. Before the runtime fix, the two pending-choice groups failed
in the source profile. Both profiles now pass all seven groups.

The adapter only rewrites a pending ordinary move action without an active
gimmick. Full called-move eligibility/history, disobedience, charging/recharge,
priority/order edges, simultaneous Mental Herb conditions, complete item/ability
suppression and source presentation remain separate audits. Expansion-only
formats and gimmicks retain their native framework. This suite does not claim
complete Encore or Mental Herb parity.

Both production ROMs build. All seven focused groups pass in both profiles,
along with every earlier source move suite, six AI timing checks, 53 source
checks and 12 ARM probes. The full native suite passes 5,450 tests, with the
same nine expected failures and 585 existing TODOs. The production audit has
no new or changed gaps. The same rebuilt Johto ROM passes all 12 demo checks,
101 campaign checks and 19 directed warp traversals, including Falkner and
the post-battle rewards.

### Source Cursed Body eligibility and called-move history

The source Cursed Body ability rolls a 3-in-10 chance, then invokes the shared
Disable command. That command requires recorded move history, a matching known
slot, and PP remaining after the attack. Native Expansion instead disabled
the selected move directly, including its last-PP use and Sleep Talk/Metronome
calls. The source profile now validates the recorded move and live slot before
applying the effect. It uses the imported five-tick Disable start and existing
post-action/end-turn transitions. Native profiles and active gimmicks retain
their Cursed Body selection and duration.

Both source move callers clear last/counter-move history before selecting a
called move, whose text deliberately leaves it cleared. Metronome now joins
Sleep Talk in the source history adapter. This also makes subsequent Disable
fail after Metronome; Encore continues to reject it. Ordinary later actions
restore their own history. No target identifiers, save layouts or capacities
change.

`build_cursed_body.py` pins the ability, shared Disable, called-move history,
post-hit gates, Future Sight exclusion and Mold Breaker exception list. Eleven
battle groups (82 cases per profile) cover both sides, all four slots, last PP,
contact/noncontact moves, the 30% chance, miss/protection/immunity gates,
intact substitutes, holder knockouts, Mold Breaker, existing Disable, Mental
Herb retention or consumption, expiry, switching, Future Sight and reactions to
Metronome after a hit, miss or protection. Three direct Cursed Body groups
reproduced the old runtime's eligibility failures before the fix.

Exact source RNG/call ordering, substitute-breaking hits, all multi-hit and
recoil/self-faint cases, charging/recharge, disobedience, reflected moves, item-cure order,
other history consumers and original presentation remain separate audits.
Expansion-only callers, formats and gimmicks are not certified as source
behavior. The existing native hit/ability/item scheduling remains in use.

Both production ROMs build. All eleven focused groups pass in both profiles,
along with all 101 earlier source move groups, six AI timing checks, 54 source
checks and 12 ARM probes. The full native suite passes 5,461 tests, with the
same nine expected failures and 585 existing TODOs. The production audit has
no new or changed gaps. The same final Johto ROM passes all 12 demo checks,
101 campaign checks and 19 directed warp traversals, including Falkner, rewards
and Save/reset/Continue.

### Source Cursed Body after Substitute breaks

The pinned source removes Substitute's active flag as soon as a damaging hit
exhausts its HP. Its subsequent post-hit ability gate checks that current flag,
so Cursed Body can activate on the breaking hit even though the holder loses
no HP. Expansion's direct-damage gate previously blocked that activation.

The source profile now recognizes the breaking hit through positive move damage
and the exhausted Substitute HP before Expansion's delayed flag cleanup. The
existing known-move, remaining-PP, history and Mental Herb checks still apply.
Intact substitutes block it; sound and Infiltrator attacks that hit the holder
continue to work. Native profiles and active gimmicks retain their behavior.
No identifiers, state fields, save layouts or capacities change.

The existing pinned Cursed Body generator now verifies the complete damage,
flag-clear and post-hit call chain, with additional source Substitute and sound
list fixtures. Seven new battle groups cover 30 cases per profile: one HP below,
equal to and above the break threshold; contact/noncontact attacks; both sides;
last PP and Mental Herb; Sleep Talk/Metronome; sound/Infiltrator bypass; a
following miss, protection or status move; and native Z-move behavior. The
boundary and Mental Herb groups reproduced the missing activation before the
runtime fix. Existing CI prefixes include all these tests and source checks.

This closes ordinary damaging Substitute-breaking hits for Cursed Body.
Other post-hit abilities' Substitute gates, complete multi-hit and recoil rules,
source RNG/order, presentation and optional Expansion formats remain separate
audits. The previous suite's Substitute-breaking exclusion is superseded for
this bounded case.

Both production ROMs build. All seven new groups pass in both profiles, together
with all 112 earlier source move groups, six AI timing checks, 54 source checks
and 12 ARM probes. The full native suite passes 5,468 tests, with the same nine
expected failures and 585 existing TODOs. The production move/machine audit has
no new or changed gaps.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards and Save/reset/Continue. Authentic source
startup remains separate from this demo campaign.

### Source Protect/Endure successive-use rules

The pinned Protect and Endure commands share `ProtectChance`. After each prior
success, it requires another successful 1-in-3 roll, up to six rolls: the
success denominators are 1, 3, 9, 27, 81, 243 and 729. The stored count saturates
at six, so later attempts stay at 1-in-729. Expansion previously capped the
odds at 1-in-27 and continued increasing the stored count.

The source profile now uses the imported denominators and saturates the
existing counter for ordinary Protect/Endure. One tagged weighted roll preserves
the aggregate probability; it does not reproduce the source RNG stream or its
sequence of ternary draws. Native profiles, optional protection moves and
active gimmicks retain their existing paths. No identifiers, save/state layouts
or engine capacities change.

`build_protect_chain.py` verifies exact pinned Protect/Endure fixtures, the
shared loop, cap, failure reset, selected-other-move reset, switch reset and
opponent-first gate. CI and the production audit enforce its generated header
and manifest. Nine battle groups cover 62 cases per profile: both sides and
moves, first-use protection/survival and PP, every probability stage, alternating
Protect/Endure, count saturation, failure, ordinary moves, switching/reentry,
acting after the opponent and optional Detect's retained native odds. The
saturation group reproduced the old runtime's source mismatch before the fix.

This closes the ordinary direct-use probability/counter scope. Interrupted or
called actions, disobedience, item/switch action ordering, global priority and
AI, all protection interactions, exact RNG and source presentation remain
separate audits. Optional Expansion formats and gimmicks are not certified as
source behavior.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All nine
focused groups (62 cases per profile), all 119 earlier source move groups and
six AI timing checks pass, along with 55 source checks and 12 ARM compiler
probes. The full native suite passes 5,477 tests, with nine unchanged expected
failures and 585 existing TODOs (6,071 total), and no unexpected failures.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.

### Source Belly Drum eligibility and HP cost

The pinned Belly Drum command first requires current HP strictly greater than
`max(1, floor(maxHP / 2))`. It then requests a forced Attack increase through
the source stat engine, which reverses the direction for effective Contrary.
If no stat change is possible, it fails without spending HP. Otherwise it
charges that half-maximum cost. The encoded sixteen-stage request reaches
+6 normally or -6 with Contrary from every starting stage.

Expansion's native gate always checks the upper Attack limit: Contrary at +6
fails, while Contrary at -6 can spend HP without changing Attack. The source
profile now supplies the effective ability to the existing limit comparator,
so Contrary instead checks the lower limit. The native max-stat operation and
HP calculation already produce the source final stage and cost, and remain in
use. Native profiles, optional effect users and active gimmicks retain their
existing gate. IDs, state/save layouts and engine capacities are unchanged.

`build_belly_drum.py` validates the pinned command, forced-stat dispatch,
Contrary reversal, source stage bounds, no-change failure, minimum/floored HP
cost and ability lookup after Neutralizing Gas. One new exact-blob fixture
supplies the command; the other fixtures are already pinned. Its generated
manifest records the source contract and stage cases, and is checked by CI and
the production audit.

Eight battle groups cover 84 cases per profile: both sides, ordinary and
Contrary users at -6/-4/0/+4/+6, even/odd HP and half-HP boundaries, one-to-three
maximum HP, other-stat preservation, repeated attempts after healing,
switch/reentry, suppressed Contrary and native Z-move healing/limits. The
stage-limit group reproduced the old runtime's source mismatch before the fix.

This closes the selected ordinary eligibility/final-stage/HP-cost scope.
Original Contrary success/failure text and animations, HP-versus-stat/item-event
ordering, complete held-item/ability interactions, called/reflected moves,
disobedience, global stat/damage/AI rules and exact source RNG remain separate
audits. Optional Expansion formats and gimmicks are not certified as source
behavior.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All eight
focused groups (84 cases per profile), all 128 earlier source move groups and
six AI timing checks pass, along with 56 source checks and 12 ARM compiler
probes. The full native suite passes 5,485 tests, with nine unchanged expected
failures and 585 existing TODOs (6,079 total), and no unexpected failures.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.

### Source Rapid Spin cleanup under Sheer Force

The pinned Rapid Spin script treats its Speed increase and cleanup separately.
Sheer Force marks the secondary effect as failed, so Speed does not rise, but
the later `clearhazards` command still removes the user's Leech Seed, binding
move, and every layer of Spikes/Toxic Spikes on the user's side. Move failure
ends the script before cleanup; post-hit processing also aborts the remaining
sequence if the user faints. An intact or broken target Substitute does not
block the separate cleanup command. The source end-effect gate continues to
suppress Life Orb and Shell Bell.

Expansion's Sheer Force skip previously bypassed the cleanup along with other
move-end effects. The source profile now runs the existing cleanup script once
for successful ordinary singles Rapid Spin damage by a living user, then resumes
at the native skip destination. This keeps the Speed boost and other suppressed
end effects disabled. Native profiles, other moves, double battles and active
gimmicks retain their existing paths. No new state, identifiers, save-layout
changes or capacity limits are introduced.

`build_rapid_spin.py` checks the pinned default move row, effect-script order,
secondary-effect failure, cleanup operations, hit/faint gates and end-item
suppression. One new exact-blob fixture supplies the cleanup command; existing
fixtures provide the rest. CI and the production audit check the generated
manifest and the dedicated battle prefix.

Eleven groups cover 66 cases per profile: both sides, ordinary and Sheer Force
users, individual minimum/maximum hazard layers, the untouched opposite side,
combined binding/Leech Seed/stacked hazards, miss/protection/Ghost immunity/full
paralysis, intact/broken substitutes, target knockout, user contact knockout,
Life Orb/Shell Bell suppression, Neutralizing Gas, repeated cleanup through the
last PP and a following move, optional Mortal Spin, Terastal and double battles.
The hazard-layer group reproduced the old runtime's missing source cleanup.

Scope remains this bounded ordinary cleanup interaction. Native cleanup
message/animation order is retained. Complete contact/faint/switch/item/ability
scheduling, called/reflected/multi-hit moves, full Sheer Force damage/AI/RNG
rules and hazard/trapping mechanics remain separate audits. Expansion-only
hazards, formats and gimmicks are not certified as source behavior.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All eleven
focused groups (66 cases per profile), all 136 earlier source move groups and
six AI timing checks pass, along with 57 source checks and 12 ARM compiler
probes. The full native suite passes 5,496 tests, with nine unchanged expected
failures and 585 existing TODOs (6,090 total), and no unexpected failures.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.

### Source Perish Song target gates and countdown

The pinned `perish_song.asm` starts the user's counter independently of the
opponent, never refreshes an existing counter, and calls `checkpriority` only
for an opponent without a counter. That command checks positive-priority Armor
Tail first. Its Prankster branch checks Dark typing and returns before the
Soundproof branch; other users check Soundproof with Mold Breaker respected.
The effect script has no general hit check or Fly/Dig hidden-target gate.

Expansion previously cancelled the entire Prankster move against Armor Tail,
blocked a non-Dark Soundproof opponent even under Prankster, and applied its
general hiding check to Fly/Dig targets. The source profile now
resolves these gates per opponent, leaves the user's counter independent, and
bypasses Fly/Dig hiding while retaining the separate ability/type immunities.
Native profiles, doubles, active gimmicks and dynamically retyped Perish Song
retain their existing paths. No new counters, IDs, save layouts or capacity
limits are introduced.

The native countdown representation is retained: it starts at three and prints
before decrement, whereas the source starts at four and decrements before
printing. Both display 3, 2, 1, 0 and faint on the fourth end turn including use.
`build_perish_song.py` verifies the exact pinned command, effect-script command
list, priority and immunity branch order, counter non-refresh and end-turn
countdown. One new exact-blob fixture supplies the move command; existing
fixtures supply the other routines. CI and the production audit check the
manifest and dedicated battle prefix.

Nine groups cover 56 cases per profile: both sides; the ordinary/Prankster/Mold
Breaker versus ordinary/Soundproof/Armor Tail matrix; hidden Dark targets;
each countdown turn through fainting; repeat failure through the last PP;
switch/recast without refreshing the user; Protect, Substitute, Fly and Dig;
a Soundproof user; and native Terastal/double-battle controls. The ability
matrix reproduced the original failure before the runtime correction. The
hidden-target control separately reproduced the inherited hiding-check gap.

Scope remains these ordinary singles gates and countdown controls. Native
animation/message scheduling is retained: the source updates the user counter
before displaying opponent immunity. Complete end-turn faint ordering, Baton
Pass, mid-turn ability changes, called moves, AI choice, dynamically retyped
moves and optional formats/gimmicks remain separate audits.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All nine
focused groups (56 cases per profile), all 147 earlier source move groups and
six AI timing checks pass, along with 58 source checks and 12 ARM compiler
probes. The full native suite passes 5,505 tests, with nine unchanged expected
failures and 585 existing TODOs (6,099 total), and no unexpected failures.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.

### Source Foresight gates and identification accuracy

The pinned Foresight command rejects Fly/Dig targets after the normal hit
check, so No Guard and Lock-On cannot bypass its effect-level guard. Repeating
identification fails; Substitute does not block it. The source type table
removes only Normal/Fighting versus Ghost immunity after identification.

Source identification ignores only positive target evasion and keeps negative
evasion and the user's accuracy changes. Expansion previously discarded all
evasion stages. The source profile now preserves those reductions and uses
the source's exact stage fractions for attacks against an identified opponent.
The combined stage is capped at -6..6 before applying (3+n)/3 or 3/(3-n).
Native percentage approximations are retained outside this scope.

The source's listed Foresight accuracy of -1 is stored as the byte 255. Despite
the table comment describing an accuracy bypass, this pinned effect calls
`checkhit`, copies that byte unchanged, and applies stat/ability/item modifiers.
For example, with no other modifiers a -6 accuracy stage produces floor(255 *
3 / 9) = 85 percent, and -5 produces 95 percent. Wonder Skin replaces the base
with 50 before stage modifiers. The port retains the public zero sentinel for
listed data, but uses the raw source byte in this execution path instead of
unconditionally bypassing accuracy. No Guard and Mold Breaker retain their
selected visible-target interactions.

These corrections are scoped to ordinary singles with no active gimmick.
Native profiles, doubles, active gimmicks and the optional Miracle Eye flag
keep their native paths. No identifiers, save structures, counters or engine
capacities change. `build_foresight.py` verifies the exact source command,
effect-script order, raw byte copying, immunity marker, hidden-target and
reflection gates, stage arithmetic, Wonder Skin and multiply/divide behavior.
Battle execution uses a separate source accuracy path to keep the existing
native AI estimation cost intact. The six timing checks retain their original
ceilings, including 24 frames for the smart Steven multi-battle case. Full
source AI accuracy estimates remain a separate gap.

Five new exact-blob fixtures supply the move, reflection, bypass list, type
table and math helper. CI and the production audit check the generated header,
manifest and dedicated battle prefix.

Ten groups cover 90 parameter combinations per profile, with weighted
probability trials: both sides; Fly/Dig with ordinary, either-side No Guard and
Lock-On; raw accuracy and Wonder Skin at selected severe/neutral stages; all
even evasion stages from -6 to +6 with neutral/reduced user accuracy; Ghost
versus unrelated immunities; Substitute/Protect; PP, repeated use and switch/
reentry; visible No Guard/Mold Breaker; and optional Miracle Eye, Terastal and
doubles. The initial tests reproduced the three discrepancies; the raw-byte
cases also exposed the native table's rounded -5 ratio before it was corrected.

Scope remains these gates and stage calculations. Source failure messages,
animations and complete reflected/called-move ordering remain separate.
Affection, other accuracy item/ability/weather modifiers, global accuracy/RNG,
Baton Pass and AI accuracy estimates/choices remain separate audits. Other
moves with a source -1 accuracy byte are not certified by this suite.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All ten
focused groups (90 parameter combinations per profile, including weighted
probability trials), all 156 earlier source move groups and six AI timing
checks pass, along with 59 source checks and 12 ARM compiler probes. The full
native suite passes 5,515 tests, with nine unchanged expected failures and 585
existing TODOs (6,109 total), and no unexpected failures. The final source
execution/AI separation was rerun through all source prefixes and the full
native suite without relaxing the AI timing ceilings.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.

### Source Mean Look application and reflection gates

The pinned Mean Look effect script has no general hit check. Its trap bypasses
Substitute and Protect, but the effect explicitly rejects Fly/Dig targets even
with No Guard or Lock-On. Ghost targets remain immune and repeat trapping fails.
The separate Magic Bounce command respects Substitute unless the original
attacker has Infiltrator; Mold Breaker prevents reflection. A reflected Mean
Look still applies through the original user's Substitute and cannot bounce
again. Protect does not block this reflection because Mean Look never performs
the general hit check that marks protection in the source.

Expansion previously blocked direct/reflected trap application through
Substitute, allowed No Guard/Lock-On to trap hidden targets, and reflected
through a defender's Substitute. Move-specific execution gates now reproduce
these source cases in ordinary singles without active gimmicks. Native
profiles, optional trapping moves, doubles and active gimmicks retain their
native gates. The native target-side trap and trapper fields adapt the source's
user-side CANT_RUN bit without new state, identifiers or save-layout changes.
Ordinary switching by the trapper releases the target.

`build_mean_look.py` verifies the pinned effect command order, absence of a hit
check, hidden/repeat/Ghost gates, reflection ordering and both switch-reset
routines. One exact-blob move fixture supplements the existing source files.
CI and the production move/machine audit verify the generated manifest and
run the dedicated battle prefix.

Nine groups cover 60 parameter cases per profile: both sides; Substitute,
Protect and ordinary application; Fly/Dig with ordinary, either-side No Guard
and Lock-On; the Magic Bounce/Substitute/Infiltrator/Mold Breaker matrix;
reflected application without recursion; Ghost immunity, repeat failure and
PP consumption; trapper switch release; and native Spider Web, Terastal and
double-battle controls. Four groups reproduced the inherited discrepancies
before the implementation changed.

This suite covers application and the selected controls, not the entire
trapping lifecycle. Baton Pass, Run Away/Shed Shell switching, fleeing, forced
switches, complete called-move/ability/priority ordering, accuracy modifiers,
source failure text/animations and AI estimates/choices remain separate audits.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All nine
focused groups (60 cases per profile), all 166 earlier source move groups and
six AI timing checks pass, along with 60 source checks and 12 ARM compiler
probes. The full native suite passes 5,524 tests, with nine unchanged expected
failures and 585 existing TODOs (6,118 total), and no unexpected failures.
The AI timing ceilings remain unchanged.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.

### Source Run Away voluntary switching

In the pinned default release (`FAITHFUL` undefined), `UserCanSwitch` checks
Run Away before trapping abilities, wrapping and the opponent's CANT_RUN flag.
The player uses this rule directly. `AI_UserCanSwitch` first checks for another
living party member, then uses the same rule. `GetTrueUserAbility` respects
Neutralizing Gas. The source's ability description only mentions wild escape;
the executable default-build switch rule is authoritative here.

Expansion previously allowed Run Away to flee from wild battles but still
blocked voluntary switching through these traps. The source profile now
permits ordinary singles switches through Mean Look, Wrap, Arena Trap, Magnet
Pull and Shadow Tag. The shared move/field and ability trap checks serve the
player's selection path; a matching AI eligibility gate lets the existing
switching logic consider a legal switch. This does not replace source AI
strategy or certify its estimates. No identifiers, save fields or capacities
change, and the trap state remains intact until normal switch cleanup. Wrap
still deals residual damage while the Pokemon stays in battle.

The exemption respects ability suppression, including the native optional
Gastro Acid control. Native profiles, doubles and active gimmicks retain their
native paths. Optional Ingrain, Fairy Lock, Sky Drop, Commander and Battle Arena
restrictions remain active. Optional moves sharing the permanent-trap field
receive the same exemption in scoped singles; their complete behavior is not
certified as source content.

`build_run_away.py` verifies the default-build branch, ordered switch gates,
player/AI call sites, ability suppression and trapping-ability identities from
existing exact-blob fixtures. CI and the production audit verify the generated
manifest and run the dedicated battle prefix. Eight groups cover 72 parameter
cases per profile: both sides; positive and neutral-ability eligibility;
ordinary switches through each selected trap; residual damage and retained
trap state; Neutralizing Gas/Gastro Acid; either side's Terastal; optional field
restrictions and doubles; and actual AI switching at the end of a Perish Song
countdown. Live eligibility and AI tests reproduced inherited failures before
the correction. Negative controls explicitly use Keen Eye because forcing
ABILITY_NONE can leave a species' default ability active in the test harness.

Wild fleeing, forced switching, the full source trapping-ability rules,
Shed Shell/item suppression, Ghost exemptions and other non-Run Away switching
rules remain separate audits. Full source AI choices and estimates remain open.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All eight
focused groups (72 cases per profile), all 175 earlier source move groups and
six AI timing checks pass, along with 61 source checks and 12 ARM compiler
probes. The full native suite passes 5,532 tests, with nine unchanged expected
failures and 585 existing TODOs (6,126 total), and no unexpected failures.
The AI timing ceilings remain unchanged.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.

### Source mutual trapping abilities

The pinned `CheckIfTrappedByAbility` checks trapping in both directions. If the
opponent can trap the user, it reverses the turn context and checks whether the
user can also trap the opponent. If both checks succeed, neither Pokemon is
ability-trapped. The wrapper preserves the result flags when restoring turn
context. Ghost targets are immune, Magnet Pull requires Steel typing, Arena
Trap requires grounding, and Shadow Tag applies to other targets.

Expansion only exempted matching Shadow Tag holders. The source profile now
cancels all mutually eligible trapping abilities in ordinary singles without
active gimmicks, while preserving one-way traps. This also removes the native
blanket same-Shadow-Tag exemption in this scope: a Ghost Shadow Tag holder can
trap a non-Ghost Shadow Tag holder because the reverse trap does not apply.
The shared eligibility query serves player selection and the existing AI
switch gate; no AI strategy or estimates are replaced.

Eligibility uses current types, abilities after suppression and grounding.
The existing Run Away switch exemption remains earlier in the path. Cancelled
ability traps do not clear Mean Look or Wrap, and no counters, identifiers,
save fields or capacities change. Native profiles, doubles and active gimmicks
retain their native path. The native grounding helper retains optional field
extensions; selected Flying, Levitate, Air Balloon and Iron Ball cases match
the source's ordinary grounding checks.

`build_trapping_abilities.py` verifies the pinned wrapper, reversed-turn helper,
Ghost/type/grounding predicates, suppression and switch-gate ordering from
existing exact-blob fixtures. It generates 400 independent expected source
and native-control vectors over three trapping abilities plus neutral Keen
Eye, and Normal, Steel, Flying, Ghost and Steel/Flying examples. CI and the
production audit verify both the manifest and generated test header.

Eight groups cover 439 cases per profile: the 400-case matrix; Neutralizing
Gas; selected grounding/item cases on both sides; eligibility after optional
Gastro Acid suppression; retained Mean Look/Wrap effects; native Terastal and
doubles; and actual AI switching when an imminent Perish Song faint prompts a
legal switch. Four groups reproduced the inherited failures before the fix.
Neutral controls use explicit Keen Eye rather than ABILITY_NONE.

This closes the selected ability-trap eligibility and mutual-cancellation
scope. Complete wild fleeing/Teleport, source AI choices/estimates, forced
switching, full switch timing, Shed Shell/item suppression, Unnerve and all
other grounding modifiers remain separate audits. Optional content remains
available without certifying it as source behavior.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All eight
focused groups (439 cases per profile), all 183 earlier source battle groups
and six AI timing checks pass, along with 62 source checks and 12 ARM compiler
probes. The full native suite passes 5,540 tests, with nine unchanged expected
failures and 585 existing TODOs (6,134 total), and no unexpected failures.
The AI timing ceilings remain unchanged.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.


### Source binding countdown and residual damage

The pinned `BattleCommand_traptarget` applies a uniformly chosen count of four
or five, or seven with Grip Claw. `HandleWrap` decrements before checking for
release: the last countdown turn prints release without dealing damage.
Expansion instead treated those counts as damaging turns and released the
Pokemon one turn later. The source profile now adapts Wrap, Fire Spin and
Whirlpool to the source timing in ordinary singles without active gimmicks.
It stores one fewer native damage tick, preserving existing fields, cleanup,
identifiers, save layouts and capacities.

The source returns before decrementing or releasing when Magic Guard prevents
residual damage or a Substitute is present. Creating a new Substitute clears
an existing bind in both engines; the pause applies when Infiltrator binds a
Pokemon already behind a Substitute. The new path preserves that pause and
resumes on the turn the protection disappears, including when only release
remains. Fly and Dig do not prevent damage or pause the countdown.

Residual damage is one eighth of maximum HP, or one sixth with Binding Band,
rounded down with a minimum of one. The source reads the opponent's current
item each turn, so gaining or losing Binding Band changes the next tick.
Unnerve does not suppress this non-berry item. The source profile now follows
that live item rule. Native profiles retain their cached item behavior.

`build_binding_moves.py` verifies the ordered source gates, duration selection,
Grip Claw parameter, Substitute cleanup/Infiltrator interaction, live item
lookup and HP-fraction helpers using existing exact-blob fixtures. CI and the
production audit check its generated manifest. Fourteen battle groups cover
108 cases per profile: all three moves, both sides, both random durations and
Grip Claw; paused and resumed damage; the release boundary; Binding Band gained
and lost with and without Unnerve; repeated binds; Fly/Dig; normal Substitute
creation/blocking; and native controls for optional binding moves, doubles and
Terastal. Countdown, damage-pause and item-change tests reproduced inherited
failures before the correction.

This closes the selected countdown and residual-damage scope. Initial hit and
secondary-effect ordering, all immunity interactions, broader switching/Baton
Pass cleanup and source AI estimates remain separate audits. Native messages
and animations remain presentation gaps, including source suppression of the
residual animation during Fly/Dig. Optional item suppression and Gastro Acid
remain engine extensions. Counters already created retain their stored values
if an optional gimmick starts later; no retroactive conversion is introduced.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All fourteen
focused groups (108 cases per profile), all 191 earlier source battle groups
and six AI timing checks pass, along with 63 source checks and 12 ARM compiler
probes. The full native suite passes 5,554 tests, with nine unchanged expected
failures and 585 existing TODOs (6,148 total), and no unexpected failures.
The AI timing ceilings remain unchanged.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.


### Source Teleport in ordinary wild battles

The pinned `BattleCommand_teleport` distinguishes wild escape from trainer
switching. In ordinary wild battles it ends the encounter on either side,
without checking levels or requiring another living party Pokemon. Expansion
instead used its trainer-style switch path for the player under the default
modern preset, so Teleport switched to a reserve or failed without one. The
source profile now routes ordinary wild singles to the existing flee path.

The source checks unsuppressed Run Away first, then the opponent's Mean Look
flag, then source trapping-ability eligibility. Wrap does not prevent Teleport.
Smoke Ball and Shed Shell do not override these Teleport checks. Neutralizing
Gas suppresses Run Away, mutually eligible trapping abilities cancel, and a
Mean Look already in effect still blocks escape after a later Ghost-type
change. Both sides now use that ordered eligibility check. Existing move
cancelers, party updates and native teleport outcome handling remain in place.

Trainer Teleport still switches through source move/ability traps when a
living replacement exists, without passing Baton Pass state. Optional legacy
trainer generation presets retain their native selection. Doubles, link and
special encounter formats, active gimmicks and optional Ingrain/Fairy Lock/
Commander/Sky Drop restrictions retain native execution. Ordinary recordings
use the same source rule. No identifiers, save fields or capacities change.

`build_teleport.py` verifies the ordered wild gates, excluded item/Wrap checks,
trainer distinction, source suppression/mutual trapping and special-type
boundary. The new Teleport fixture is pinned to its exact Git blob alongside
existing source fixtures. The generator also imports the original two-line
move description into the source profile; native descriptions remain intact.
CI and the production audit verify the generated manifest and description.

Thirteen groups cover 102 cases per profile: level and reserve variations;
both native wild generation presets; Mean Look/Wrap with Run Away, Smoke Ball
and Shed Shell; type-sensitive ability traps and mutual cancellation;
Neutralizing Gas; an existing trap after a live Ghost-type change; sleep,
paralysis and Taunt; living/fainted/missing trainer reserves; trainer traps;
and native controls for doubles, player Terastal and optional field effects.
They also check the live move-description string. The initial wild player
cases reproduced the inherited failure before the correction.

Wild opponents use the actual random-move controller in this test harness.
Each focused wild opponent therefore has one available move, with the player
providing setup and follow-up actions. Continued combat after failed escape
is checked through a subsequent player action. Recorded-test teardown itself
sets a teleport outcome, so outcome values alone are not used to prove that a
player successfully escaped.

This closes ordinary wild Teleport execution, not all source escape rules.
The source's TRAP/FORCEITEM/NEVER_SHINY/LEGENDARY encounter prohibition still
needs complete encounter-type mapping. Native special flags and the optional
no-running guard are preserved. Source AI choices, general fleeing, Pursuit
and full switch/party persistence timing, source flee presentation and other
special cases remain separate. Trick-or-Treat only supplies the optional live
type change used by one regression; its whole behavior is not certified.

Validation with Arm GNU GCC 13.2.1: both production ROMs build. All thirteen
focused groups (102 cases per profile), all 205 earlier source battle groups
and six AI timing checks pass, along with 64 source checks and 12 ARM compiler
probes. The full native suite passes 5,567 tests, with nine unchanged expected
failures and 585 existing TODOs (6,161 total), and no unexpected failures.
The AI timing ceilings remain unchanged.

The production-linked audit matches all 255 basic move/PP records, 18 target
stat-drop records, 254 Sleep Talk eligibility entries and 43,792 teaching
combinations. The 109 recorded machine/lesson gaps are unchanged, with no new
or changed findings.

The same final Johto ROM passes all 12 demo checks, 101 campaign checks and
19 directed warp traversals, including all starter branches, Sprout Tower,
Falkner, the badge/Roost/Togepi rewards, resident schedules and Save/reset/
Continue. The authentic source opening remains separate from this demo gate.


### Source Shed Shell and Ghost AI switch exemptions

The pinned `AI_UserCanSwitch` first requires another living party Pokemon,
then uses the same `UserCanSwitch` rule as player selection. Shed Shell is
checked before trapping abilities, Wrap and Mean Look. The default-build
Run Away exemption and a live Ghost-type check also precede those traps.
Unnerve only suppresses edible berries, so it does not disable Shed Shell.

Expansion's AI eligibility gate directly rejected binding and escape-prevention
state and trapping abilities. Unlike the normal player path, it did not honor
Shed Shell, and it rejected Ghost Pokemon still affected by binding moves.
The source profile now applies those two exemptions before the AI trap checks
in ordinary singles without active gimmicks. Existing switch strategy,
candidate selection and the living-reserve requirement remain in place.
This does not add these exemptions to general wild-flee predicates.

The gate reads current battle types and the current effective held item.
Gaining or losing Shed Shell through Trick, adding Ghost typing after Mean
Look, and removing Ghost typing while bound update the next eligibility check.
The item is not consumed and trap state is not cleared merely by considering
a switch. Native profiles, doubles, active gimmicks and optional Ingrain,
Fairy Lock, Sky Drop, Commander and Battle Arena restrictions retain the
native AI path. The previous Run Away adapter remains in place. No identifiers,
save fields or capacities change.

`build_switch_exemptions.py` verifies the shared player/AI call sites, gate
order, live type lookup, Shed Shell held-effect identity and the Unnerve berry
exclusion from existing exact-blob source fixtures. CI and the production
audit check its generated manifest.

Nine actual AI battle groups cover 39 cases per profile. They test Shed Shell
against Mean Look, Wrap, Arena Trap, Magnet Pull and Shadow Tag, with Smoke
Ball and no-item controls; two Ghost species under Fire Spin and Whirlpool;
item/type gains and losses; Unnerve and Neutralizing Gas; optional Klutz and
Embargo suppression; player Terastal and Fairy Lock controls; and absent or
fainted reserves. An imminent Perish Song faint prompts the existing AI to
switch. The tests distinguish a chosen switch from a replacement after
fainting and check the departing Pokemon's saved HP and held item. Seven
groups reproduced the inherited blocked-switch failures before the fix.

This closes the selected AI eligibility gap. Full source AI strategy, scoring
and estimates, player eligibility under every optional item-suppression case,
general fleeing, forced switching, Pursuit and full switch timing remain
separate audits. Optional moves sharing the permanent-trap field receive the
same scoped exemption without certifying those moves as source content.
Klutz, Embargo, Trick-or-Treat and Soak are selected native extension controls.

Validation: both production ROM builds, all 65 source checks and 12 ARM
compiler probes passed. The source profile passed 227 battle groups plus six
AI timing groups without changing timing ceilings. The full native suite
passed 5,576 groups (nine expected failures and 585 TODOs). After replacing a
deprecated test-only party alias, all nine new groups passed again in both
profiles with CI's deprecated/unused warning errors enabled. The production
ELF audit matched all 255 move/PP records, 18 secondary stat drops, 254
Sleep Talk eligibility entries and 43,792 teaching combinations; its 109
known gap entries had no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 source warps,
Falkner's gym and the post-battle rewards. These results certify this scoped
eligibility change, not full battle or campaign parity.

### Source Roar protection and hidden-target hit gates

The pinned Roar script calls `checkhit` before priority, reflection and forced
switching. That hit check tests Protect before No Guard, tests either side's
No Guard before Fly/Dig, and tests Lock-On only after Fly/Dig. Its perfect-hit
exception follows those gates. Substitute does not block Roar.

Expansion's ordinary Roar bypassed Protect and let Lock-On bypass Fly/Dig.
The source profile now blocks Roar with Protect, including before Magic Bounce,
and rejects a hidden Fly/Dig target unless either side has effective No Guard.
The override applies only to Roar execution in singles without active gimmicks.
Native AI hit estimates, move/species/item identifiers, save fields, capacities,
party selection and the existing forced-switch machinery are unchanged.
Whirlwind is absent from the pinned source and retains its native behavior,
as do doubles, active gimmicks and optional protective effects.

`build_roar_hit_rules.py` verifies the source effect sequence and gate ordering,
Protect, Substitute and No Guard checks, and selected existing forced-switch
rules. The original Roar effect is added as an exact-blob fixture from the
existing source pin; no source version or variant changes. CI and the
production move/machine audit verify the generated manifest.

Nine emulator battle groups cover 63 cases per profile: both sides' Protect,
Substitute, Fly/Dig, No Guard and Lock-On interactions; reduced accuracy and
raised evasion; living/fainted/absent trainer replacements; Suction Cups and
Soundproof with Mold Breaker; Protect before Magic Bounce; optional Whirlwind,
Terastal on either side and doubles; and ordinary wild level comparisons with
and without a player reserve. Failed wild Roar is followed by a damaging move
to establish that combat continues, rather than relying only on the recorded
test teardown's outcome. The first two groups reproduced both inherited
hit-gate failures before the runtime correction.

This is a scoped hit-gate correction. Source special-encounter prohibitions,
the roaming opponent's level exemption, full reflected-move execution,
Prankster/Soundproof ordering (covered in the later Roar priority suite),
turn priority, deferred switch timing, candidate selection, ability activation
order, AI and source presentation remain separate audits. Ordinary wild level
and trainer reserve checks are regression coverage of matching native paths. The subsequent
Magic Bounce suite verifies that Roar reflects through Substitute as a source
sound exception and imports the general Substitute reflection gate.

Validation: both production ROM builds, all 66 source checks and 12 ARM
compiler probes passed. The source profile passed 236 battle groups plus six
AI timing groups without changing timing ceilings. The full native suite
passed 5,585 groups, including all nine new Roar groups (63 cases), with nine
expected failures and 585 existing TODOs; there were no unexpected failures.
The production ELF audit retained zero basic move-data differences and zero
teaching compatibility mismatches, with 109 known gaps and no new or changed
entries. The same final Johto ROM passed all 12 demo checks and 101 campaign
checks, including all 19 source warps, Falkner and the post-battle rewards.
These checks validate the scoped hit-gate correction, not full Roar, battle
or campaign parity.

Validated production ROM SHA-256:
`203964fd1a5fa2a42710a7341a3e0732831799fa32f68fd83b2074bfe116861a`.

### Source Magic Bounce Substitute eligibility

The pinned reflection command checks Protect failure and Fly/Dig before
Substitute. Ordinary moves cannot reflect through Substitute unless the
original user has Infiltrator, the move is one of the six explicit bypass
entries, or it is one of the ten source sound moves. Roar is a sound move:
its existing reflection through Substitute is correct, as the new battle
checks establish. Mold Breaker suppression and the no-recursion gate remain.

The earlier adapter covered only Mean Look. The source profile now applies
this reflection gate to all 255 mapped source moves in ordinary singles
without active gimmicks. Native reflection-pool flags still decide whether a
move is a reflection candidate; the following inventory suite certifies that static pool.
Source membership uses the pinned PP registry independently of whether the
PP override is enabled. The generated exception table preserves source move
identity mappings, including Disarm Voice. Optional Expansion moves, Magic
Coat, doubles and active gimmicks retain native behavior. No identifiers,
capacities or save fields change, and AI estimates remain untouched.

`build_magic_bounce.py` verifies the pinned reflection/Substitute command
ordering and imports the six explicit exceptions and ten sound entries. All
source inputs already have exact-blob fixtures at the existing source pin.
CI and the production move/machine audit verify both the generated table and
its 255-row identity manifest. The shared rule replaces the previous
Mean Look-specific reflection check.

Nine battle groups cover 78 cases per profile: both sides' Toxic, Thunder
Wave and Will-O-Wisp with/without Substitute and with Infiltrator/Mold Breaker;
Leer, Charm and Scary Face; all six explicit bypass entries; Growl, Screech,
Sing, Supersonic and Roar; Protect/Fly/Dig with No Guard; no recursive bounce;
reflection after breaking a live Substitute; and optional Spider Web, Magic
Coat, either-side Terastal and doubles. The status and stat-drop groups fail
on the unchanged parent runtime and pass with the adapter. Reflection
activation for Encore is checked even when its returned effect has no legal
last move; this is not certification of reflected Encore execution.

Static reflection-pool coverage is recorded below. Reflected-effect execution/accuracy, nested
ability-triggered moves, timing/priority/ability ordering and source
presentation remain separate audits. The existing native protect, hidden,
Mold Breaker and recursion paths are regression controls, not newly imported
implementations. Other Roar special-encounter and forced-switch gaps remain.

Validation: both production ROM builds, all 67 source checks and all 12 ARM
compiler probes passed. All 245 source battle groups and six AI timing groups
passed without relaxing timing ceilings. The full native suite passed 5,594
groups with nine expected failures and 585 existing TODOs; there were no
unexpected failures. All nine new groups (78 cases per profile) passed in
both source and native profiles, with CI's deprecated/unused warning errors
enabled for the new code and tests.

The production audit retains zero basic move-data differences and zero
teaching compatibility mismatches; its 109 known gap entries have no new or
changed findings. The same final Johto ROM passed all 12 demo checks and 101
campaign checks, including 19 directed warps, Falkner, the badge/Roost/Togepi
rewards and Save/reset/Continue. These results certify this scoped reflection
gate, not full Magic Bounce, battle or campaign parity.

Validated production ROM SHA-256:
`09f1a862fc2ca9960eea56613473323f336c602b2666109e80ef8b99e948a7df`.

### Source Magic Bounce reflection candidate inventory

The pinned default move table, 152 effect constants and indexed script
pointers now define an independent reflection inventory for all 255 mapped
moves. Exactly 31 moves select scripts containing `bounceback`; 224 do not.
The source Fly label aliases Dig and is resolved explicitly. The two newly imported pointer
and constant fixtures are verified against their GitHub blobs at the existing
source pin. PoisonPowder correctly maps to the target Poison Powder alias.

The existing compiled reflection accessor matches that source inventory, so
this suite retains the runtime. A generated test table checks all 255 flags,
and the production-linked move/machine audit now reports the same comparison.
Two new battle groups exercise all 31 candidates from either side, with and
without Mold Breaker (124 cases), plus six self/field/nonreflecting sound
controls from either side (12 cases). These checks run under both native and
source profiles through the existing Magic Bounce CI prefix.

This completes static reflection-candidate coverage and ordinary activation
coverage. Returned accuracy is audited in the following suite; other returned
effects, conditional pre-reflection gates, nested ability execution, timing,
AI and presentation remain separate work. Generation presets are not the specification: the source-derived
expectations fail if future flags drift. No production data, runtime, saved
identifiers, optional mechanics or table capacities change.

Validation: both production builds, all 67 source checks and all 12 ARM
compiler probes passed. The source profile passed 248 source-rule groups and
six AI timing groups without changing timing ceilings. The full native suite
passed 5,597 groups, with nine expected failures and 585 existing TODOs; no
unexpected failures occurred. The new inventory check and both new battle
groups passed in both profiles with deprecated/unused warning errors enabled.

The production-linked audit matches all 255 reflection flags (31 candidates),
retains zero audited move-data differences and zero teaching compatibility
mismatches, and records the same 109 known gaps with no new or changed entries.
The final Johto ROM passed all 12 demo checks and 101 campaign checks,
including 19 directed warps, Falkner, rewards and Save/reset/Continue.
Both production ROM hashes are unchanged from the previous suite.

Validated Johto ROM SHA-256:
`09f1a862fc2ca9960eea56613473323f336c602b2666109e80ef8b99e948a7df`.

### Source Magic Bounce returned-move accuracy

The pinned `bounceback` command sets `SUBSTATUS_IN_ABILITY` around `ResetTurn`;
`BattleCommand_checkhit` immediately returns on that flag before its accuracy
roll. The port previously rolled accuracy again for the reflected move. The
source profile now skips that returned roll for mapped source moves in singles
without active gimmicks, including status effects and the separate stat-change
accuracy path. The source builder verifies this command ordering against the
existing exact-blob fixtures.

An existing battle-only padding bit records whether reflection originated from
Magic Bounce or Magic Coat. It is assigned for each reflection and cleared on
reflection completion and ordinary action cleanup. Magic Coat, Expansion-only
moves, doubles, active gimmicks and native profiles retain their own accuracy
behavior. Source membership uses the pinned PP registry independently of the
PP override. The adjustment is in execution, outside the AI accuracy estimator;
no save layout, target identifier or capacity changes.

Ten battle groups cover 56 cases per profile: both sides' Toxic, Thunder Wave,
Will-O-Wisp and Sing; seven stat drops; Supersonic, Leech Seed and Foresight;
raised evasion and Bright Powder; original-user PP consumption and unchanged
reflector PP; ordinary accuracy after reflection; type/Insomnia immunities;
no reflection and Mold Breaker controls; optional Grass Whistle, Magic Coat,
either-side Terastal and doubles; and Magic Bounce precedence over Magic Coat.
The status, stat-drop and confusion groups reproduced missed returned moves
on the unchanged parent runtime.

This certifies the returned accuracy-roll bypass, not full Magic Bounce.
Original pre-reflection hit-check RNG consumption, source random-stream timing,
non-accuracy hit gates, full reflected effects, nested execution, priority,
AI and presentation remain separate audits. Existing gates and immune effects
are regression controls; this suite does not import all of those rules.

Validation: both production ROM builds, all 67 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,607 groups with nine
expected failures and 585 existing TODOs; there were no unexpected failures.
The source profile passed 258 source-rule groups and six AI timing groups
without relaxing timing ceilings. All ten new groups (56 cases per profile)
passed with deprecated/unused warning errors enabled. A separate ARM compile
probe confirms the battle-state structure remains 1,192 bytes.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The final Johto ROM passed
all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`601fb85597bf9794ae9538d07e4cdc661c0a24a89c1eda2c6d570d8c083dbe97`.

### Source Roar Prankster and Soundproof ordering

The pinned priority table gives Roar priority -6; Prankster raises it to -5.
`checkpriority` checks positive-priority Armor Tail separately, then its
Prankster branch checks Dark typing and returns before Soundproof. A failed
Roar ends its effect script before `bounceback`. Thus Prankster Roar is blocked
by Dark targets despite its negative priority, while non-Dark Soundproof
targets do not block it. Ordinary users still respect Soundproof; Mold Breaker
still suppresses it and Suction Cups.

The previous native path required positive priority for Dark immunity, checked
Soundproof first and processed reflection before that immunity decision. The
source profile now checks Prankster/Dark immunity before reflection and bypasses
the Soundproof decision for non-Dark targets of Prankster Roar. Both adaptations
are in move execution, outside shared AI estimates. Scope is Normal-type Roar
in singles without active gimmicks. Dynamically retyped Roar, Whirlwind, doubles
and active gimmicks retain the tested native paths. No move IDs, save fields,
party capacities or move priority values change.

The new priority-table fixture is verified against its exact GitHub blob at
the existing source pin. `build_roar_hit_rules.py` verifies that table, the
Prankster increment, ordered immunity branches and the failure exit before
reflection. The existing CI Roar prefix and source/production audit include
these checks without adding a second source pin.

Ten battle groups cover 90 cases per profile: both sides; ordinary, Prankster
and Mold Breaker users against ordinary, Soundproof, Suction Cups and Armor
Tail targets with and without Dark typing; Dark immunity before Magic Bounce;
the actual reflector ability on a returned Roar; Fly/Dig reached with No Guard;
Protect and Substitute; ordinary wild continuation/escape outcomes; and native
Whirlwind, either-side Terastal, Electrify and doubles controls. The unchanged
parent failed the Dark-target, Soundproof and pre-reflection regression groups.

This closes these Roar immunity decisions and their ordering before reflection.
Source special-encounter bans, the roaming opponent's level exemption, broader
returned effects, deferred switch timing, candidate choice, full turn ordering,
AI and presentation remain separate audits. Other moves using `checkpriority`
and broader combinations with optional protective effects remain unaudited.

Validation: both production builds, all 67 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,617 groups, with nine
expected failures and 585 existing TODOs; no unexpected failures occurred.
The source profile passed 268 source-rule groups and six AI timing groups
without changing timing ceilings. All ten new groups (90 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`fb45d6078e956b443d0849c22e11955eccffc4640b3adef16f84b6670d659ab3`.

### Source Roar roaming level exemption

Source `roar.asm` compares the user and target levels, then exempts only the
opponent in `BATTLETYPE_ROAMING`. The player never receives that exemption.
The existing engine rejected every lower-level user. The source profile now
allows the roaming opponent's Roar through the final level gate in singles
without active gimmicks. Earlier hit/ability gates remain in force; a reflected
Roar uses its actual post-reflection user. Ordinary wild battles, trainer
switches, optional Whirlwind, doubles and active gimmicks retain their paths.
No move IDs, save layout, roster capacities or shared AI estimates change.

The pinned fixture check now validates the complete level/side/roaming branch
and the preceding side-dependent level swap. `ROAMING_BATTLE_TEST` adds the
real roamer flag to scripted wild battle tests; it does not replace the live
Roar command or claim flee-AI coverage. Six groups cover 56 cases per profile:
both sides and three level relations with/without a reserve; ability gates
including Mold Breaker and Prankster; Protect/Substitute; either-side Terastal
and Whirlwind controls; and both directions of Magic Bounce at unequal levels.
Failed escape cases execute a later damaging move to prove battle continuation.
That check exposed stale `targetsDone` state in the native reflection return:
the reflector's following attack played its animation but dealt no damage.
`MoveEndClearBits` now clears the reflector's target bookkeeping before
restoring the original attacker, in both profiles. Eight of these cases
cover both sides, failed Roar and successful Growl, and Magic Bounce/Magic Coat.
The unchanged runtime failed both the roaming-level and reflection-continuation
regressions. This cleanup does not change which moves can be reflected.

This closes the roaming opponent's Roar level exemption. Source special
encounter prohibitions, roaming encounter selection, flee AI, post-battle
roaming persistence, deferred switching, presentation and broader optional
interactions remain separate audits.

Validation: both production builds, all 67 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,623 groups, with nine
expected failures and 585 existing TODOs; no unexpected failures occurred.
The source profile passed 274 source-rule groups and six AI timing groups
without changing timing ceilings. All six new groups (56 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`f7b7e88a93cc10d1f3d133bc4d18246db957257843420bf890a8afdfd892b2f2`.

### Source sound-status Prankster ordering

The pinned `checkpriority` command checks positive-priority Armor Tail, then
branches on the user's actual ability. Its Prankster branch checks Dark typing
and returns before Soundproof. The source scripts for Growl, Sing, Supersonic
and Screech invoke that command before `bounceback`. Those four moves have
base priority zero, so Prankster raises them to +1; Armor Tail still blocks
them. This extends the earlier Roar execution correction to those four moves.

The existing native path blocked Prankster sound moves with Soundproof and
reflected them before applying Dark immunity. A generated five-entry table
now selects the source sound status moves with `checkhit`, `checkpriority`
and `bounceback` in that order, including the already-covered Roar. It is
derived from the pinned move category/type, sound list and effect scripts;
Perish Song and Heal Bell are excluded because their scripts use separate
handlers. The existing source priority-table fixture confirms the four new
moves use default priority zero. Existing fixture checks retain the exact
Prankster/Soundproof branch and failure-before-reflection evidence.

The runtime adapter remains in execution, outside shared AI estimates. Scope
is Normal-type source sound status moves in singles without active gimmicks.
Native Armor Tail and Mold Breaker decisions remain in use. No identifiers,
move priorities, save fields or engine capacities change.

Eight new battle groups cover 130 cases per profile: both sides, ordinary/
Prankster/Mold Breaker users, Dark and non-Dark Soundproof targets, Armor Tail,
Dark immunity before Magic Bounce, the actual reflector ability, Protect and
Substitute, optional Noble Roar, either-side Terastal, doubles and Ion Deluge.
The unchanged parent failed the Soundproof, pre-reflection Dark and Substitute
regression groups. The hidden Fly/Dig reflection gate was inspected and found
already implemented and covered by existing tests; it needed no code change.

This closes these four sound moves' Prankster Dark/Soundproof decisions and
pre-reflection ordering. Other source moves' priority decisions, broader
returned effects, conditional gates, full turn ordering, AI and presentation
remain separate audits. Dynamically retyped moves and optional formats retain
the tested native paths. Mixed Magic Coat interactions with these source
priority gates remain unaudited. CI includes the new source-test prefix.

Validation: both production builds, all 67 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,631 groups, with nine
expected failures and 585 existing TODOs; no unexpected failures occurred.
The source profile passed 282 source-rule groups and six AI timing groups
without changing timing ceilings. All eight new groups (130 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`e37d7b9a443dddb024277d40ec52d280035d657017860d915a03596a728ba420`.

### Source pre-reflection Prankster Dark immunity

Of the pinned source's 31 reflection candidates, 29 invoke `checkpriority`
before `bounceback`. The user's actual Prankster ability triggers Dark immunity,
and the later `failuretext` exits before reflection. Spikes and Toxic Spikes
omit this check. The preceding sound-status suite covered five candidates;
this suite extends the pre-reflection decision to the remaining 24 moves.

The generator derives eligibility and source types from the pinned move rows,
effect mapping and scripts, and checks the failure exit. A source-profile
execution adapter now applies Dark immunity before Magic Bounce for those
moves in singles, with matching source types and no active gimmicks. The new
24-move scope requires the target's actual Magic Bounce ability; optional
Magic Coat alone retains its existing ordering. The previous five sound
adapters keep their behavior. Shared AI estimates, identifiers, priorities,
save layout and Expansion capacities are unchanged.

Nine battle groups cover 184 cases per profile: all 24 moves on both sides
against Dark and non-Dark targets; PP consumption; returned status, stat,
seed and trapping effects; the reflector's actual ability; both source hazard
exceptions; and optional Noble Roar, Magic Coat, doubles, either-side Terastal
and dynamically retyped controls. Existing all-candidate ordinary-user and
Mold Breaker tests remain in the source suite. Two new groups failed against
the unchanged runtime and pass with this correction.

This closes pre-reflection Prankster Dark immunity for the 29 source candidates
within the stated scope. Full reflected-effect parity, other conditional gates,
pre-reflection accuracy RNG, type-immunity ordering, broader priority rules,
AI and presentation remain separate audits. Magic Coat combinations with the
five earlier sound adapters remain unaudited.

Validation: both production builds, all 67 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,640 groups, with nine
expected failures and 585 existing TODOs; no unexpected failures occurred.
The source profile passed 291 source-rule groups and six AI timing groups
without changing timing ceilings. All nine new groups (184 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`12aaf1ef1ee3bc58b4c2f7e463146c083b238ed696975d0594ac89ecc816c843`.

### Source Corrosion powder-immunity exception

The pinned `checkpowder` handler returns early for PoisonPowder or Toxic when
the actual attacker has Corrosion. Of the four source powder moves, only
PoisonPowder takes that branch. It skips the matchup checks for Safety Goggles,
either Grass type and Overcoat. Native Expansion retained those powder
immunities even with Corrosion, so the source profile now skips that blocker
for Poison-type PoisonPowder during execution in singles without active gimmicks.

The adapter uses the actual, suppression-aware attacker ability and leaves
shared AI estimates and the later status handlers unchanged. Magic Coat
returns, doubles, active gimmicks and dynamically retyped moves retain their
tested native behavior. No identifiers, save fields or capacities change.

The original powder list and Safeguard command are now authenticated fixtures.
The new verifier checks the exact Corrosion branch, powder matchup gates,
status-stage continuation and Safeguard exit. Source powder immunity records
a failed matchup but does not itself end the move; an otherwise eligible
Magic Bounce target still reflects it. That native reflection result already
matched, and the new tests retain it. Reflected moves use Magic Bounce's
actual ability, not the original user's Corrosion.

Ten battle groups cover 121 cases per profile: all four powders and all three
powder barriers on both sides, ordinary/Mold Breaker/Corrosion users, PP,
Protect, Safeguard, existing status, misses, both reflection directions,
ability suppression, Magic Coat, doubles, either-side Terastal and Electrify.
The unchanged parent failed the Corrosion bypass and ability-comparison groups;
all ten pass after the correction. CI includes the new verifier and test prefix.

This closes the powder-immunity stage only. Source Corrosion's later status-
immunity and Substitute bypasses, Toxic, Toxic Orb and damaging poison effects
remain separate audits, as do general status rules, the source random stream,
full returned-effect ordering, AI and presentation.

Validation: both production builds, all 68 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,650 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 301 source-rule groups and six AI timing groups
without changing timing ceilings. All ten new groups (121 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`bd344bc31a03d1d6172bdec6741e86a339909c40ba90599fb10b62c2fa19aa97`.

### Source Corrosion Substitute bypass

The pinned source selects only PoisonPowder and Toxic for the direct-user
Corrosion branch in `CanStatusTarget`. That branch jumps past the status-stage
Substitute check. The earlier `checkhit` Substitute gate rejects Swagger and
trapping effects, so it does not stop these two moves. Both can poison the
owner of a Substitute without damaging or removing it. Protect, Safeguard,
misses and existing major status still prevent the tested applications.

Native execution blocked this interaction in two places: its move canceler
and `trynonvolatilestatus` handler. One execution-only eligibility helper now
bypasses both Substitute checks for Poison-type PoisonPowder/Toxic with the
actual, suppression-aware Corrosion user, in singles without active gimmicks.
The shared Substitute/AI helpers and reflection eligibility remain unchanged.
Magic Coat returns, doubles, active gimmicks and dynamically retyped moves
retain their tested native paths. No identifiers, save fields or capacities
change.

The distinction from reflection is deliberate: Corrosion does not bypass
Magic Bounce's separate Substitute gate. A protected Magic Bounce target
therefore receives poison without reflecting. A reflected move uses the
reflector's actual ability and cannot borrow the original user's Corrosion
to reach that user's Substitute. The native ability checks later in status
application remain outside this suite.

The Toxic command is now an authenticated fixture. A new source verifier
checks both effect scripts, the early Substitute gate, the exact Corrosion
branch, existing-status checks, Safeguard exit and separate reflection gate.
Eleven groups cover 98 cases per profile: both moves and sides; ordinary,
Corrosion, Infiltrator and Mold Breaker users; Poison/Steel targets; PP and
unchanged Substitute HP; Protect, Safeguard, existing status and misses;
both reflection directions; suppression; and optional move/format controls.
Three groups failed against the unchanged parent before the correction.
CI includes the new verifier and source-test prefix.

This closes the two moves' Corrosion Substitute bypass within the stated
scope. Corrosion's status-stage ability/item immunity bypasses, Toxic Orb,
damaging poison effects and their healing lifecycle remain separate audits,
as do general status rules, full RNG, AI decisions and presentation.

Validation: both production builds, all 69 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,661 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 312 source-rule groups and six AI timing groups
without changing timing ceilings. All eleven new groups (98 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`2518fd04f160ddf198f581490338232f4637876f32eb52071d80545c7cef428f`.

### Source Corrosion status abilities and healing order

The pinned source's direct-user Corrosion branch for PoisonPowder and Toxic
also skips Immunity, Pastel Veil and Leaf Guard prevention. It applies and
displays poison, then runs post-status healing. Immunity and Pastel Veil cure
that poison before the next battler acts; Leaf Guard does not cure existing
status, so its owner stays poisoned even in sun.

Healing order matters: the source checks held status-healing items before
status-healing abilities. A Pecha or Lum Berry is consumed first, leaving
nothing for Immunity or Pastel Veil to cure. Native Expansion instead rejected
the initial status and, if allowed through, would run the ability cure before
the berry. The source profile now bypasses those three ability-prevention
checks during actual Toxic/PoisonPowder execution and offers the two healing
berry effects before the normal move-end immunity phase.

The adapter shares the earlier Corrosion status eligibility helper: actual,
suppression-aware Corrosion; Poison-type Toxic/PoisonPowder; singles; no active
gimmick; and no optional Magic Coat return. It does not change shared AI/status
estimates, identifiers, save fields or Expansion capacities. Protect,
Safeguard, accuracy and existing major status still gate application. Optional
ability barriers, other status moves and damaging poison effects keep their
native paths. The source defines HELD_PREVENT_POISON but assigns it to no live
item, so no speculative item mapping was introduced.

The new verifier authenticates the prevention branch, sun check, status
application, post-status order, healing ability table and routines, and Pecha/
Lum source item records. Twelve groups cover 198 cases per profile, including
both moves and sides, ordinary and Corrosion users, visible poison then cure,
PP, no residual damage after healing, berry consumption before ability healing,
Substitute, prevention gates, suppression and optional-mechanic controls.
Three groups failed against the unchanged parent. CI runs the new source
verifier and battle prefix.

This closes the scoped status-ability bypass and immediate healing sequence.
Toxic Orb, broader damaging-poison/hazard behavior, general status/Synchronize
rules, full RNG, AI decisions and source presentation remain separate audits.

Validation: both production builds, all 70 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,673 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 324 source-rule groups and six AI timing groups
without changing timing ceilings. All twelve new groups (198 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`d598bdc4ceca3d16b991ba9534465239425aa5bcd7f75228d3d9fc9141e9d845`.

### Source status orbs and Safeguard

The pinned `HandleStatusOrbs` passes mode 2 into `CanStatusTarget`. That mode
explicitly skips Safeguard, Substitute and Mold Breaker checks. It still uses
the living holder's type, actual ability and existing status. Toxic Orb checks
the holder's own Corrosion for the Poison/Steel exception; an opposing
Corrosion user cannot supply it, and Corrosion does not bypass Fire immunity
to Flame Orb.

The port's ordinary status eligibility routine blocked these held items behind
Safeguard. The two orb handlers now use an explicit orb eligibility entry point
which requests the source Safeguard exception in singles without an active
gimmick on either battler. Both entry points share the same private status
checker, and ordinary move/ability/AI queries always retain the normal gate.
All other type, ability, existing-status and item-suppression checks remain.
No identifiers, save fields or Expansion capacities change.

The source runs status orbs after that turn's poison/burn damage and does not
consume the held item. The existing native activation timing and item retention
already match these cases. Tests verify no residual damage on the activation
turn, then damage on the following turn while the orb remains held. Damage
rounding and the complete end-turn sequence remain separate audits.

The verifier authenticates both orb item records, exact activation dispatch,
mode-2 Safeguard/Substitute/Mold Breaker gates, actual-holder Corrosion and
placement after poison/burn damage. Thirteen groups cover 136 cases per
profile: both orbs and sides, Safeguard controls, type and ability protections,
Corrosion ownership and suppression, existing status, Protect/Substitute,
item retention, first residual timing, doubles, either active Terastal,
optional item suppression and ordinary status-move controls. Five groups
failed against the unchanged parent. CI includes the new verifier and prefix.

This closes the scoped activation gates, item retention and first residual
turn. Complete item definitions/art, broader orb/status/Synchronize behavior,
end-turn ordering, damage rounding and presentation remain separate audits.
Doubles, active gimmicks and optional mechanics retain their native paths.

Validation: both production builds, all 71 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,686 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 337 source-rule groups and six AI timing groups
without changing timing ceilings. All thirteen new groups (136 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`fea02657406b2e896f22378f364c5e59debff897ab273a1584ced8728b9eb30b`.

### Source damaging poison and Corrosion

The pinned source uses `EFFECT_POISON_HIT` for Poison Sting, Gunk Shot,
Poison Jab and Sludge Bomb. Their scripts apply damage, roll the secondary
chance and call `CanPoisonTarget` in direct-user mode. The Corrosion shortcut
accepts only `EFFECT_POISON` and `EFFECT_TOXIC`, so damaging poison moves still
check Poison/Steel immunity and the ordinary status protections.

Expansion allowed Corrosion to bypass those type checks for damaging moves.
The source profile now uses an authenticated, generated four-move membership
table in the additional-effect handler. During eligible poison effects, the
ordinary status query receives no Corrosion exception. The actual attacker
ability and shared AI/status estimates remain unchanged. Toxic and PoisonPowder
keep their already audited Corrosion behavior.

The adapter is limited to these four moves with Poison battle type in singles
without an active gimmick on either battler. Optional damaging poison moves,
dynamically retyped moves, doubles and active gimmicks retain native behavior.
No identifiers, save fields or Expansion capacities change.

Eleven groups cover 174 cases per profile: all four moves and both sides,
ordinary and Corrosion users, damage and PP, susceptible and Poison/Steel
victims, secondary-effect success/failure, Immunity, Pastel Veil, Leaf Guard
with and without sun, Protect, Safeguard, Substitute, existing status, misses,
ability suppression, poison-status controls and optional-mechanic boundaries.
The Corrosion/Poison-type group fails against the unchanged parent. The new
source verifier and battle prefix are wired into CI.

This closes the scoped damaging-poison Corrosion/type distinction and selected
protection gates. The source's 30% secondary records are authenticated; the
battle tests force both outcomes and do not certify the full source RNG.
General status/hazard behavior, damage rounding, complete post-hit ordering,
AI decisions and source presentation remain separate audits.

Validation: both production builds, all 72 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,697 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 348 source-rule groups and six AI timing groups
without changing timing ceilings. All eleven new groups (174 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`fea2f96d56b51c6fca90cb6da69c04b469c510a86322b630603b58c5ec503089`.

### Source Heavy Boots and Toxic Spikes absorption

The pinned hazard entry routine checks airborne state, then the effective
held item, before dispatching either Spikes or Toxic Spikes. Heavy Boots
return before the Poison-type absorption branch. A grounded Poison-type
holder therefore leaves Toxic Spikes in place, including both layers. The
same gate applies to ordinary and forced entry.

Expansion absorbed Toxic Spikes before consulting Heavy-Duty Boots. The
source profile now checks effective boots before that absorption branch in
the switch-in execution path. It preserves the item, skips absorption and
advances the existing hazard counter normally. Shared hazard/AI queries,
identifiers, save fields and Expansion capacities remain unchanged. The
adapter is limited to singles without an active gimmick on either battler.

The new verifier authenticates the Heavy Boots held effect, common ordinary/
forced entry path, ordering before both hazard handlers and grounded Poison
absorption. An additional fixture from the same source pin authenticates the
two-layer Toxic Spikes cap. The source item maps to the existing target
`ITEM_HEAVY_DUTY_BOOTS` held effect; full source name, price, description, art
and inventory migration remain separate work.

Eleven battle groups cover 108 cases per profile: both sides and layers,
boots and no-item controls, later susceptible entrants, preserved layer counts,
stacked Spikes/Toxic Spikes in either order, ordinary and Steel-type targets,
Flying and Levitate, effective-item suppression, Knock Off and reentry,
Roar/Whirlwind, doubles and either active Terastal. Six groups failed against
the unchanged parent. CI includes the new source verifier and battle prefix.

This closes the scoped boots/absorption ordering gap. Full source hazard
grounding, forced-switch Mold Breaker interactions, status immunity, damage
rounding, entry-item ordering, AI decisions and presentation remain separate
audits. Doubles and active gimmicks retain native absorption; optional item
suppression/removal continues through the existing engine paths.

Validation: both production builds, all 73 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,708 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 359 source-rule groups and six AI timing groups
without changing timing ceilings. All eleven new groups (108 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`060f80e5d4f806b68a0ac4de6a3ad12bf9d1c869fc8d348c405266c5afe7593d`.

### Source Synchronize and Substitute after direct status moves

The pinned `SynchronizeAbility` switches perspective to the actual holder,
then returns poison, bad poison, paralysis or burn through the ordinary status
commands. Those commands use `StatusTargetVerbose` mode zero, including
`CheckSubstituteOpp`. The original attacker's Substitute therefore blocks the
returned status. The reflector has Synchronize; it does not inherit the
original attacker's Infiltrator or Corrosion. Ability processing also skips
move-based sound exceptions in the source Substitute check.

Expansion's Synchronize eligibility query did not check Substitute. The source
profile now adds this gate at actual Synchronize activation for the six direct
source status moves: PoisonPowder, Stun Spore, Thunder Wave, Toxic, Glare and
Will-O-Wisp. A generated table authenticates their identities and source types.
The adapter requires their original battle type, singles, no active gimmick,
and no optional Magic Coat return. It uses the existing failed-activation
popup while keeping the substitute intact and preventing status application.
Shared status/AI queries, identifiers, save fields and capacities are unchanged.

Synchronize is checked before the holder's healing berry in the source. The
existing native sequence already matches the tested cases: the holder can
heal after the return attempt, while an original attacker protected by
Substitute keeps its own Lum Berry. Ordinary returns without Substitute still
apply, including bad poison from Toxic.

Eleven groups cover 178 cases per profile: all six moves and both sides,
with/without Substitute, PP and substitute HP, actual reflector ability,
original Infiltrator/Corrosion/Mold Breaker, substitutes on both sides,
both berry owners, ability suppression, doubles, either active Terastal,
retyped moves and out-of-scope status/damaging effects. Six groups failed
against the unchanged parent. CI includes the source verifier and battle prefix.

This closes the scoped Substitute return gate for direct source status moves.
Synchronize after damaging effects, contact abilities and other status sources,
full ordering, failure text, source animations, RNG and AI decisions remain
separate audits. Optional moves, retyped moves, Magic Coat returns, doubles and
active gimmicks retain native paths.

Validation: both production builds, all 74 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,719 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 370 source-rule groups and six AI timing groups
without changing timing ceilings. All eleven new groups (178 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`4d0e075c94e2e39f544b021ac6305004310b48bb20568294602535d7edce18f3`.

### Source Synchronize and Substitute after damaging moves

The pinned secondary burn, poison and paralysis commands apply their status
through `StatusTarget` and `PostStatusWithSynchronize`. The return therefore
reuses the same direct-status Substitute check as the previous suite. A source
move-script audit identifies 21 damaging moves in this path; Tri Attack has
both burn and paralysis outcomes, while freeze does not trigger Synchronize.
The new authenticated Tri Attack fixture pins its three-way dispatch.

The source profile extends the existing activation gate with generated move,
original type and status membership. A Substitute protecting the original
attacker now blocks the return while leaving Synchronize's activation visible.
The actual reflector ability governs the return, so the original attacker's
Infiltrator, Corrosion or Mold Breaker cannot bypass its own Substitute.
The holder's healing berry still resolves after the return attempt; a protected
attacker retains its own berry.

The activation helper now receives the existing status-trigger context.
Poison Touch during the same source move remains a separate ability effect,
even for Poison Jab where both sources produce poison. Shared eligibility/AI
queries, save fields, identifiers and optional capacities are unchanged.
The adapter keeps its singles, original battle type and no-active-gimmick gates.

Twelve groups cover 234 cases per profile: every source move, both sides and
Substitute/no-Substitute controls, both reflectable Tri Attack outcomes and
freeze, original attacker abilities, outgoing Substitute/Infiltrator, berry
ownership, suppression, failed secondary rolls, misses, Protect, doubles,
either active Terastal, dynamic retyping and Poison Touch. The all-move group
failed on the unchanged runtime before the adapter was added. The previous
direct-status suite now uses three non-source damaging moves for its optional
move boundary. CI includes the new source verifier and battle prefix.

This closes the scoped Substitute return gate for source damaging status
moves. Full Synchronize behavior for contact abilities and other status sources,
secondary RNG, damage/recoil and status ordering, failure text, source animation
and AI remain separate audits. Optional moves, retyping, Magic Coat, doubles
and active gimmicks retain their existing paths.

An adjacent freeze gap surfaced during validation: applied freeze initializes
`freezeTurns` to two, while the action check thaws at two, even when the random
thaw roll fails. The freeze boundary test lets the holder act first to isolate
Synchronize. Source freeze duration/thaw handling needs its own correction and
regression suite; this change does not claim to resolve it.

Validation: both production builds, all 75 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,731 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 382 source-rule groups and six AI timing groups
without changing timing ceilings. All twelve new groups (234 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`912dd2b46b1a19ab8625850ddcdb44a376d1ed14cace240e9e881c7c2e979f11`.

### Source natural freeze and thaw duration

The pinned frozen-action block checks Sacred Fire, Scald and Flare Blitz for
self-thaw, then compares one `BattleRandom` byte against `1 + (20 percent)`.
The source `percent` macro expands to integer multiplication by 255 divided by
100, so rolls 0 through 51 thaw and 52 through 255 do not: 52/256, rather than
a generic 20% or 25% preset. Failed checks prevent the action. There is no
freeze duration counter or forced-thaw limit in this complete source block.

The inherited engine initializes newly applied `freezeTurns` to two and also
uses two as its forced-thaw limit. A freshly frozen battler therefore thawed
on its next attempted action even when its random thaw roll failed. In the
source profile's ordinary singles scope, the natural action gate now uses
the authenticated byte threshold and ignores the native duration counter.
It neither advances that counter nor lets existing counter contents force a
thaw. Existing status clearing and party updates still run on a successful
thaw. No new status-origin metadata, save fields or identifiers are introduced.

The scope checks both actual opposing battlers, including when the frozen
battler chooses a self-targeted move. Doubles and either active gimmick keep
native natural-thaw behavior. This is a status rule independent of the move
that caused freezing: optional freezing moves in ordinary source-profile
singles use the same natural check. Their other effects remain unaudited.
Basic source self-thaw moves, optional Flame Wheel and berry cures retain
their existing paths.

Eleven battle groups cover 128 deterministic cases and two probability cases.
They include Ice Punch, Ice Beam, Blizzard and Tri Attack on both sides,
fresh freeze before and after the holder acts, PP preservation, successful
and failed rolls, five successive blocked actions, byte-boundary checks under
two generation presets, switching, Lum/Aspear cures, refreezing after a consumed
berry, self-thaw moves, doubles, either Terastal and optional freezing attacks.
The source probability cases enumerate all 256 byte values on each side.
Seven groups failed on the unchanged runtime; the four boundary/control
groups passed. CI includes the new authenticated verifier and battle prefix.

This resolves the natural-thaw portion of the previously recorded freeze gap.
The source RNG stream and full action-cancellation order are not ported here.
In particular, self-thaw versus confusion and other blockers, freeze versus
flinch/recharge/disobedience, incoming thaw attacks, freeze eligibility,
optional ability/item interactions and source presentation remain separate
audits. Native-profile battles retain their existing implementation.

Validation: both production builds, all 76 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,742 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 393 source-rule groups and six AI timing groups
without changing timing ceilings. All eleven new groups passed with
deprecated/unused warning errors enabled:
128 deterministic cases and two probability cases. The source probability
checks exercised all 256 byte values on each side.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`f18792c635a0887cd592bbc9b10e0f3204822bb49a77ac40fc2278da6324c384`.

### Source self-thaw before confusion, infatuation and Disable

The pinned frozen-action block recognizes Sacred Fire, Scald and Flare Blitz
by move identity. It calls `DefrostUser` before the source checks confusion,
infatuation and Disable. Thus a later blocker can prevent an attack, but the
battler remains thawed and keeps the move's PP. Recharge and effective flinch
occur earlier and prevent the self-thaw stage. The source move-identity check
has no battle-type restriction and does not use the natural-thaw random roll.

The engine previously deferred self-thaw until after these action blockers.
For the three authenticated source moves, ordinary source-profile singles now
clear freeze immediately before the Disable canceler, after flinch. The thaw
script uses the existing generic thaw message and status/party update. Execution
then resumes at the same canceler, so Disable still blocks its selected move.
Cleared freeze also prevents a second thaw at the original later stage.
No canceler IDs, save fields, move capacities or shared AI queries change.

The shared freeze scope checks both actual opposing battlers. Doubles and
either active gimmick keep native ordering. Optional self-thaw moves and
Frostbite also retain their existing paths. Normalize does not remove the
source move-identity exemption. Ordinary Fire and Water attacks receive no
new thaw exemption.

Twelve battle groups cover 128 cases per profile: all three moves and both
sides, successful and self-hitting confusion, acting and blocked infatuation,
Disable applied after legal move selection, PP, thaw/volatile animation order,
flinch, Inner Focus, Steadfast, combined flinch/confusion, optional thaw moves,
doubles, either Terastal, Normalize, non-thawing attacks, Frostbite and party
status persistence after switching. Five groups failed on the unchanged runtime;
seven control groups passed. CI includes the new source verifier and prefix.

This closes the self-thaw relationship to Disable, confusion and infatuation.
It does not reorder those blockers relative to each other or port the entire
source action sequence. Obedience, PP validation, Truant and other earlier
native cancelers, natural freeze versus flinch, source confusion probability
and damage, incoming thaw attacks, freeze eligibility, optional combinations
and original presentation remain separate audits.

Validation: both production builds, all 77 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,754 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 405 source-rule groups and six AI timing groups
without changing timing ceilings. All twelve new groups (128 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`ad6559ba11ecd5dfb6fe10298bb9e85a9848dc0cba5afdc3df4c236e21884945`.

### Source move-effect flinch eligibility

Pinned source: Polished Crystal v3.2.3 at
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`, default release variant.
`build_flinch_hit.py` authenticates all thirteen default-source FlinchHit/Stomp
identities, their effect-script mappings and the complete `flinchtarget` gate.
After damage and the secondary-effect roll, this gate rejects Substitute,
sleep and freeze before checking turn order and effect failure. The status is
checked when the effect executes, before the target's own wake/thaw check.

The GBA execution adapter now rejects the mapped move-effect flinch against
sleeping or frozen targets in source-profile singles without either active
gimmick. Consequently a natural thaw, Sacred Fire/Scald/Flare Blitz self-thaw,
waking on the current action or Sleep Talk can proceed without a move-effect
flinch. A rejected flinch does not activate Steadfast. The adapter does not
change status timers, cancellation order, move/save IDs or table capacities.

This distinction matters for the preceding self-thaw suite: its two flinch
controls used Bite against an already frozen target, an inherited native
eligibility assumption. They now use Tackle with King's Rock to test an actual
source-eligible flinch. The authenticated item/Stench post-hit path calls
`FlinchTarget` directly and bypasses the move-effect sleep/freeze gate; the new
adapter does not impose that gate on it. Natural freeze versus effective
item/Stench flinch and sleep versus effective flinch remain separate ordering
gaps. No natural-freeze cancellation reorder is included here.

Twelve new battle groups cover 308 cases per profile: every mapped move on both
sides, successful/failed natural thaw, all three source self-thaw moves, waking
on the current action, Sleep Talk while still asleep, healthy targets, Inner
Focus, Shield Dust, Steadfast, other nonvolatile statuses, a subsequent healthy
turn, optional Fake Out, doubles, either Terastal, King's Rock, Razor Fang and
Stench. Five groups failed before the runtime change; seven control groups
passed. CI includes the source verifier and new battle prefix. The existing
self-thaw suite retains twelve groups and 128 cases with corrected flinch
setup.

This closes sleep/freeze eligibility for the thirteen source move effects.
It does not certify complete flinch eligibility, secondary-effect probability,
recharge clearing, Mold Breaker/ability suppression, item/Stench behavior,
AI, original presentation or the full source action sequence. Optional moves,
other statuses, doubles and either active gimmick keep their existing paths.

Validation: both production builds, all 78 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,766 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 417 source-rule groups and six AI timing groups
without changing timing ceilings. All twelve new groups (308 cases per profile)
passed with deprecated/unused warning errors enabled. An initial native run
reached its 20-minute local outer limit after 5,535 passes with no reported
test failures; the complete rerun used eight workers and a 40-minute outer
limit. The battle tests and AI frame ceilings were unchanged.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`727bc7fffabf6c54967aa0271c8b70a3a2afe6a42e5d0d7ff5508b224d052019`.

### Source effective flinch before frozen actions

Pinned source: Polished Crystal v3.2.3 at
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`, default release variant.
`build_frozen_flinch.py` authenticates the flinch/freeze ordering, the direct
item/Stench flinch path, the true-user ability query and Steadfast's Speed
selection. Effective flinch calls `CantMove` and `EndTurn` before the source
reaches either natural thaw or its three self-thaw moves. Thus the frozen
battler retains status and PP, while active Steadfast still raises Speed.

The source-profile frozen-battler branch now invokes the existing flinch
canceler before the sleep/freeze gate. This prevents both successful and failed
natural-thaw outcomes from replacing the source flinch response, and prevents
flinched attempts from reaching the freeze timer or random roll. The existing
flinch script handles cancellation and Steadfast once; a subsequent non-flinched
attempt still checks its own thaw roll or self-thaw move.

The source also rechecks `GetTrueUserAbility` when the target acts. This query
accounts for Neutralizing Gas but does not apply the previous attacker's Mold
Breaker bypass. The adapter uses the acting battler's active ability, clearing
a pending flinch if Inner Focus protects it. Clearing the flag also prevents
the later native flinch stage from blocking a naturally thawed or self-thawing
battler. Neutralizing Gas can still suppress Inner Focus and Steadfast.

Fourteen new battle groups cover 172 cases per profile: King's Rock, Razor Fang
and Stench on both sides; both natural-thaw outcomes; failed flinch rolls;
Steadfast and repeated flinches; the next non-flinched attempt; Inner Focus with
and without Mold Breaker; all three source self-thaw moves; Neutralizing Gas;
Shield Dust; confusion/infatuation; party status across switching; optional
Fake Out; doubles; either Terastal with a self-targeting move; and sleeping
target controls. Nine groups failed before the runtime change; five controls
passed. CI includes the new source verifier and battle prefix.

This closes effective-flinch precedence for frozen battlers in ordinary
source-profile singles without either active gimmick. Any effective optional
flinch producer in that scope inherits the frozen-status rule, while its own
move effect remains outside this parity claim. Doubles, either active gimmick
and sleeping targets keep their existing ordering. Healthy-battler action
ordering, recharge clearing, earlier native cancelers, full item/Stench
eligibility and probabilities, other suppression combinations, incoming thaw,
source RNG stream, AI and presentation remain separate audits. Stable move,
item, species and save identifiers and the engine's capacities are preserved.

Validation: both production builds, all 79 source checks and all 12 ARM
compiler probes passed. The final full native suite passed 5,780 groups, with
nine expected failures and 585 existing TODOs; no unexpected failures occurred.
The final source profile passed 431 source-rule groups and six AI timing groups
without changing timing ceilings. All fourteen new groups (172 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`4bf349bdf43f9ca9fa6644023ee148e22336b09107b0141509420d7500cf0410`.

### Source effective flinch before sleeping actions

Pinned source: Polished Crystal v3.2.3 at
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`, default release variant.
`build_sleeping_flinch.py` authenticates the complete source sleep-action block
and its position after effective flinch. It also verifies the preceding suite's
flinch block, active ability query and separate item/Stench path. Effective
flinch ends the action before either ordinary or Early Bird sleep decrement,
waking or Sleep Talk execution. Sleep status and move PP remain unchanged;
active Steadfast still raises Speed even when sleep would prevent acting.

The existing early-flinch adapter now handles sleeping as well as frozen
battlers in source-profile singles without either active gimmick. It rechecks
the acting battler's active Inner Focus after suppression, without the previous
attacker's Mold Breaker bypass. Inner Focus discards the pending flag and lets
ordinary sleep progression run; Neutralizing Gas can still suppress it or
Steadfast. A subsequent non-flinched attempt resumes the sleep check, while
repeated flinches preserve the timer. No saved fields, identifiers, capacities
or non-flinched sleep processing change.

Thirteen new battle groups cover 116 cases per profile: both sides, all three
item/Stench producers, waking and non-waking counters, Steadfast, Early Bird,
Sleep Talk and called-move PP, repeated flinches, the next non-flinched attempt,
failed flinch rolls, Inner Focus with and without Mold Breaker, Neutralizing
Gas, Shield Dust, optional Fake Out, doubles, either Terastal with a self-targeted
move, and party status after switching. Eight groups failed on the unchanged
runtime; five controls passed. The preceding frozen-flinch and move-effect
flinch suites' item/Stench and optional Fake Out sleep controls now expect the
newly imported ordering.
CI includes the authenticated source verifier and the new battle prefix.

This closes effective-flinch precedence for sleeping battlers in the stated
scope. It supersedes the preceding suite's recorded sleep-order gap. Sleep
application and duration, Rest, sleep clause, complete Sleep Talk selection,
full item/Stench eligibility and probability, healthy-battler ordering, recharge
clearing, earlier native cancelers, source RNG stream, AI and presentation
remain separate audits. Optional flinch producers inherit this general status
rule without certifying their own effects. Native-profile battles, doubles and
either active gimmick retain their existing order.

Validation: both production builds, all 80 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,793 groups, with nine
expected failures and 585 existing TODOs; no unexpected failures occurred.
The source profile passed 444 source-rule groups and six AI timing groups
without changing timing ceilings. All thirteen new groups (116 cases per
profile) passed with deprecated/unused warning errors enabled. A final native
focused run also passed the strengthened Sleep Talk animation assertions.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`5da09c4390999936ba792b142a4ff6151aa651032b59bc5042b07b1110814b8a`.

### Source action-time Inner Focus recheck

Pinned source: Polished Crystal v3.2.3 at
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`, default release variant.
`build_flinch_focus.py` authenticates the source flinch block and true-user
ability query through the existing source verifiers. The block clears the
pending flag and checks active Inner Focus before `CantMove`, without any
nonvolatile-status prerequisite. The previous attacker's Mold Breaker does
not bypass this acting-battler check; Neutralizing Gas can still suppress it.

The flinch canceler now performs that recheck for any acting battler in ordinary
source-profile singles without either active gimmick. Protected flinch is
cleared before `CancelMultiTurnMoves`, so a charged move is not cancelled by
the rejected flinch. Later action blockers still apply. The earlier sleep/freeze
dispatch delegates to the same handler and continues its existing status checks
when Inner Focus rejects the flinch. Unprotected flinches retain cancellation
and Steadfast. No save fields, IDs, capacities or probabilities change.

Fifteen battle groups cover 94 cases per profile: all thirteen source flinch
moves on both sides, King's Rock and Razor Fang, successful/failed effect rolls,
ordinary Inner Focus protection, Steadfast, Neutralizing Gas and protection
after it switches out, burn/poison/paralysis, confusion/infatuation, charged
Solar Beam, the following turn, optional Fake Out, doubles and either Terastal
with a self-targeted move. Optional Gastro Acid and Ability Shield retain their
existing engine behavior as regression controls. Nine groups failed before the
runtime change; six controls passed. CI runs the authenticated source verifier
and the new battle prefix.

This completes the active Inner Focus recheck beyond the previously adapted
sleeping/frozen cases. It does not move healthy-battler flinch ahead of earlier
native cancelers, change flinch application/eligibility or recharge clearing,
port probabilities or the RNG stream, or certify full action order, AI or
presentation. Optional flinch producers inherit this general action check;
their own effects and optional item/ability parity remain separate audits.
Native-profile battles, doubles and either active gimmick keep native behavior.

Validation: both production builds, all 81 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,808 groups, with nine
expected failures and 585 existing TODOs; no unexpected failures occurred.
The source profile passed 459 source-rule groups and six AI timing groups
without changing timing ceilings. All fifteen new groups (94 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`0063daf63557f4b677b55af5ce4c7d14ad84695255f6a5c0792358c42587f048`.

### Source move-effect flinch clears recharge

Pinned source: Polished Crystal v3.2.3 at
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`, default release variant.
`build_flinch_recharge.py` authenticates all thirteen FlinchHit/Stomp mappings
and gates, `FlinchTarget`, `EndRechargeOpp`, the secondary-effect checks,
Hyper Beam/Giga Impact recharge scripts, both sides' locked move selection,
and the existing action-time Inner Focus rule.

For the thirteen mapped moves in ordinary source-profile singles without
either active gimmick, an eligible flinch now clears pending recharge before
the target's action check. It sets the pending flinch even if Inner Focus is
active: the source checks that ability only when the target acts. Unprotected
targets flinch instead of displaying recharge, and Steadfast activates. Active
Inner Focus permits the already selected move to proceed through later checks;
a repeated Hyper Beam or Giga Impact consumes PP and starts recharge again.
The engine's selected move slot, action and PP handlers are reused. No IDs,
save fields, capacities or probabilities change.

Fourteen battle groups cover 176 cases per profile: all thirteen moves against
both source recharge moves on both sides, Inner Focus, Mold Breaker, all four
move slots, Steadfast, Neutralizing Gas, failed secondary rolls and misses,
Shield Dust/Covert Cloak/Sheer Force, intact and broken Substitute, sleep/freeze,
targets that already acted, and subsequent actions. Doubles and either Terastal
are native controls. Item/Stench and optional Dragon Rush controls explicitly
retain their separate paths. Six groups fail with the parent runtime; eight
controls pass. CI includes the source verifier and battle prefix.

This closes move-effect recharge clearing for the mapped source moves. The
separate direct item/Stench path, including after-action behavior, remains open.
General recharge application, fainted targets, broader flinch eligibility,
probabilities/RNG stream, full cancellation order, AI and original presentation
remain separate audits. Optional recharge producers inherit this pending-state
adapter without certification of their effects. Optional flinch producers,
native-profile battles, doubles and either active gimmick retain native behavior.

Validation: both production builds, all 82 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,822 groups, with nine
expected failures and 585 existing TODOs; no unexpected failures occurred.
The source profile passed 473 source-rule groups and six AI timing groups
without changing timing ceilings. All fourteen new groups (176 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`0bd7cb6aaaa681a21cc1869f3d87376118f34281983500867e70c567029b4590`.

### Source item and Stench flinch clears recharge

Pinned source: Polished Crystal v3.2.3 at
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`, default release variant.
`build_proc_recharge.py` authenticates the held-item/Stench selection, complete
`.flinch_up` helper, both flinch-item attributes and end-turn flag clearing,
with the prior recharge and active Inner Focus verifiers as dependencies.
The direct helper calls `FlinchTarget` without the move-effect sleep/freeze or
acted-turn gates. Active Inner Focus is checked later when the target acts.

Successful existing King's Rock, Razor Fang and Stench procs now clear pending
recharge in ordinary source-profile singles without either active gimmick.
An explicit transient origin flag marks only those two producer call sites;
optional Fling and intrinsic move effects retain their separate paths. The
adapter runs after inherited effect eligibility gates, sets flinch and clears
recharge even if the target already acted. Pending actions retain the existing
Inner Focus, Steadfast, sleep/freeze, move-slot and PP behavior. After an already
completed action, the target can choose again next turn without a stale flinch.
No save fields, stable IDs, capacities or probabilities change.

Sixteen new groups cover 272 cases per profile: both items and Stench, both
source recharge moves on both sides, before/after-action timing, Inner Focus,
Steadfast, Mold Breaker, Neutralizing Gas, all four move slots, frozen/asleep
targets, missed hits and failed rolls, no-damage moves, all thirteen intrinsic
source flinch moves, Substitute, Shield Dust, Covert Cloak, Sheer Force,
optional Fling, doubles and either Terastal. Eight groups fail with the parent
runtime and eight controls pass. The previous move-effect suite's item/Stench
control is updated to assert this source adapter. CI runs the new verifier
and battle prefix.

This supersedes the pending item/Stench recharge-clearing gap in the previous
suite for successful inherited procs. It does not certify full proc eligibility
or chance/RNG behavior. Covert Cloak, broken Substitute, Sheer Force, attacker
fainting to Rocky Helmet, multi-hit attacks and optional interactions still
need their own source audits. General recharge application, full cancellation
order, AI and original presentation remain open. Native-profile battles,
doubles and either active gimmick retain native behavior. Optional recharge
and damage moves inherit the adapter without certification of their effects.

Validation: both production builds, all 83 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,838 groups, with nine
expected failures and 585 existing TODOs; no unexpected failures occurred.
The source profile passed 489 source-rule groups and six AI timing groups
without changing timing ceilings. All sixteen new groups (272 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`4e7d7599376605d29833c6c20828beebfaddc05fcea3b939dbc198eb9599959d`.

### Source flinch proc blockers: Covert Cloak and Sheer Force

Pinned source: Polished Crystal v3.2.3 at
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`, default release variant.
`build_proc_blockers.py` authenticates the complete direct flinch helper via
the previous verifiers, its post-hit entry gates, the separate end-move Sheer
Force check, Covert Cloak's source attribute and the Thunderbolt/Ice Beam/
Flamethrower scripts. Source `effectchance` rejects Covert Cloak and Sheer
Force; the later direct held-item/Stench flinch helper only checks Shield Dust
after Mold Breaker, fainted targets and intrinsic flinch-command exclusion.

The explicit held-item/Stench origin marker now selects those source blocker
rules in ordinary source-profile singles without either active gimmick.
Covert Cloak and Sheer Force no longer reject these direct flinch procs.
Shield Dust still blocks them and is recorded through the existing handler;
Mold Breaker can bypass it. Active Inner Focus remains an action-time recheck.
The same source scope helper is reused for the prior recharge adapter, so the
newly eligible procs also clear recharge before or after the target acts.
Intrinsic move effects and optional Fling retain their own checks. No IDs,
save fields, capacities, probabilities or move damage calculations change.

Fourteen new groups cover 242 cases per profile: both flinch items and Stench,
Covert Cloak, Sheer Force with three intrinsic-status moves and a no-item
control, Shield Dust, Mold Breaker, Inner Focus, Steadfast, both source recharge
moves, both turn orders, failed rolls/misses, all thirteen intrinsic source
flinch moves, other secondary effects, intact/broken Substitute, optional Fling,
doubles and either Terastal. Six groups fail against the parent runtime and
eight controls pass. The previous proc-recharge blocker control now asserts
these source rules. CI includes the new verifier and battle prefix.

This supersedes the Covert Cloak and Sheer Force proc-blocker gaps recorded in
the previous suite. Full proc eligibility is still not certified: broken
Substitute, attacker fainting to Rocky Helmet, multi-hit attacks and other
item/ability combinations remain separate work. Chance/RNG behavior, general
recharge application, complete action order, AI and original presentation
remain open. Native-profile battles, doubles and either active gimmick retain
native behavior. Optional damage/recharge moves inherit the scoped adapter
without certification of their own effects.

Validation: both production builds, all 84 source checks and all 12 ARM
compiler probes passed. The full native suite passed 5,852 groups, with nine
expected failures and 585 existing TODOs; no unexpected failures occurred.
The source profile passed 503 source-rule groups and six AI timing groups
without changing timing ceilings. All fourteen new groups (242 cases per profile)
passed with deprecated/unused warning errors enabled.

The production-linked audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching compatibility mismatches;
its 109 known gaps have no new or changed entries. The same final Johto ROM
passed all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`bcd844ea7b977bb57facbd1ce58aca6e4e4ecaafab2a9837a6716dfaacbac016`.

## Consolidated attack behavior suite

The [attack suite](tools/polished_port/ATTACK_SUITE.md) inventories all 255 source
moves, 133 effects and 129 script commands. Twelve new battle groups execute
1,680 cases per profile: all-move dispatch/PP; 124 direct attacks into ordinary
targets, Protect and Substitute; 21 source stat vectors and saturation; recovery,
recoil and draining arithmetic; and ability/format/gimmick controls. CI now runs
all Polished groups together, with exact executed-group accounting and retained
logs. This includes earlier groups absent from the old prefix list.

The broader matrix exposed and corrects odd-HP Recover/Roost rounding, exact
third-damage recoil for Double-Edge/Flare Blitz, source quarter-damage Brave Bird
recoil, and Big Root's position in drain arithmetic. These source changes apply
to mapped moves in ordinary singles without either active gimmick. Native and
optional formats keep their prior rules. Parent-runtime tests reproduced the
three arithmetic-group failures before the fixes.

This does not certify all attack behavior: dispatch and scoped semantic tests
are distinguished in the generated catalog. Complete source damage/RNG rules,
effect branches, cross-mechanic interactions, ordering and presentation/AI remain
open. The strict-completeness gate deliberately fails for that unfinished work.

Validation: both production builds, all 86 source checks and all 12 ARM
compiler probes passed. The native suite passed 5,864 groups, with nine existing
expected failures and 585 existing TODOs; no unexpected failures occurred.
The consolidated source run passed all 642 source groups (541 battle groups and
101 unit/data groups), plus six AI timing groups without relaxing their limits.
This includes 127 pre-existing groups absent from the old source command list
and the twelve new groups (1,680 cases per profile). The catalog now includes
both TEST and battle-test declarations; an initial accounting rejection for
omitted unit tests was corrected and the entire source command rerun successfully.

The production audit retains zero audited move-data differences, 255 matching
reflection flags and zero teaching compatibility mismatches. Its 109 known
machine/lesson gaps have no new or changed entries. The final Johto ROM passed
all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`32cbc0ad9f9ac928103d98adeedca2c7876892f2a164552d3149440bbb5f8476`.

## Multi-hit selection and action-loop parity

The source-derived `multihit.json` and generated runtime table cover all seven
source multi-hit attacks: Double Slap, Double Kick, Pin Missile, Rock Blast,
Icicle Spear, Fury Strikes and Bonemerang. Both source effects use the same
MultiHit script. Double Kick and Bonemerang always select two strikes. Active
Skill Link selects five for the other five moves; otherwise Loaded Dice selects
four/five equally; otherwise six equiprobable source slots produce
`2, 3, 4, 5, 2, 3` (one-third each for two/three, one-sixth each for four/five).
Previously only Fury Strikes used that distribution in the port.

The source loop returns to the critical/damage commands, without checking sleep
again. Effect Spore sleep therefore permits remaining strikes in the current
attack; the next action observes sleep normally. The mapped source singles
adapter now follows this boundary. Sleep/flinch before the attack still cancel
it. Source selection and sleep-loop changes are restricted to these seven moves
in ordinary singles without either active gimmick; native builds, optional moves,
doubles and active gimmicks retain their existing rules.

Thirty new battle groups exercise 530 parameter combinations per profile, plus
repeated probability trials. They cover every raw source slot under both native
generation presets, both sides, Skill Link/Loaded Dice priority and suppression,
fixed two-strike attacks, initial sleep/flinch/miss/Protect, once-per-action PP
and Pressure, a single accuracy check, target/attacker fainting, intact/broken
Substitute damage, contact sleep/paralysis/burn, Cursed Body, powder immunity,
per-hit Weak Armor damage changes, critical/ordinary sequences and Metronome
caller PP. Native Metronome excludes custom Fury Strikes, so its control uses
Fury Swipes; the source profile calls the actual mapped Fury Strikes identity.
Parent-runtime checks reproduced both changed behaviors before the fixes.

This closes the audited selection and sleep-loop gaps, not all multi-hit
interactions. Effect Spore probabilities/duration and complete contact ability
eligibility/order, broken-Substitute ability/proc eligibility, Rocky Helmet
faint/proc ordering, full damage/critical formulas and RNG stream, deferred
switching, AI estimates and original presentation remain open. The tests force
contact status outcomes to isolate loop behavior. Optional contact freeze and
other native-only mechanics retain their existing rules. The attack catalog
keeps both effect families incomplete until their remaining obligations pass.

Validation: both production builds, all 87 source checks and all 12 ARM
compiler probes passed. The native suite passed 5,894 groups, with nine existing
expected failures and 585 existing TODOs; no unexpected failures occurred.
The consolidated source run passed all 672 source groups (571 battle groups and
101 unit/data groups), plus six AI timing groups without relaxing their limits.
All 30 new multi-hit groups passed in both profiles.

The production audit retains zero audited move-data differences, 255 matching
reflection flags and zero teaching compatibility mismatches. Its 109 known
machine/lesson gaps have no new or changed entries. The final Johto ROM passed
all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`0702941f337224805f238c76f4e2e88c5c3c64e6ffadb0086c39248010f8508b`.

## Contact-status selection, eligibility and order

The pinned contact classifier now supplies a scoped table for all 255 source
move identities. It uses source categories, the 21 abnormal-contact exceptions,
and Struggle's explicit contact rule. The adapter applies only to Effect Spore,
Poison Point, Static, Flame Body and Poison Touch during mapped source moves in
ordinary singles without either active gimmick. Other contact consumers keep
their existing paths; this is not a general contact-engine certification.

Effect Spore chooses a random byte before a separate three-in-ten activation
roll. The source percent macro uses 255, giving these exact intervals:

| Outcome | Byte interval | Eligible-hit probability |
| --- | --- | --- |
| Poison | 0–84 | 255/2560 |
| Paralysis | 85–168 | 252/2560 |
| Sleep | 169–255 | 261/2560 |

Poison Point, Static and Flame Body also use three-in-ten activation regardless
of the native generation preset. Effect Spore stores a uniform sleep counter of
one through three, as its actual source instructions specify. The next action
decrements before checking wake-up, so this blocks zero through two subsequent
actions without Early Bird. Early Bird decrements twice. This scoped correction
does not change sleep counters from other moves or optional ability effects.

Source defender contact-status abilities can activate on the hit that exhausts
a Substitute, because the source clears its live flag before post-hit effects.
Poison Touch instead checks the hit's Substitute marker, and stays blocked on
both intact and breaking hits. It becomes eligible on later direct-HP strikes.
Protective Pads suppresses both sides of contact in the source, including
Poison Touch; Punching Glove suppresses punches. Optional Long Reach remains
available with its native prevention behavior.

The source runs Poison Touch before the defender's contact ability. A scoped
move-end phase now preserves that order without running Poison Touch twice.
Its source entry also sets b=1 before the shared affliction routine; therefore
it bypasses that routine's b=0 Shield Dust/Covert Cloak checks. This deliberately
follows the pinned executable branch despite the nearby more general comment.
Native builds, optional moves, doubles and either active gimmick retain their
prior order, protection and probability rules. Saved identifiers and layouts
are unchanged.

Thirty-one new groups execute 545 parameter combinations per profile, plus
exhaustive tagged RNG trials. They cover live classification for 124 direct
attacks on both sides, source byte boundaries/probabilities, independent
activation, sleep/waking/Early Bird, intact and broken Substitute, both contact
abilities during Double Kick, Safeguard, existing status, type and ability
immunity, powder immunity, item prevention, suppression, Mold Breaker, holder
knockout and native/optional/format/gimmick controls. Five groups reproduced
failures against the parent runtime. Two earlier multi-hit fixtures now force
the source sleep-selection byte while retaining the same loop expectations.

This supersedes the preceding multi-hit suite's open Effect Spore selection and
sleep-counter obligations and its scoped contact-status Substitute boundaries.
Complete contact ability/item eligibility and ordering, all status-immunity
configuration variants, simultaneous curing/Synchronize chains, recoil and
self-faint ordering, other contact consumers, source RNG stream/call alignment,
original presentation and AI estimates remain open. Passing these checks does
not mark a whole move effect or ability family fully ported.

Validation: both production builds, all 88 source checks and all 12 ARM
compiler probes passed. The native suite passed 5,925 groups, with nine existing
expected failures and 585 existing TODOs; no unexpected failures occurred.
The consolidated source run passed all 703 source groups (602 battle groups and
101 unit/data groups), plus six AI timing groups without relaxing their limits.
All 31 new contact-status groups passed in both profiles.

The production audit retains zero audited move-data differences, 255 matching
reflection flags and zero teaching compatibility mismatches. Its 109 known
machine/lesson gaps have no new or changed entries. The final Johto ROM passed
all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`b3a664d6e4a4c26f55670a0c5ce840c9247758ea56ba9d594d4c9f75f4c26619`.

## Volatile contact abilities, stat gates and countdowns

The next source contact-table suite covers Cute Charm, Tangling Hair and Perish
Body. All three now share the pinned contact classification and exhausted-
Substitute eligibility for mapped source moves in ordinary singles without
either active gimmick. Native builds, optional moves, doubles and active
gimmicks keep their existing paths; optional Gooey remains independent.

Cute Charm uses the source three-in-ten activation chance even under a native
Gen 3 preset. Its living-holder, opposite-gender, existing-infatuation and
Oblivious gates are retained. Tangling Hair's source forced-stat routine checks
both participants for fainting, so its holder can no longer lower Speed after
being knocked out. Its existing attacker-Substitute, Mist, Clear Amulet,
Clear Body/White Smoke, Contrary and stat-limit gates are regression-tested.

Perish Body deliberately has the opposite holder-faint rule: the pinned source
has no living-holder check, so a knockout hit can start the attacker's count.
The count survives replacement of the fainted holder. The source tests the
attacker's existing count first; if absent it starts that count, then adds the
holder's count only if missing. Repeated contact cannot refresh either count.
Soundproof does not block it, switching clears it, and the fourth end turn
including activation faints the affected Pokemon. Source counter four is
represented by Expansion timer three with the same observed countdown.

Thirty-two new groups cover 947 parameter combinations per profile plus
exhaustive tagged probability trials. These include all 124 direct attacks
against each ability on both sides (744 cases), exact 49/50/51-HP Substitute
boundaries, holder knockout, surviving Perish counts, gender and protection
gates, Mental Herb/Destiny Knot, stat reactions and saturation, asymmetric
Perish counts, switching, multi-hit progression and Poison Touch ordering.
Optional ability, move, doubles and either-active-gimmick controls remain.
Four groups reproduced failures against the parent runtime. Attacker-Substitute
protection against Tangling Hair already worked and is retained as a control.

This narrows the previous contact suite's unverified target-table obligations;
it does not certify all contact abilities, items or post-hit behavior. Aftermath,
damaging items, recoil/global faint order, complete curing/reflection/stat chains,
deferred switching, source RNG stream, infatuation action timing, full end-turn
ordering, original presentation and AI estimates remain separate audits.

Validation: both production builds, all 89 source checks and all 12 ARM
compiler probes passed. The native suite passed 5,957 groups, with nine existing
expected failures and 585 existing TODOs; no unexpected failures occurred.
The consolidated source run passed all 735 source groups (634 battle groups and
101 unit/data groups), plus six AI timing groups without relaxing their limits.
All 32 new volatile-contact groups passed in both profiles.

The production audit retains zero audited move-data differences, 255 matching
reflection flags and zero teaching compatibility mismatches. Its 109 known
machine/lesson gaps have no new or changed entries. The final Johto ROM passed
all 12 demo checks and 101 campaign checks, including 19 directed warps,
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`c2a956f0fe5dc194d62361505cb371e1722b3d4e2cf4e8830bc322254842751e`.

## Whole battle coverage and shared-rule foundations

The next suite now inventories the full battle boundary, beyond attack effects:
326 Git-authenticated source files, 3,927 lexical global blocks, all 255 moves,
133 effects, 129 command names, source ability/held-effect identifiers and all
registered source tests. Fifteen domains include setup, actions, formulas,
status, abilities/items, field/end-turn, switching/fainting, capture/escape,
rewards, AI, facility/link rules and presentation/RNG. The archive verifies
commit, tree and blob identities and rejects missing files. Lexical blocks
include data, presentation and alternate branches; their inventory is not
semantic coverage or proof that every external dependency has been audited.

The whole-battle runner preserves the old attack report and now emits a domain
report in CI. Missing/skipped source execution fails; strict completion still
exits 2 for unverified behavior. All fifteen domains and all 133 effect families
retain open obligations. This extends the suite's scope to remaining battle
logic; it does not claim that all remaining logic has been implemented or
behaviorally certified. Native AI timing is not source decision parity.

Fifteen new battle groups correct and exercise confusion's 85/256 self-hit
chance, one-in-four full paralysis, half-Speed paralysis independent of native
presets, direct move sleep's uniform stored counters 2–4, Hail's Ice physical
Defense boost and source Sandstorm special Defense under older native presets.
Quick Feet, PP, waking/Early Bird, four sleep moves, both sides, Cloud Nine,
Utility Umbrella, odd Defense, Psystrike and native doubles/Terastal controls
are included. Source action/weather rules also govern optional attacks inside
ordinary source-profile singles. Effect Spore and Rest keep separate counters.
Exact RNG stream, self-confusion damage and full formula/action/event order are
still open. See tools/polished_port/BATTLE_SUITE.md for scope and commands.

Validation: both production builds, all 92 source checks (including eight
whole-suite negative/coverage tests) and all 12 ARM compiler probes passed.
The native suite passed 5,972 groups, with nine existing expected failures and
585 existing TODOs; no unexpected failures occurred. The consolidated source
run passed all 750 source groups (649 battle groups and 101 unit/data groups),
plus six AI timing groups without relaxing their limits. All fifteen new
foundation groups passed in both profiles. The strict completion check correctly
exits 2: fifteen domains and 133 effect families retain unverified behavior;
3,927 lexical blocks still require behavioral review/triage.

The production audit retains zero audited move-data differences, 255 matching
reflection flags and zero teaching compatibility mismatches. Its 109 known
machine/lesson gaps have no new or changed entries. The final Johto ROM passed
all twelve demo checks and 101 campaign checks, including nineteen directed
warps, Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`f3c5391e6b3529f62136127886369ade8f72fc6b37256a6b8e7aeff099f0793b`.


## Shared battle calculations and weather suite

The whole-battle suite now authenticates 330 pinned source files and 4,061
lexical blocks. Twenty-six new groups add executable evidence for shared rules:
confusion uses raw-stat compression and numerator-stage rounding; Speed applies
paralysis before ability/item modifiers, omits native badges, returns the raw
fainted stat and caps at 65,535. Quick Powder checks the current copied species.
Source critical chances are 1/24, 3/24, 12/24 and guaranteed from stage three;
nine source high-critical moves, Leek eligibility and zero-power Return are
explicit. Source default options disable affection battle bonuses while keeping
friendship intact. Weather abilities last five/eight turns; Snow Warning starts
Hail, Slush Rush prevents its damage, and source weather can replace overworld
weather without refreshing an unchanged weather type.

The tests include 8,112 confusion vectors, 169 live-state stage combinations,
a 25,480-case Speed matrix, both sides, expiry boundaries, ordinary wild
battles and native doubles/Terastal controls. The source fixture includes math
internals and default options. Optional abilities, forms and gimmicks remain
available through scoped adapters.

This is additional behavior coverage, not closure of all remaining battle
logic. All fifteen domains and 133 effect families retain open obligations.
Full damage/action/residual/faint ordering, confusion berries, optional affection
settings, external Future Sight, exact RNG stream, AI choices, capture/rewards
and facility/link behavior still need source parity evidence. See
`tools/polished_port/BATTLE_SUITE.md` and `manifests/battle_core.json`.

The AI hot paths skip source-only critical branches in doubles and avoid an
affection lookup when five hearts are impossible; the original six frame limits
remain enforced. The campaign driver now replans only when a live NPC occupies
the blocked next tile, with an eight-replan limit. Three negative/route controls
ensure that static collision failures remain fatal and retries cannot loop.

The final validation of this previously unpushed suite is carried forward into
the shared accuracy/action-order suite below, which includes all 26 core groups.


## Shared accuracy and action-order suite

The next suite adds 33 executable groups and authenticates the source priority
table, bringing the battle inventory to 331 files and 4,062 lexical blocks.
All 255 mapped move accuracy/priority records are generated from the pinned
release. The accuracy tests exercise 43,433 stage calculations using 2,028
source-derived vectors, 1,248 ordered ability/item combinations, and 1,020
priority checks across both sides and Prankster.

Ordinary source singles now use exact three-based accuracy ratios. Keen Eye,
Illuminate and Mind's Eye preserve beneficial negative evasion; Illuminate is
independent of native generation presets. Wonder Skin sets checked status
accuracy to 50 before stage/ability/item arithmetic. Thunder/Hurricane weather
checks use the target's Utility Umbrella. The pinned sun expression evaluates
to raw accuracy 128 (its percent macro uses 255), and that executable behavior
is preserved deliberately. Raw 255 is scaled normally unless the effect has
an explicit hit-check bypass. Zoom Lens boosts a hit after the opposing side
switches. Lock-On no longer bypasses Fly/Dig; No Guard and Poison-type Toxic
still do, with Protect and the previously ported effect-specific guards intact.

Source quick-turn effects now wait for matching selected priorities: Custap is
not consumed across a different priority bracket or an opposing switch. Unnerve
blocks Custap, Quick Draw takes precedence over its holder's Lagging Tail, and
pure Speed comparisons exclude move-only quick/lagging flags. Odd HP thresholds,
Gluttony, both sides, probabilities, native profiles, optional moves, doubles
and either active Terastal are covered. Six initial accuracy groups reproduced
failures on the parent runtime; expanded Custap testing exposed the missing
Unnerve gate. Source-specific adjustments retain the optional engine's capacity
and stable save identifiers.

This adds scoped evidence across accuracy, abilities, items, weather, switching
and action order. It does not close the fifteen battle domains or 133 effect
families. Full damage/cancellation/residual/faint sequencing, Lock-On lifetime,
external Future Sight, exact RNG stream, source AI choices, capture/rewards and
facility/link behavior remain open. Shared quick-item rules apply throughout
ordinary source singles, including optional attacks; unmapped move accuracy
and priorities retain their previously defined behavior.

Validation: both production ROM builds, all 95 source checks and all twelve
ARM compiler probes passed. The complete native suite passed 6,031 groups,
with nine existing expected failures and 585 existing TODOs; there were no
unexpected failures. All 809 source groups (707 battle groups and 102 unit/data
groups) and six AI timing groups passed without relaxed limits. The 33 new
accuracy/action-order groups and the previous 26 shared-core groups passed in
both profiles. Strict completion still correctly exits 2 for fifteen open
domains, 4,062 unverified lexical blocks and 133 effect families.

The production move/machine audit retains zero audited move-data differences,
255 matching reflection flags and zero teaching-compatibility mismatches.
Its 109 known machine/lesson gaps have no new or changed entries. The Johto ROM
passed all twelve demo checks and 101 campaign checks, including nineteen
directed warps, Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.

Validated Johto ROM SHA-256:
`832e8080c1ef0e4e6c6174af2d645b20d74d48c1e8069aac104f93175be0f221`.

## Shared source damage pipeline

The next battle suite replaces inherited damage ordering for 165 mapped source
attacks in ordinary source singles. Raw stat compression, numerator-stage
modifiers, ordered abilities/items, burn, criticals, screens, STAB/weather/type
combination and conditional move multipliers follow pinned Polished Crystal.
The AI calculation interface shares the same numeric path. Native extensions
retain their existing path and saved identifiers remain unchanged.

The suite includes 26 new groups and 10,816 generated numerical vectors,
exercised on both sides and with physical/special attacks. Four parent-runtime
failures establish that the tests detect the previous behavior. Authenticated
source lists define punching, slicing, launcher, Sheer Force and Reckless
eligibility; Flare Blitz is deliberately excluded from source Reckless.

This does not close whole-battle parity: all fifteen domains retain outstanding
obligations. Future Sight, Low Kick and Gyro Ball are not routed through the new
calculation; their source-specific data and external-user rules require separate
work. Damage-related event order, suppression/copy interactions, type/immunity
edge cases, exact RNG, AI choices, capture/rewards and facility/link behavior
remain open. Full details and evidence are in `tools/polished_port/BATTLE_SUITE.md`
and `tools/polished_port/manifests/damage_pipeline.json`.

Validation: all 835 source groups and six AI timing groups passed. The complete
native suite passed 6,057 groups with nine existing expected failures and 585
existing TODOs, with no unexpected failures. The 26 added groups pass in both
profiles, and the original AI frame limits remain unchanged. Both production
ROM builds, all 96 source checks and twelve ARM compiler probes passed.

The production-linked move/machine audit found zero differences in the 255
mapped move records and zero mismatches across 43,792 teaching-compatibility
checks. All 109 previously documented machine/lesson gaps remain unchanged.
Strict completion still deliberately exits 2: fifteen domains, 4,065 lexical
blocks and 133 effect families retain behavioral verification obligations.

The Johto campaign passed 101 checks and nineteen directed warps, including
Falkner, badge/Roost/Togepi rewards and Save/reset/Continue, on ROM SHA-256
`02e314dc00ef53246bf5950777278ecba847becd43b30c011fb5a81b662e0cfd`.
After the final Me First, Dive and Glaive Rush compatibility guards, the ROM was
rebuilt and all twelve demo checks passed again; those guards also pass the
final source and native battle suites. Final Johto ROM SHA-256:
`9e578a3cbdd4d7743197dcf2eb380fa61cae77d14c7cbfbdd1eb25c2399c518a`.

## Dynamic powers and delayed attacks

The shared source calculation now includes all 168 mapped attacks whose effect
scripts call `damagecalc`. The three previously deferred moves have dedicated
adapters; this is not a claim that every branch of those attacks is certified.

Low Kick reads the pinned body-data row for all 391 mapped species/forms,
including cosmetic aliases and the current transformed species. It halves that
weight after Light Metal suppression, then chooses the first strictly lower
threshold in the source's descending table. The unusual thresholds 2000, 1000,
50, 25, 10 and 0 are intentional source behavior, not modern weight tiers.
Unmapped species, Float Stone, Autotomize and Heavy Metal keep native arithmetic.
Light Metal on weight-one Gastly/Haunter produces zero: the source table scan
can never terminate. This adapter deliberately retains native arithmetic for
that ability-copy boundary instead of reproducing the hang; it is an explicit
source deviation.
Gyro Ball uses effective Speed, halves both words while the user's exceeds 255,
omits the native plus-one and clamps to 1–150; a zero user Speed produces one.

Future Sight retains target-indexed native storage while resolving source
singles in user Speed order, honoring Trick Room and fresh random Speed ties.
The comparison is skipped when no delayed attack is pending; exact RNG stream
parity remains open. Impact resets the skipped hit-check loop state,
checks Protect and Fly/Dig/No Guard, and bypasses Substitute. Protect and Endure
survive until a pending source impact. Switched-out or fainted original users
supply their party stats/types, with no attacking stages, ability or held-item
boost; the active replacement's accuracy stage is ignored. The source damage
and critical paths are used once per external hit. Active users retain current
stats/items, but Analytic and Metronome never boost Future Sight. Impact does
not overwrite selected-move history, change consecutive-use counters, advance
Rampage, clear Rollout or activate Destiny Bond. Doubles, gimmicks and native
profiles retain their separate paths.

Twenty-eight groups include all 65,535 positive word-weight values, 391 mapped
weights, 1,560 both-side/Light Metal damage comparisons plus four zero-weight
guards, 529 Gyro Ball boundary vectors, 968 effective-Speed comparisons and
338 external/active accuracy-stage combinations. Live tests cover switching, STAB, held boosts, active stat changes,
critical probabilities, Dark immunity, protection, Substitute, semi-invulnerable
targets, repeated scheduling, both-side impact order, Trick Room, tied-Speed
probabilities, history and native controls.
The first five groups all failed on the parent runtime. Expanded testing exposed
additional Substitute, stale hit-check loop, protection-lifetime and delayed
move bookkeeping gaps before the fixes.

The authenticated archive now has 336 source files and 4,067 lexical blocks.
All fifteen battle domains and 133 effect families still retain obligations.
In particular, global residual/faint/replacement ordering (including simultaneous
lethal delayed attacks), complete ability/item trigger ordering, type and
suppression edges, source AI decisions, capture/rewards, facility/link rules and
exact RNG/presentation are still open. The strict completion gate must continue
to reject full parity; a passing regression suite cannot close those obligations.

Validation: all 863 source groups and six AI timing groups passed after the
final guards, with the original AI frame limits unchanged. The full native
run passed 6,084 groups with nine existing expected failures and 585 existing
TODOs, with no unexpected failures; the final 28-group native rerun also
passed after the Trick Room, Speed-tie and zero-weight guards. Both final
production ROM builds, all 97 source checks, twelve ARM compiler probes and
twelve live demo checks passed.

The final production-linked move/machine audit found zero differences in all
255 mapped move records and zero mismatches across 43,792 compatibility checks.
All 109 documented machine/lesson gaps are unchanged. Strict completeness
continues to exit 2 for the fifteen domains, 4,067 lexical blocks and 133 effect
families that still need behavioral evidence.

The campaign passed 101 checks and nineteen directed warps, including Falkner,
badge/Roost/Togepi rewards and Save/reset/Continue, on Johto ROM SHA-256
`ac3d5192d2d8e51b56586471040930780da85cc253fd071daa8cdd7a00418172`.
After the final guards, both ROMs were rebuilt and the twelve demo checks and
production-linked audit passed again. Final Johto ROM SHA-256:
`4d075879c5bab3e9ef6698e237e0f6cafc83dce3a87bdc0c107decdee15ebea0`.

## Shared capture, rewards and trainer systems

The source-profile singles runtime now uses pinned capture arithmetic, including
ball-before-catch-rate rounding, HP compression, source ball conditions,
Heavy Ball catch-rate persistence, inclusive critical-capture ownership bands
and the 115-band byte wobble table. Timer Ball's byte overflow and the pinned
Love Ball form-comparison bug are retained deliberately. Original species data
supplies catch rate, Fast Ball Speed and EXP/EV yields after Transform. Friend
Ball supplies 200 friendship, captures award EXP, and knocked-off held items
stay removed when delivering the caught Pokemon. Native profiles, doubles,
gimmicks, unmapped targets and Expansion-only balls retain native capture paths.

Repeat Ball ownership uses 43 bytes inside the existing Pokedex reserved-byte
union, without moving later save fields or changing species IDs. Cosmetic
aliases share ownership; the source's regional/variant entries remain distinct.
Capture, gifts, evolution, trades, hatching and explicit Pokedex registration
record the source entry. Old saves have only National Dex ownership: migration
interprets those flags as base-form ownership. Historical variant ownership
cannot be reconstructed. A production-linked probe verifies seven captured Pokemon delivered to six
party slots and one box slot, cosmetic aliases, separate regional ownership,
legacy migration and two Flash save/reset/load cycles (72 assertions). The
real-input campaign separately checks capture/trade ownership across
Save/reset/Continue. These are scoped checks, not certification of every save
consumer or acquisition path.

Safari now selects source bait/rock actions, mutates the persistent catch-rate
byte, updates eating/anger counters and then checks raw-Speed escape. Bait can
reach zero catch rate; anger expiry restores the base rate. Source capture
rewards exclude the unsent Safari lead and include living held Exp. Shares.
The tests cover calculations/counters and reward eligibility, not the complete
Safari controller/menu/end sequence. Exact source random-stream draw counts
and presentation timing remain open.

EXP uses original-source yield, unscaled level arithmetic, public 16-bit OT ID,
traded/trainer/Lucky Egg boosts before one combined participant/share division,
party-order recipients and a minimum eligible award of one. Fainted recipients
are excluded; level-100 recipients can gain EVs. The source's explicit WONTFIX
rule is retained: EV power/Macho Brace bonuses use the active player's item.
Active Pokerus multiplies after the power bonus; cured Pokerus does not. The
default stat/total caps are 252/510. Existing saved EXP/IV/EV values are not
rewritten. Level-one growth and broader happiness/post-battle persistence
remain open.

Authenticated attributes cover 147 trainer classes and all 43 Pokemon in the
21 currently registered teams. Source party-wide custom flags, class defaults,
DV-to-IV scaling, gender, nature, deterministic ability slots and 160 friendship
replace native construction. Source trainer item inventories and class base
money are selected for these teams. Whiteout loss uses the source payout table
and actual earned Johto/Kanto badge bits, capped at eight badges, rather than
the demo's native field-permission badge flags. Unregistered teams and source
AI move/item/switch heuristics remain unfinished.

The archive now authenticates 340 files. Twenty-six focused runtime groups and
five host tests cover these adapters, including independent source vectors,
Transform, caught-item persistence, owned-capture display, Pokerus/caps and
rejection of a missing trainer binding. The first four capture cases failed
before the arithmetic adapter. The complete catalog includes 889 source groups
and six AI timing groups; those six groups establish frame budgets only.

Full battle parity remains OPEN. Capture preflight/tutorial/storage paths,
complete Safari flow, global residual/faint/replacement sequencing, remaining
ability/item interactions, source AI, run/roaming, facility/link rules and exact
RNG/presentation still require behavioral evidence. The existing fifteen-domain
completion gate continues to reject a full-parity claim.

Validation: all 889 source groups and six AI timing groups passed, with the
original frame limits unchanged. Earlier source sweeps did not complete: the
evolution fixtures assumed native EXP and one reached an unhandled full-moveset
prompt, timing out before later tests also timed out on that runner. The
Poliwhirl fixture now awards enough EXP to evolve without an unrelated move
prompt, while Caterpie explicitly expects source Bug Bite before its evolution
move. All six evolution groups passed in both profiles before the full source
rerun. Real-input emulator probes also passed evolution completion and B-button
cancellation in both profiles. No gameplay changes or timing-limit increases
were needed.

The native sweep passed 6,110 groups and
exposed one incorrect expectation in the new EXP control: it mixed generation-3
splitting with the native build's current participation rules. The control now
uses generation 9, and all 26 focused native groups passed on the final code.
The six updated evolution controls also passed in the native profile.
The nine existing expected failures and 585 existing TODOs are unchanged; no
other unexpected native failures occurred. This is full-sweep plus focused-rerun
evidence, not a claim of a second full native sweep after the fixture corrections.

Both final production ROM builds, 100 source checks (with focused rechecks after
the test/manifest updates), twelve ARM probes and twelve final demo checks
passed. Production-linked checks verified all 21 registered trainers/43 Pokemon
and 72 capture-storage assertions over two Flash save/reset/load cycles. The
move/machine audit reports zero differences in 255 move records and zero
mismatches in 43,792 compatibility checks; all 109 known machine/lesson gaps
remain unchanged.

The campaign passed 102 checks and nineteen directed warps, including all
starter branches, Falkner, badge/Roost/Togepi rewards and captured/traded source
ownership through Save/reset/Continue. Campaign ROM SHA-256:
`26775c5aa2813c2b880b34d34c4e89d6ea4f2dfc6a405a56e7e1af418986f98a`.
After the defensive field Exp. Share guard, both ROMs were rebuilt; the twelve
demo checks, trainer probe, two-reset storage probe and move/machine audit all
passed again. Final Johto ROM SHA-256:
`9c1c9d9aa4346568fe12228762c1259aef6998f3e20c4cba205667a462d2f3c1`.

The strict completion gate still exits 2 for fifteen domains, 4,136 lexical
blocks and 133 effect families awaiting complete behavioral evidence.

## Source escape and roaming flee decisions

Twenty-seven additional runtime groups and four host tests cover authenticated
`CheckRunSpeed`, `EnemyCanFlee`, `CheckLockedIn` and roaming status persistence.
The independent byte-ALU reference supplies 5,184 vectors, including word
truncation, zero divisors, quotient overflow, inclusive random-byte equality
and the 255-to-zero attempt-counter wrap. Run uses effective Speed; choosing
Fight resets the counter, while switching preserves it. The source does not
halve Speed for Macho Brace or Power items, including ordinary action ordering.
Active Run Away precedes Smoke Ball, then Ghost typing; move traps precede
trapping abilities. Neutralizing Gas still suppresses Run Away.

The real wild opponent controller now selects source roaming actions. Sleep,
freeze and locked move commitments prevent flee selection; traps and status
are checked again when the flee action executes. A faster roamer gives the
player an action before fleeing, so newly applied trapping/status can stop it.
Enemy Smoke Ball does not bypass source traps, and waking an initially sleeping
roamer does not invent a flee decision later in the same turn. Eligible roaming
opponents grant the player's source free-escape shortcut. Doubles, active
gimmicks, special battle formats and additional native restrictions retain
their scoped native paths.

The first four valid regression groups failed on the parent runtime: ability
versus item precedence, effective paralysis Speed, Ghost escape under older
native settings, and training-item Speed. Full parity remains OPEN. Source
special battle-type bindings, trainer forfeiture, replacement-menu escape,
complete Safari flow, roamer creation/routes/encounters and complete battle-end
outcomes still require evidence. Exact RNG stream and source presentation are
not certified by these deterministic scenario checks. Expansion's full HP and
save capacity is retained.

All 916 source groups and six AI timing groups passed with unchanged frame
budgets. Final review added an Enigma e-Reader control that failed because
roamer ordering consulted the player's eligibility rather than the fleeing
opponent's. After correcting that guard, all 27 escape groups passed again in
both source and native profiles. This is full-source plus focused final-rerun
evidence; the current suite does not claim a new full native sweep.

All 102 source reproducibility/check commands and twelve ARM compiler probes
passed. The production Flash probe passed twelve assertions across one
save/reset/load cycle: source toxic poison became ordinary poison and 300 HP
survived without truncation. The probe exercises the shipping save APIs; it
does not certify the full roamer encounter or battle-end lifecycle. Both ROM
builds, twelve demo checks, 21 registered trainer teams/43 Pokemon and the
72-assertion capture-storage probe also passed. The production-linked audit
found zero differences in all 255 mapped moves and zero mismatches across
43,792 compatibility checks; the 109 known machine/lesson gaps are unchanged.
The strict completeness gate still exits 2 for fifteen domains, 4,136 lexical
blocks and 133 effect families awaiting complete behavioral evidence.

The campaign passed 102 checks and nineteen directed warps, including all
starter/rival branches, Sprout Tower, Falkner, badge/Roost/Togepi rewards and
Save/reset/Continue, on Johto ROM SHA-256
`1a1abc0a2e1374980f9d53a0d10be10465ce9151c831c051e97ef359c152f8f8`.
After the optional Enigma action-order guard, both production ROMs were rebuilt.
The twelve demo checks, twelve roamer Flash assertions, 21 trainer/43 Pokemon
probe, 72 capture-storage assertions and production-linked move/machine audit
all passed again. Final Johto ROM SHA-256:
`422447102b0ac75aba0e89336e588219d3c27660246e0a63cd9743355ff0549a`.

## Source battle friendship and level-one growth

This suite imports all 23 happiness event rows from the pinned default source,
including the 100/160 tier boundaries, signed penalties and additive raw
Soothe Bell/Luxury Ball bonuses. Bonuses also apply when the source base gain
is zero; negative changes receive no extras, and values saturate at 0/255.
The shared event adapter binds level-up/home gains, teaching/vitamin requests,
fainting and imported boss battles for mapped player Pokemon. Live battler
friendship is synchronized so later moves use the updated party value.

Battle X Items, Guard Spec and Dire Hit now award source happiness only after
successful effects. Repeated/capped failures cannot reuse a previous stat-change
result. The strong-foe penalty uses the source 30-level boundary and 160-point
tier; a player faint does not lose happiness when the opposing active Pokemon
has already fainted. Imported boss eligibility is derived from the source
class list for all 21 registered trainers: Falkner qualifies, Sprout Elder Li
does not. Eggs and fainted party members do not receive boss gains. Optional
unregistered trainers, opponent controllers, extra species, doubles, facilities,
link battles and active gimmicks keep their scoped native paths.

Source species-data mode creates mapped level-one Pokemon with zero EXP. Party
and boxed level resolution, battle EXP bars and the summary screen share the
correct threshold. Levels 2–100 match all four source growth curves. Existing
saved EXP values and target/save layouts are retained; unmapped species and
the native species profile keep the native level-one threshold.

Twenty new regression groups include 23,552 independent byte/carry reference
cases and 400 growth thresholds, tier/home/item boundaries, live successful
and failed item use, faint/replacement and simultaneous lethal recoil,
multi-level EXP rewards, party synchronization and optional-format controls.
The four initial regression cases failed on the parent runtime before fixes.
The production Flash probe checks zero-EXP level-one records and friendship
values through save/reset/load; its fixture does not certify all event flows.

This is a scoped suite. Walking cadence, vitamin/EV-berry/Rare Candy item
dispatch, grooming and other field services, exact location provenance,
X-item boost magnitude, global faint/residual/replacement ordering, full
battle-end persistence, presentation and RNG stream remain open. Importing the
23-row table does not certify every event's gameplay binding. All fifteen
battle domains and 133 effect families remain open; the enlarged authenticated
inventory contains 342 files and 4,143 lexical blocks.

Validation: all 936 source groups and six AI timing groups passed. The full
native regression sweep passed 6,158 groups, with its nine existing expected
failures and 585 existing TODOs; there were no unexpected failures. All twenty
new groups also passed in both focused profiles. All 104 source reproducibility
commands and twelve ARM compiler probes passed. Both production ROMs built.

The Johto ROM passed twelve demo checks, 21 trainer teams/43 Pokemon, the new
30-assertion friendship/growth Flash probe, 72 capture-storage assertions and
twelve roamer-storage assertions. The production move/machine audit retains
zero audited move-data differences and zero mismatches in 43,792 compatibility
checks, with its 109 known machine/lesson gaps unchanged. The campaign passed
102 checks and nineteen directed warps, including all starter/rival branches,
Sprout Tower, Falkner, badge/Roost/Togepi rewards and Save/reset/Continue.
Strict completeness correctly exits
2 for fifteen open domains, 4,143 lexical blocks and 133 effect families.

Validated Johto ROM SHA-256:
`84e3ac873fc3dce29e507ca0327fd183b79bae90bd54da582a174975c39769a4`.


## Three-suite completion plan: lifecycle implementation

The remaining battle work is assigned to exactly three milestones in
`tools/polished_port/BATTLE_PARITY_PLAN.md`: (1) end-turn/entry/replacement
foundations, (2) actions/damage/moves/status/abilities/items plus complete
switching and faint chains, and (3) setup, AI,
capture/escape, rewards, facility/link and presentation/RNG integration.
The generated ownership manifest rejects missing/duplicate domains or a fourth
suite. Each milestone can require multiple implementation commits; no unfinished
obligation is discarded to fit the three-suite organization.

The first lifecycle implementation adds an authenticated source phase schedule
and live faint checkpoints. Both battlers finish each residual phase before
faint animations, EXP and whole-party outcome checks. Delayed Future Sight
attacks participate in the same checkpoint. Ordinary simultaneous final KOs
produce a campaign loss. Replacements wait until the residual/item phases end;
both outgoing battlers determine send-out order, incoming battlers determine
hazard/ability order, and hazard KOs can require another replacement pass without
repeating end-turn damage. Per-phase Speed comparisons include weather and Trick
Room expiry; screens expire by effect and then current Speed.

Source residual corrections freeze the Toxic counter under Magic Guard, retain
Poison Heal's counter increase at full HP, use maxHP/16 burn even under Heatproof,
and allow non-Poison Black Sludge to hurt Magic Guard holders. Leech Seed heals
half its nominal drain after Big Root, with the source minimum of one; Liquid
Ooze damages the recipient despite its Magic Guard. Three initial distinguishing
regressions failed on the parent before the arithmetic fixes. An initial
all-berries-delayed assumption was rejected after tracing SubtractHP: ordinary
HP/status changes still activate healing immediately. Final Leppa/healing checks
are additional sweeps. Leppa no longer activates at ordinary move end; Harvest
and Pickup defer their forced consumption to the final sweep, and Unnerve exit
runs both item sweeps immediately, including between residual phases.

Entry handling applies Spikes before Toxic Spikes regardless of placement order,
finishes both sides' hazards/entry items before entry abilities, applies passive
Neutralizing Gas before hazards, announces dual Gas once, and orders Unnerve with
other entry abilities by Speed. Air Balloon/Room Service run during their source
entry-item phase, and Room Service can change the subsequent ability order.
Baton Pass preserves the source binding and Toxic counters. Source CANT_RUN
is stored on the trapping Pokemon: the replacement inherits the opponent's
trap and the departing user's Mean Look target is freed. Ordinary
switching keeps its reset behavior; Perish Song's already-supported transfer is
retained. Runtime state is transient; party/save layouts and native phase IDs
are unchanged. Native optional phases remain available, and actual link,
facilities, doubles and active gimmicks retain their existing scoped paths.

Forty-one new parameterized live battle groups cover these corrections,
including low-HP rounding, simultaneous poison/weather/Future Sight KOs,
replacement loops, both ordering directions, item interception and native
profile controls. Review caught and corrected the reversed Baton Pass trap
mapping with a failing-before/passing-after test. Six of those entry-status
groups cover voluntary Toxic Spikes Synchronize before berry cures, forced
entry's no-reflection branch, opposing Substitute, forced-to-voluntary context
reset, simultaneous entrants and Mold Breaker/Levitate/Magic Guard controls.

Suite 1 is the shared lifecycle implementation milestone. Suite 2 owns the
remaining action-triggered faint chains, voluntary/forced/pivot/Pursuit behavior
and all move/status/ability/item branches, including interactions with this
runtime. Suite 3 owns exact RNG, source presentation, special contexts and final
cross-system closure. No whole behavioral domain is certified solely by these
regressions. All fifteen domains, 133 effect families and 4,143 lexical blocks
remain open under the unchanged strict completeness gate.

Validation: all 977 source groups and six AI timing groups passed. The full
native sweep passed 6,197 groups with nine existing expected failures and 585
existing TODOs. Its only two failures were incorrect expectations in the new
Trick Room/Room Service scenes: native residual/entry sorting remains
fast-to-slow under Trick Room. After correcting only those test expectations,
all 35 lifecycle groups passed in a focused native rerun; all six entry-status
groups had passed in the full native sweep. All 41 added groups therefore have
passing source and native evidence. This is a full native sweep plus focused
test corrections, not a second full native sweep; runtime code was unchanged.

All 106 source reproducibility checks and twelve ARM compiler probes passed.
Both production ROMs built. The Johto ROM passed twelve demo checks, 21 trainer
teams/43 Pokemon, 72 capture-storage, twelve roamer-storage and thirty
friendship/growth Flash assertions. The production-linked move/machine audit
found zero audited move-data differences and zero mismatches in 43,792
compatibility checks; all 109 previously recorded machine/lesson gaps remain.

The complete campaign passed 102 checks and nineteen directed warps, including
all starter/rival branches, Sprout Tower, Falkner, badge/Roost/Togepi rewards and
Save/reset/Continue. Its initial wrapper reached a ten-minute execution limit;
the successful rerun used a thirty-minute limit without changing the ROM.
Strict completeness still exits 2 for fifteen domains, 4,143 lexical blocks
and 133 effect families. Suite 1 is implemented and regression-validated;
domain closure remains pending the later suites.

Validated Johto ROM SHA-256:
`cb255c31a399a03ef468b51ee8d1a9cbf25302e83b4c42a25f72a0bc686ecec0`.


## Suite 2 — shared action resolution and faint chains

Source remains default/non-FAITHFUL Polished Crystal v3.2.3 at
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`; parent target is `8383cf92`.
`action_resolution.json` authenticates the relevant source ordering and retains
all 255 move identities, 133 effect families and 129 command obligations. Four
negative/source checks and the reproducibility check now run in CI.

Ordinary mapped single-battle actions now queue faints until their end effects
finish, then resolve faint animations, EXP and whole-party outcomes before
replacement/pivot handling. Recoil runs before post-faint abilities and uses
capped per-hit damage. Destiny Bond replaces the Moxie/Aftermath branch;
otherwise Moxie precedes Aftermath. Recoil keeps the directly struck target's
first-faint priority, while Aftermath, Liquid Ooze and counter-item damage can
prioritize the attacker. Immediate healing after recoil/drain and Aftermath can
prevent a subsequent contact-effect KO. Transient state does not change party
or save layouts.

Aftermath and Liquid Ooze damage bypass source Magic Guard, including full-HP
Ooze and Dream Eater with Big Root. Helmet/counter-berry damage retains Magic
Guard protection. A broken Substitute permits Helmet/Jaboca/Rowap reactions;
an intact Substitute prevents Air Balloon popping, and a fainted holder keeps
its Balloon. Source Eject Button/Red Card respond even to damage absorbed by an
intact Substitute. U-turn reserves its switch before end-move items, takes
Life Orb damage before departure, and permits queued Pursuit only once. A
reserved pivot cancelled by Life Orb does not fall back to Eject Button.

Destiny Bond clears at the start of a different chosen action. A cancelled
repeat choice preserves it; executing a repeat clears it and fails regardless
of native generation settings. The AI failure query is side-effect free; only
action execution changes the volatile. Doubles, unmapped optional moves and
active gimmicks retain native action eligibility, with explicit live controls.

Validation: the final full source catalog passed **1,020 groups plus six AI
frame-budget groups**. All **43 new action groups passed in both profiles**.
The broad native run passed **6,235 groups**, with nine existing expected
failures and 585 existing TODOs; the later additions/source-only refinements
were checked in the focused 43-group runs. This is a broad native sweep plus
focused follow-up evidence, not a claim of a second full native sweep.
All 108 reproducibility checks, four action-contract tests and twelve ARM
compiler probes passed. Both production ROMs built. The final Johto ROM passed
102 campaign checks and nineteen directed warps, including all starter/rival
branches, Sprout Tower, Falkner, rewards and native Save/reset/Continue.

A native-only Life Orb KO while Eject Button has a pending replacement times
out. A separate checkout reproduced it on the unchanged parent battle runtime,
so it is not introduced by this delivery. The new source regression verifies
its corrected reservation behavior; the optional native control uses a
nonlethal hit. This native edge remains explicitly unverified.

Suite 2 remains open for complete effect/command branch evidence and the full
voluntary/forced/Baton Pass/Eject Pack switching graph. These are still Suite 2
obligations within the three-suite plan. Suite 3 retains context, AI-decision,
RNG/presentation and final integration closure. No whole effect family or domain
is certified by this delivery: strict completeness still exits 2 for fifteen
domains, 4,143 lexical blocks and 133 effect families.

Validated final Johto ROM SHA-256:
`31935b515a913430e74703c8f037eeee78600b662b9f432fca4b166df0f4c5d4`.

## Suite 2 continuation — deferred switching and stat items

Continues from `cb98d8a2` against the same pinned default source. This remains
part of Suite 2 in the three-suite plan; no fourth suite or completion waiver
is introduced.

`SetDeferredSwitch` and `ForceDeferredSwitch` now have a shared live counterpart
for U-turn, Baton Pass, trainer Teleport/Roar and Button/Card/Pack. The first
reservation wins, including when it cannot ultimately switch. Move effects
reserve before end-move items; Button/Card reserve after Life Orb and before
Pickpocket/stat herbs. Actual eligibility, consumption and departure wait until
the action's faint/EXP/outcome checkpoint. Replacements do not run the outgoing
move's stat-item checks again. Trainer Teleport uses source behavior regardless
of the native generation preset.

Source Eject Pack examines living holders' current negative stages in current
Speed/Trick Room order. A decrease that leaves every stage neutral or positive
does not activate it; acquiring Pack with an existing negative stage can.
White Herb/Pack checks finish before Mirror Herb, then Throat Spray. A Pack
reservation does not interrupt the remaining herb effects. Source opponent-item
switches consume the item before checking the original move user's Suction
Cups, including Button and opponent Pack; own Pack has no such check. Red Card's
activation latch is reset for the next action. Native optional Overheat retains
its own timing; native item restoration is accounted for in the test controls.

Seventeen new live groups in `test/battle/polished_deferred_switch.c` cover
reservation precedence, invalid reservations, existing/neutral stages,
faint/final-opponent boundaries, Suction Cups consumption, Mirror Herb order,
Baton Pass transfer/Pursuit behavior, trainer Teleport, Roar and repeated Card
use. The authenticated contracts and eight source anchors are recorded in
`manifests/action_resolution.json`; six mutation/contract tests and the existing
three plan tests pass. The strict gate remains unchanged and exits 2 for all
fifteen domains, 4,143 lexical source blocks and 133 effect families.

Remaining Suite 2 obligations include entry-triggered Pack/Intimidate chains,
all voluntary/Pursuit/trap combinations, called-move interactions and the
unverified effect branches. The earlier native-only Life Orb/Eject Button KO
edge remains open. Exact source RNG stream and presentation remain Suite 3
obligations; the current adapters still use Expansion switch UI/animations.

Validation: all **1,037 source groups plus six AI timing groups** and the full
**6,259-group native regression run** pass. The native run retains nine expected
failures and 585 TODOs. All **17 new groups pass in both profiles**. The 108
source reproducibility checks, twelve ARM probes, six action-contract tests and
three completion-plan tests pass. Both 32 MiB production ROMs build. The final
source-only Mirror Herb Speed/alive refinement was followed by the complete
source catalog and both focused 17-group profiles; the full native count is
from the preceding broad sweep.

The production campaign initially exhausted Surf during Finch's challenge and
its input driver repeatedly selected that empty slot. The return-battle driver
now reads live PP, selects an existing usable attack, and uses owned Potions
through the Bag at low HP, as the later campaign drivers already do. The shared
item driver resolves the active Pokemon through the live battle-menu slot
order and never attempts to heal a full-HP Pokemon. It records
fallback attacks and Potion use. This changes only the replay's controller
input; it does not patch the ROM, party, HP, PP, items or battle outcome.

The final shipping Johto ROM passed **102 campaign checks and nineteen directed
warps**, including every starter/rival branch, Sprout Tower, Falkner, rewards,
menu-item use and native Save/reset/Continue. All 21 production trainer teams
and 43 Pokemon passed the shipping-factory probe. Final Johto ROM SHA-256:
`0e146a40c03d6a84546fd9e39a54f01f24c6e08d2457c41b69b4afa48ca03da8`.

## Suite 2 continuation — Intimidate entry item chains

Continues from `101e53c4` against the same pinned default source. The three-suite
ownership and strict completeness requirements are unchanged.

Intimidate now runs the source's immediate Mirror Herb check, White Herb/Pack
pass and second Mirror Herb pass. Each pass uses current Speed/Trick Room
order. Pack checks current negative stages and reserves before replacement
availability is tested. Its private reservation leaves the surrounding action's
reservation intact. The four source Intimidate immunities and Rattled response
are selected independently of native generation settings.

A selected Pack completes departure, replacement hazards and entry abilities
before the interrupted entry sequence resumes. Transient frames preserve entry
counters, pending entrants, Speed order, scripting actors and faint queues.
The source's two-entry loop still visits its second side after a nested switch,
so that replacement can activate Intimidate again. Script return capacity now
accommodates chains across both full parties; save and party layouts are
unchanged. Neutralizing Gas deactivation runs the stat-item checks but prevents
nested Pack execution while the outgoing source ability would be the -1 sentinel.

Thirteen new live groups in `test/battle/polished_entry_items.c` cover pending
weather/Download entrants, repeated replacement Intimidate, Rattled/Mirror/White
Herb order, current positive/negative stages, native-generation controls,
U-turn and Skill Swap continuations, Gas departure, hazard KO replacement,
eight chained Pack departures across full parties, Speed/Trick Room priority
through Baton Pass/Ingrain, and no-reserve item retention. Both profiles pass
all thirteen groups plus the six pre-existing entry groups. Nine authenticated
action-contract tests retain the source order and reservation/suppression
requirements, including mutation rejection.

This does not close Suite 2. Voluntary/Pursuit/trap combinations, other entry
ability and copied-ability branches, generic entry/end-turn White Herb timing,
called moves and unverified effect branches remain open. In particular, two
voluntary switches currently use separate target entry sequences; the new
simultaneous-entry tests explicitly use double-faint replacements. The existing
native-only Life Orb/Eject Button KO edge also remains open. Exact RNG and
source presentation remain Suite 3 work.

Validation: all **1,050 source groups plus six AI timing groups** pass. The full
native run passes **6,272 groups**, retaining the same nine expected failures
and 585 TODOs. All 108 source reproducibility checks, twelve ARM probes, nine
action-contract tests and three plan tests pass. Both 32 MiB production ROMs
build; all 21 shipping trainer teams and 43 Pokemon pass their factory probe.
The final production replay passes **102 campaign checks and nineteen directed
warps**, including every starter/rival branch, Sprout Tower, Falkner, rewards,
Finch, menu-item use and native Save/reset/Continue. Johto ROM SHA-256:
`bad34386bebaf7d3e45961e1546faf653f99f85e69df87b248256d07f4766e47`.
The strict gate still exits 2: all fifteen domains, 4,143 lexical source blocks
and 133 effect families retain explicit closure obligations.

## Suite 2 continuation — immediate ability stat-item checkpoints

Continues from `e8ffca27`, whose CI #1635 passed, against the pinned default
source at `3fa43192379df5c3e7b09a08e4d5d79af4f02f42`. The original three-suite
plan remains in force; this is another implementation slice within Suite 2.

The source's Download, Tangling Hair, StatUpAbility, Weak Armor, Moody and
Anger Point routines check Mirror Herb immediately after their stat changes.
The target now runs these checkpoints before the next hit, entry ability,
end-turn ability or contact item. A first-hit copy therefore cannot accumulate
later Justified/Weak Armor boosts. Defiant and Competitive can interrupt a
multi-stat command; the transient continuation preserves its primary queue,
actors, scripting state and animation flags while Mirror Herb runs. Selection
uses the actual ability owner, rather than a stale last-ability record.

Mirror Herb checks require both battlers alive. Switching clears both sides'
pending Mirror copies before entry; the optional Opportunist queue is retained
when active. A live test exposed and now guards a pending Moxie boost leaking
from a fainted holder onto its replacement. Source entry has no general White
Herb sweep, and source end turn has no White Herb/Pack sweep. Negative stages
inherited through Baton Pass or created by Moody wait for the next move-end
or Intimidate checkpoint. Optional Sticky Web's entry response is preserved.
No party, save or target identifier layouts change.

Fifteen live groups in `test/battle/polished_stat_items.c` cover Download entry
order; Weak Armor and Justified between hits; nested Defiant/Competitive;
Tangling Hair/Contrary; Speed Boost before Moody; delayed White Herb and Pack;
Baton Pass inheritance; Anger Point before Helmet; Moxie/faint/replacement
boundaries; optional Sticky Web; and the native doubles control. Tickle is an
explicit optional-content continuation test, not a claimed source move.
Thirteen authenticated action-contract tests include mutations of each of the
six source ability checkpoints, the alive gate, switch reset and the absence
of a general end-turn herb pass.

Suite 2 remains open. In particular, Mirror's complete pending-boost ledger
(stat caps, item transfers and non-ability checkpoints), the full eligibility
and generation-independent behavior of each ability, simultaneous voluntary
entry, remaining voluntary/Pursuit/trap combinations, called moves and other
unverified effect branches are not certified here. The pre-existing native
Life Orb/Eject Button KO edge remains open. Exact RNG and presentation remain
Suite 3 obligations. Passing native tests establishes regression coverage.

Validation: all **1,065 source groups plus six AI timing groups** pass. The full
native run passes **6,287 groups**, with the existing nine expected failures
and 585 TODOs. All fifteen new groups pass in both profiles. Both test builds
use `UNUSED_ERROR=1 DEPRECATED_ERROR=1`; all affected/new objects were rebuilt
with those strict flags. All 108 source reproducibility checks, twelve ARM
probes, thirteen action-contract tests and three completion-plan tests pass.
Both 32 MiB production ROMs build, and all 21 shipping trainer teams and 43
Pokemon pass their production factory probe. The strict completeness gate
still exits 2 for all fifteen domains, 4,143 lexical blocks and 133 effect
families, as required while the remaining branch evidence is open.

The final shipping Johto ROM passes **102 campaign checks and nineteen directed
warps**, including all starter/rival branches, Sprout Tower, Falkner, rewards,
Finch, menu-item use and native Save/reset/Continue. Johto ROM SHA-256:
`f61e4746d8deb53ad9c1c1947811c451faf26988d0d288af05dc15eb2d506aa8`.

## Suite 2 continuation — Mirror Herb pending boosts and item transfers

Continues from `84e2598b`, whose CI #1636 passed, using the same pinned default
source at `3fa43192379df5c3e7b09a08e4d5d79af4f02f42`. The original three-suite
ownership and strict completion requirements remain unchanged.

The source records actual positive stat increments in pending nibbles before
checking the recipient's held item or current stat limits. A separate transient
Mirror ledger now mirrors that behavior, saturating each stat at fifteen.
Native Opportunist retains its existing queue. At a Mirror checkpoint, both
sides' pending copies are drained even when no herb is held, the effective item
is suppressed, or every copied stat is capped. Eligibility uses the current
item and effective ability; the herb is consumed only when at least one stat
can change. Mirror copies do not feed the opposing Mirror ledger.

This fixes acquiring Mirror Herb through Pickpocket after Contrary Close
Combat: the new holder can copy the pending defense boosts, including a mixed
capped/uncapped case, while a completely capped holder keeps its herb. Failed,
itemless and suppressed checkpoints cannot be replayed after Charm, Trick or
Skill Swap. Actual increments are recorded after the raiser's cap, before the
recipient's Simple/Contrary transformation. Accuracy and evasion are included.
The ledger resets at battle initialization and switching; it is not erased by
native per-move queue cleanup or end-turn scheduler initialization. A Sheer
Force-skipped move-end check can therefore leave a berry boost pending until
the source end-turn check.

Each source healing-item sweep, including Unnerve departure, now performs the
whole two-battler Mirror check after its stat berry and before confusion
healing. The existing resumable stat-command continuation is shared with this
check. No party, save, source identity or optional-content tables change.

Twelve new live groups in `test/battle/polished_mirror_ledger.c` cover late item
acquisition with zero/partial/full stat caps; expired and fresh boosts after
Trick; normal/Contrary capped failures and renewed eligibility; Klutz/Skill
Swap; actual increments with Simple; a skipped-check berry; opposing-herb
recursion; accuracy/evasion with Contrary; and native Opportunist/doubles
controls. Seventeen source-contract tests authenticate these rules, including
mutations of overflow saturation, item-independent recording, success-only
consumption and the healing-item checkpoint order.

Suite 2 remains open. Dedicated Berserk Gene pre-action and Armored Mewtwo
checkpoints, complete ability/item eligibility and copied/called-move branches,
simultaneous voluntary entry, voluntary/Pursuit/trap combinations and the
remaining effect branches still need closure. This does not certify every
item-transfer interaction or every source command branch. The earlier native
Life Orb/Eject Button KO edge remains open; exact RNG and presentation are
Suite 3 obligations. Passing native tests is regression evidence, not proof of
complete source parity.

Validation: all 108 reproducibility checks, 17 action-contract tests, three
completion-plan tests and 12 ARM emulator compiler probes pass. The strict
source run passes 1,077 groups plus six AI timing checks; the native run
passes 6,299 groups with nine existing expected failures and 585 existing
TODO groups. Both 32 MiB ROM profiles build successfully with the strict
unused/deprecation diagnostics enabled. The production trainer factory
passes all 21 trainers / 43 Pokemon, and the rebuilt Johto ROM passes all
102 campaign checks and 19 warp checks through Falkner, the Zephyr Badge,
Roost, Elm's call, the Togepi Egg and native Save/reset/Continue. Its SHA-256
is `c7542620300fd2a54084b039b9eb2e6634594ad76e077d0627b5f5518fdc0f5f`.
The native ROM SHA-256 is
`12b08c61d3f7b3b74ae8e54980644f643b8ce7eb56de001a194415999d9f4fb6`.
The strict completeness gate still exits 2 as intended: fifteen domains,
4,143 lexical source blocks and 133 effect families retain open obligations.

## Suite 2 continuation — Berserk Gene before action selection

Continues from `fd964b10`, whose CI #1637 passed, against the pinned default
source at `3fa43192379df5c3e7b09a08e4d5d79af4f02f42`.

`HandleBerserkGene` belongs at the start of each source turn, after entry and
end-turn processing but before AI decisions and the player's action menu.
The port now visits both holders in current Speed/Trick Room order, completes
their item effects, then runs the separate two-battler Mirror Herb checkpoint.
AI turn data is refreshed afterward. A gene gained through Trick, newly
unsuppressed by Skill Swap, or carried by a replacement waits for this boundary.
A holder knocked out before the next turn cannot activate it.

A successful two-stage Attack change consumes the gene before checking the
holder's effective Own Tempo and existing confusion. Contrary and stat caps
apply; a capped failure keeps the item and is retried on later turns. Safeguard
is bypassed. New confusion stores an equally likely counter of two or three,
then uses the ordinary per-action decrement; existing confusion is preserved.
Native profiles and doubles retain immediate entry activation and permanent
confusion. No party/save layouts, stable identifiers or content tables change.

Eighteen live regression groups cover both sides, Download/Mirror timing,
voluntary and simultaneous switching, Speed/Trick Room order, item acquisition,
stat-cap retries, Contrary, Klutz/Skill Swap, Own Tempo/Gas, Unnerve, Safeguard,
confusion duration/probability, existing confusion, first-action Full Heal,
pre-boundary KOs and native doubles. Five distinguishing failures were reproduced
on the parent runtime before implementation. Nineteen authenticated action
contract tests include mutations of pre-action order, success-only consumption,
Speed selection, Own Tempo/existing confusion and the duration mask.

Suite 2 remains open for Armored Mewtwo's dedicated checkpoint, other ability
and item branches, simultaneous voluntary entry abilities, voluntary/Pursuit/
trap combinations, called/copied moves and the remaining effect obligations.
Exact RNG stream/call counts, source messages, animations and presentation remain
Suite 3 work. The eighteen groups are scoped behavior evidence, not certification
of every Berserk Gene interaction or complete battle parity.

Validation: all 1,095 source groups plus six AI timing checks pass, and the
full native sweep passes 6,317 groups with the same nine expected failures and
585 TODO groups. All eighteen new groups pass in both profiles. Strict unused
and deprecation diagnostics were enabled for the affected objects and both
production ROM builds. All 108 reproducibility commands, nineteen action
contract tests, three completion-plan tests and twelve ARM probes pass.
The production factory checks all 21 trainers / 43 Pokemon. The rebuilt Johto
ROM passes all 102 campaign checks and nineteen directed warps, plus the twelve
garden/presentation checks, without any replay-input changes. The strict
completeness gate still exits 2 for fifteen domains, 4,143 lexical source blocks
and 133 effect families; none of those obligations is waived by this suite.

Johto ROM SHA-256:
`74a6dc8890da39fde975912e766ba2e27dd559bf666e369d1b4608dcaf63e58a`.
Native ROM SHA-256:
`08e11f4e1650e7f71541c8a2104f4b00e517abdb0ca3df52dee936d3d4298cbe`.

## Suite 2 continuation — Sketch history and permanent move storage

Continues from `e6ec3789`, whose CI #1639 passed, against the pinned default
source at `3fa43192379df5c3e7b09a08e4d5d79af4f02f42`.

Source Sketch reads the opponent's last counter-move record, which Sleep Talk
and Metronome clear even when they fail. Displaying a called attack does not
restore that record. Sketch clears its own history before failure checks,
rejects actual link mode, any opposing Substitute (including Infiltrator),
transformed users, absent/Struggle history and already-known moves. Ordinary
failed moves remain eligible; an opponent unable to act preserves its prior
executed move. The runtime now follows those rules in source singles without
active gimmicks. Native profiles, doubles and either active gimmick retain
native behavior; optional moves retain their native copy bans.

Successful Sketch writes base PP and clears only the replaced slot's PP-Up
bits. It changes the permanent party slot only if that slot actually contains
Sketch, without copying unrelated temporary moves or PP into the party.
Borrowed copies remain temporary. Disable and Encore retain their durations
and follow the surviving move identity, or clear when that move disappears.
Choice locks share Encore storage in the source; the separate target Choice
record is likewise cleared only when its move is replaced. Failed Sketch keeps
that lock.
No save layout, stable identifier or content table changes.

Seventeen regression groups include fourteen live battle groups covering both
sides/all slots, successful and failed history, Substitute/Infiltrator,
transformed users, duplicate/Struggle rejection, PP preservation, switching, Choice locks
and native doubles/gimmick controls. Three explicitly seeded production-command
boundary groups exercise otherwise unreachable borrowed-slot, PP-Up/lock and
link-mode states. These boundary checks do not claim a real linked battle or
save/load playback. Four distinguishing failures were reproduced against the
parent runtime. Twenty-two authenticated action-contract tests include
mutations of history, failure guards, base PP, party persistence and lock
remapping.

Suite 2 remains open for Armored Mewtwo's checkpoint, other ability/item
branches, simultaneous voluntary entry, voluntary/Pursuit/trap combinations,
general called/copied/transformed history and remaining effect obligations.
Source link/Tower construction and playback, exact RNG, AI knowledge, source
messages, animations and presentation remain Suite 3 work. Native regression
success and the seeded boundary checks do not establish complete source parity.

Validation: all 1,112 source groups plus six AI timing checks pass, as do all
seventeen new groups in both profiles. The full native catalog passes 6,334
groups with the same nine expected failures and 585 TODO groups. Both
production ROMs build with strict
unused/deprecation diagnostics. All 108 reproducibility commands, twenty-two
action-contract tests, three completion-plan tests and twelve ARM probes pass.
The final production factory passes all 21 trainers / 43 Pokemon; the final
Johto ROM passes all 102 campaign checks and nineteen directed warps, plus the
twelve garden/presentation checks, without replay-input changes. The strict
completeness gate still exits 2 for fifteen domains, 4,143 lexical source blocks
and 133 effect families.

Johto ROM SHA-256:
`3a5aaefa51d41d744f404f990aed73ae7878dfc6043d14a7dcd7cf34f3364b83`.
Native ROM SHA-256:
`f364fa015849ad29fc01e045f7b040619d9e2c0c2d849bea4ab6d61b8111feab`.

## Suite 2 consolidated copy, selection, item and switching batch

Pinned default source remains authoritative. This batch addresses the named
remaining action gaps together: Transform/Imposter, Skill Swap, Conversion,
Cud Chew/Recycle, Heal Bell, wild Thief/Pickpocket, Knock Off/Bug Bite timing,
voluntary switch ordering, Pursuit/trap interactions and Giovanni1's opening.

Transform permits repeated transformations, rejects the source protected
targets, copies the stored ability, activates its entry routine, preserves the
original party identity and remaps surviving move locks. Skill Swap rejects
hidden targets and clears Unburden, Flash Fire and pending Cud Chew on both
sides; it runs user then target entry, excluding Imposter and Cloud Nine.
Cud Chew has its own full item-ID record rather than consuming Recycle history.
Heal Bell cures active and benched Soundproof holders under the source rules.

Conversion now opens the actual player move-selection controller to choose a
known move's listed type, including zero-PP moves. Invalid/current-type choices
retry; only Conversion spends PP. Battle-test recording has a distinct choice
tag. Enemy wild selection chooses an eligible slot. Smart trainer AI, link
transport and broader recording compatibility remain explicit Suite 3 work.

Two chosen switches resolve in source Speed/Trick Room and turn-order-item
order, completing each entry before the next switch. Previous references to
"simultaneous voluntary entry" were incorrect. The simultaneous entry path is
for initial entry and simultaneous faint replacements. Dedicated controls cover
Pursuit before/during a pivot, outgoing KOs, no repeated attack on a replacement,
and U-turn escaping Mean Look.

Wild theft gives an empty holder the item and sends a second item to the bag,
subject to capacity; wild opponents cannot steal. Sticky Hold stops theft only
while its holder lives. Knock Off/Bug Bite reserve eligible items before damage
can trigger HP/stat berries. Bug Bite excludes the six EV berries and respects
Unnerve, including with Mold Breaker (Unnerve is absent from the source's
Mold Breaker suppression list). A successful stolen-berry effect arms Cud Chew.

Giovanni1 and Armor Suit use appended IDs. The source team, form, gender, nature,
ability, nickname, moves, held item and badge-scaled level are registered. Its
one initial boost checkpoint runs Attack, Defense, Speed, Special Attack and
Special Defense, then Mirror Herb, before entry abilities. Reentry cannot repeat
it. Source story/map integration, trainer art, Armor Suit icon and source battle
animation/presentation are still unported; these additions are not claimed as a
playable Giovanni story phase. Existing save identifiers are not renumbered.

Thirty-eight new groups include a deliberately seeded full-bag eligibility
boundary; they do not claim a full-bag UI sequence. Source authentication and
negative mutation controls cover the new contracts. A separate production-linked
fixture uses real controller input for Conversion, rather than battle-test playback.
Full certification of every conditional branch across all 133 effect families
remains OPEN in Suite 2. This batch does not move those obligations into Suite 3
or weaken the strict completeness gate.

Validation: the complete source catalog passes **1,150/1,150** groups plus all
six AI timing groups. The final 38 new groups pass in both source and native
profiles after the controller and fixture refinements. The full native run
passed all 6,334 existing groups and 35 of the new groups; the other three
new fixtures had contradictory turn order, a hidden-target expectation that
needed No Guard, or an implicit move invalidated by Imposter. Those fixtures
were corrected and all 38 rerun successfully. The native catalog retains its
nine expected failures and 585 TODO groups; this is regression evidence, not
source-parity closure.

All 112 workflow reproducibility/check commands pass, including 23 action
contract tests, three completion-plan tests and twelve ARM compiler probes.
Both production ROMs build with strict unused/deprecation diagnostics. The
production factory verifies all 22 registered trainers / 44 Pokemon, including
Giovanni1's genderless Mewtwo, nickname, held item and four moves. The real
Conversion controller retries an invalid type, accepts a zero-PP Water move,
displays its actual PP and spends only Conversion's PP. The final Johto ROM
passes all 102 campaign checks, nineteen directed warps and twelve garden
checks, including Save/reset/Continue. The strict completeness gate still
returns its expected exit 2 for fifteen domains, 4,143 lexical blocks and
133 effect families.

Johto ROM SHA-256:
`c4c52e76f778f1d32620409ca8c6de659800d918e7d502b30e2c5143f5f9bf01`.
Native ROM SHA-256:
`a4c9e5b6c3cebbb3083ffed5d0c06bcdc77017d711a00a1f51b11d5730dc02bf`.

## Suite 2 continuation — Curse branches and Trick's Unburden state

Continues from `433f8391` (CI #1642 passed), using pinned default Polished
Crystal `3fa43192379df5c3e7b09a08e4d5d79af4f02f42`.

Ghost Curse now rejects Fly/Dig even with No Guard and rejects Substitute
unless the user's effective ability is Infiltrator. Neutralizing Gas suppresses
that exception. After Protean changes a non-Ghost user to Ghost, Curse addresses
the opponent as the source command does, rather than retaining the native
self target selected before the type change. Failed application spends PP but
no HP. Non-Ghost Curse retains Speed-down, Attack-up, Defense-up order.

Trick no longer activates Unburden merely by exchanging an item for an empty
slot. It also preserves an existing consumption-earned boost when the holder
receives an item; the source speed ability tests the volatile flag rather than
requiring an empty item slot. This change is scoped to source Trick. Optional
Switcheroo, doubles and either active gimmick retain native behavior. No save,
party, species, move or item identifiers change.

Twenty live regression groups in `polished_curse_trick.c` cover both sides of
the Substitute boundary, Infiltrator suppression, hidden targets, Protean,
odd/minimum HP costs, user fainting and replacement, duplicate rejection and
PP, Protect/Magic Bounce, Magic Guard suppression of residual damage, a later
Substitute, ordinary switching/Baton Pass, Contrary/Simple and individual stat
caps. Trick tests cover both directions of an empty-slot transfer, consumption
followed by receiving another item with observed turn order, and native
controls. Five distinguishing groups failed on the parent runtime. Five added
authenticated-source mutation groups bring action-contract tests to 28.

This is scoped Suite 2 evidence. Complete ability/item eligibility, other
Unburden item-loss/acquisition triggers, Trick Choice-lock timing and remaining
effect branches still require source review and live evidence. Exact RNG,
messages and animations remain Suite 3 obligations. The three-suite ownership
and strict completion gate remain unchanged; complete battle parity is OPEN.

Validation: all **1,170 source groups plus six AI timing groups** pass. The full
native run passes **6,392 groups**, retaining the same nine expected failures
and 585 TODO groups. Both profiles include all twenty new groups. Strict unused
and deprecation diagnostics are enabled. All 112 reproducibility/check commands
pass, including 28 action-contract tests, three completion-plan tests and twelve
ARM compiler probes. Both 32 MiB production ROMs build. The final Johto ROM passes
all 102 campaign checks, nineteen directed warps and twelve garden checks with
unchanged replay input, including native Save/reset/Continue. The production
trainer factory verifies all 22 teams / 44 Pokemon. The strict completeness gate
still returns its expected exit 2 for fifteen domains, 4,143 lexical source
blocks and 133 effect families.

Johto ROM SHA-256:
`bb8a1131bdfd9e0dc9aeaf2d0a4d85317d8f655accbadb3fbb4d1e0833ccc582`.
Native ROM SHA-256:
`7e6d4d085cf7597e3f26628b38c05e44a68adf539e5bdecb1f41ab540be0c950`.

## Suite 2 continuation — Unburden item transfer and consumption

Continues from `2c529f93` (CI #1643 passed), using default Polished Crystal
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`.

Pinned Thief and Knock Off clear held-item storage directly without calling
item consumption or changing the Unburden volatile. Pickpocket reuses the
source Thief command. These paths now preserve Unburden state: losing the item
does not create a boost, and receiving an item through Thief does not erase a
boost already earned by consumption. The shared transfer helper receives the
policy from its caller, so optional Sticky Barb still uses native rules even
when a Thief hit triggers its contact transfer. Covet, Magician, doubles and
active gimmicks also retain their native Unburden behavior.

Bug Bite follows a different source path: `ConsumeStolenOpponentItem` changes
to the victim's turn before consuming the berry, so it activates the victim's
Unburden rather than the eater's. That existing implementation is now covered
alongside successful own-berry/White Herb consumption, Air Balloon bursting,
failed removal behind Substitute, suppression while Neutralizing Gas is active,
and resumption of an earned boost after Gas leaves. Live tests check actual
next-turn move order as well as held items and volatile flags.

Fourteen battle groups in `test/battle/ability/polished_unburden.c` cover these
boundaries, including both sides of Thief/Knock Off and effective/ineffective
Bug Bite berries. Three distinguishing groups reproduced mismatches on the
parent runtime. Four new authenticated-source mutation groups protect the
nonconsuming transfers, Pickpocket's command reuse, Bug Bite victim selection
and effective-ability consumption checks; action-contract coverage is now 32
groups. Stable save, party, species, item and move identifiers are unchanged.

Suite 2 remains OPEN. Acquisition through Harvest/Pickup after ability changes,
other ability/item eligibility and persistence branches, and source Choice-lock
selection/transfer timing still need dedicated source/live coverage. Exact RNG,
messages and animations remain Suite 3 obligations. This batch does not certify
all branches of the item system or change the three-suite completion gate.

Validation: all **1,184 source groups plus six AI timing groups** pass. The full
native run passes **6,406 groups**, with the same nine expected failures and
585 TODOs (7,000 total). Both profiles execute all fourteen new groups. All
112 reproducibility/check commands pass, including 32 action-contract groups
and twelve ARM probes. Strict unused/deprecation builds produce both 32 MiB
production ROMs. The final Johto ROM passes all 102 campaign checks, nineteen
directed warps and twelve garden checks with unchanged replay inputs, including
Save/reset/Continue. Production construction matches all 22 trainer teams /
44 Pokemon. The strict completeness gate still returns expected exit 2 for
fifteen domains, 4,143 lexical source blocks and 133 effect families.

Johto ROM SHA-256:
`ea1d110d2c2cc838b761ddda6d66c664c9b08f89b8007e59b3cf2321aa390403`.
Native ROM SHA-256:
`46ec368a8650d6c4240a283515373a29e59cba1239af0bcb76352147a6f17c94`.

## Suite 2 continuation — Harvest and Pickup recovery history

Continues from `6a3b346b` (CI #1644 passed), using default Polished Crystal
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`.

Source Pickup reads the active opponent's party-slot used-item history without
a same-turn restriction. It now recovers items consumed on earlier turns,
including history belonging to a Pokemon that switched out and returned.
It does not read a benched slot or its own history, and wild opponents cannot
use it. A held item still prevents recovery. The selected history is cleared
when transferred, so the two sides cannot reuse the same stored item.

Harvest and Pickup now preserve an earned Unburden volatile after ability
changes. The source recovery routines only restore held-item storage; they do
not clear that flag. Optional Recycle remains native, as do doubles and active
gimmicks. Existing source end-turn scheduling keeps recovery ahead of the final
healing pass, so a faster Harvest cannot immediately consume its restored berry
and supply that berry to slower Pickup in the same ability pass.

Twenty live regression groups in `polished_item_recovery.c` cover earlier-turn
history, switch returns and inactive slots, held-item rejection, both wild
roles, own-history rejection, nonberry Pickup, nonconsuming removal, Transform
into each recovery ability, Harvest's berry/sun/50-percent/Cloud Nine rules,
Neutralizing Gas, two Pickup users, reconsumption order and native controls.
Six distinguishing groups failed on the parent runtime. Six new source mutation
groups authenticate those contracts, the party-slot address helpers and the
end-turn ordering; action-contract coverage is now 38 groups. No save layouts
or species, move, item or party identifiers change.

Suite 2 remains OPEN for source post-battle item backup/restoration, other
ability/item eligibility and persistence branches, Choice-lock selection and
transfer timing, and remaining attack-effect branches. Exact RNG sequence and
presentation remain Suite 3 obligations. The probability checks here establish
Harvest's rate and effective-weather gate, not byte-for-byte RNG parity.

Validation: all **1,204 source groups plus six AI timing groups** pass. The full
native run passes **6,426 groups**, retaining nine expected failures and 585
TODOs (7,020 total). Both profiles execute all twenty recovery groups. All 112
reproducibility/check commands pass, including 38 action-contract groups and
twelve ARM probes. The final contract-test refinement was rechecked separately.
Both strict unused/deprecation production builds produce 32 MiB ROMs. The Johto
ROM passes all 102 campaign checks, nineteen directed warps and twelve garden
checks with unchanged replay inputs, including Save/reset/Continue. Production
construction matches all 22 trainer teams / 44 Pokemon. The strict completeness
gate still returns expected exit 2 for fifteen domains, 4,143 lexical source
blocks and 133 effect families.

Johto ROM SHA-256:
`03e983afdda703b5f4ecce060d1abed49fe8aabc2aa0e8a16a23eb59b1c12b00`.
Native ROM SHA-256:
`88f1c5dc4a4c7803934a417af39ed56ac8ce6806989e18af2a3b758b78b849f4`.

## Next step changed to Suite 2 closure

After `8e340802` and successful CI #1646, the user requested that the next step
close Suite 2. `tools/polished_port/BATTLE_PARITY_PLAN.md` and the generated
`battle_completion_suites.json` now define one consolidated closure pass for
all eight owned domains and all 133 effect families / 129 commands / 255 moves.
The next implementation must reconcile the existing evidence, finish the full
gap list and validate closure; it is not another separately finished item or
ability batch. Ownership validation rejects moving any Suite 2 domain to a
neighboring suite. Suite 2 remains open until that implementation and its
branch-evidence review are complete. This is a planning and ownership change,
not a claim of additional engine parity.
