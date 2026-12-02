# Three suites to finish battle parity

Source: Polished Crystal v3.2.3, default non-FAITHFUL build at
`3fa43192379df5c3e7b09a08e4d5d79af4f02f42`.
Starting target: `7e88f8f9f2b68240951c97b2a222429283b7a302`.

The three implementation suites below contain all remaining work. Suite 1
establishes the shared lifecycle runtime; Suite 2 completes action-specific
behavior on top of it; Suite 3 closes context and cross-system obligations.
Implementation and verified complete behavioral parity are separate statuses.
The existing strict completeness gate remains unchanged.

| Suite | Primary completion domains | Deliverable |
| --- | --- | --- |
| 1. End-turn, entry and replacement foundations | field | Source residual/timer phases and Speed order; faint/EXP/outcome checkpoints; deferred replacement and hazard KO loops; shared entry order, Baton Pass state and entry status corrections. |
| 2. Action and attack resolution | actions, damage, moves, status, abilities, items, switching, fainting | Every branch of 133 source effect families and 255 moves; complete voluntary/forced/pivot/Pursuit switching; recoil/contact/Destiny Bond/Aftermath chains; interactions with Suite 1 phases. |
| 3. Battle contexts and integration | setup, capture_escape, rewards, ai, facility_link, presentation_rng | Source AI and construction; capture/rewards/persistence; Tower/link; RNG and observable sequence; final production/campaign/save validation and closure of every outstanding obligation. |

## Suite 1 — shared lifecycle runtime

The initial broad lifecycle draft is refined before publication: complete
move-triggered switching/faint chains belong with the move-resolution pipeline
in Suite 2. No work is dropped. Entry and replacement corrections implemented
here are foundational evidence for those later switching/fainting closures.

- Authenticate the source residual schedule and checkpoint placement. Finish
  both battlers in each phase before faints, EXP and whole-party outcomes;
  retain first-faint order and defer replacements until the source boundary.
- Re-evaluate Speed per phase, including weather/status changes and Trick Room
  expiry. Expire screens by effect, then battler. Keep final Leppa/healing
  sweeps after ability/orb phases while retaining immediate damage/status
  healing and Unnerve-exit sweeps.
- Correct Toxic/Magic Guard/Poison Heal, burn/Heatproof, Black Sludge and
  Leech Seed/Big Root/Liquid Ooze arithmetic. Retain the earlier binding,
  Encore/Disable, Perish Song and weather adapters and their regressions.
- Apply both entrants' hazards/items before entry abilities; Spikes before
  Toxic Spikes; passive Gas before hazards; Speed-ordered entry abilities.
  Preserve source Baton Pass binding/Toxic counters and correctly translate
  the source trap-user bit to Emerald's trapped-target representation.
- Run ordinary and item-forced entry's Toxic Spikes Synchronize before the
  entrant's berry; Roar-style forced-target entry skips reflection. Preserve opposing Substitute and immunity
  checks. Repeat replacements after hazard KOs without repeating residuals.
- Run source/native catalogs, AI budgets, source authentication, both ROM
  builds, production probes and the playable campaign with Save/Continue.

Suite 1 implementation status: implemented and regression-validated; domain closure pending. These are scoped runtime
changes, not certification of all branches in any whole battle domain.

## Suite 2 — actions, attacks and their lifecycle interactions

1. Account for all 129 commands, 133 effects and 255 move identities with
   source interpretation, live bindings and distinguishing branch evidence.
   Include called/copied/transformed moves, multihit/multi-turn state, PP and
   history, protection/substitutes, cancellation and failure paths.
2. Finish arithmetic, stat/critical/STAB/type/weather/screen/accuracy order,
   rounding/saturation and probabilistic decisions. Complete status/volatile
   application, reflection, cure, duration and persistence; every ability/item
   trigger, suppression, recovery, removal and consumption branch.
3. Complete voluntary/forced/pivot/Pursuit behavior, traps, outgoing cleanup,
   state transfer and replacement selection. Finish action-triggered faint
   order, drain/recoil/contact, Destiny Bond/Aftermath, simultaneous outcomes
   and delayed effects. Verify interactions with all Suite 1 boundaries.
4. Retain controls for native optional species, moves, formats and gimmicks.
   Any residual/entry mismatch discovered in these interactions remains an
   explicit dependent obligation and must be fixed before final closure.

Suite 2 implementation status: **closed with the documented source nontermination
deviation**. `SUITE2_CLOSURE_REVIEW.md` records the branch reconciliation and
`SUITE2_VALIDATION.json` records the frozen candidate, complete catalogs and
production acceptance. The GitHub Actions run for the containing commit records
published-head verification. Shared action resolution, deferred switching,
Intimidate entry-item chains and immediate ability stat-item checkpoints are
implemented. The current implementation
covers per-hit recoil/faint/contact order, action-level faint/EXP/outcome
checkpoints, source Destiny Bond lifecycle, Aftermath/Liquid Ooze eligibility,
Substitute boundaries, and first-wins reservations shared by U-turn, Baton
Pass, trainer Teleport/Roar and switch items. Pack checks current negative
stages in source Speed order; switch execution follows the action checkpoint.

The resumed closure work also covers item-backup and Choice history, source
obedience/cancellation, entry-information abilities and X items, forgetting,
rampage/Explosion and in-battle evolution boundaries. Subsequent reviewed
branches correct Metronome/Rage and Protect chains, caller PP and charging,
Counter saturation, Rest/Roost/Transform, end-turn and absorption abilities,
survival items, wild Red Card, item-entry hazards and fainted Mean Look lifetime.
The closure review records source decisions, runtime functions, distinguishing
evidence and final execution. It retains the reachable Light Metal nontermination
exception explicitly; safe source quirks, including packed Leppa wrap, remain reproduced.

Intimidate's private item passes can complete nested replacement chains while
preserving the surrounding action. Download, Tangling Hair, StatUpAbility,
Weak Armor, Moody and Anger Point now have immediate Mirror Herb checkpoints.
Nested stat commands preserve their continuation. Mirror Herb requires both
battlers alive and pending copies clear on switching; generic entry/end-turn
White Herb and end-turn Pack sweeps no longer consume source items early.
An independent Mirror ledger now records actual increments before held-item
and recipient-cap checks, clears failed/itemless copies, and retains pending
boosts across skipped checks. Each healing sweep copies both sides after its
stat berry. Optional Sticky Web entry, native Opportunist, native profiles and
doubles retain controls.

Berserk Gene now runs in the source pre-action phase: both holders finish in
current Speed/Trick Room order, then Mirror Herb runs before AI/player action
selection. Entry and mid-turn acquisitions wait until that boundary. Failed
stat changes preserve the item; successful changes consume it before Own Tempo
and existing-confusion checks. Safeguard is bypassed and new confusion uses
uniform counters of two or three. Native doubles retain entry activation and
permanent confusion.

