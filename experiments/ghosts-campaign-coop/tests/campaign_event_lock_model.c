#include "campaign_event_lock_model.h"

static int valid_player(int player_slot)
{
    return player_slot >= 0 && player_slot < (int)GHC_CAMPAIGN_EVENT_LOCK_PLAYER_COUNT;
}

static int valid_event(int event_id)
{
    return event_id >= 0 && event_id < (int)GHC_CAMPAIGN_EVENT_LOCK_COUNT;
}

static int valid_resource(int resource_id)
{
    return resource_id >= 0 && resource_id < (int)GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT;
}

static int event_allows_resource(int event_id, int resource_id)
{
    if (!valid_event(event_id) || !valid_resource(resource_id)) return 0;
    if (event_id == 0 && resource_id == GHC_CAMPAIGN_RESOURCE_FLARESTACK_TIMELINE) return 1;
    if (event_id == 1 && resource_id == GHC_CAMPAIGN_RESOURCE_CARRIER_ROPE_STATE) return 1;
    if (event_id == 2 && (resource_id == GHC_CAMPAIGN_RESOURCE_AMMO_COUNTER_HIDE ||
                          resource_id == GHC_CAMPAIGN_RESOURCE_ALLOW_FIRE ||
                          resource_id == GHC_CAMPAIGN_RESOURCE_WEAPON_HIDE_STATE)) return 1;
    if (event_id == 3 && (resource_id == GHC_CAMPAIGN_RESOURCE_AMMO_COUNTER_HIDE ||
                          resource_id == GHC_CAMPAIGN_RESOURCE_ALLOW_FIRE ||
                          resource_id == GHC_CAMPAIGN_RESOURCE_VIRUS_UPLOAD_STATE)) return 1;
    return 0;
}

static int resource_active_for_player_event(
    const GhcCampaignEventLockModel *state,
    int player_slot,
    int event_id
)
{
    uint32_t resource_id;
    for (resource_id = 0; resource_id < GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT; ++resource_id) {
        if (state->resource_owner_by_resource[resource_id] == player_slot &&
            state->resource_event_by_resource[resource_id] == event_id)
            return 1;
    }
    return 0;
}

static void clear_resources_for_player(GhcCampaignEventLockModel *state, int player_slot)
{
    uint32_t resource_id;
    for (resource_id = 0; resource_id < GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT; ++resource_id) {
        if (state->resource_owner_by_resource[resource_id] == player_slot) {
            state->resource_owner_by_resource[resource_id] = GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER;
            state->resource_event_by_resource[resource_id] = GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT;
        }
    }
}

