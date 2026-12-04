#include "ps3scale/ps2_auto_enhancer.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static ps3scale_ps2_auto_plan_t evaluate(
    int netemu, int identity, int target, int existing, int l2h)
{
    ps3scale_ps2_auto_input_t input;
    ps3scale_ps2_auto_plan_t plan;
    memset(&input, 0, sizeof(input));
    memset(&plan, 0xA5, sizeof(plan));
    input.platform_supported = netemu;
    input.identity_valid = identity;
    input.target_valid = target;
    input.existing_config = existing;
    input.l2h_supported = l2h;
    assert(ps3scale_ps2_auto_plan_build(&input, &plan) == 0);
    return plan;
}

int main(void)
{
    ps3scale_ps2_auto_plan_t plan;
    ps3scale_ps2_auto_input_t input;

    plan = evaluate(0, 1, 1, 0, 1);
    assert(plan.action == PS3SCALE_PS2_AUTO_UNSUPPORTED_HARDWARE);
    assert(plan.config_flags == 0);

    plan = evaluate(1, 0, 1, 0, 1);
    assert(plan.action == PS3SCALE_PS2_AUTO_IDENTITY_UNAVAILABLE);

    plan = evaluate(1, 1, 0, 0, 1);
    assert(plan.action == PS3SCALE_PS2_AUTO_INVALID_TARGET);

    plan = evaluate(1, 1, 1, 1, 1);
    assert(plan.action == PS3SCALE_PS2_AUTO_KEEP_EXISTING_CONFIG);
    assert(plan.config_flags == 0);

    plan = evaluate(1, 1, 1, 0, 1);
    assert(plan.action == PS3SCALE_PS2_AUTO_BUILD_SAFE_L2H_PROFILE);
    assert(plan.config_flags == PS3SCALE_PS2_CFG_ENABLE_L2H);

    /* No local L2H support means no offline profile is safe to generate. */
    plan = evaluate(1, 1, 1, 0, 0);
    assert(plan.action == PS3SCALE_PS2_AUTO_NO_SAFE_PROFILE);
    assert(plan.config_flags == 0);

    /* Classics have no generic plaintext fallback; an ENC is never synthesized. */
    plan = evaluate(1, 1, 1, 0, 0);
    assert(plan.action == PS3SCALE_PS2_AUTO_NO_SAFE_PROFILE);

    memset(&input, 0, sizeof(input));
    assert(ps3scale_ps2_auto_plan_build(NULL, &plan) == -1);
    assert(ps3scale_ps2_auto_plan_build(&input, NULL) == -1);

    puts("PS3 SCALE PS2 offline auto-enhancer tests: PASS");
    return 0;
}
