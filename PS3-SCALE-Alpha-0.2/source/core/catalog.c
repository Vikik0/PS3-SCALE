#include "ps3scale/catalog.h"
#include "ps3scale/catalog_signature.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CATALOG_LINE_MAX 1024
#define PROFILE_PATCH_MAX_BYTES 16

static int copy_field(char *destination, size_t capacity, const char *source)
{
    size_t length;

    if (!destination || !capacity || !source)
        return -1;
    length = strlen(source);
    if (!length || length >= capacity)
        return -1;

    memcpy(destination, source, length + 1);
    return 0;
}

static int copy_field_allow_empty(char *destination, size_t capacity,
                                  const char *source)
{
    size_t length;

    if (!destination || !capacity || !source)
        return -1;
    length = strlen(source);
    if (length >= capacity)
        return -1;
    memcpy(destination, source, length + 1);
    return 0;
}

static int valid_title_id(const char *value)
{
    size_t i;

    if (!value || strlen(value) != 9)
        return 0;
    for (i = 0; i < 9; i++) {
        if (!((value[i] >= 'A' && value[i] <= 'Z') ||
              (value[i] >= '0' && value[i] <= '9')))
            return 0;
    }
    return 1;
}

static int valid_source_url(const char *value)
{
    size_t i, length;

    if (!value || strncmp(value, "https://", 8) != 0)
        return 0;
    length = strlen(value);
    if (length <= 8)
        return 0;
    for (i = 0; i < length; i++) {
        unsigned char ch = (unsigned char)value[i];
        if (ch <= 0x20u || ch >= 0x7fu)
            return 0;
    }
    return 1;
}

static int valid_trust(const char *value)
{
    return value &&
           (strcmp(value, "A_HARDWARE_TESTED") == 0 ||
            strcmp(value, "B_COMMUNITY") == 0 ||
            strcmp(value, "B_COMMUNITY_MANUAL") == 0 ||
            strcmp(value, "NATIVE_60_ADVISORY") == 0);
}

static int parse_delay_seconds(const char *value, unsigned *delay_seconds)
{
    unsigned long parsed;
    char *end = NULL;
    size_t i;

    if (!value || !value[0] || !delay_seconds)
        return -1;
    for (i = 0; value[i]; i++) {
        if (!isdigit((unsigned char)value[i]))
            return -1;
    }
    parsed = strtoul(value, &end, 10);
    if (!end || *end || parsed > 600ul)
        return -1;
    *delay_seconds = (unsigned)parsed;
    return 0;
}

static int valid_app_version(const char *value)
{
    return value && strlen(value) == 5 &&
           isdigit((unsigned char)value[0]) &&
           isdigit((unsigned char)value[1]) &&
           value[2] == '.' &&
           isdigit((unsigned char)value[3]) &&
           isdigit((unsigned char)value[4]);
}

static int valid_hex(const char *value, size_t max_bytes)
{
    size_t i, length;

    if (!value || !value[0])
        return 0;
    length = strlen(value);
    if ((length & 1u) || length > max_bytes * 2u)
        return 0;
    for (i = 0; i < length; i++) {
        if (!isxdigit((unsigned char)value[i]) ||
            value[i] != (char)toupper((unsigned char)value[i]))
            return 0;
    }
    return 1;
}

static int valid_hex_address(const char *value)
{
    size_t i, length;

    if (!value || !value[0])
        return 0;
    length = strlen(value);
    if (length > 8)
        return 0;
    for (i = 0; i < length; i++) {
        if (!isxdigit((unsigned char)value[i]) ||
            value[i] != (char)toupper((unsigned char)value[i]))
            return 0;
    }
    return 1;
}

