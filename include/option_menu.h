#ifndef GUARD_OPTION_MENU_H
#define GUARD_OPTION_MENU_H

void CB2_InitOptionMenu(void);
#if POLISHED_JOHTO_DEMO
void CB2_InitPolishedInitialOptions(void);
void ApplyPolishedInitialOptions(void);
#endif
u8 GetBattleStyleOption(void);
void SetBattleStyleOption(u8 style);

#endif // GUARD_OPTION_MENU_H
