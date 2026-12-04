#include "local_player_gate.h"

static GhcLocalPlayerGateStatus gh_fail(
    GhcLocalPlayerGateResult *result,
    uint8_t slot,
    GhcLocalPlayerGateStatus status
) {
    if (result) {
        result->ready = 0u;
        result->failing_slot = slot;
        result->status = (uint8_t)status;
        result->reserved = 0u;
    }
    return status;
}

GhcLocalPlayerGateStatus ghc_local_player_gate_validate(
    const GhcLocalPlayerObservation players[GHC_LOCAL_PLAYER_SLOT_COUNT],
    GhcLocalPlayerGateResult *result
) {
    uint8_t slot;
    uint8_t i;
    uint8_t j;
    const GhcLocalPlayerObservation *p1;
    const GhcLocalPlayerObservation *p2;
    uint64_t p1_addresses[6];
    uint64_t p2_addresses[6];

    if (!result) {
        return GHC_LOCAL_GATE_INVALID_ARGUMENT;
    }
    if (!players) {
        return gh_fail(result, GHC_LOCAL_PLAYER_NO_SLOT, GHC_LOCAL_GATE_INVALID_ARGUMENT);
    }

    result->ready = 0u;
    result->failing_slot = GHC_LOCAL_PLAYER_NO_SLOT;
    result->status = GHC_LOCAL_GATE_INVALID_ARGUMENT;
    result->reserved = 0u;

    for (slot = 0u; slot < GHC_LOCAL_PLAYER_SLOT_COUNT; ++slot) {
        const GhcLocalPlayerObservation *player = &players[slot];
        uint8_t expected_primary = (uint8_t)(slot == 0u);
        uint8_t expected_port = slot;
        uint8_t expected_role = slot == 0u
            ? GHC_LOCAL_ROLE_LOGAN : GHC_LOCAL_ROLE_GUEST_SOLDIER;

        if (player->split_screen_active > 1u
            || player->is_split_screen_player > 1u
            || player->input_connected > 1u
            || player->input_frame_valid > 1u
            || player->observation_frame_valid > 1u
            || player->client_id_valid > 1u
            || player->entity_id_valid > 1u
            || player->local_client_num_valid > 1u) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_INVALID_BOOLEAN_FLAG);
        }
        if (!player->split_screen_active) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_SPLITSCREEN_INACTIVE);
        }
        if (!player->is_split_screen_player) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_NOT_SPLITSCREEN_PLAYER);
        }
        if (player->is_primary != expected_primary) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_PRIMARY_MISMATCH);
        }
        if (player->controller_port != expected_port) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_CONTROLLER_MISMATCH);
        }
        if (!player->input_connected) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_INPUT_NOT_CONNECTED);
        }
        if (!player->input_frame_valid) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_INPUT_FRAME_MISSING);
        }
        if (!player->observation_frame_valid) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_OBSERVATION_FRAME_MISSING);
        }
        if (player->role != expected_role) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_ROLE_MISMATCH);
        }
        if (!player->client_id_valid) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_CLIENT_ID_MISSING);
        }
        if (!player->entity_id_valid) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_ENTITY_ID_MISSING);
        }
        if (!player->local_client_num_valid) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_LOCAL_CLIENT_NUM_MISSING);
        }
        if (!player->gclient_address || !player->gentity_address || !player->player_state_address) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_STATE_ADDRESS_MISSING);
        }
        if (!player->input_command_address) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_INPUT_COMMAND_ADDRESS_MISSING);
        }
        if (!player->view_context_address) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_VIEW_CONTEXT_ADDRESS_MISSING);
        }
        if (!player->hud_context_address) {
            return gh_fail(result, slot, GHC_LOCAL_GATE_HUD_CONTEXT_ADDRESS_MISSING);
        }
    }

    p1 = &players[0];
    p2 = &players[1];
    if (p1->observation_frame != p2->observation_frame) {
        return gh_fail(result, 1u, GHC_LOCAL_GATE_OBSERVATION_FRAME_MISMATCH);
    }
    if (p1->input_frame_number != p1->observation_frame) {
        return gh_fail(result, 0u, GHC_LOCAL_GATE_INPUT_FRAME_STALE);
    }
    if (p2->input_frame_number != p2->observation_frame) {
        return gh_fail(result, 1u, GHC_LOCAL_GATE_INPUT_FRAME_STALE);
    }
    if (p1->local_client_num == p2->local_client_num) {
        return gh_fail(result, 1u, GHC_LOCAL_GATE_DUPLICATE_LOCAL_CLIENT_NUM);
    }
    if (p1->client_id == p2->client_id) {
        return gh_fail(result, 1u, GHC_LOCAL_GATE_DUPLICATE_CLIENT_ID);
    }
    if (p1->entity_id == p2->entity_id) {
        return gh_fail(result, 1u, GHC_LOCAL_GATE_DUPLICATE_ENTITY_ID);
    }

    p1_addresses[0] = p1->gclient_address;
    p1_addresses[1] = p1->gentity_address;
    p1_addresses[2] = p1->player_state_address;
    p1_addresses[3] = p1->input_command_address;
    p1_addresses[4] = p1->view_context_address;
    p1_addresses[5] = p1->hud_context_address;
    p2_addresses[0] = p2->gclient_address;
    p2_addresses[1] = p2->gentity_address;
    p2_addresses[2] = p2->player_state_address;
    p2_addresses[3] = p2->input_command_address;
    p2_addresses[4] = p2->view_context_address;
    p2_addresses[5] = p2->hud_context_address;

    for (i = 0u; i < 6u; ++i) {
        for (j = 0u; j < 6u; ++j) {
            if (p1_addresses[i] == p2_addresses[j]) {
                if (i < 3u && j < 3u) {
                    return gh_fail(result, 1u, GHC_LOCAL_GATE_DUPLICATE_STATE_ADDRESS);
                }
                return gh_fail(result, 1u, GHC_LOCAL_GATE_DUPLICATE_ENGINE_CONTEXT_ADDRESS);
            }
        }
    }

    result->ready = 1u;
    result->failing_slot = GHC_LOCAL_PLAYER_NO_SLOT;
    result->status = GHC_LOCAL_GATE_READY;
    result->reserved = 0u;
    return GHC_LOCAL_GATE_READY;
}

