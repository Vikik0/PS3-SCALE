#ifndef PS3SCALE_PS2_AUTO_ENHANCER_H
#define PS3SCALE_PS2_AUTO_ENHANCER_H

#include "ps3scale/ps2_config.h"

typedef enum ps3scale_ps2_auto_action {
    PS3SCALE_PS2_AUTO_UNSUPPORTED_HARDWARE = 0,
    PS3SCALE_PS2_AUTO_IDENTITY_UNAVAILABLE,
    PS3SCALE_PS2_AUTO_INVALID_TARGET,
    PS3SCALE_PS2_AUTO_KEEP_EXISTING_CONFIG,
    PS3SCALE_PS2_AUTO_DOWNLOAD_VERIFIED_GAME_CONFIG,
    PS3SCALE_PS2_AUTO_BUILD_SAFE_L2H_PROFILE,
    PS3SCALE_PS2_AUTO_NO_SAFE_PROFILE
} ps3scale_ps2_auto_action_t;

typedef struct ps3scale_ps2_auto_input {
    int platform_supported;
    int identity_valid;
    int target_valid;
    int existing_config;
    int game_config_available;
    int game_config_verified;
    int l2h_supported;
} ps3scale_ps2_auto_input_t;

typedef struct ps3scale_ps2_auto_plan {
    ps3scale_ps2_auto_action_t action;
    unsigned config_flags;
} ps3scale_ps2_auto_plan_t;

/*
 * Selects the safest automatic per-game path.
 * A verified NET/CUSTOM ISO profile or ENC Classics profile wins; otherwise only the generic L2H hint is
 * generated, and only on a firmware revision known to support command 0x46.
 * Existing CONFIG files are never overwritten by automatic mode.
 */
int ps3scale_ps2_auto_plan_build(
    const ps3scale_ps2_auto_input_t *input,
    ps3scale_ps2_auto_plan_t *plan);

#endif