Sketch now uses cleared source counter-move history, rejects Substitute unless
the effective user ability is Infiltrator, and preserves the distinction between battle-only and permanent
party moves. Base PP replaces only the selected slot's PP-Up bits; Disable/Encore/Choice
follow the surviving move identity. Fourteen live groups cover execution,
failures, switching, PP and native controls; three seeded production-command
boundary groups cover temporary slots, locks and actual link-mode rejection.
Called-move history is reconciled in the consolidated Suite 2 action and move
ledgers. Link construction and playback retain the Suite 3 integration owner.

The consolidated remaining-action batch adds Transform and Skill Swap state
and ability activation, player-selected Conversion, Cud Chew's separate berry
record, Heal Bell, wild theft/Pickpocket, pending Knock Off/Bug Bite consumption,
and Giovanni1's Armored Mewtwo opening checkpoint. Equal-priority voluntary
switches now use source Speed/Trick Room and turn-order items, completing each
entry sequentially. The former "simultaneous voluntary entry" wording was
incorrect: the shared entry pass applies to initial entry and simultaneous
faint replacements, not two independently chosen switches. Pursuit interception,
KO/replacement, U-turn and Mean Look interactions have dedicated live controls.

Authenticated contracts and live bindings remain in
`manifests/action_resolution.json`. The consolidated review reconciles all 133
effect families, 129 commands and 255 moves with their live bindings and branch
evidence; the final catalogs validate the frozen implementation. The conservative
whole-battle inventory continues to include the original broader contexts and
observable-sequence obligations. Conversion's
Smart AI and link transport, exact RNG calls, recorded/link compatibility, and
source presentation remain Suite 3 obligations. The appended Giovanni1 trainer
binding is available for the battle checkpoint and factory probe; its overworld
story encounter still awaits its map. Giovanni and the Armor Suit now use their source artwork.

The current reconciliation also covers all used commands/effect scripts in
`SUITE2_MOVE_RECONCILIATION.md` and all source ability/held-effect identities in
`SUITE2_ABILITY_ITEM_RECONCILIATION.md`. These ledgers identify named behavior
fixtures and the final execution record. Selectable source affection and
type-based physical/special categories are included in Suite 2 mechanics; their
source option menus retain the existing Suite 3 setup owner. Likewise the
accepted Shift/Predict replacement order and wild faint prompt transitions
retain Suite 2 ownership and passed production real-input probes in both profiles.
Neither the default Set style nor a default-disabled option excludes a reachable
mechanical branch from this suite.

## Suite 3 — battle contexts and final closure

A push to `polished-crystal-port` runs all six areas in the existing CI workflow.
The **Suite 3 battle contexts and integration** job checks the source and native
battle catalogs, AI timing, production emulator probes, campaign, and
Save/reset/Continue results from that run. Its summary gives a result and the
reviewed parity status for each area. The `polished-suite-3` artifact identifies
the individual checks and remaining obligations. Manual CI runs can also select
**Require reviewed whole-battle parity** to enforce the existing strict gate.

1. Finish trainer/wild generation and all special context bindings; source AI
   scoring, knowledge, selection, item use, switching and tie decisions.
2. Finish capture/escape/roamers and reward/persistence flows: party/box/Dex
   delivery, EXP/growth, learning/evolution cancellation, friendship event
   dispatch, money/Pay Day, losses and restoration.
3. Finish Tower/link construction, restrictions, outcomes and synchronization.
   Retain native extra facilities/doubles/gimmicks as optional capabilities.
4. Verify shared RNG stream/call counts and observable event/message order.
   Source artwork, animations and timing remain explicit obligations; a
   logic-only test cannot remove them from the existing completeness gate.
5. Re-run all source/native regressions and meaningful production-linked
   probes, campaign and save/reset/Continue checks. Close every outstanding
   domain/block/effect obligation with source evidence before strict
   completeness is allowed to pass.

