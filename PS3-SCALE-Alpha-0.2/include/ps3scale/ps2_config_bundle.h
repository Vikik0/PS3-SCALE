#ifndef PS3SCALE_PS2_CONFIG_BUNDLE_H
#define PS3SCALE_PS2_CONFIG_BUNDLE_H

#include <stddef.h>
#include <stdint.h>

#define PS3SCALE_PS2_CONFIG_BUNDLE_EXPECTED_RECORDS 1403u
#define PS3SCALE_PS2_CONFIG_BUNDLE_MAX_BYTES (512u * 1024u)

typedef struct ps3scale_ps2_config_bundle {
    unsigned char *storage;
    size_t storage_size;
    size_t count;
    size_t index_offset;
    size_t data_offset;
    size_t data_size;
} ps3scale_ps2_config_bundle_t;

/* Load and structurally validate the complete offline NET/CUSTOM data pack. */
int ps3scale_ps2_config_bundle_load(const char *path,
                                    ps3scale_ps2_config_bundle_t *bundle);
void ps3scale_ps2_config_bundle_free(ps3scale_ps2_config_bundle_t *bundle);
size_t ps3scale_ps2_config_bundle_count(
    const ps3scale_ps2_config_bundle_t *bundle);

/* Returns 1 when found, 0 when absent, and -1 for invalid arguments/state. */
int ps3scale_ps2_config_bundle_find(
    const ps3scale_ps2_config_bundle_t *bundle,
    const char *type,
    const char *title_id,
    const unsigned char **data,
    size_t *size,
    char git_blob_sha1[41]);

#endif