static int valid_flag(uint8_t value)
{
    return value <= 1u;
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_init(
    GhcCampaignEventLockModel *state
)
{
    uint32_t i;
    if (!state) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (state->initialized == 1u) return GHC_CAMPAIGN_EVENT_LOCK_OK;
    if (state->initialized != 0u) return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;

    for (i = 0; i < GHC_CAMPAIGN_EVENT_LOCK_COUNT; ++i) {
        state->owner_by_event[i] = GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER;
        state->completed_by_event[i] = 0u;
    }
    for (i = 0; i < GHC_CAMPAIGN_EVENT_LOCK_PLAYER_COUNT; ++i)
        state->active_event_by_player[i] = GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT;
    for (i = 0; i < GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT; ++i) {
        state->resource_owner_by_resource[i] = GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER;
        state->resource_event_by_resource[i] = GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT;
    }

    state->initialized = 1u;
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_acquire(
    GhcCampaignEventLockModel *state,
    uint8_t session_ready,
    uint8_t native_pair_current,
    int player_slot,
    int event_id
)
{
    GhcCampaignEventLockStatus status;

    if (!state || !valid_flag(session_ready) || !valid_flag(native_pair_current))
        return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (!session_ready) return GHC_CAMPAIGN_EVENT_LOCK_SESSION_NOT_READY;
    if (!native_pair_current) {
        if (state->initialized == 1u)
            (void)ghc_campaign_event_lock_model_clear_active(state);
        return GHC_CAMPAIGN_EVENT_LOCK_SESSION_STALE;
    }
    status = ghc_campaign_event_lock_model_init(state);
    if (status != GHC_CAMPAIGN_EVENT_LOCK_OK) return status;
    if (!valid_player(player_slot)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_PLAYER;
    if (!valid_event(event_id)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_EVENT;

    if (state->owner_by_event[event_id] != GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER)
        return GHC_CAMPAIGN_EVENT_LOCK_EVENT_BUSY;
    if (state->active_event_by_player[player_slot] != GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT)
        return GHC_CAMPAIGN_EVENT_LOCK_PLAYER_BUSY;
    if (state->completed_by_event[event_id])
        return GHC_CAMPAIGN_EVENT_LOCK_ALREADY_COMPLETE;

    /* No yield is permitted between the checks and these two assignments. */
    state->owner_by_event[event_id] = (int8_t)player_slot;
    state->active_event_by_player[player_slot] = (int8_t)event_id;
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_release(
    GhcCampaignEventLockModel *state,
    uint8_t session_ready,
    uint8_t native_pair_current,
    int player_slot,
    int event_id,
    uint8_t completed
)
{
    if (!state || !valid_flag(session_ready) || !valid_flag(native_pair_current) || !valid_flag(completed))
        return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (state->initialized != 1u) return GHC_CAMPAIGN_EVENT_LOCK_NOT_INITIALIZED;
    if (!session_ready) return GHC_CAMPAIGN_EVENT_LOCK_SESSION_NOT_READY;
    if (!native_pair_current) {
        (void)ghc_campaign_event_lock_model_clear_active(state);
        return GHC_CAMPAIGN_EVENT_LOCK_SESSION_STALE;
    }
    if (!valid_player(player_slot)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_PLAYER;
    if (!valid_event(event_id)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_EVENT;

    if (state->owner_by_event[event_id] != player_slot ||
        state->active_event_by_player[player_slot] != event_id)
        return GHC_CAMPAIGN_EVENT_LOCK_NOT_OWNER;
    if (resource_active_for_player_event(state, player_slot, event_id))
        return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_ACTIVE;

    if (completed) state->completed_by_event[event_id] = 1u;
    state->owner_by_event[event_id] = GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER;
    state->active_event_by_player[player_slot] = GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT;
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_resource_acquire(
    GhcCampaignEventLockModel *state,
    uint8_t session_ready,
    uint8_t native_pair_current,
    int player_slot,
    int event_id,
    int resource_id
)
{
    GhcCampaignEventLockStatus status;
    uint32_t i;

    if (!state || !valid_flag(session_ready) || !valid_flag(native_pair_current))
        return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (!session_ready) return GHC_CAMPAIGN_EVENT_LOCK_SESSION_NOT_READY;
    if (!native_pair_current) {
        if (state->initialized == 1u)
            (void)ghc_campaign_event_lock_model_clear_active(state);
        return GHC_CAMPAIGN_EVENT_LOCK_SESSION_STALE;
    }
    status = ghc_campaign_event_lock_model_init(state);
    if (status != GHC_CAMPAIGN_EVENT_LOCK_OK) return status;
    if (ghc_campaign_event_lock_model_validate(state) != GHC_CAMPAIGN_EVENT_LOCK_OK)
        return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
    if (!valid_player(player_slot)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_PLAYER;
    if (!valid_event(event_id)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_EVENT;
    if (!valid_resource(resource_id)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (!event_allows_resource(event_id, resource_id))
        return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_NOT_ALLOWED;
    if (state->owner_by_event[event_id] != player_slot ||
        state->active_event_by_player[player_slot] != event_id)
        return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_NOT_OWNER;

    for (i = 0; i < GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT; ++i) {
        if (state->resource_owner_by_resource[i] == player_slot &&
            state->resource_event_by_resource[i] == event_id &&
            (int)i > resource_id)
            return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_ORDER_VIOLATION;
    }
    if (state->resource_owner_by_resource[resource_id] != GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER)
        return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_BUSY;

    /* No yield is permitted between the checks and these two assignments. */
    state->resource_owner_by_resource[resource_id] = (int8_t)player_slot;
    state->resource_event_by_resource[resource_id] = (int8_t)event_id;
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_resource_release(
    GhcCampaignEventLockModel *state,
    uint8_t session_ready,
    uint8_t native_pair_current,
    int player_slot,
    int event_id,
    int resource_id
)
{
    if (!state || !valid_flag(session_ready) || !valid_flag(native_pair_current))
        return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (!session_ready) return GHC_CAMPAIGN_EVENT_LOCK_SESSION_NOT_READY;
    if (!native_pair_current) {
        if (state->initialized == 1u)
            (void)ghc_campaign_event_lock_model_clear_active(state);
        return GHC_CAMPAIGN_EVENT_LOCK_SESSION_STALE;
    }
    if (state->initialized != 1u) return GHC_CAMPAIGN_EVENT_LOCK_NOT_INITIALIZED;
    if (ghc_campaign_event_lock_model_validate(state) != GHC_CAMPAIGN_EVENT_LOCK_OK)
        return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
    if (!valid_player(player_slot)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_PLAYER;
    if (!valid_event(event_id)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_EVENT;
    if (!valid_resource(resource_id)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (state->owner_by_event[event_id] != player_slot ||
        state->active_event_by_player[player_slot] != event_id ||
        state->resource_owner_by_resource[resource_id] != player_slot ||
        state->resource_event_by_resource[resource_id] != event_id)
        return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_NOT_OWNER;

    state->resource_owner_by_resource[resource_id] = GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER;
    state->resource_event_by_resource[resource_id] = GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT;
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_resource_set_acquire(
    GhcCampaignEventLockModel *state,
    uint8_t session_ready,
    uint8_t native_pair_current,
    int player_slot,
    int event_id,
    const int *resource_ids,
    uint32_t resource_count
)
{
    uint32_t i;
    uint32_t j;

    if (!state || !valid_flag(session_ready) || !valid_flag(native_pair_current) ||
        !resource_ids || resource_count == 0u ||
        resource_count > GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT)
        return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (!session_ready) return GHC_CAMPAIGN_EVENT_LOCK_SESSION_NOT_READY;
    if (!native_pair_current) {
        if (state->initialized == 1u)
            (void)ghc_campaign_event_lock_model_clear_active(state);
        return GHC_CAMPAIGN_EVENT_LOCK_SESSION_STALE;
    }
    if (state->initialized != 1u) return GHC_CAMPAIGN_EVENT_LOCK_NOT_INITIALIZED;
    if (ghc_campaign_event_lock_model_validate(state) != GHC_CAMPAIGN_EVENT_LOCK_OK)
        return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
    if (!valid_player(player_slot)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_PLAYER;
    if (!valid_event(event_id)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_EVENT;
    if (state->owner_by_event[event_id] != player_slot ||
        state->active_event_by_player[player_slot] != event_id)
        return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_NOT_OWNER;

    for (i = 0; i < resource_count; ++i) {
        int resource_id = resource_ids[i];
        if (!valid_resource(resource_id))
            return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
        if (!event_allows_resource(event_id, resource_id))
            return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_NOT_ALLOWED;
        if (i > 0u && resource_id <= resource_ids[i - 1u])
            return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_ORDER_VIOLATION;
        if (state->resource_owner_by_resource[resource_id] != GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER)
            return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_BUSY;
        for (j = 0; j < GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT; ++j) {
            if (state->resource_owner_by_resource[j] == player_slot &&
                state->resource_event_by_resource[j] == event_id &&
                (int)j > resource_id)
                return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_ORDER_VIOLATION;
        }
    }

    /* Commit only after every requested resource has passed validation. */
    for (i = 0; i < resource_count; ++i) {
        int resource_id = resource_ids[i];
        state->resource_owner_by_resource[resource_id] = (int8_t)player_slot;
        state->resource_event_by_resource[resource_id] = (int8_t)event_id;
    }
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_resource_set_release(
    GhcCampaignEventLockModel *state,
    uint8_t session_ready,
    uint8_t native_pair_current,
    int player_slot,
    int event_id,
    const int *resource_ids,
    uint32_t resource_count
)
{
    uint32_t i;

    if (!state || !valid_flag(session_ready) || !valid_flag(native_pair_current) ||
        !resource_ids || resource_count == 0u ||
        resource_count > GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT)
        return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (!session_ready) return GHC_CAMPAIGN_EVENT_LOCK_SESSION_NOT_READY;
    if (!native_pair_current) {
        if (state->initialized == 1u)
            (void)ghc_campaign_event_lock_model_clear_active(state);
        return GHC_CAMPAIGN_EVENT_LOCK_SESSION_STALE;
    }
    if (state->initialized != 1u) return GHC_CAMPAIGN_EVENT_LOCK_NOT_INITIALIZED;
    if (ghc_campaign_event_lock_model_validate(state) != GHC_CAMPAIGN_EVENT_LOCK_OK)
        return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
    if (!valid_player(player_slot)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_PLAYER;
    if (!valid_event(event_id)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_EVENT;
    if (state->owner_by_event[event_id] != player_slot ||
        state->active_event_by_player[player_slot] != event_id)
        return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_NOT_OWNER;

    for (i = 0; i < resource_count; ++i) {
        int resource_id = resource_ids[i];
        if (!valid_resource(resource_id))
            return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
        if (!event_allows_resource(event_id, resource_id))
            return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_NOT_ALLOWED;
        if (i > 0u && resource_id <= resource_ids[i - 1u])
            return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_ORDER_VIOLATION;
        if (state->resource_owner_by_resource[resource_id] != player_slot ||
            state->resource_event_by_resource[resource_id] != event_id)
            return GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_NOT_OWNER;
    }

    /* No partial release: all ownership checks happen before this loop. */
    for (i = 0; i < resource_count; ++i) {
        int resource_id = resource_ids[i];
        state->resource_owner_by_resource[resource_id] = GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER;
        state->resource_event_by_resource[resource_id] = GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT;
    }
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

int8_t ghc_campaign_event_lock_model_resource_owner(
    const GhcCampaignEventLockModel *state,
    int resource_id
)
{
    if (!state || state->initialized != 1u || !valid_resource(resource_id))
        return GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER;
    return state->resource_owner_by_resource[resource_id];
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_abort_player(
    GhcCampaignEventLockModel *state,
    int player_slot
)
{
    int event_id;
    if (!state) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (state->initialized != 1u) return GHC_CAMPAIGN_EVENT_LOCK_NOT_INITIALIZED;
    if (!valid_player(player_slot)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_PLAYER;

    event_id = state->active_event_by_player[player_slot];
    if (!valid_event(event_id)) return GHC_CAMPAIGN_EVENT_LOCK_NO_ACTIVE_EVENT;
    if (state->owner_by_event[event_id] != player_slot)
        return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;

    clear_resources_for_player(state, player_slot);
    state->owner_by_event[event_id] = GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER;
    state->active_event_by_player[player_slot] = GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT;
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_clear_active(
    GhcCampaignEventLockModel *state
)
{
    uint32_t player;
    if (!state) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (state->initialized != 1u) return GHC_CAMPAIGN_EVENT_LOCK_NOT_INITIALIZED;
    if (ghc_campaign_event_lock_model_validate(state) != GHC_CAMPAIGN_EVENT_LOCK_OK)
        return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;

    for (player = 0; player < GHC_CAMPAIGN_EVENT_LOCK_PLAYER_COUNT; ++player) {
        GhcCampaignEventLockStatus status = ghc_campaign_event_lock_model_abort_player(state, (int)player);
        if (status != GHC_CAMPAIGN_EVENT_LOCK_OK && status != GHC_CAMPAIGN_EVENT_LOCK_NO_ACTIVE_EVENT)
            return status;
    }
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_reset_event(
    GhcCampaignEventLockModel *state,
    int event_id
)
{
    if (!state) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (state->initialized != 1u) return GHC_CAMPAIGN_EVENT_LOCK_NOT_INITIALIZED;
    if (!valid_event(event_id)) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_EVENT;
    if (state->owner_by_event[event_id] != GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER)
        return GHC_CAMPAIGN_EVENT_LOCK_RESET_BUSY;
    state->completed_by_event[event_id] = 0u;
    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}

int8_t ghc_campaign_event_lock_model_owner(
    const GhcCampaignEventLockModel *state,
    int event_id
)
{
    if (!state || state->initialized != 1u || !valid_event(event_id))
        return GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER;
    return state->owner_by_event[event_id];
}

int8_t ghc_campaign_event_lock_model_active_for_player(
    const GhcCampaignEventLockModel *state,
    int player_slot
)
{
    if (!state || state->initialized != 1u || !valid_player(player_slot))
        return GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT;
    return state->active_event_by_player[player_slot];
}

uint8_t ghc_campaign_event_lock_model_is_complete(
    const GhcCampaignEventLockModel *state,
    int event_id
)
{
    if (!state || state->initialized != 1u || !valid_event(event_id)) return 0u;
    return state->completed_by_event[event_id];
}

uint8_t ghc_campaign_event_lock_model_is_owner(
    const GhcCampaignEventLockModel *state,
    int player_slot,
    int event_id
)
{
    if (!state || state->initialized != 1u || !valid_player(player_slot) || !valid_event(event_id))
        return 0u;
    return (uint8_t)(state->owner_by_event[event_id] == player_slot &&
                     state->active_event_by_player[player_slot] == event_id);
}

GhcCampaignEventLockStatus ghc_campaign_event_lock_model_validate(
    const GhcCampaignEventLockModel *state
)
{
    uint32_t event_id;
    uint32_t player;

    if (!state) return GHC_CAMPAIGN_EVENT_LOCK_INVALID_ARGUMENT;
    if (state->initialized != 1u) return GHC_CAMPAIGN_EVENT_LOCK_NOT_INITIALIZED;

    for (event_id = 0; event_id < GHC_CAMPAIGN_EVENT_LOCK_COUNT; ++event_id) {
        int owner = state->owner_by_event[event_id];
        if (owner < GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER || owner >= (int)GHC_CAMPAIGN_EVENT_LOCK_PLAYER_COUNT)
            return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
        if (!valid_flag(state->completed_by_event[event_id]))
            return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
        if (owner >= 0 && state->active_event_by_player[owner] != (int8_t)event_id)
            return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
    }

    for (event_id = 0; event_id < GHC_CAMPAIGN_EVENT_LOCK_RESOURCE_COUNT; ++event_id) {
        int owner = state->resource_owner_by_resource[event_id];
        int resource_event = state->resource_event_by_resource[event_id];
        if (owner < GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER ||
            owner >= (int)GHC_CAMPAIGN_EVENT_LOCK_PLAYER_COUNT)
            return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
        if (owner == GHC_CAMPAIGN_EVENT_LOCK_NO_OWNER) {
            if (resource_event != GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT)
                return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
        } else {
            if (!valid_event(resource_event) || !event_allows_resource(resource_event, (int)event_id))
                return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
            if (state->owner_by_event[resource_event] != owner ||
                state->active_event_by_player[owner] != resource_event)
                return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
        }
    }

    for (player = 0; player < GHC_CAMPAIGN_EVENT_LOCK_PLAYER_COUNT; ++player) {
        int active = state->active_event_by_player[player];
        if (active != GHC_CAMPAIGN_EVENT_LOCK_NO_EVENT && !valid_event(active))
            return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
        if (valid_event(active) && state->owner_by_event[active] != (int8_t)player)
            return GHC_CAMPAIGN_EVENT_LOCK_STATE_CORRUPT;
    }

    return GHC_CAMPAIGN_EVENT_LOCK_OK;
}
