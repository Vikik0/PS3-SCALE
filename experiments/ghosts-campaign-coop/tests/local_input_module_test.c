#include "../client/ps3/local_input.h"
#include "../client/ps3/prx/script_override.h"

#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

int module_start(size_t args, void *argp);
int32_t ghc_local_input_refresh(void);
uint32_t ghc_local_input_connected_mask(void);
uint32_t ghc_local_input_valid_mask(void);
uint32_t ghc_local_input_read_error_mask(void);
uint32_t ghc_local_input_player_frame_valid(uint32_t player_slot);
uint32_t ghc_local_input_player_connected(uint32_t player_slot);
uint32_t ghc_local_input_player_buttons(uint32_t player_slot);
uint32_t ghc_local_input_player_pressed_buttons(uint32_t player_slot);
uint32_t ghc_local_input_player_released_buttons(uint32_t player_slot);
uint32_t ghc_local_input_player_left_stick(uint32_t player_slot);
uint32_t ghc_local_input_player_left_stick_normalized(uint32_t player_slot);
uint32_t ghc_local_input_player_l2_pressure(uint32_t player_slot);
uint32_t ghc_local_input_poll_total(void);
uint32_t ghc_local_input_last_error(void);

static GhcLocalInputSnapshot g_next_snapshot;
static int g_poll_result = GHC_LOCAL_INPUT_OK;

int ghc_local_input_poll_ps3(GhcLocalInputSnapshot *snapshot)
{
    if (!snapshot) return GHC_LOCAL_INPUT_ERROR_ARGUMENT;
    *snapshot = g_next_snapshot;
    return g_poll_result;
}

int32_t ghc_script_override_reload(void)
{
    return (int32_t)GHC_SCRIPT_OVERRIDE_EMPTY;
}

static void set_port(
    GhcLocalInputSnapshot *snapshot,
    uint8_t port,
    uint16_t digital2,
    uint8_t left_x,
    uint8_t l2_pressure
)
{
    uint16_t raw[GHC_PAD_BUTTON_DATA_COUNT] = {0};
    raw[3] = digital2;
    raw[4] = 128u;
    raw[5] = 128u;
    raw[6] = left_x;
    raw[7] = 128u;
    raw[18] = l2_pressure;
    assert(ghc_local_input_decode_port(port, 1u, 24, raw, &snapshot->players[port]) == GHC_LOCAL_INPUT_OK);
    snapshot->connected_mask |= (uint8_t)(1u << port);
    snapshot->connected_count++;
}

static void test_fresh_two_player_frame_is_exposed(void)
{
    ghc_local_input_snapshot_clear(&g_next_snapshot);
    set_port(&g_next_snapshot, 0u, (uint16_t)(1u << 6), 220u, 90u);
    set_port(&g_next_snapshot, 1u, (uint16_t)(1u << 5), 32u, 120u);
    g_poll_result = GHC_LOCAL_INPUT_OK;

    assert(ghc_local_input_refresh() == GHC_LOCAL_INPUT_OK);
    assert(ghc_local_input_valid_mask() == 0x03u);
    assert(ghc_local_input_connected_mask() == 0x03u);
    assert(ghc_local_input_player_frame_valid(1u) == 1u);
    assert(ghc_local_input_player_frame_valid(2u) == 1u);
    assert(ghc_local_input_player_frame_valid(0u) == 0u);
    assert(ghc_local_input_player_frame_valid(3u) == 0u);
    assert(ghc_local_input_player_connected(1u) == 1u);
    assert(ghc_local_input_player_connected(2u) == 1u);
    assert(ghc_local_input_player_buttons(1u) == GHC_LOCAL_BUTTON_CROSS);
    assert(ghc_local_input_player_buttons(2u) == GHC_LOCAL_BUTTON_CIRCLE);
    assert(ghc_local_input_player_pressed_buttons(1u) == GHC_LOCAL_BUTTON_CROSS);
    assert(ghc_local_input_player_pressed_buttons(2u) == GHC_LOCAL_BUTTON_CIRCLE);
    assert(ghc_local_input_player_l2_pressure(2u) == 120u);
    assert(ghc_local_input_poll_total() == 1u);
}

