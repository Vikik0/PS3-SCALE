#ifndef PS3SCALE_WEBMAN_H
#define PS3SCALE_WEBMAN_H

#include "ps3scale/game.h"

enum {
    PS3SCALE_WEBMAN_ERROR_INVALID_REQUEST = -10,
    PS3SCALE_WEBMAN_ERROR_NETWORK_INIT = -11,
    PS3SCALE_WEBMAN_ERROR_SOCKET = -12,
    PS3SCALE_WEBMAN_ERROR_CONNECT = -13,
    PS3SCALE_WEBMAN_ERROR_SEND = -14,
    PS3SCALE_WEBMAN_ERROR_RESPONSE = -15,
    PS3SCALE_WEBMAN_ERROR_HTTP_STATUS = -16
};

/* Returns 0 only when the local webMAN MOD HTTP service responds. */
int ps3scale_webman_available(void);

/* Returns 0 only when the local PS3MAPI HTTP endpoint responds. */
int ps3scale_webman_ps3mapi_available(void);

/* Starts PS3MAPI through webMAN when it is not already active. */
int ps3scale_webman_ensure_ps3mapi(void);

/*
 * Ask webMAN MOD to launch the selected title with a hardware-selected PS2
 * emulator. For PS2 ISO games, ps2_emulator may be NULL (webMAN default),
 * "ps2_netemu.self" or "ps2_emu.self". The caller must select the emulator
 * from positively identified hardware. Non-PS2 launch routes are unchanged.
 * Returns a PS3SCALE_WEBMAN_ERROR_* code on failure. Bounded network I/O:
 * call from a worker.
 */
int ps3scale_webman_start_game_with_emulator(
    const ps3scale_game_t *game, const char *ps2_emulator);

/* Safe hardware-agnostic wrapper; PS2 emulator selection stays with webMAN. */
int ps3scale_webman_start_game(const ps3scale_game_t *game);

/* Ask webMAN MOD to launch an installed application by its validated Title ID. */
int ps3scale_webman_start_app(const char *title_id);

#endif
