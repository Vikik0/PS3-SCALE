#include "ps3scale/ps2_auto_enhancer.h"

int ps3scale_ps2_auto_plan_build(
    const ps3scale_ps2_auto_input_t *input,
    ps3scale_ps2_auto_plan_t *plan)
{
    const unsigned allowed =
        PS3SCALE_PS2_CFG_DISABLE_SMOOTHING |
        PS3SCALE_PS2_CFG_ENABLE_L2H |
        PS3SCALE_PS2_CFG_FRAME_PACING |
        PS3SCALE_PS2_CFG_ENABLE_PRESSURE |
        PS3SCALE_PS2_CFG_SKIP_ICACHE;

    if (!input || !plan)
        return -1;

    plan->action = PS3SCALE_PS2_AUTO_NO_SAFE_PROFILE;
    plan->config_flags = 0;

    if (!input->platform_supported) {
        plan->action = PS3SCALE_PS2_AUTO_UNSUPPORTED_HARDWARE;
        return 0;
    }
    if (!input->identity_valid) {
        plan->action = PS3SCALE_PS2_AUTO_IDENTITY_UNAVAILABLE;
        return 0;
    }
    if (!input->target_valid) {
        plan->action = PS3SCALE_PS2_AUTO_INVALID_TARGET;
        return 0;
    }
    if (input->existing_config) {
        plan->action = PS3SCALE_PS2_AUTO_KEEP_EXISTING_CONFIG;
        return 0;
    }

    /*
     * Use exactly the options selected by the user. The UI derives
     * supported_flags from the positively identified emulator and firmware.
     * Never silently add 0x21: it is an advanced compatibility experiment.
     */
    if (input->requested_flags == 0u ||
        (input->requested_flags & ~allowed) != 0u ||
        (input->requested_flags & ~input->supported_flags) != 0u)
        return 0;

    plan->action = PS3SCALE_PS2_AUTO_BUILD_LOCAL_PROFILE;
    plan->config_flags = input->requested_flags;
    return 0;
}
