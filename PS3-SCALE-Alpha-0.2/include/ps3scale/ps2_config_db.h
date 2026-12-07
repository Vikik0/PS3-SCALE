#ifndef PS3SCALE_PS2_CONFIG_DB_H
#define PS3SCALE_PS2_CONFIG_DB_H

#include <stddef.h>

#define PS3SCALE_PS2_CONFIG_MAX_ENTRIES 5000u
#define PS3SCALE_PS2_CONFIG_TYPE_MAX 8
#define PS3SCALE_PS2_CONFIG_ID_MAX 16
#define PS3SCALE_PS2_CONFIG_TITLE_MAX 128
#define PS3SCALE_PS2_CONFIG_SHA1_MAX 41
#define PS3SCALE_PS2_CONFIG_SOURCE_COMMIT "9e2952e131d6fc7ccc717d9d224a74644328a591"

typedef struct ps3scale_ps2_config_entry {
    char type[PS3SCALE_PS2_CONFIG_TYPE_MAX];
    char title_id[PS3SCALE_PS2_CONFIG_ID_MAX];
    char title[PS3SCALE_PS2_CONFIG_TITLE_MAX];
    unsigned long file_size;
    char git_blob_sha1[PS3SCALE_PS2_CONFIG_SHA1_MAX];
} ps3scale_ps2_config_entry_t;

typedef struct ps3scale_ps2_config_lookup {
    char normalized_id[PS3SCALE_PS2_CONFIG_ID_MAX];
    char type[PS3SCALE_PS2_CONFIG_TYPE_MAX];
    size_t item_index;
} ps3scale_ps2_config_lookup_t;

typedef struct ps3scale_ps2_config_db {
    ps3scale_ps2_config_entry_t *items;
    ps3scale_ps2_config_lookup_t *lookup;
    size_t count;
} ps3scale_ps2_config_db_t;

int ps3scale_ps2_config_db_load(const char *path,
                                ps3scale_ps2_config_db_t *db);
void ps3scale_ps2_config_db_free(ps3scale_ps2_config_db_t *db);
int ps3scale_ps2_config_normalize_id(const char *source,
                                     char *output, size_t output_size);
const ps3scale_ps2_config_entry_t *ps3scale_ps2_config_db_find(
    const ps3scale_ps2_config_db_t *db,
    const char *title_id,
    const char *preferred_type);
int ps3scale_ps2_config_build_url(const ps3scale_ps2_config_entry_t *entry,
                                  char *url, size_t url_size);

#endif
