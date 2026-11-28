#include "online_contract.h"
#include "json_min.h"
#include <stdio.h>
#include <string.h>
#define CB_HEALTH_TOKEN_COUNT 128

static void contract_error(char *error, size_t error_size, const char *message)
{
    if (error && error_size) snprintf(error, error_size, "%s", message);
}

static int read_string(const char *json, const cb_json_token *tokens, int count,
                       const char *key, char *value, size_t value_size)
{
    int token = cb_json_object_get(json, tokens, count, 0, key);
    if (token < 0 || tokens[token].type != CB_JSON_STRING) return -1;
    return cb_json_string(json, &tokens[token], value, value_size);
}

int cb_online_health_contract_valid(const char *json, char *error, size_t error_size)
{
    cb_json_token tokens[CB_HEALTH_TOKEN_COUNT];
    char version[16], retry_contract[64], transport[32], room_namespace[32];
    int count, ok, storage, secret, psn_required, max_players;

    if (!json) {
        contract_error(error, error_size, "Lobby health response is missing");
        return -1;
    }
    count = cb_json_parse(json, tokens, CB_HEALTH_TOKEN_COUNT);
    if (count <= 0 || tokens[0].type != CB_JSON_OBJECT) {
        contract_error(error, error_size, "Lobby returned invalid health JSON");
        return -1;
    }

    ok = cb_json_object_get(json, tokens, count, 0, "ok");
    storage = cb_json_object_get(json, tokens, count, 0, "storageConfigured");
    secret = cb_json_object_get(json, tokens, count, 0, "tokenConfigured");
    if (!cb_json_bool(json, ok >= 0 ? &tokens[ok] : NULL, 0) ||
        !cb_json_bool(json, storage >= 0 ? &tokens[storage] : NULL, 0) ||
        !cb_json_bool(json, secret >= 0 ? &tokens[secret] : NULL, 0)) {
        contract_error(error, error_size,
                       "Lobby API is reachable but cloud storage or guest-token setup is missing");
        return -1;
    }

    if (read_string(json, tokens, count, "version", version, sizeof(version)) < 0 ||
        strcmp(version, CB_ONLINE_API_VERSION) != 0) {
        contract_error(error, error_size,
                       "Lobby API version mismatch. Update the PS3 package or use its matching test server.");
        return -1;
    }
    if (read_string(json, tokens, count, "startedMatchDiscRetry",
                    retry_contract, sizeof(retry_contract)) < 0 ||
        strcmp(retry_contract, CB_ONLINE_STARTED_DISC_RETRY_CONTRACT) != 0) {
        contract_error(error, error_size,
                       "Lobby API is missing the safe started-match disc retry contract.");
        return -1;
    }
    if (read_string(json, tokens, count, "gameplayTransport",
                    transport, sizeof(transport)) < 0 ||
        strcmp(transport, CB_ONLINE_GAMEPLAY_TRANSPORT) != 0) {
        contract_error(error, error_size,
                       "Lobby API gameplay transport is incompatible with this PS3 package.");
        return -1;
    }
    if (read_string(json, tokens, count, "roomNamespace",
                    room_namespace, sizeof(room_namespace)) < 0 ||
        strcmp(room_namespace, CB_ONLINE_ROOM_NAMESPACE) != 0) {
        contract_error(error, error_size,
                       "This PS3 preview package requires the isolated Preview room namespace.");
        return -1;
    }

    psn_required = cb_json_object_get(json, tokens, count, 0, "psnRequired");
    max_players = cb_json_object_get(json, tokens, count, 0, "maxPlayersPerRoom");
    if (cb_json_bool(json, psn_required >= 0 ? &tokens[psn_required] : NULL, 1) != 0 ||
        cb_json_int(json, max_players >= 0 ? &tokens[max_players] : NULL, 0) !=
            CB_ONLINE_EXPECTED_MAX_PLAYERS) {
        contract_error(error, error_size,
                       "Lobby API player or account requirements are incompatible with this PS3 package.");
        return -1;
    }

    if (error && error_size) error[0] = '\0';
    return 0;
}