static int valid_patch_list(const char *value, unsigned *patch_count)
{
    char copy[PS3SCALE_PROFILE_PATCHES_MAX];
    char *entry;
    unsigned count = 0;

    if (!value || !value[0] || strlen(value) >= sizeof(copy))
        return -1;
    memcpy(copy, value, strlen(value) + 1);

    entry = strtok(copy, ";");
    while (entry) {
        char *first = strchr(entry, ',');
        char *second;
        char *address;
        char *expected;
        char *replacement;
        size_t address_length;
        char *end = NULL;
        unsigned long address_value;

        if (!first)
            return -1;
        *first++ = '\0';
        second = strchr(first, ',');
        if (!second)
            return -1;
        *second++ = '\0';

        address = entry;
        expected = first;
        replacement = second;
        address_length = strlen(address);
        if (!address_length || address_length > 8)
            return -1;
        if (!valid_hex_address(address) ||
            !valid_hex(expected, PROFILE_PATCH_MAX_BYTES) ||
            !valid_hex(replacement, PROFILE_PATCH_MAX_BYTES) ||
            strlen(expected) != strlen(replacement))
            return -1;

        address_value = strtoul(address, &end, 16);
        if (!end || *end || address_value == 0 ||
            address_value > 0xFFFFFFDFul || strcmp(expected, replacement) == 0)
            return -1;

        count++;
        if (count > PS3SCALE_PROFILE_MAX_PATCHES)
            return -1;
        entry = strtok(NULL, ";");
    }

    if (!count)
        return -1;
    if (patch_count)
        *patch_count = count;
    return 0;
}

static int parse_profile_line(char *line, ps3scale_profile_t *profile)
{
    char *fields[9];
    char *cursor;
    char *tab;
    size_t count = 0;
    unsigned patch_count = 0;

    if (!line || !profile)
        return -1;

    cursor = line;
    fields[count++] = cursor;
    while ((tab = strchr(cursor, '\t')) != NULL) {
        if (count >= sizeof(fields) / sizeof(fields[0]))
            return -1;
        *tab = '\0';
        cursor = tab + 1;
        fields[count++] = cursor;
    }

    /* Eight-column legacy catalogs default to the safe two-minute load wait. */
    if (count != 8 && count != 9)
        return -1;
    if (!valid_title_id(fields[0]) ||
        !(valid_app_version(fields[1]) ||
          (strcmp(fields[4], "NATIVE_60_ADVISORY") == 0 &&
           strcmp(fields[1], "*") == 0)) ||
        !valid_trust(fields[4]) || !valid_source_url(fields[7]))
        return -1;

    if (fields[5][0]) {
        if (valid_patch_list(fields[5], &patch_count) != 0)
            return -1;
    } else if (strcmp(fields[4], "B_COMMUNITY_MANUAL") != 0 &&
               strcmp(fields[4], "NATIVE_60_ADVISORY") != 0) {
        /* Manual reference and native-60 advisory rows may omit a guarded
           signature. Neither trust tier can ever be auto-applied. */
        return -1;
    }

    memset(profile, 0, sizeof(*profile));
    if (copy_field(profile->title_id, sizeof(profile->title_id), fields[0]) != 0 ||
        copy_field(profile->app_ver, sizeof(profile->app_ver), fields[1]) != 0 ||
        copy_field(profile->title, sizeof(profile->title), fields[2]) != 0 ||
        copy_field(profile->effect, sizeof(profile->effect), fields[3]) != 0 ||
        copy_field(profile->trust, sizeof(profile->trust), fields[4]) != 0 ||
        copy_field_allow_empty(profile->patches, sizeof(profile->patches), fields[5]) != 0 ||
        copy_field(profile->notes, sizeof(profile->notes), fields[6]) != 0 ||
        copy_field(profile->source_url, sizeof(profile->source_url), fields[7]) != 0)
        return -1;

    if (count == 9) {
        if (parse_delay_seconds(fields[8], &profile->delay_seconds) != 0)
            return -1;
    } else {
        profile->delay_seconds = 120u;
    }

    profile->patch_count = patch_count;
    if (copy_field(profile->region, sizeof(profile->region),
                   ps3scale_game_region_name(profile->title_id)) != 0)
        return -1;
    return 0;
}