static void copy_native_player_identity(
    GhcLocalPlayerObservation *destination,
    const GhcLocalPlayerObservation *source
) {
    destination->split_screen_active = source->split_screen_active;
    destination->is_split_screen_player = source->is_split_screen_player;
    destination->is_primary = source->is_primary;
    destination->controller_port = source->controller_port;
    destination->input_connected = source->input_connected;
    destination->input_frame_valid = source->input_frame_valid;
    destination->observation_frame_valid = source->observation_frame_valid;
    destination->client_id_valid = source->client_id_valid;
    destination->entity_id_valid = source->entity_id_valid;
    destination->local_client_num_valid = source->local_client_num_valid;
    destination->role = source->role;
    destination->reserved[0] = 0u;
    destination->client_id = source->client_id;
    destination->entity_id = source->entity_id;
    destination->local_client_num = source->local_client_num;
    destination->reserved2[0] = 0u;
    destination->reserved2[1] = 0u;
    destination->reserved2[2] = 0u;
    destination->observation_frame = source->observation_frame;
    destination->input_frame_number = source->input_frame_number;
    destination->gclient_address = source->gclient_address;
    destination->gentity_address = source->gentity_address;
    destination->player_state_address = source->player_state_address;
    destination->input_command_address = source->input_command_address;
    destination->view_context_address = source->view_context_address;
    destination->hud_context_address = source->hud_context_address;
}

static int same_native_player_identity(
    const GhcLocalPlayerObservation *left,
    const GhcLocalPlayerObservation *right
) {
    return left->split_screen_active == right->split_screen_active
        && left->is_split_screen_player == right->is_split_screen_player
        && left->is_primary == right->is_primary
        && left->controller_port == right->controller_port
        && left->role == right->role
        && left->client_id == right->client_id
        && left->entity_id == right->entity_id
        && left->local_client_num == right->local_client_num
        && left->gclient_address == right->gclient_address
        && left->gentity_address == right->gentity_address
        && left->player_state_address == right->player_state_address
        && left->input_command_address == right->input_command_address
        && left->view_context_address == right->view_context_address
        && left->hud_context_address == right->hud_context_address;
}

static GhcLocalPlayerGateStatus tracker_fail(
    GhcLocalPlayerGateTracker *tracker,
    GhcLocalPlayerGateResult *result,
    uint8_t failing_slot,
    GhcLocalPlayerGateStatus status
) {
    tracker->ready = 0u;
    result->ready = 0u;
    result->failing_slot = failing_slot;
    result->status = (uint8_t)status;
    result->reserved = 0u;
    return status;
}