Johto's Battle Style follows `DefaultOptions` and `Options_BattleStyle` in
Polished Crystal v3.2.3. New games start in Set. The menu cycles through Set,
Switch and Predict. After a trainer's Pokémon faints, Switch names the incoming
party member and Predict asks the same question without revealing its identity.
The prompt uses the trainer's source class for singular or plural wording.
Existing saves keep their Set or Switch choice.
[Source menu](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/menus/options_menu.asm#L208-L259)
and [trainer prompt](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/core.asm#L2873-L2928).

The production emulator exercises the Options menu in both directions, writes
cartridge Flash, resets and reopens the selected style before battle. It checks
the incoming nickname in Switch, the full Predict message on the initial and
repeated offer, and the immediate send-out in Set. The native profile exercises
Shift and Set. The combined job requires these reports for setup and presentation.

### Current Suite 3 implementation

| Area | Implemented in the GBA port | Remaining closure work |
| --- | --- | --- |
| Setup | Wild, scripted and roaming encounters generate six source DVs. Legendary encounters guarantee three perfect DVs. Roamers preserve their ability slot across Flash reload. Sprout Tower Bellsprout can carry Growth. All 956 source trainer records use stable GBA IDs. Inver draws six of seven and uses the source inverse type matchups. Wild gender uses the lead’s form and the 398 ratio bytes addressable in the release ROM. | Some mismatched species-extension bytes read CGB VRAM. Those cases, special encounter scripts, and the full encounter lifecycle remain open. |
| Capture and escape | Dusk Ball applies the cave bonus in Dark Cave. The source time comparison cannot activate the bonus in outdoor maps. Sprout Tower is a dungeon in the source. Raikou and Entei share the source 16-route graph, use grass encounter odds of 25/256 each when present, and persist separately in Flash. Static legendary singles block Run, Teleport and Roar before the Ghost, Run Away or Smoke Ball exemptions. | Burned Tower release, 13 outstanding GBA route bindings, remaining scripted capture outcomes and special battle exits. |
| Rewards | After a win or capture, the party is processed in reverse slot order after held items are restored. Natural Cure, Pickup and Honey Gather use the source conditions. Pay Day pays after a win or capture with the release's three-byte arithmetic and ₽9,999,999 wallet limit. Whiteout counts the level of every occupied party slot, including Eggs. | Special scripted rewards, all experience and loss branches, and their persistence. |
| AI | Ordinary wild and registered trainer singles pack usable moves and sample the four-slot table with rejection. Trainer ties retain the holes left by lower-ranked moves. The roster maps all ten class and badge flags. Basic covers all 47 source moves routed through its redundancy and status-only checks. Types scores all 255 default-release moves. Status covers all 14 default-release moves routed through the layer. Risky scores all 176 damaging moves. Aggressive ranks all 174 eligible attacks. The trainer’s revealed-move list records both Sleep Talk and the attack it calls. After an ordinary knockout award, registered singles trainers send the first living reserve with the best source matchup score. Setup, Offensive, Opportunist and Cautious run during move selection. Smart scoring covers all 97 default-release moves in its effect table. Of these, 94 can change their own score. Bubble Beam, Bulldoze and Baton Pass have verified neutral Smart scores. Registered trainers with medicine use source priority, health and status thresholds and the party's maximum level. Conversion rerolls invalid slots for wild and Smart trainers. | Voluntary switches, pivots, replacements without an award, other writes to the shared base-type buffer, remaining opponent knowledge and source item policies. |
| Facility and link | Level-50 singles construct opponents from all 432 source sets using eight difficulty rows, species and held-item clauses, and Flash-backed recent teams. Registration accepts three distinct base species with distinct nonempty held items, excludes Eggs and the five source bans, and accepts fainted Pokémon at any level. Each battle rebuilds the selected trio at level 50 and preserves the original six across a mid-set Flash save. Tower singles force Set and award one to eight BP for each opponent defeated, including completed battles in a lost set. The BP wallet caps at 50,000. Level-50 Factory singles draft six source rentals, with stronger offers for completed swaps. Link singles keep five opponents by public name and ID, evict the last entry when full and swap the first inverted pair after each result. Compatible two-player link singles carry both players' Conversion choices and preserve them in the recording. | Trainer identities, Tycoon and rental progression, the remaining facility rules, and synchronization across the remaining link actions. |
| Presentation and RNG | The ROM includes all 147 trainer-class portraits and seven alternate Kimono palettes. The Johto bag and storage use the source tiles and palettes for 244 ordinary item identities. Pickup and Honey Gather show the party member and awarded item. All 391 mapped Pokémon species/forms and the Egg have source battle pictures and normal/shiny palettes. The picture player follows the source front and summary scripts. Ordinary, fishing, ghost, roaming, static legendary and registered trainer singles use the source opening text. Seeded production probes check item results and the next draw. | The shared Game Boy RNG stream, complete draw order, message sequence, artwork, animation and timing. |

The full trainer probe builds 1,912 parties through the cartridge party factory (zero and sixteen badges), checks the 324 Inverse type matchups, decompresses all 154 portrait and palette entries, and verifies the new trainer flags after Flash reset. The Tower probe constructs 1,692 ordinary Level-50 singles teams through the facility entry point, visits all 432 source sets and checks every slot against the selected source set. The source compares only the first two prospective slots against the three saved teams in `CheckSetRepeats`. The seeded replay observes that the third slot can repeat and verifies all nine saved set indices after reset.

Level-50 Tower singles commit the streak record before clearing a lost or forfeited set. Each victory saves the number defeated and the original registered party. A reset during an unfinished set awards the earned BP once. A deliberately paused set remains resumable. The lobby board displays the current and record streaks with up to five digits. The production probe exercises ten settlements, including a partial-set record, the 255/256 carry, streaks beyond 9,999 and the 16-bit wrap. Two consecutive cartridge resets verify the interrupted set's 10,005-win record, BP and original party.

Factory Level-50 singles use both tier masks from the sixth trainer's reward row, with one extra row per six swaps up to row eight. Six different base species are required. Multiple rentals can hold the same item. The cartridge probe matches 63 seeded offers against the pinned sets, confirms choices five, two and four through the menu, and reconstructs rentals after a paused challenge is loaded from Flash. Source set IDs occupy a separate range so older rentals and opponent swaps still load. [Rental generation](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/events/battle_tower/load_trainer.asm#L24-L106).

Factory Level-50 singles credit every defeated opponent when the set ends. A loss or interruption pays the completed battles, records the streak, then clears the active streak and swaps. A paused set carries its wins into the resumed set. Each victory is saved before its BP message, including the seventh win against the Factory Head. The cartridge checks all 64 combinations of difficulty row and completed battles, the wallet and lifetime caps, and six battle-room and lobby paths across Flash resets. Facility boss identity, presentation and win events remain open. [Source settlement](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/events/battle_tower/battle_tower.asm#L108-L204) · [Factory award rows](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/events/battle_tower/load_trainer.asm#L602-L612).

Every completed seven-battle set in Level-50 singles awards one AbilityPatch in the Tower or one Mint Leaf in the Factory before settling BP. A full Item Pocket displays the source message and the streak and BP still settle. A loss or a forfeited partial set earns only the BP due. Mint Leaf uses a new item ID, the source Bag icon and a resale value of ₽150. AbilityPatch sells for ₽500. The production-linked lobby replay resets during each prize message and twice after the result is saved, and checks the Bag and BP in both facilities. This covers receipt of the prizes. The AbilityPatch party-menu behavior and the NPC uses of Mint Leaf are separate obligations. [Tower prize](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/maps/BattleTower1F.asm#L86-L107) · [Factory prize](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/maps/BattleFactory1F.asm#L81-L100) · [Full-pocket handling](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/overworld/scripting.asm#L582-L611).

Level-50 Factory singles generate three opponents from the source tier masks. The first two prospective sets must differ from the six rentals on offer and the previous three teams. The third slot can repeat a set. Species must be distinct within the team, and held items can repeat. Scouting uses the streak at the start of the set. It reveals three names at 0–6 wins, two at 7–13, the lead and its first move at 14–20, and only that move at 21–27. At 28 or more wins the release checks whether either of the first two opponents shares the third opponent's primary type. Its assembly advances the comparison pointer but keeps the candidate pointer fixed. The cartridge probe replays 441 teams, compares the attendant's dialogue with the pinned script, and checks the team offered for swapping and the opponent history after a Flash reload. [Opponent generation](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/events/battle_tower/load_trainer.asm#L201-L322) and [scouting](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/events/battle_tower/battle_tower.asm#L316-L432).

The default release compares the low record byte even when the old record has a higher high byte. For example, a three-win loss after a record of 257 changes the displayed record to 259. The port reproduces that Tower result. The release also addresses the next byte in WRAM when the high byte increases. That byte belongs to the source Battle Factory's current streak. Level-50 singles now apply this write to the Factory streak. An inactive Factory starts at zero, and an active Factory keeps its low byte and accumulated swaps. [Result settlement](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/events/battle_tower/battle_tower.asm#L93-L204), [save layout](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/ram/wramx.asm#L936-L940) and [lobby board](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/maps/BattleTower1F.asm#L143-L150).

The contexts probe includes 576 seeded wild gender/nature cases, 192 scored trainer move selections, and 256 scoring-layer cases with next-draw checks. The trainer factory probe verifies all 956 class settings at each badge count from zero through sixteen. Wild gender construction uses the default release ROM and symbol hashes recorded in `build_wild_gender.py`. A lead Egg supplies no field ability. Cute Charm compares the complete packed gender/form byte. For the original reads into CGB VRAM, the port retains the target species ratio until the corresponding video state is available.

Registered singles trainers with Smart evaluate Recover, Rest, Roost, Fresh Snack and HealingLight using the release's rounded HP thresholds. Weather setters and Thunder read the field weather. HealingLight reads the weather affecting its user. Reflect and Light Screen check the user's HP, while Safeguard, Toxic and Leech Seed check the opponent's HP. The emulator checks 861 score and RNG cases and six trainer battles. With Smart unlocked at sixteen badges, Joey picks Recover at 20/150 HP and Rain Dance at full HP. At zero badges the moves tie at low HP. Basic discourages Recover at full HP, so Joey picks Rain Dance. Against Drought, a Utility Umbrella removes HealingLight's sun bonus while Rain Dance still scores against the active sun. [Recovery and screens](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L744-L809) · [Weather setters](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1819-L1855) · [Thunder](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1973-L1985).

Smart also scores Agility, Scary Face, String Shot, Trick Room, Thunder Wave, Glare, Stun Spore and Icy Wind using each battler's effective Speed and the current Trick Room state. Each comparison on a Speed tie consumes a draw and treats the trainer as slower for scoring. Icy Wind only earns its opening-turn bonus while the trainer has more than a quarter of its HP. Bubble Beam and Bulldoze share its source move effect and receive no bonus. The emulator adds 588 score and RNG cases. In two battles with identical Speed stats, Joey chooses Splash against an unboosted player and Trick Room against a Choice Scarf holder. On the next turn, with Trick Room active, he chooses Splash. [Trick Room, paralysis and Icy Wind](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L932-L994) · [Speed control](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2689-L2698) · [Speed comparison and ties](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/home/battle.asm#L766-L821).

Smart scores eight more moves against the release’s HP thresholds. Substitute loses ten points at half HP or less. Belly Drum also checks the trainer’s Attack stage, and Pain Split compares the two current HP values. Destiny Bond, Pursuit, Hyper Beam and Giga Impact use the quarter-HP boundary. Explosion checks for surviving reserves before its HP check. The emulator covers these decisions with 650 score and RNG cases and four trainer battles. At 30/150 HP against a player with 59 HP, Joey chooses Pain Split when only the player has a usable reserve. He chooses Explosion when both sides have a reserve or when the player’s only reserve is fainted or an Egg. [Explosion](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L415-L447) · [Substitute and recharge moves](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L996-L1024) · [Pain Split and Destiny Bond](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1173-L1221) · [Pursuit and Belly Drum](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1776-L1876).

The 16-move status and accuracy batch covers Aerial Ace, Swift, Feint Attack, Aura Sphere, Disarming Voice, Supersonic, Confuse Ray, Sweet Kiss, Attract, Swagger, Stomp, Body Slam, Sacred Fire, Flare Blitz, Amnesia and Sleep Talk. The scoring probe adds 286 cases for stat-stage and HP boundaries, freeze, remaining sleep turns, Minimize, first-turn conditions, and the next RNG draw. Five trainer battles test the Sleep Talk decision at two sleep turns with ordinary, Early Bird and Neutralizing Gas abilities, and compare Sacred Fire against Recover at low HP with and without freeze. [Accuracy](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L567-L586) · [Confusion and Amnesia](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L852-L894) · [Sleep Talk](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1193-L1213) · [Defrost](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1409-L1418) · [Swagger and Attract](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1686-L1705) · [Minimize](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1946-L1957).

Smart scoring covers Sing, Sleep Powder, Hypnosis, Spore, Dream Eater, Wrap, Fire Spin, Whirlpool, Heal Bell, Rapid Spin, Future Sight, Rollout, Rage, Endure, Haze and Foresight. Sleep moves check for a usable Dream Eater. Endure checks for a usable Reversal. Rapid Spin's Spikes check requires all three layers. Heal Bell scans the recorded status of living party members before scoring the active battler's condition. The emulator adds 435 score and RNG cases and seven trainer battles, including zero-badge sleep controls and a poisoned reserve tested both alive and fainted. [Usable move list](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/move.asm#L59-L95) · [Sleep and Dream Eater](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L367-L459) · [Binding moves](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L810-L850) · [Heal Bell](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1223-L1277) · [Endure and Rollout](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1598-L1684) · [Rapid Spin](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1794-L1817).

Smart scoring now covers Absorb, Mega Drain, Giga Drain, Drain Punch, Leech Life, Draining Kiss, Double Team, Smokescreen, Flash, Fly, Dig, Solar Beam, High Jump Kick, Gust, Earthquake and Magnitude. The drain score uses type effectiveness, including Inverse battles, and Sap Sipper. Gust, Earthquake and Magnitude read the player’s previous selection. Fly, Dig and Solar Beam respect revealed Protect and Endure, with exceptions for Power Herb and the source’s weather and semi-invulnerability branches. The emulator adds 828 score and RNG cases. Eight trainer battles exercise revealed moves, Power Herb, the two turns of Fly and Dig, and Giga Drain against Marill with and without Sap Sipper. [Draining moves](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L381-L413) · [Accuracy and evasion](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L461-L687) · [Two-turn moves](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L896-L931) · [Earthquake and Magnitude](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1717-L1746) · [High Jump Kick, Gust and Solar Beam](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1878-L1972).

The final Smart batch covers Quick Attack, Mach Punch, Bullet Punch, Aqua Jet, Ice Shard, Extreme Speed, Counter, Mirror Coat, Disable, Encore, Protect, Curse, Mean Look, Roar, Perish Song and Baton Pass. The priority bonus requires predicted damage strictly greater than the player’s HP and includes Parental Bond’s second hit. Counter and Mirror Coat use previously revealed attacking moves. Roar and Mean Look read the stored best reserve score. Perish Song can refresh it before a later move slot. Baton Pass writes to the unused byte following the seven stat stages and leaves its score unchanged. The tests reconcile all 97 identities with the pinned effect table, add 1,417 score and RNG cases and exercise 13 trainer battles. These include exact knockout thresholds, reserve matchups across two turns, Perish Song slot order, and Encore and counter choices after the player reveals a move. [Reactive scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1053-L1171) · [Priority, trapping and protection](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1279-L1596) · [Switch matchup scores](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/switch.asm#L1-L277) · [Baton Pass](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L1748-L1774) · [Stat-stage layout](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/ram/wram0.asm#L529-L540).

Basic now applies the release’s ten-point penalty to sixteen more moves. Recover, Rest, Roost, Fresh Snack and HealingLight check the user’s exact maximum HP. Rain Dance, Sunny Day, Sandstorm and Hail check the active field weather even when its effects are suppressed. Reflect, Light Screen and Safeguard check the trainer’s side. Supersonic, Confuse Ray and Sweet Kiss check the target’s confusion and Safeguard. Swagger checks only confusion. The emulator adds 168 score and next-draw cases. Three two-turn battles check the trainer’s own screens, the player’s Safeguard and the change from Drought to rain. [Pinned Basic predicates](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/redundant.asm)

Suite 3 move-scoring batches now target 48 distinct source moves per commit. This batch covers the last 26 Basic moves and the 22 Ice and Dark moves in Types. Basic checks active effects and their owners, hazard limits, party HP, gender, and Speed under Trick Room. On a Speed tie it spends one draw before the Smart layer runs. The release checks other party slots by HP, so an Egg with nonzero HP counts for Roar. The emulator checks that case, a trainer with no reserves, and the second turn after Focus Energy or Leech Seed. [Basic scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/redundant.asm)

Types gives a super-effective damaging move one point. It penalizes a resisted move only when another usable attack has a different listed type. Soundproof and Bulletproof consult the trainer’s previous selection. The 936 Types cases cover the normal and Inverse charts, mixed and unavailable slots, and ability suppression. At two badges Joey picks Ice Beam against Dragonite and Crunch against Slowpoke. The combined Basic and Smart probe now runs 5,395 scoring and next-draw cases. [Types scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L137-L221)

The next 48 moves cover all 17 Fighting, 10 Ghost and 21 Psychic moves. An immunity costs ten points even for a status move. Foresight, Scrappy and Mind’s Eye let Fighting moves hit Ghosts. Ring Target removes a type immunity while preserving the target’s other type matchup. The 3,030 Types cases use the source’s normal and Inverse tables. Once Foresight identifies Annihilape, Joey prefers Brick Break. A Ring Target changes his choice from Shadow Ball to Psychic against Umbreon and from Brick Break to Shadow Ball against Wyrdeer. [Source type matchups](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/effect_commands.asm#L1720-L1835)

The next batch adds 12 Flying, eight Bug, eight Steel, eight Rock, nine Poison, and the three moves listed as unknown (Hidden Power, Metronome and Struggle). The Types layer uses Hidden Power’s listed type. A trainer with Fairy Hidden Power scores it neutral against Heracross and chooses Aerial Ace. Against Umbreon, Safety Goggles change the trainer’s choice from PoisonPowder to Dark Pulse. For this decision the source checks the target’s Grass typing, Safety Goggles and active Overcoat even when the attacker has Corrosion. The emulator checks 5,055 type-scoring cases and compares the scores and selected moves in six additional trainer battles. [AI scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L137-L221) · [Powder matchup](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/effect_commands.asm#L1720-L1748)

The next 48 moves cover all 31 damaging Normal moves, six Dragon moves, seven Fairy moves and four Grass status moves. The Types layer scores Explosion against the target’s active Damp ability. Pinsir picks Rock Slide against Quagsire with Damp and picks Explosion with Mold Breaker. The trainer’s Dragon Rage gets the immunity penalty against Clefable until Ring Target removes it. Spore keeps its neutral score against Marill with Sap Sipper, while Safety Goggles cost it ten points. Against Annihilape, Sylveon scores Hyper Voice using its listed Normal type even with Pixilate and chooses Moonblast. The emulator compares 7,187 type-scoring cases and checks eight additional trainer battles. [Types scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L137-L221) · [Ability checks](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/abilities.asm#L863-L949)

This batch adds all 39 Normal status moves, eight Ground moves and Rain Dance. Against Annihilape, the Types layer now penalizes both Foresight and Brick Break before identification. Ground checks whether the target is airborne separately from the type chart. Against Zapdos, a trainer prefers Quick Attack to Earthquake and Spikes, then prefers Earthquake when Zapdos holds Iron Ball or Ring Target. Mold Breaker removes Weezing’s Levitate immunity. A held Air Balloon still blocks Ground. Rain Dance receives the usual resistance penalty against Water Absorb Vaporeon when Earthquake is available. The emulator checks 9,229 score cases on the normal and Inverse charts and nine additional trainer battles. [Airborne checks and type matchups](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/effect_commands.asm#L1611-L1719) · [Types scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L137-L221)

The last 41 Types moves cover all ten Fire moves, nine Electric moves, ten damaging Grass moves and twelve damaging Water moves. Flash Fire also blocks Sunny Day and Will-O-Wisp, and Lightning Rod blocks Thunder Wave. Against Water Absorb Quagsire, the trainer chooses Rock Slide. After Quagsire protects itself, the trainer scores Surf as neutral and chooses it on the next turn. The next seven Status moves are Sing, Hypnosis, Spore, Sleep Powder, Supersonic, Confuse Ray and Sweet Kiss. The Twins begin penalizing Hypnosis against Insomnia at four badges. Youngster Joey already does so at two badges through his class. The emulator checks 12,117 Types and Status scoring cases. [Ability checks](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/abilities.asm#L863-L949) · [Status scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2476-L2621)

Status now covers Toxic, PoisonPowder, Thunder Wave, Stun Spore, Glare, Will-O-Wisp and Attract. Poison and paralysis check the move matchup as well as the target’s type and ability. Burn checks Fire typing and Water Veil. Attract checks Oblivious. The trainer can discourage the same move in both Types and Status. Risky adds five points when predicted damage exceeds the target’s current HP. This batch covers all 32 ordinary-hit moves, six priority moves, Hyper Beam, Giga Impact and Explosion. Explosion skips the damage check above half HP. At or below half HP it proceeds on random bytes 200–255. In a trainer battle, Staryu gains the knockout bonus for Surf against a 60-HP Smeargle at eight badges. At 61 HP the move receives its ordinary score. The GBA probe checks 12,773 Types and Status cases and 481 Risky cases. The original v3.2.3 ROM also reproduced the 481 Risky cases with controlled random bytes and 268 Status cases using release items. [Status and Risky scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2476-L2690) · [Knockout damage prediction](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2310-L2434)

The 48 additional attacks in Risky include 12 with a flinch effect, eight that can lower Special Defense, seven that can paralyze, six that can confuse, six that drain HP, five that can burn and four that can poison. Sheer Force raises the predicted damage of the 42 attacks with a secondary-effect roll. The six draining moves use their ordinary damage even against Liquid Ooze. In battle, Feraligatr with Sheer Force gets the knockout bonus for Water Pulse against a 53-HP Smeargle. The bonus disappears at 54 HP or with Torrent at full health. The GBA probe and the original v3.2.3 ROM check 1,159 Risky cases, including exact HP boundaries, immunity, disabled slots and random draw counts. [Knockout scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2622-L2686) · [Sheer Force effect check](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/effect_commands.asm#L6668-L6703)

Risky now covers another 48 attacks, including both two-strike moves and Magnitude. The source combines the two strikes before applying Technician and skips Parental Bond’s extra damage for those moves. It assigns Magnitude 70 power without a random draw. Against a Psyduck with 100 Defense, a level-50 Technician Persian with 100 Attack gets the five-point bonus for Double Kick at 40 HP. At 41 HP it loses the bonus. With the same Attack, Parental Bond Kangaskhan gets the bonus for Magnitude at 39 HP and for Bonemerang at both 39 and 40 HP. The context probe checks 1,819 Risky cases against the original ROM, including the HP boundaries and the next random draw. [Source damage prediction](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2310-L2434)

Risky now includes the last 39 damaging moves. The GBA and pinned release probes check 2,290 Risky cases. The five multi-hit attacks consume a hit-count draw even against an immune target. Skill Link skips that draw. The trainer estimates three hits with Skill Link and four with Loaded Dice, including when the holder has Skill Link. The release's `inc b` instruction overwrites the zero flag from its Skill Link comparison. [Source damage prediction](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2310-L2434)

The first Aggressive batch covers Tackle, Scratch, Quick Attack, Surf, Water Gun, Bite, Ember, Vine Whip and ThunderShock. It keeps the last slot among tied attacks and penalizes each lower-ranked attack by one point, or eleven on immunity. Status moves, Counter, Mirror Coat and disabled slots are excluded from ranking. A moveset containing another usable damaging candidate still awaits its Aggressive port. That batch verified 89 comparisons. At eight badges Staryu selects Surf over Quick Attack even when Surf's predicted damage exactly equals the target's HP. [Source Aggressive scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2206-L2308)

The second Aggressive batch adds the next 48 eligible attacks in release move order, from Acrobatics through Close Combat. The GBA probe and the original v3.2.3 ROM check all 3,249 ordered pairs among the 57 covered attacks and 24 additional combinations. In one comparison, Hydro Pump wins against Pin Missile on a Water target. Loaded Dice changes the winner to Pin Missile. In live eight-badge trainer battles, Technician Persian picks Double Kick against Smeargle and Aerial Ace against Gengar. [Source ranking and damage estimation](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2206-L2434)

The third Aggressive batch covers the next 48 eligible attacks, from Low Kick through Explosion. The scoring probe checks all 11,025 ordered pairs among the 105 covered attacks and 40 additional combinations against the original v3.2.3 ROM. At eight badges, a level-50 Gengar scores Seismic Toss and Night Shade at 50 damage each against Drowzee and selects Night Shade from the later slot. Against Smeargle, Gengar selects Seismic Toss and applies the eleven-point immunity penalty to Night Shade. [Source ranking and fixed-damage estimates](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2206-L2388)

The fourth Aggressive batch covers 48 attacks from Fury Strikes through Rapid Spin. The probe checks all 23,409 ordered pairs among the 153 covered attacks and 63 additional combinations against Polished Crystal v3.2.3. In eight-badge trainer battles, level-50 Raticate chooses Super Fang over Seismic Toss when Smeargle has 100 HP. Both moves predict 50 damage, so the later slot wins. At 99 HP, Super Fang predicts 49 damage and Raticate chooses Seismic Toss. [Source ranking and fixed-damage estimates](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2206-L2388)

The final Aggressive batch covers the 21 remaining attacks from Shadow Claw through Struggle. The release and GBA probes agree on all 30,276 ordered pairs and 70 additional cases, including Knock Off with a held item, Hidden Power with different DVs, and Struggle against Ghost. Counter and Mirror Coat are excluded by the source. [Source Aggressive scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/scoring.asm#L2206-L2388)

In 27 trainer singles, a sleeping Smeargle uses Sleep Talk with one eligible attack and two excluded charging moves. The trainer observes Sleep Talk when it is announced, then the called attack when its own announcement runs. The tests read the four revealed-move slots on both announcements. [Source move history](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/used_move_text.asm) · [Source Sleep Talk selection](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/sleep_talk.asm)

After an opponent faints, the release ranks the surviving reserves in party order. Each reserve supplies its own attacks, held item and ability. For defense, `GetSwitchScores` reads the same two `wBaseType` bytes for every candidate. Its call to `GetAbility` preserves that buffer. Ordinary EXP leaves the final recipient's base types there. A level-100 recipient receives only EVs, which load the defeated species. Returning from an in-battle evolution reloads the active player's species. [Replacement selection](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/switch.asm#L1-L108) · [Ability lookup](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/home/pokemon.asm#L231-L272) · [EXP recipient](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/core.asm#L6589-L6601) · [EV yield](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/core.asm#L6995-L7006).

The replacement probe checks the first 48 damaging moves in release order, Acrobatics through Blizzard, plus five controls. Every party includes a fainted reserve. Two battles give Psyduck both Water Gun and Ice Punch. When Psyduck reveals Water Gun, Joey sends Quagsire with Water Absorb. When Psyduck reveals Ice Punch, Quagsire ties with the earlier Rattata and Joey sends Rattata. The Exp. Share controls check the score after an off-field Tangela receives EXP and after a level-100 Tangela receives only EVs. In the Sprout Tower campaign replay, Elder Li replaces Hoothoot with Bellsprout before Gastly. The replay heals Totodile earlier to survive Vine Whip.

The second replacement batch covers the next 48 damaging moves in release order, Psybeam through Dream Eater. Against Psyduck, each competes with Water Gun so the test can distinguish a resisted attack from a neutral one by its winning score. Six more battles test reserve moves and the player's ability or held item. Dig loses to Tackle against Levitate Weezing and wins when Weezing holds an Iron Ball. Against Ursaluna, Rock Blast ties Rock Throw with Guts and loses to it with Bulletproof. A reserve with four status moves scores as neutral. A reserve with Thunder in its fourth slot receives the Electric matchup bonus even at zero PP. The Suite 3 report compares all 107 GBA results with the slots and scores recorded from the original ROM. [Release matchup scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/switch.asm#L108-L277) · [Recorded replacement choices](fixtures/battle_logic/trainer_replacements.json)

The third replacement batch covers 48 attacks from Poison Jab through Steel Wing. Against Gengar with Cursed Body, Tackle provides an immune comparison. The 48 battles exercise all four offensive matchup scores, including type immunity on Super Fang and the combined Ghost and Poison resistance to Bug Bite. Eight additional battles test ability changes. For example, Joey sends the reserve with Water Pulse against Levitate Gengar when his Pinsir has Hyper Cutter. He sends Pinsir with Bonemerang when it has Mold Breaker. The other pairs check Explosion against Damp, Hyper Voice against Soundproof, and Energy Ball against Bulletproof. The GBA report checks 163 choices and scores against the release ROM, covering 144 of its 176 damaging moves. [Source switch scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/switch.asm#L108-L277) · [Recorded replacement choices](fixtures/battle_logic/trainer_replacements.json)

The final replacement batch covers the 32 remaining attacks, Return through Struggle, against Water/Fairy Azumarill. All 176 damaging moves now have a live post-knockout replacement case. Eight additional matchups run once against Joey and once against Inver. Joey selects Aqua Jet against Pidgeot. Inver selects Magnitude, and goes back to Aqua Jet when Pidgeot holds an Air Balloon. Hidden Power and Struggle retain their neutral matchup in the replacement calculation. The GBA probe confirms that the lead fainted before reading the new party slot and score in each of the 211 battles. [Release switch scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/switch.asm#L108-L277) · [Inverse type chart](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/data/types/inverse_type_matchups.asm)

The first status-move batch covers 48 of the 79 status moves, from Swords Dance through Rest. For each move, Joey prefers the reserve that knows only that move over one that also knows Water Gun against Psyduck. Eight more battles vary how much Joey has seen of Chinchou's moveset and which ability his Lanturn has. Repeating Agility leaves three distinct moves known after Water Gun, so Joey still sends Volt Absorb Lanturn. Revealing Light Screen instead fills the fourth slot, so Joey sends Rattata. Water Absorb Lanturn wins that same four-move comparison. The probe checks the move history in GBA battle memory and compares all 267 replacement choices and scores with the release. [Move history](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/used_move_text.asm#L52-L102) · [Known and inferred attacks](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/switch.asm#L131-L183)

The final 31 status moves run from Bulk Up through Nasty Plot. Each has two post-knockout battles with identical parties. Against Psyduck, Joey sends the Rattata that knows only the status move. In an inverse battle, Water Gun is super effective, so Inver sends the Rattata that also knows Water Gun. The winning score is 10 in both battles. The report checks that all 255 release moves have a named replacement case and compares the selected reserve and score in all 329 cases with the release ROM. Voluntary switches and pivots remain open. [Replacement scoring](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/ai/switch.asm#L108-L277) · [Recorded choices](fixtures/battle_logic/trainer_replacements.json)

To reproduce the reference results, install PyBoy and run `python3 tools/polished_port/scripts/record_trainer_replacements.py polishedcrystal-3.2.3.gbc polishedcrystal-3.2.3.sym` from the repository root. The recorder verifies both release files by SHA-256 and replays each selected move through `UpdateUsedMoves` before calling `GetSwitchScores`. [Recorded replacement choices](fixtures/battle_logic/trainer_replacements.json)

When the player transforms, the trainer learns the four copied moves after the transformation message and before the copied ability activates. Imposter on entry follows the same rule. When an opposing Ditto transforms, the trainer learns the player's moves individually as the player announces them. The GBA probe covers 48 release moves, from Acrobatics through Supersonic, in twelve four-move sets. Each set runs once for the player's Transform, once for the player's Imposter and once for the opposing trainer's Imposter. Three additional battles check that Armored Mewtwo blocks the copy. A failed manual Transform still reveals that the player used Transform. [Release Transform](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/transform.asm#L1-L34) · [Move reveal and ability order](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/transform.asm#L153-L191) · [Imposter entry](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/abilities.asm#L314-L319)

The next Transform batch covers Sonic Boom through Hone Claws, bringing coverage to 96 release moves across 75 trainer battles. After opposing Imposter activates, the probe restores the same first-turn move menu and selects each occupied slot in turn. Each selection must reveal just the announced move. For example, choosing Hypnosis from the final four-move set leaves Confusion, Psychic and Hone Claws hidden. The opposing Ditto starts asleep in these trials so its copied moves cannot interrupt the player's announcement. [Release move history](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/used_move_text.asm#L1-L13) · [Transform reveal](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/transform.asm#L160-L178)

The third Transform batch covers Agility through Transform, bringing coverage to 144 release moves across 111 trainer battles. When the player selects Metronome, the trainer records Metronome and then the move it calls. When the player selects Transform against a Ditto that has already used Imposter, the move fails and the trainer's history contains only Transform when the next turn begins. [Release Metronome](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/metronome.asm#L14-L36) · [Transform failure](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/transform.asm#L1-L7)

The fourth Transform batch covers Water Pulse through Zap Cannon. The probe now checks 192 of the 255 release moves across 147 trainer battles. If the opponent answers Transform with Explosion and ends the battle, the probe checks the four copied moves at battle end. After an opposing Ditto activates Imposter, the player can use Conversion and choose Bulk Up to become Fighting-type. At the next turn the trainer's move history still contains only Conversion. [Release Conversion choice](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/conversion.asm#L84-L118) · [Type change](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/conversion.asm#L164-L191)

The fifth Transform batch covers Foresight through Rain Dance, bringing coverage to 240 of the 255 release moves across 183 trainer battles. After the opposing Ditto uses Imposter, an awake Smeargle uses Sleep Talk, then Heal Bell, then Sleep Talk again. Both attempts at Sleep Talk fail. The trainer remembers Sleep Talk in the first slot and Heal Bell in the second. Attract and Return stay hidden. [Release move history](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/used_move_text.asm#L52-L105) · [Sleep Talk status check](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/sleep_talk.asm#L1-L10)

The final Transform batch covers Sunny Day through Struggle. All 255 release moves are now checked across 195 trainer battles. The last set uses three moves and leaves the fourth slot empty. In a separate sequence after opposing Imposter, the player spends the last PP of Sunny Day, Crunch, Mirror Coat and Nasty Plot. Choosing Fight again forces Struggle. The trainer then remembers Crunch, Mirror Coat, Nasty Plot and Struggle in that order. [Release move selection](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/core.asm#L4968-L4979) · [Forced Struggle](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/core.asm#L5225-L5234) · [Four-move history](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/used_move_text.asm#L52-L100)

The first Baton Pass move-history batch covers Acrobatics through Supersonic in 24 trainer battles. Ditto enters with Imposter and copies Splash, two of the 48 tested moves, and Baton Pass. When the trainer passes from Smeargle to Magikarp, the trainer remembers all four moves. When Ditto passes to Psyduck, the four moves remain known at the party menu and clear by Psyduck's first action menu. Growl then becomes the only known move. [Release switch cleanup](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/core.asm#L1144-L1197) · [Recording announced moves](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/used_move_text.asm#L1-L13)

The second Baton Pass batch adds Sonic Boom through Hone Claws, bringing move-history coverage to 96 of the 255 release moves across 48 trainer battles. In every battle, Psyduck now passes back to Ditto after using Growl. At the party menu, the trainer remembers Growl and Baton Pass in that order. By Ditto's next action menu, Imposter has copied Magikarp's Splash. Both Ditto's move list and the trainer's knowledge contain Splash with three empty slots. [Release switch cleanup](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/core.asm#L1185-L1197) · [Transform reveal](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/transform.asm#L164-L178)

The third Baton Pass batch adds Agility through Transform, bringing move-history coverage to 144 of the 255 release moves across 72 trainer battles. After Smeargle passes to Magikarp, Ditto can use its copied Metronome. The called move displaces Splash from the trainer's four remembered moves. Flash Cannon, Metronome, Baton Pass and the called move stay in that order until the player selects Psyduck. In the Brave Bird and Transform battle, Ditto can instead use Transform a second time against Magikarp. Both Ditto's move list and the trainer's memory then contain only Splash. [Release Metronome selection](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/metronome.asm#L14-L36) · [Full move history](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/used_move_text.asm#L52-L100) · [Transform eligibility and reveal](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/transform.asm)

The fourth Baton Pass batch adds Water Pulse through Zap Cannon, bringing move-history coverage to 192 of the 255 release moves across 96 trainer battles. When Ditto copies Splash in slots one and three, using each copy spends only that slot's PP. The trainer remembers both copies until Ditto passes. In the Bulk Up and Conversion battle, choosing Bulk Up in the Conversion menu makes Ditto Fighting-type and leaves its stats unchanged. Using Bulk Up on the next turn raises Attack and Defense by one stage each. After Baton Pass, Psyduck has both boosts, its own Water type and an empty move history. [PP consumption by slot](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/effect_commands.asm#L1123-L1170) · [Conversion type choice](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/conversion.asm#L164-L191) · [Baton Pass and incoming types](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/core.asm#L1185-L1300)

The fifth Baton Pass batch adds Foresight through Rain Dance, bringing move-history coverage to 240 of the 255 release moves across 120 trainer battles. In the DragonBreath battle, Ditto copies Baton Pass in slots three and four. Choosing either slot from the same turn spends only its own PP. The trainer remembers both copies at the party menu and starts with an empty move history when Psyduck enters. In the Rain Dance battle, Ditto starts rain on the turn Smeargle passes to Magikarp. Four turns of rain remain. The countdown reaches three as Ditto passes to Psyduck, two after Growl, and one as Psyduck passes back. After Ditto uses Splash, the rain ends and the trainer remembers only Splash. [PP by selected slot](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/effect_commands.asm#L1123-L1170) · [Baton Pass cleanup](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/core.asm#L1184-L1197) · [Rain Dance duration](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/weather.asm#L5-L27) · [End-of-turn weather](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/endturn.asm#L224-L251)

The final Baton Pass batch adds Sunny Day through Struggle. The trainer move-history probe now covers all 255 release moves across 128 battles and checks the initial PP in every copied slot. The final Smeargle has Splash, Struggle, Baton Pass and an empty fourth slot. The port previously gave copied Struggle its base 1 PP. Transform and Imposter now give it the release's 5 PP under Polished Crystal battle rules. After Smeargle passes to Magikarp, Ditto can select Struggle. The hit damages Magikarp, costs Ditto one quarter of its maximum HP rounded down, and leaves Struggle at 5 PP. The trainer still remembers the three moves until Ditto passes to Psyduck. [Copied PP](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/move_effects/transform.asm#L105-L123) · [Struggle PP exemption](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/effect_commands.asm#L1123-L1132) · [Struggle recoil](https://github.com/Rangi42/polishedcrystal/blob/3fa43192379df5c3e7b09a08e4d5d79af4f02f42/engine/battle/effect_commands.asm#L5896-L5935)

The battle picture converter reads the pinned picture, palette and animation pointer tables. It places the original 40-, 48- or 56-pixel front pictures and 48-pixel back pictures in GBA OBJ tiles. The connected white background becomes transparent, with enclosed white kept in the palette. The picture probe compares OBJ VRAM during playback and checks the static backs, both palettes, summary Egg cycle thresholds and an unmapped Expansion control. Move-effect graphics, cries and whole-scene timing remain open.

The battle contexts probe exercises 640 Setup cases, including Ghost Curse, Focus Energy, turn order, unavailable slots and the next RNG draw. It also spends Pay Day against a Focus Sash holder and checks the wallet and five link records after four Flash reloads. A separate static legendary encounter checks the displayed introduction and attempts all three escape actions with a Ghost holding Smoke Ball.

The rewards probe exercises 70 Pay Day cases, including the Amulet Coin saturation, three-byte carry and the seven-digit wallet ceiling. Four playable outcomes scatter coins with Pay Day before the battle ends. Win and capture award the doubled coins once, escape leaves the wallet intact, and loss uses the nine-badge party's highest level, including an Egg. The probe checks the wallet after a cartridge reset in all four cases. The source prints only the low six decimal digits of a large Pay Day payout.

The combined run requires the production contexts report, the Dusk Ball map test
and recorded and live two-player Conversion alongside the existing campaign and catalogs.
The serial probe connects two emulated GBAs, negotiates the protocol over the cable,
retries an invalid guest choice and checks both battlers' Tackle PP on the following turn.
The contexts probe verifies 127 seeded reward cases, 15 trainer medicine decisions,
96 wild and scripted encounters, all 280 adjacent and random-jump cases with the player on Route 29, and every possible roaming encounter byte. Four Flash reloads cover win, capture, escape and defeat. Capture checks the caught Pokémon in the party and Honey in the bag.

## Completed milestone and next suite

The consolidated Suite 2 pass requested from `8e340802` and resumed from
`2f285962` is complete as an implementation milestone. Its source scope remains
actions, damage, moves, status, abilities, items, switching and fainting. The
complete move/command, ability/item and switching/fainting ledgers provide the
source interpretations, live bindings and distinguishing evidence. None of
these mechanical obligations was reassigned to Suite 3.

`SUITE2_VALIDATION.json` records the complete source/native runs, reviewed shared
fixture, AI performance controls, source guards, reproducibility, ARM probes,
both shipping builds and production/campaign/Save/reset/Continue checks. The
associated Actions run verifies the exact published implementation commit.
Inventory counts and passing tests are supporting evidence for the reconciliation.

Nineteen unused effect constants are true default-build inventory exclusions.
The reachable weight-one/Light Metal nontermination is a deliberate terminating
deviation, retained in the closure record and final parity assessment. Source
selectable mechanics were included despite their default-disabled settings.

The **next planned implementation suite is Suite 3**, with the six original
domains and work listed above. Suite 1 retains its implemented-foundations status;
complete battle parity and the strict completeness gate remain OPEN.

## Ownership and evidence

`manifests/battle_completion_suites.json` assigns all fifteen major domains
exactly once by primary completion owner. Shared foundations can be implemented
in an earlier suite; that does not close their owner's remaining obligations.
New gaps go into one of these three suites, never an unplanned fourth suite.
The authenticated inventory in `manifests/battle_suite.json` remains the full,
conservative audit universe, including unused source variants.

Closure requires a source anchor and interpretation, live target binding,
success/failure/boundary tests and optional-feature controls. Generic native
regressions and source-only fixtures are supporting evidence. Complete battle
parity remains OPEN until Suite 3 closes the remaining ledger.
