#ifndef PS3SCALE_PS2_AUTO_ENHANCER_H
#define PS3SCALE_PS2_AUTO_ENHANCER_H

#include "ps3scale/ps2_config.h"

typedef enum ps3scale_ps2_auto_action {
    PS3SCALE_PS2_AUTO_UNSUPPORTED_HARDWARE = 0,
    PS3SCALE_PS2_AUTO_IDENTITY_UNAVAILABLE,
    PS3SCALE_PS2_AUTO_INVALID_TARGET,
    PS3SCALE_PS2_AUTO_KEEP_EXISTING_CONFIG,
    PS3SCALE_PS2_AUTO_BUILD_LOCAL_PROFILE,
    PS3SCALE_PS2_AUTO_NO_SAFE_PROFILE
} ps3scale_ps2_auto_action_t;

typedef struct ps3scale_ps2_auto_input {
    int platform_supported;
    int identity_valid;
    int target_valid;
    int existing_config;
    unsigned requested_flags;
    unsigned supported_flags;
} ps3scale_ps2_auto_input_t;

typedef struct ps3scale_ps2_auto_plan {
    ps3scale_ps2_auto_action_t action;
    unsigned config_flags;
} ps3scale_ps2_auto_plan_t;

/*
 * Offline-only automatic plan:
 * - Existing valid CONFIG files are preserved.
 * - The exact user-selected allow-listed options are generated locally only
 *   when every requested command is supported by the detected netemu firmware.
 * - Advanced instruction-cache optimization is never selected by default.
 * - The automatic planner never downloads NET, CUSTOM, or ENC files.
 * Exact game-specific CONFIG downloads remain a separate, explicit menu action.
 */
int ps3scale_ps2_auto_plan_build(
    const ps3scale_ps2_auto_input_t *input,
    ps3scale_ps2_auto_plan_t *plan);

#endif
