#ifndef CB_ONLINE_CONTRACT_H
#define CB_ONLINE_CONTRACT_H
#include <stddef.h>
#define CB_ONLINE_API_VERSION "0.8.8"
#define CB_ONLINE_STARTED_DISC_RETRY_CONTRACT "same-confirmed-fingerprint-only"
#define CB_ONLINE_GAMEPLAY_TRANSPORT "retroarch-netplay"
#define CB_ONLINE_EXPECTED_MAX_PLAYERS 4
#define CB_ONLINE_ROOM_NAMESPACE "preview-isolated"
int cb_online_health_contract_valid(const char *json, char *error, size_t error_size);
#endif
