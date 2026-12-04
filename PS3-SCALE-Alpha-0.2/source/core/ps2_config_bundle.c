#include "ps3scale/ps2_config_bundle.h"

#include "ps3scale/ps2_config_db.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#define BUNDLE_HEADER_SIZE 60u
#define BUNDLE_ENTRY_SIZE 72u
#define BUNDLE_MAGIC "P2CB"
#define BUNDLE_VERSION 1u

static uint32_t read_le32(const unsigned char *p)
{
    return (uint32_t)p[0] |
           ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

static int all_zero(const unsigned char *p, size_t size)
{
    size_t i;
    for (i = 0; i < size; ++i)
        if (p[i] != 0)
            return 0;
    return 1;
}

static int valid_sha1(const unsigned char *p)
{
    size_t i;
    for (i = 0; i < 40u; ++i) {
        unsigned char ch = p[i];
        if (!((ch >= '0' && ch <= '9') ||
              (ch >= 'a' && ch <= 'f')))
            return 0;
    }
    return 1;
}

static int valid_id(const char *id)
{
    size_t i;
    if (!id || !id[0] || strlen(id) >= PS3SCALE_PS2_CONFIG_ID_MAX)
        return 0;
    for (i = 0; id[i]; ++i) {
        unsigned char ch = (unsigned char)id[i];
        if (!((ch >= 'A' && ch <= 'Z') ||
              (ch >= '0' && ch <= '9') ||
              ch == '_' || ch == '.' || ch == '-'))
            return 0;
    }
    return 1;
}

static int entry_strings(const unsigned char *entry,
                         char type[9], char id[17])
{
    const unsigned char *type_end;
    const unsigned char *id_end;
    size_t type_len;
    size_t id_len;

    type[0] = '\0';
    id[0] = '\0';
    type_end = (const unsigned char *)memchr(entry, 0, 8u);
    id_end = (const unsigned char *)memchr(entry + 8u, 0, 16u);
    if (!type_end || !id_end)
        return -1;
    type_len = (size_t)(type_end - entry);
    id_len = (size_t)(id_end - (entry + 8u));
    if ((type_len != 3u && type_len != 6u) || id_len == 0u ||
        !all_zero(type_end + 1u, 8u - type_len - 1u) ||
        !all_zero(id_end + 1u, 16u - id_len - 1u))
        return -1;

    memcpy(type, entry, type_len);
    type[type_len] = '\0';
    memcpy(id, entry + 8u, id_len);
    id[id_len] = '\0';
    if ((strcmp(type, "NET") != 0 && strcmp(type, "CUSTOM") != 0) ||
        !valid_id(id))
        return -1;
    return 0;
}

int ps3scale_ps2_config_bundle_load(const char *path,
                                    ps3scale_ps2_config_bundle_t *bundle)
{
    FILE *fp = NULL;
    struct stat st;
    unsigned char *storage = NULL;
    size_t file_size;
    uint32_t count;
    uint32_t index_size;
    uint32_t data_size;
    size_t expected_offset = 0;
    size_t i;
    char previous_type[9] = "";
    char previous_id[17] = "";
    int result = -1;

    if (!path || !path[0] || !bundle)
        return -1;
    ps3scale_ps2_config_bundle_free(bundle);

    if (stat(path, &st) != 0 || !S_ISREG(st.st_mode) ||
        st.st_size < (off_t)BUNDLE_HEADER_SIZE ||
        (uint64_t)st.st_size > PS3SCALE_PS2_CONFIG_BUNDLE_MAX_BYTES)
        return -1;
    file_size = (size_t)st.st_size;

    fp = fopen(path, "rb");
    if (!fp)
        return -1;
    storage = (unsigned char *)malloc(file_size);
    if (!storage)
        goto cleanup;
    if (fread(storage, 1, file_size, fp) != file_size || ferror(fp))
        goto cleanup;
    if (fclose(fp) != 0) {
        fp = NULL;
        goto cleanup;
    }
    fp = NULL;

    if (memcmp(storage, BUNDLE_MAGIC, 4u) != 0 ||
        read_le32(storage + 4u) != BUNDLE_VERSION)
        goto cleanup;
    count = read_le32(storage + 8u);
    index_size = read_le32(storage + 12u);
    data_size = read_le32(storage + 16u);
    if (count != PS3SCALE_PS2_CONFIG_BUNDLE_EXPECTED_RECORDS ||
        index_size != count * BUNDLE_ENTRY_SIZE ||
        data_size == 0u ||
        (uint64_t)BUNDLE_HEADER_SIZE + index_size + data_size != file_size ||
        memcmp(storage + 20u, PS3SCALE_PS2_CONFIG_SOURCE_COMMIT, 40u) != 0)
        goto cleanup;

    for (i = 0; i < count; ++i) {
        const unsigned char *entry =
            storage + BUNDLE_HEADER_SIZE + i * BUNDLE_ENTRY_SIZE;
        char type[9];
        char id[17];
        uint32_t offset = read_le32(entry + 24u);
        uint32_t size = read_le32(entry + 28u);
        const unsigned char *payload;
        int order;

        if (entry_strings(entry, type, id) != 0 ||
            !valid_sha1(entry + 32u) || size == 0u ||
            size > 1024u * 1024u || offset != expected_offset ||
            (uint64_t)offset + size > data_size)
            goto cleanup;

        if (i != 0u) {
            order = strcmp(previous_type, type);
            if (order > 0 || (order == 0 && strcmp(previous_id, id) >= 0))
                goto cleanup;
        }

        payload = storage + BUNDLE_HEADER_SIZE + index_size + offset;
        if (size < 8u || payload[0] != 0x3du ||
            payload[1] != 0 || payload[2] != 0 || payload[3] != 0)
            goto cleanup;

        memcpy(previous_type, type, sizeof(previous_type));
        memcpy(previous_id, id, sizeof(previous_id));
        expected_offset += size;
    }
    if (expected_offset != data_size)
        goto cleanup;

    bundle->storage = storage;
    bundle->storage_size = file_size;
    bundle->count = count;
    bundle->index_offset = BUNDLE_HEADER_SIZE;
    bundle->data_offset = BUNDLE_HEADER_SIZE + index_size;
    bundle->data_size = data_size;
    storage = NULL;
    result = 0;

cleanup:
    if (fp)
        (void)fclose(fp);
    free(storage);
    return result;
}

void ps3scale_ps2_config_bundle_free(ps3scale_ps2_config_bundle_t *bundle)
{
    if (!bundle)
        return;
    free(bundle->storage);
    memset(bundle, 0, sizeof(*bundle));
}

size_t ps3scale_ps2_config_bundle_count(
    const ps3scale_ps2_config_bundle_t *bundle)
{
    return bundle && bundle->storage ? bundle->count : 0u;
}

int ps3scale_ps2_config_bundle_find(
    const ps3scale_ps2_config_bundle_t *bundle,
    const char *type,
    const char *title_id,
    const unsigned char **data,
    size_t *size,
    char git_blob_sha1[41])
{
    char normalized[PS3SCALE_PS2_CONFIG_ID_MAX];
    size_t i;

    if (!bundle || !bundle->storage || !type || !title_id ||
        !data || !size || !git_blob_sha1 ||
        (strcmp(type, "NET") != 0 && strcmp(type, "CUSTOM") != 0) ||
        ps3scale_ps2_config_normalize_id(
            title_id, normalized, sizeof(normalized)) != 0)
        return -1;

    *data = NULL;
    *size = 0;
    git_blob_sha1[0] = '\0';

    for (i = 0; i < bundle->count; ++i) {
        const unsigned char *entry =
            bundle->storage + bundle->index_offset + i * BUNDLE_ENTRY_SIZE;
        char entry_type[9];
        char entry_id[17];
        uint32_t offset;
        uint32_t entry_size;

        if (entry_strings(entry, entry_type, entry_id) != 0)
            return -1;
        if (strcmp(entry_type, type) != 0 ||
            strcmp(entry_id, normalized) != 0)
            continue;

        offset = read_le32(entry + 24u);
        entry_size = read_le32(entry + 28u);
        if ((uint64_t)offset + entry_size > bundle->data_size ||
            !valid_sha1(entry + 32u))
            return -1;

        *data = bundle->storage + bundle->data_offset + offset;
        *size = entry_size;
        memcpy(git_blob_sha1, entry + 32u, 40u);
        git_blob_sha1[40] = '\0';
        return 1;
    }
    return 0;
}
