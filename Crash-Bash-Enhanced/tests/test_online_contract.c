#include "online_contract.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static const char valid_health[] =
    "{\"ok\":true,\"storageConfigured\":true,\"tokenConfigured\":true,"
    "\"version\":\"0.8.8\","
    "\"startedMatchDiscRetry\":\"same-confirmed-fingerprint-only\","
    "\"gameplayTransport\":\"retroarch-netplay\",\"roomNamespace\":\"preview-isolated\","
    "\"psnRequired\":false,\"maxPlayersPerRoom\":4}";

static void replace_once(char *buffer, size_t capacity,
                         const char *before, const char *after)
{
    char *at = strstr(buffer, before);
    size_t before_size = strlen(before);
    size_t after_size = strlen(after);
    size_t tail_size;
    assert(at);
    tail_size = strlen(at + before_size) + 1;
    assert(strlen(buffer) - before_size + after_size + 1 <= capacity);
    memmove(at + after_size, at + before_size, tail_size);
    memcpy(at, after, after_size);
}

static void expect_rejected(const char *json, const char *message)
{
    char error[192];
    memset(error, 0, sizeof(error));
    assert(cb_online_health_contract_valid(json, error, sizeof(error)) == -1);
    assert(error[0] != '\0');
    if (message) assert(strstr(error, message) != NULL);
}

int main(void)
{
    char error[192];
    char altered[sizeof(valid_health) + 32];

    assert(cb_online_health_contract_valid(valid_health, error, sizeof(error)) == 0);
    assert(error[0] == '\0');
    expect_rejected(NULL, "missing");
    expect_rejected("{not-json}", "invalid health JSON");

    snprintf(altered, sizeof(altered), "%s", valid_health);
    replace_once(altered, sizeof(altered), "\"version\":\"0.8.8\"", "\"version\":\"0.8.7\"");
    expect_rejected(altered, "version mismatch");

    snprintf(altered, sizeof(altered), "%s", valid_health);
    replace_once(altered, sizeof(altered), "same-confirmed-fingerprint-only", "different-contract");
    expect_rejected(altered, "disc retry contract");

    snprintf(altered, sizeof(altered), "%s", valid_health);
    replace_once(altered, sizeof(altered), "retroarch-netplay", "unsupported");
    expect_rejected(altered, "transport is incompatible");

    snprintf(altered, sizeof(altered), "%s", valid_health);
    replace_once(altered, sizeof(altered), "\"storageConfigured\":true", "\"storageConfigured\":false");
    expect_rejected(altered, "storage or guest-token");

    snprintf(altered, sizeof(altered), "%s", valid_health);
    replace_once(altered, sizeof(altered), "\"roomNamespace\":\"preview-isolated\"", "\"roomNamespace\":\"default\"");
    expect_rejected(altered, "isolated Preview room namespace");

    snprintf(altered, sizeof(altered), "%s", valid_health);
    replace_once(altered, sizeof(altered), "\"psnRequired\":false", "\"psnRequired\":true");
    expect_rejected(altered, "account requirements");

    snprintf(altered, sizeof(altered), "%s", valid_health);
    replace_once(altered, sizeof(altered), "\"maxPlayersPerRoom\":4", "\"maxPlayersPerRoom\":3");
    expect_rejected(altered, "account requirements");

    puts("Native lobby API health-contract tests passed.");
    return 0;
}