static int catalog_load_stream(FILE *file, ps3scale_catalog_t *catalog)
{
    char line[CATALOG_LINE_MAX];
    ps3scale_catalog_t *parsed;

    if (!file || !catalog)
        return -1;

    parsed = (ps3scale_catalog_t *)malloc(sizeof(*parsed));
    if (!parsed)
        return -1;
    memset(parsed, 0, sizeof(*parsed));
    while (fgets(line, sizeof(line), file)) {
        size_t length = strlen(line);
        ps3scale_profile_t profile;
        size_t i;

        if (length && line[length - 1] != '\n' && !feof(file)) {
            free(parsed);
            return -1;
        }
        while (length && (line[length - 1] == '\n' ||
                          line[length - 1] == '\r')) {
            line[--length] = '\0';
        }
        if (!length || line[0] == '#')
            continue;

        if (parsed->count >= PS3SCALE_CATALOG_MAX_PROFILES ||
            parse_profile_line(line, &profile) != 0) {
            free(parsed);
            return -1;
        }

        for (i = 0; i < parsed->count; i++) {
            if (strcmp(parsed->items[i].title_id, profile.title_id) == 0 &&
                strcmp(parsed->items[i].app_ver, profile.app_ver) == 0) {
                free(parsed);
                return -1;
            }
        }
        parsed->items[parsed->count++] = profile;
    }

    if (ferror(file) || !parsed->count) {
        free(parsed);
        return -1;
    }

    *catalog = *parsed;
    {
        int count = (int)parsed->count;
        free(parsed);
        return count;
    }
}

int ps3scale_catalog_load(const char *path, ps3scale_catalog_t *catalog)
{
    FILE *file;
    int result;

    if (!path || !catalog)
        return -1;
    file = fopen(path, "rb");
    if (!file)
        return -1;
    result = catalog_load_stream(file, catalog);
    if (fclose(file) != 0 && result > 0)
        return -1;
    return result;
}

int ps3scale_catalog_load_signed(const char *path,
                                ps3scale_catalog_t *catalog)
{
    FILE *file = NULL;
    int result;

    if (!path || !catalog ||
        ps3scale_catalog_signature_open(path, &file) != 0)
        return -1;
    result = catalog_load_stream(file, catalog);
    if (fclose(file) != 0 && result > 0)
        return -1;
    return result;
}

const ps3scale_profile_t *ps3scale_catalog_match(
    const ps3scale_catalog_t *catalog,
    const char *title_id,
    const char *app_ver)
{
    size_t i;

    if (!catalog || !title_id || !app_ver ||
        !valid_title_id(title_id) || !valid_app_version(app_ver))
        return NULL;

    /* Prefer a pinned exact-version profile over any title-level advisory. */
    for (i = 0; i < catalog->count; i++) {
        const ps3scale_profile_t *profile = &catalog->items[i];
        if (strcmp(profile->title_id, title_id) == 0 &&
            strcmp(profile->app_ver, app_ver) == 0)
            return profile;
    }
    for (i = 0; i < catalog->count; i++) {
        const ps3scale_profile_t *profile = &catalog->items[i];
        if (strcmp(profile->title_id, title_id) == 0 &&
            strcmp(profile->app_ver, "*") == 0 &&
            strcmp(profile->trust, "NATIVE_60_ADVISORY") == 0)
            return profile;
    }
    return NULL;
}

const ps3scale_profile_t *ps3scale_catalog_match_game(
    const ps3scale_catalog_t *catalog,
    const ps3scale_game_t *game)
{
    const ps3scale_profile_t *profile;

    if (!game || !game->region[0])
        return NULL;
    profile = ps3scale_catalog_match(catalog, game->title_id, game->app_ver);
    if (!profile || strcmp(profile->region, game->region) != 0)
        return NULL;
    return profile;
}

int ps3scale_profile_is_native_60(const ps3scale_profile_t *profile)
{
    return profile &&
           strcmp(profile->trust, "NATIVE_60_ADVISORY") == 0 &&
           profile->patch_count == 0u &&
           profile->patches[0] == '\0';
}

int ps3scale_profile_is_auto_apply_eligible(const ps3scale_profile_t *profile)
{
    return profile &&
           strcmp(profile->trust, "A_HARDWARE_TESTED") == 0 &&
           profile->patch_count == 1u &&
           profile->patches[0] != '\0' &&
           profile->delay_seconds <= 600u;
}

size_t ps3scale_catalog_count_matches(
    const ps3scale_catalog_t *catalog,
    const ps3scale_game_list_t *games)
{
    size_t i, count = 0;

    if (!catalog || !games)
        return 0;

    for (i = 0; i < games->count; i++) {
        const ps3scale_game_t *game = &games->items[i];
        if (game->kind == PS3SCALE_GAME_PS3_FOLDER ||
            game->kind == PS3SCALE_GAME_PS3_HDD ||
            game->kind == PS3SCALE_GAME_PS3_ISO) {
            if (ps3scale_catalog_match_game(catalog, game))
                count++;
        }
    }
    return count;
}
