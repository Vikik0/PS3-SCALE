#include "ps3scale/ps2_config_db.h"

#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PS2_CONFIG_LINE_MAX 256

static int valid_type(const char *type)
{
    return type &&
        (strcmp(type, "CUSTOM") == 0 ||
         strcmp(type, "NET") == 0 ||
         strcmp(type, "GX") == 0 ||
         strcmp(type, "SOFT") == 0 ||
         strcmp(type, "ENC") == 0);
}

static int valid_id_chars(const char *value)
{
    size_t i;
    if (!value || !value[0] || strlen(value) >= PS3SCALE_PS2_CONFIG_ID_MAX)
        return 0;
    for (i = 0; value[i]; i++) {
        unsigned char ch = (unsigned char)value[i];
        if (!(isalnum(ch) || ch == '_' || ch == '.' || ch == '-'))
            return 0;
    }
    return 1;
}

static int is_serial_prefix(const char *value)
{
    static const char *prefixes[] = {
        "SLUS", "SLES", "SLPM", "SLPS", "SCUS", "SCES",
        "SCPS", "SLKA", "SCAJ", "SLPA", "SLAJ", "PAPX"
    };
    size_t i;
    for (i = 0; i < sizeof(prefixes) / sizeof(prefixes[0]); i++)
        if (strncmp(value, prefixes[i], 4) == 0)
            return 1;
    return 0;
}

int ps3scale_ps2_config_normalize_id(const char *source,
                                     char *output, size_t output_size)
{
    char compact[16];
    size_t i, count = 0;
    int had_separator = 0;

    if (!source || !output || output_size < 10)
        return -1;
    output[0] = '\0';

    for (i = 0; source[i]; i++) {
        unsigned char ch = (unsigned char)source[i];
        if (isalnum(ch)) {
            if (count + 1 >= sizeof(compact))
                return -1;
            compact[count++] = (char)toupper(ch);
        } else if (ch == '_' || ch == '-' || ch == '.' || ch == ' ') {
            had_separator = 1;
        } else {
            return -1;
        }
    }
    compact[count] = '\0';

    if (count == 9 &&
        isalpha((unsigned char)compact[0]) &&
        isalpha((unsigned char)compact[1]) &&
        isalpha((unsigned char)compact[2]) &&
        isalpha((unsigned char)compact[3]) &&
        isdigit((unsigned char)compact[4]) &&
        isdigit((unsigned char)compact[5]) &&
        isdigit((unsigned char)compact[6]) &&
        isdigit((unsigned char)compact[7]) &&
        isdigit((unsigned char)compact[8]) &&
        (had_separator || is_serial_prefix(compact))) {
        int written = snprintf(output, output_size, "%.4s_%.3s.%.2s",
                               compact, compact + 4, compact + 7);
        return (written < 0 || (size_t)written >= output_size) ? -1 : 0;
    }

    if (count == 0 || count >= output_size)
        return -1;
    memcpy(output, compact, count + 1);
    return 0;
}

static int valid_git_blob_sha1(const char *value)
{
    size_t i;
    if (!value || strlen(value) != 40u)
        return 0;
    for (i = 0; i < 40u; ++i)
        if (!isxdigit((unsigned char)value[i]))
            return 0;
    return 1;
}

