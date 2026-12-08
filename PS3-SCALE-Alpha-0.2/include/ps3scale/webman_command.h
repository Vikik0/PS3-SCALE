#ifndef PS3SCALE_WEBMAN_COMMAND_H
#define PS3SCALE_WEBMAN_COMMAND_H

#include <stddef.h>
#include "ps3scale/game.h"

/*
 * Build a validated webMAN launch path. For PS2 ISO games, ps2_emulator may
 * be NULL (webMAN default), "ps2_netemu.self", or "ps2_emu.self". The caller
 * must select a backend from positively identified hardware; invalid emulator
 * selectors are rejected. Non-PS2 launch paths are unchanged.
 */
int ps3scale_webman_build_start_path_for_emulator(
    const ps3scale_game_t *game, const char *ps2_emulator,
    char *output, size_t output_size);

/* Hardware-agnostic safe default: leave PS2 emulator selection to webMAN. */
int ps3scale_webman_build_start_path(const ps3scale_game_t *game,
                                     char *output, size_t output_size);

/* Build a safe /play.ps3?<TITLE_ID> route for an installed companion app. */
int ps3scale_webman_build_app_start_path(const char *title_id,
                                         char *output, size_t output_size);

#endif
