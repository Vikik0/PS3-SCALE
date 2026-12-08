#include "ps3scale/ps2_auto_enhancer.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static ps3scale_ps2_auto_plan_t evaluate(
    int netemu, int identity, int target, int existing,
    unsigned requested, unsigned supported)
{
    ps3scale_ps2_auto_input_t input;
    ps3scale_ps2_auto_plan_t plan;
    memset(&input, 0, sizeof(input));
    memset(&plan, 0xA5, sizeof(plan));
    input.platform_supported = netemu;
    input.identity_valid = identity;
    input.target_valid = target;
    input.existing_config = existing;
    input.requested_flags = requested;
    input.supported_flags = supported;
    assert(ps3scale_ps2_auto_plan_build(&input, &plan) == 0);
    return plan;
}

int main(void)
{
    ps3scale_ps2_auto_plan_t plan;
    ps3scale_ps2_auto_input_t input;
    const unsigned safe_flags =
        PS3SCALE_PS2_CFG_ENABLE_L2H |
        PS3SCALE_PS2_CFG_DISABLE_SMOOTHING;
    const unsigned advanced_flags =
        safe_flags | PS3SCALE_PS2_CFG_SKIP_ICACHE;

    plan = evaluate(0, 1, 1, 0, safe_flags, safe_flags);
    assert(plan.action == PS3SCALE_PS2_AUTO_UNSUPPORTED_HARDWARE);
    assert(plan.config_flags == 0);

    plan = evaluate(1, 0, 1, 0, safe_flags, safe_flags);
    assert(plan.action == PS3SCALE_PS2_AUTO_IDENTITY_UNAVAILABLE);

    plan = evaluate(1, 1, 0, 0, safe_flags, safe_flags);
    assert(plan.action == PS3SCALE_PS2_AUTO_INVALID_TARGET);

    plan = evaluate(1, 1, 1, 1, advanced_flags, advanced_flags);
    assert(plan.action == PS3SCALE_PS2_AUTO_KEEP_EXISTING_CONFIG);
    assert(plan.config_flags == 0);

    plan = evaluate(1, 1, 1, 0,
                    PS3SCALE_PS2_CFG_ENABLE_L2H,
                    PS3SCALE_PS2_CFG_ENABLE_L2H);
    assert(plan.action == PS3SCALE_PS2_AUTO_BUILD_LOCAL_PROFILE);
    assert(plan.config_flags == PS3SCALE_PS2_CFG_ENABLE_L2H);

    /* The opt-in cache experiment is included only when explicitly selected. */
    plan = evaluate(1, 1, 1, 0, advanced_flags, advanced_flags);
    assert(plan.action == PS3SCALE_PS2_AUTO_BUILD_LOCAL_PROFILE);
    assert(plan.config_flags == advanced_flags);

    /* A requested command unsupported by this firmware blocks the profile. */
    plan = evaluate(1, 1, 1, 0,
                    PS3SCALE_PS2_CFG_SKIP_ICACHE,
                    PS3SCALE_PS2_CFG_ENABLE_L2H);
    assert(plan.action == PS3SCALE_PS2_AUTO_NO_SAFE_PROFILE);
    assert(plan.config_flags == 0);

    /* No selected options and unknown flag bits are never auto-generated. */
    plan = evaluate(1, 1, 1, 0, 0u, advanced_flags);
    assert(plan.action == PS3SCALE_PS2_AUTO_NO_SAFE_PROFILE);
    plan = evaluate(1, 1, 1, 0, 0x80000000u, 0x80000000u);
    assert(plan.action == PS3SCALE_PS2_AUTO_NO_SAFE_PROFILE);

    memset(&input, 0, sizeof(input));
    assert(ps3scale_ps2_auto_plan_build(NULL, &plan) == -1);
    assert(ps3scale_ps2_auto_plan_build(&input, NULL) == -1);

    puts("PS3 SCALE PS2 offline auto-enhancer tests: PASS");
    return 0;
}