static int parse_line(char *line, ps3scale_ps2_config_entry_t *entry)
{
    char *type, *id, *title, *tab, *metadata, *sha1;
    size_t title_length;

    if (!line || !entry || line[0] == '#' || !line[0])
        return -1;
    type = line;
    tab = strchr(type, '\t');
    if (!tab) return -1;
    *tab++ = '\0';
    id = tab;
    tab = strchr(id, '\t');
    if (!tab) return -1;
    *tab++ = '\0';
    title = tab;
    metadata = strchr(title, '\t');
    if (metadata)
        *metadata++ = '\0';

    if (!valid_type(type) || !valid_id_chars(id))
        return -1;
    title_length = strlen(title);
    while (title_length &&
           (title[title_length - 1] == '\r' ||
            title[title_length - 1] == '\n'))
        title[--title_length] = '\0';
    if (!title_length)
        return -1;

    memset(entry, 0, sizeof(*entry));
    snprintf(entry->type, sizeof(entry->type), "%s", type);
    snprintf(entry->title_id, sizeof(entry->title_id), "%s", id);
    snprintf(entry->title, sizeof(entry->title), "%s", title);

    if (metadata) {
        char *end = NULL;
        unsigned long size;
        sha1 = strchr(metadata, '\t');
        if (!sha1)
            return -1;
        *sha1++ = '\0';
        errno = 0;
        size = strtoul(metadata, &end, 10);
        if (errno != 0 || !end || *end != '\0' ||
            size == 0 || size > 1024u * 1024u ||
            !valid_git_blob_sha1(sha1))
            return -1;
        entry->file_size = size;
        snprintf(entry->git_blob_sha1, sizeof(entry->git_blob_sha1),
                 "%s", sha1);
        {
            size_t i;
            for (i = 0; entry->git_blob_sha1[i]; ++i)
                entry->git_blob_sha1[i] =
                    (char)tolower((unsigned char)entry->git_blob_sha1[i]);
        }
    }
    return 0;
}

static int compare_lookup_entries(const void *left, const void *right)
{
    const ps3scale_ps2_config_lookup_t *a =
        (const ps3scale_ps2_config_lookup_t *)left;
    const ps3scale_ps2_config_lookup_t *b =
        (const ps3scale_ps2_config_lookup_t *)right;
    int result = strcmp(a->normalized_id, b->normalized_id);

    if (result != 0)
        return result;
    return strcmp(a->type, b->type);
}

int ps3scale_ps2_config_db_load(const char *path,
                                ps3scale_ps2_config_db_t *db)
{
    FILE *fp;
    char line[PS2_CONFIG_LINE_MAX];
    ps3scale_ps2_config_entry_t *items;
    ps3scale_ps2_config_lookup_t *lookup;
    size_t count = 0;

    if (!path || !db)
        return -1;
    fp = fopen(path, "rb");
    if (!fp)
        return -1;

    items = (ps3scale_ps2_config_entry_t *)calloc(
        PS3SCALE_PS2_CONFIG_MAX_ENTRIES, sizeof(*items));
    if (!items) {
        fclose(fp);
        return -1;
    }

    while (fgets(line, sizeof(line), fp)) {
        size_t length = strlen(line);
        ps3scale_ps2_config_entry_t entry;
        if (length && line[length - 1] != '\n' && !feof(fp)) {
            fclose(fp);
            free(items);
            return -1;
        }
        while (length && (line[length - 1] == '\n' ||
                          line[length - 1] == '\r'))
            line[--length] = '\0';
        if (!length || line[0] == '#')
            continue;
        if (count >= PS3SCALE_PS2_CONFIG_MAX_ENTRIES ||
            parse_line(line, &entry) != 0)
            continue;
        items[count++] = entry;
    }

    if (ferror(fp)) {
        fclose(fp);
        free(items);
        return -1;
    }
    fclose(fp);
    if (!count) {
        free(items);
        return -1;
    }

    {
        ps3scale_ps2_config_entry_t *smaller =
            (ps3scale_ps2_config_entry_t *)realloc(
                items, count * sizeof(*items));
        if (smaller)
            items = smaller;
    }

    lookup = (ps3scale_ps2_config_lookup_t *)calloc(
        count, sizeof(*lookup));
    if (!lookup) {
        free(items);
        return -1;
    }

    {
        size_t i;
        for (i = 0; i < count; ++i) {
            if (ps3scale_ps2_config_normalize_id(
                    items[i].title_id, lookup[i].normalized_id,
                    sizeof(lookup[i].normalized_id)) != 0) {
                free(lookup);
                free(items);
                return -1;
            }
            snprintf(lookup[i].type, sizeof(lookup[i].type), "%s",
                     items[i].type);
            lookup[i].item_index = i;
        }
    }

    qsort(lookup, count, sizeof(*lookup), compare_lookup_entries);

    /* Multiple source rows for the same normalized ID/backend are ambiguous. */
    {
        size_t i;
        for (i = 1; i < count; ++i) {
            if (strcmp(lookup[i - 1u].normalized_id,
                       lookup[i].normalized_id) == 0 &&
                strcmp(lookup[i - 1u].type, lookup[i].type) == 0) {
                free(lookup);
                free(items);
                return -1;
            }
        }
    }

    free(db->lookup);
    free(db->items);
    db->items = items;
    db->lookup = lookup;
    db->count = count;
    return (int)count;
}