static void test_global_poll_failure_quarantines_both_stale_frames(void)
{
    ghc_local_input_snapshot_clear(&g_next_snapshot);
    g_poll_result = GHC_LOCAL_INPUT_ERROR_PAD_INFO;

    assert(ghc_local_input_refresh() == GHC_LOCAL_INPUT_ERROR_PAD_INFO);
    assert(ghc_local_input_last_error() == (uint32_t)GHC_LOCAL_INPUT_ERROR_PAD_INFO);
    assert(ghc_local_input_read_error_mask() == 0x03u);
    assert(ghc_local_input_valid_mask() == 0u);
    assert(ghc_local_input_connected_mask() == 0u);
    assert(ghc_local_input_player_frame_valid(1u) == 0u);
    assert(ghc_local_input_player_frame_valid(2u) == 0u);
    assert(ghc_local_input_player_connected(1u) == 0u);
    assert(ghc_local_input_player_connected(2u) == 0u);
    assert(ghc_local_input_player_buttons(1u) == 0u);
    assert(ghc_local_input_player_buttons(2u) == 0u);
    assert(ghc_local_input_player_pressed_buttons(1u) == 0u);
    assert(ghc_local_input_player_released_buttons(2u) == 0u);
    assert(ghc_local_input_player_left_stick(1u) == 0u);
    assert(ghc_local_input_player_left_stick_normalized(2u) == 0u);
    assert(ghc_local_input_player_l2_pressure(2u) == 0u);
    assert(ghc_local_input_poll_total() == 2u);
}

static void test_partial_port_error_invalidates_only_that_slot(void)
{
    ghc_local_input_snapshot_clear(&g_next_snapshot);
    set_port(&g_next_snapshot, 0u, (uint16_t)(1u << 6), 220u, 90u);
    g_next_snapshot.read_error_mask = 0x02u;
    g_poll_result = GHC_LOCAL_INPUT_OK;

    assert(ghc_local_input_refresh() == GHC_LOCAL_INPUT_OK);
    assert(ghc_local_input_valid_mask() == 0x01u);
    assert(ghc_local_input_connected_mask() == 0x01u);
    assert(ghc_local_input_player_frame_valid(1u) == 1u);
    assert(ghc_local_input_player_frame_valid(2u) == 0u);
    assert(ghc_local_input_player_buttons(1u) == GHC_LOCAL_BUTTON_CROSS);
    assert(ghc_local_input_player_buttons(2u) == 0u);
    assert(ghc_local_input_player_connected(2u) == 0u);
}

static void test_recovery_does_not_emit_fake_release_for_held_button(void)
{
    ghc_local_input_snapshot_clear(&g_next_snapshot);
    set_port(&g_next_snapshot, 0u, (uint16_t)(1u << 6), 220u, 90u);
    set_port(&g_next_snapshot, 1u, (uint16_t)(1u << 5), 32u, 120u);
    g_poll_result = GHC_LOCAL_INPUT_OK;

    assert(ghc_local_input_refresh() == GHC_LOCAL_INPUT_OK);
    assert(ghc_local_input_valid_mask() == 0x03u);
    assert(ghc_local_input_player_pressed_buttons(1u) == 0u);
    assert(ghc_local_input_player_pressed_buttons(2u) == 0u);
    assert(ghc_local_input_player_released_buttons(1u) == 0u);
    assert(ghc_local_input_player_released_buttons(2u) == 0u);
}

int main(void)
{
    ghc_local_input_snapshot_clear(&g_next_snapshot);
    module_start(0u, NULL);
    test_fresh_two_player_frame_is_exposed();
    test_global_poll_failure_quarantines_both_stale_frames();
    test_partial_port_error_invalidates_only_that_slot();
    test_recovery_does_not_emit_fake_release_for_held_button();
    puts("Ghosts PRX local-input bridge stale-frame quarantine tests: PASS");
    return 0;
}