void ghc_local_player_gate_tracker_reset(GhcLocalPlayerGateTracker *tracker)
{
    uint32_t i;
    if (!tracker) return;
    tracker->initialized = 0u;
    tracker->poisoned = 0u;
    tracker->ready = 0u;
    tracker->reserved = 0u;
    tracker->last_observation_frame = 0u;
    for (i = 0u; i < GHC_LOCAL_PLAYER_SLOT_COUNT; ++i) {
        tracker->identity[i].split_screen_active = 0u;
        tracker->identity[i].is_split_screen_player = 0u;
        tracker->identity[i].is_primary = 0u;
        tracker->identity[i].controller_port = 0u;
        tracker->identity[i].input_connected = 0u;
        tracker->identity[i].input_frame_valid = 0u;
        tracker->identity[i].observation_frame_valid = 0u;
        tracker->identity[i].client_id_valid = 0u;
        tracker->identity[i].entity_id_valid = 0u;
        tracker->identity[i].local_client_num_valid = 0u;
        tracker->identity[i].role = 0u;
        tracker->identity[i].reserved[0] = 0u;
        tracker->identity[i].client_id = 0u;
        tracker->identity[i].entity_id = 0u;
        tracker->identity[i].local_client_num = 0u;
        tracker->identity[i].reserved2[0] = 0u;
        tracker->identity[i].reserved2[1] = 0u;
        tracker->identity[i].reserved2[2] = 0u;
        tracker->identity[i].observation_frame = 0u;
        tracker->identity[i].input_frame_number = 0u;
        tracker->identity[i].gclient_address = 0u;
        tracker->identity[i].gentity_address = 0u;
        tracker->identity[i].player_state_address = 0u;
        tracker->identity[i].input_command_address = 0u;
        tracker->identity[i].view_context_address = 0u;
        tracker->identity[i].hud_context_address = 0u;
    }
}

GhcLocalPlayerGateStatus ghc_local_player_gate_tracker_update(
    const GhcLocalPlayerObservation players[GHC_LOCAL_PLAYER_SLOT_COUNT],
    GhcLocalPlayerGateTracker *tracker,
    GhcLocalPlayerGateResult *result
) {
    GhcLocalPlayerGateStatus status;
    uint32_t frame;
    uint32_t delta;
    uint8_t slot;

    if (!tracker || !result) {
        if (result) {
            result->ready = 0u;
            result->failing_slot = GHC_LOCAL_PLAYER_NO_SLOT;
            result->status = GHC_LOCAL_GATE_INVALID_ARGUMENT;
            result->reserved = 0u;
        }
        return GHC_LOCAL_GATE_INVALID_ARGUMENT;
    }

    if (tracker->poisoned) {
        return tracker_fail(
            tracker, result, GHC_LOCAL_PLAYER_NO_SLOT, GHC_LOCAL_GATE_TRACKER_POISONED
        );
    }

    status = ghc_local_player_gate_validate(players, result);
    if (status != GHC_LOCAL_GATE_READY) {
        tracker->ready = 0u;
        return status;
    }

    frame = players[0].observation_frame;
    if (!tracker->initialized) {
        for (slot = 0u; slot < GHC_LOCAL_PLAYER_SLOT_COUNT; ++slot)
            copy_native_player_identity(&tracker->identity[slot], &players[slot]);
        tracker->last_observation_frame = frame;
        tracker->initialized = 1u;
        tracker->ready = 1u;
        return GHC_LOCAL_GATE_READY;
    }

    for (slot = 0u; slot < GHC_LOCAL_PLAYER_SLOT_COUNT; ++slot) {
        if (!same_native_player_identity(&tracker->identity[slot], &players[slot])) {
            tracker->poisoned = 1u;
            return tracker_fail(
                tracker, result, slot, GHC_LOCAL_GATE_PLAYER_IDENTITY_CHANGED
            );
        }
    }

    delta = frame - tracker->last_observation_frame;
    if (delta == 0u) {
        return tracker_fail(
            tracker, result, GHC_LOCAL_PLAYER_NO_SLOT, GHC_LOCAL_GATE_STALE_OBSERVATION_FRAME
        );
    }
    if (delta >= 0x80000000u) {
        return tracker_fail(
            tracker, result, GHC_LOCAL_PLAYER_NO_SLOT, GHC_LOCAL_GATE_NON_MONOTONIC_OBSERVATION_FRAME
        );
    }

    tracker->last_observation_frame = frame;
    tracker->ready = 1u;
    return GHC_LOCAL_GATE_READY;
}