void ps3scale_ps2_config_db_free(ps3scale_ps2_config_db_t *db)
{
    if (!db)
        return;
    free(db->lookup);
    free(db->items);
    db->lookup = NULL;
    db->items = NULL;
    db->count = 0;
}

static int type_score(const char *type, const char *preferred_type)
{
    if (!type || !preferred_type)
        return 0;
    if (strcmp(preferred_type, "ENC") == 0)
        return strcmp(type, "ENC") == 0 ? 120 : 0;
    if (strcmp(preferred_type, "NET") != 0 &&
        strcmp(preferred_type, "GX") != 0 &&
        strcmp(preferred_type, "SOFT") != 0)
        return 0;
    /*
     * A backend-specific CONFIG wins when it matches the detected emulator.
     * CUSTOM is the only cross-backend fallback. NET/GX/SOFT files are never
     * substituted for one another: their command formats target different
     * emulator implementations.
     */
    if (preferred_type && strcmp(type, preferred_type) == 0)
        return 120;
    if (strcmp(type, "CUSTOM") == 0)
        return 100;
    return 0;
}

const ps3scale_ps2_config_entry_t *ps3scale_ps2_config_db_find(
    const ps3scale_ps2_config_db_t *db,
    const char *title_id,
    const char *preferred_type)
{
    char wanted[PS3SCALE_PS2_CONFIG_ID_MAX];
    const ps3scale_ps2_config_entry_t *best = NULL;
    int best_score = 0;
    size_t low = 0;
    size_t high;
    size_t i;

    if (!db || !db->items || !db->lookup || !title_id ||
        ps3scale_ps2_config_normalize_id(title_id, wanted,
                                         sizeof(wanted)) != 0)
        return NULL;

    /* Lower-bound search by normalized ID; only matching backend rows follow. */
    high = db->count;
    while (low < high) {
        size_t middle = low + (high - low) / 2u;
        int order = strcmp(db->lookup[middle].normalized_id, wanted);

        if (order < 0)
            low = middle + 1u;
        else
            high = middle;
    }

    for (i = low; i < db->count &&
         strcmp(db->lookup[i].normalized_id, wanted) == 0; ++i) {
        const ps3scale_ps2_config_entry_t *entry =
            &db->items[db->lookup[i].item_index];
        int score = type_score(entry->type, preferred_type);

        if (score > best_score) {
            best = entry;
            best_score = score;
        }
    }
    return best;
}

int ps3scale_ps2_config_build_url(const ps3scale_ps2_config_entry_t *entry,
                                  char *url, size_t url_size)
{
    const char *extension;
    char normalized[PS3SCALE_PS2_CONFIG_ID_MAX];
    int written;

    if (!entry || !url || url_size == 0 ||
        ps3scale_ps2_config_normalize_id(entry->title_id, normalized,
                                         sizeof(normalized)) != 0 ||
        strcmp(normalized, entry->title_id) != 0)
        return -1;

    if (strcmp(entry->type, "ENC") == 0)
        extension = ".ENC";
    else if (strcmp(entry->type, "CUSTOM") == 0 ||
             strcmp(entry->type, "NET") == 0 ||
             strcmp(entry->type, "GX") == 0 ||
             strcmp(entry->type, "SOFT") == 0)
        extension = ".CONFIG";
    else
        return -1;

    written = snprintf(url, url_size,
        "https://raw.githubusercontent.com/aldostools/webMAN-MOD/"
        PS3SCALE_PS2_CONFIG_SOURCE_COMMIT
        "/_Projects_/updater/PS2CONFIG/USRDIR/CONFIG/%s/%s%s",
        entry->type, entry->title_id, extension);
    return (written < 0 || (size_t)written >= url_size) ? -1 : 0;
}
