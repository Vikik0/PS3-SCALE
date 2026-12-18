#include "ps3scale/community.h"
#include "ps3scale/catalog_signature.h"

#include <ctype.h>
#include <stdint.h>
#include <sys/stat.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>

#define COMMUNITY_LINE_MAX 1024
#define COMMUNITY_FILE_MAX_BYTES (4ul * 1024ul * 1024ul)

static int copy_field(char *destination, size_t capacity,
                      const char *source, int allow_empty)
{
    size_t length;
    if (!destination || !capacity || !source)
        return -1;
    length = strlen(source);
    if ((!allow_empty && !length) || length >= capacity)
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

static int valid_git_blob_sha1(const char *value)
{
    size_t i;
    if (!value || strlen(value) != 40)
        return 0;
    for (i = 0; i < 40; i++) {
        if (!isxdigit((unsigned char)value[i]))
            return 0;
    }
    return 1;
}

typedef struct community_sha1_context {
    uint32_t state[5];
    uint64_t bit_count;
    unsigned char buffer[64];
    size_t buffer_length;
} community_sha1_context_t;

static uint32_t sha1_rotate_left(uint32_t value, unsigned int bits)
{
    return (value << bits) | (value >> (32u - bits));
}

static void sha1_transform(community_sha1_context_t *context,
                           const unsigned char block[64])
{
    uint32_t words[80];
    uint32_t a, b, c, d, e;
    unsigned int i;

    for (i = 0; i < 16; i++) {
        words[i] = ((uint32_t)block[i * 4] << 24) |
                   ((uint32_t)block[i * 4 + 1] << 16) |
                   ((uint32_t)block[i * 4 + 2] << 8) |
                   (uint32_t)block[i * 4 + 3];
    }
    for (i = 16; i < 80; i++) {
        words[i] = sha1_rotate_left(
            words[i - 3] ^ words[i - 8] ^ words[i - 14] ^ words[i - 16], 1);
    }

    a = context->state[0];
    b = context->state[1];
    c = context->state[2];
    d = context->state[3];
    e = context->state[4];

    for (i = 0; i < 80; i++) {
        uint32_t function;
        uint32_t constant;
        uint32_t temporary;

        if (i < 20) {
            function = (b & c) | ((~b) & d);
            constant = 0x5a827999u;
        } else if (i < 40) {
            function = b ^ c ^ d;
            constant = 0x6ed9eba1u;
        } else if (i < 60) {
            function = (b & c) | (b & d) | (c & d);
            constant = 0x8f1bbcdcu;
        } else {
            function = b ^ c ^ d;
            constant = 0xca62c1d6u;
        }

        temporary = sha1_rotate_left(a, 5) + function + e +
                    constant + words[i];
        e = d;
        d = c;
        c = sha1_rotate_left(b, 30);
        b = a;
        a = temporary;
    }

    context->state[0] += a;
    context->state[1] += b;
    context->state[2] += c;
    context->state[3] += d;
    context->state[4] += e;
}

static void sha1_init(community_sha1_context_t *context)
{
    context->state[0] = 0x67452301u;
    context->state[1] = 0xefcdab89u;
    context->state[2] = 0x98badcfeu;
    context->state[3] = 0x10325476u;
    context->state[4] = 0xc3d2e1f0u;
    context->bit_count = 0;
    context->buffer_length = 0;
}

static void sha1_update(community_sha1_context_t *context,
                        const unsigned char *data, size_t length)
{
    context->bit_count += (uint64_t)length * 8u;
    while (length) {
        size_t available = sizeof(context->buffer) - context->buffer_length;
        size_t take = length < available ? length : available;

        memcpy(context->buffer + context->buffer_length, data, take);
        context->buffer_length += take;
        data += take;
        length -= take;

        if (context->buffer_length == sizeof(context->buffer)) {
            sha1_transform(context, context->buffer);
            context->buffer_length = 0;
        }
    }
}

static void sha1_final(community_sha1_context_t *context,
                       unsigned char digest[20])
{
    uint64_t bit_count = context->bit_count;
    unsigned int i;

    context->buffer[context->buffer_length++] = 0x80u;
    if (context->buffer_length > 56u) {
        while (context->buffer_length < 64u)
            context->buffer[context->buffer_length++] = 0;
        sha1_transform(context, context->buffer);
        context->buffer_length = 0;
    }
    while (context->buffer_length < 56u)
        context->buffer[context->buffer_length++] = 0;
    for (i = 0; i < 8; i++) {
        context->buffer[56u + i] =
            (unsigned char)(bit_count >> (56u - (i * 8u)));
    }
    sha1_transform(context, context->buffer);

    for (i = 0; i < 5; i++) {
        digest[i * 4] = (unsigned char)(context->state[i] >> 24);
        digest[i * 4 + 1] = (unsigned char)(context->state[i] >> 16);
        digest[i * 4 + 2] = (unsigned char)(context->state[i] >> 8);
        digest[i * 4 + 3] = (unsigned char)context->state[i];
    }
}

int ps3scale_community_verify_git_blob_sha1(const char *path,
                                             unsigned long expected_size,
                                             const char *expected_sha1)
{
    static const char hex[] = "0123456789abcdef";
    community_sha1_context_t context;
    struct stat st;
    unsigned char buffer[4096];
    unsigned char digest[20];
    unsigned char zero = 0;
    char header[32];
    char actual[41];
    FILE *file;
    size_t total = 0;
    int header_length;
    unsigned int i;

    if (!path || !path[0] || expected_size == 0 ||
        expected_size > COMMUNITY_FILE_MAX_BYTES ||
        !valid_git_blob_sha1(expected_sha1))
        return -1;
    if (stat(path, &st) != 0 || !S_ISREG(st.st_mode) ||
        st.st_size <= 0 || (unsigned long long)st.st_size != expected_size)
        return -1;

    file = fopen(path, "rb");
    if (!file)
        return -1;

    header_length = snprintf(header, sizeof(header), "blob %lu", expected_size);
    if (header_length <= 0 || (size_t)header_length >= sizeof(header)) {
        (void)fclose(file);
        return -1;
    }

    sha1_init(&context);
    sha1_update(&context, (const unsigned char *)header,
                (size_t)header_length);
    sha1_update(&context, &zero, 1);

    for (;;) {
        size_t count = fread(buffer, 1, sizeof(buffer), file);
        if (count) {
            sha1_update(&context, buffer, count);
            total += count;
            if (total > expected_size) {
                (void)fclose(file);
                return 0;
            }
        }
        if (count < sizeof(buffer)) {
            if (ferror(file)) {
                (void)fclose(file);
                return -1;
            }
            break;
        }
    }
    if (fclose(file) != 0 || total != expected_size)
        return -1;

    sha1_final(&context, digest);
    for (i = 0; i < 20; i++) {
        actual[i * 2] = hex[digest[i] >> 4];
        actual[i * 2 + 1] = hex[digest[i] & 0x0fu];
    }
    actual[40] = '\0';
    for (i = 0; i < 40; i++) {
        if (actual[i] != (char)tolower((unsigned char)expected_sha1[i]))
            return 0;
    }
    return 1;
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

static int valid_source_kind(const char *value)
{
    return value &&
           (strcmp(value, "HARDWARE_TESTED_FPS") == 0 ||
            strcmp(value, "COMMUNITY_CONFIRMED") == 0 ||
            strcmp(value, "COMMUNITY_UNVERIFIED") == 0 ||
            strcmp(value, "ARTEMIS_DATABASE") == 0 ||
            strcmp(value, "COMMUNITY_CHEATS") == 0);
}

static int valid_repository(const char *value)
{
    const char *slash;
    const char *p;
    if (!value || !value[0])
        return 0;
    slash = strchr(value, '/');
    if (!slash || slash == value || !slash[1] || strchr(slash + 1, '/'))
        return 0;
    for (p = value; *p; p++) {
        unsigned char ch = (unsigned char)*p;
        if (ch == '/')
            continue;
        if (!(isalnum(ch) || ch == '-' || ch == '_' || ch == '.'))
            return 0;
    }
    return 1;
}

static int valid_branch(const char *value)
{
    const char *p;
    size_t length;
    if (!value || !value[0] || value[0] == '/' || strstr(value, ".."))
        return 0;
    length = strlen(value);
    if (value[length - 1] == '/')
        return 0;
    for (p = value; *p; p++) {
        unsigned char ch = (unsigned char)*p;
        if (!(isalnum(ch) || ch == '-' || ch == '_' ||
              ch == '.' || ch == '/'))
            return 0;
    }
    return 1;
}

static int valid_path(const char *value)
{
    size_t length, i;
    if (!value || !value[0] || value[0] == '/' ||
        strcmp(value, "..") == 0 || strstr(value, "../") ||
        strstr(value, "/..") || strchr(value, '\\'))
        return 0;
    length = strlen(value);
    if (length < 5 || length >= PS3SCALE_COMMUNITY_PATH_MAX)
        return 0;
    if (strcasecmp(value + length - 4, ".ncl") != 0)
        return 0;
    for (i = 0; i < length; i++) {
        unsigned char ch = (unsigned char)value[i];
        if (ch < 0x20u || ch == 0x7fu)
            return 0;
    }
    return 1;
}

static int parse_file_size(const char *value, unsigned long *out)
{
    char *end = NULL;
    unsigned long parsed;
    if (!value || !value[0] || !out)
        return -1;
    parsed = strtoul(value, &end, 10);
    if (!end || *end || parsed == 0 ||
        parsed > COMMUNITY_FILE_MAX_BYTES)
        return -1;
    *out = parsed;
    return 0;
}

static int valid_category(const char *value)
{
    return value &&
        (strcmp(value, "GRAPHICS_FPS") == 0 ||
         strcmp(value, "GAMEPLAY_CHEAT") == 0 ||
         strcmp(value, "GAMEPLAY_CODE") == 0 ||
         strcmp(value, "COMMUNITY_CODE") == 0);
}

static int valid_description(const char *value)
{
    size_t i;
    if (!value || !value[0])
        return 0;
    for (i = 0; value[i]; i++) {
        unsigned char ch = (unsigned char)value[i];
        if (ch < 0x20u || ch == 0x7fu)
            return 0;
    }
    return 1;
}

static void set_legacy_metadata(ps3scale_community_file_t *record)
{
    if (strcmp(record->source_kind, "HARDWARE_TESTED_FPS") == 0) {
        strcpy(record->category, "GRAPHICS_FPS");
        strcpy(record->description,
               "FPS patch; exact effect is not documented in this index.");
    } else if (strcmp(record->source_kind, "COMMUNITY_CHEATS") == 0) {
        strcpy(record->category, "GAMEPLAY_CHEAT");
        strcpy(record->description,
               "Gameplay cheat code; not a graphics enhancement.");
    } else if (strcmp(record->source_kind, "ARTEMIS_DATABASE") == 0) {
        strcpy(record->category, "GAMEPLAY_CODE");
        strcpy(record->description,
               "Artemis code entry; not verified as a graphics enhancement.");
    } else {
        strcpy(record->category, "COMMUNITY_CODE");
        strcpy(record->description,
               "Community NCL code; graphics effect is not confirmed.");
    }
}

static int parse_community_line(char *line,
                                ps3scale_community_file_t *record)
{
    char *fields[11];
    char *cursor;
    size_t field_count = 1;

    if (!line || !record)
        return -1;
    fields[0] = line;
    cursor = line;
    while (strchr(cursor, '\t')) {
        char *tab = strchr(cursor, '\t');
        if (field_count >= 11)
            return -1;
        *tab = '\0';
        cursor = tab + 1;
        fields[field_count++] = cursor;
    }
    if (field_count != 8 && field_count != 10 && field_count != 11)
        return -1;

    memset(record, 0, sizeof(*record));
    if (copy_field(record->title_id, sizeof(record->title_id), fields[0], 1) ||
        copy_field(record->app_ver, sizeof(record->app_ver), fields[1], 1) ||
        copy_field(record->title, sizeof(record->title), fields[2], 1) ||
        copy_field(record->source_kind, sizeof(record->source_kind), fields[3], 0) ||
        copy_field(record->repository, sizeof(record->repository), fields[4], 0) ||
        copy_field(record->branch, sizeof(record->branch), fields[5], 0) ||
        copy_field(record->path, sizeof(record->path), fields[6], 0) ||
        parse_file_size(fields[7], &record->file_size) != 0)
        return -1;

    if (field_count >= 10) {
        if (copy_field(record->category, sizeof(record->category), fields[8], 0) ||
            copy_field(record->description, sizeof(record->description), fields[9], 0))
            return -1;
    } else {
        /* Continue accepting the previous eight-column cache until it refreshes. */
        set_legacy_metadata(record);
    }
    if (field_count == 11) {
        if (!valid_git_blob_sha1(fields[10]) ||
            copy_field(record->git_blob_sha1, sizeof(record->git_blob_sha1),
                       fields[10], 0))
            return -1;
    }

    if ((record->title_id[0] && !valid_title_id(record->title_id)) ||
        (record->app_ver[0] && !valid_app_version(record->app_ver)) ||
        (!record->title_id[0] && !record->title[0]) ||
        !valid_source_kind(record->source_kind) ||
        !valid_category(record->category) ||
        !valid_description(record->description) ||
        !valid_repository(record->repository) ||
        !valid_branch(record->branch) ||
        !valid_path(record->path))
        return -1;
    return 0;
}

static int community_index_load_stream(
    FILE *file,
    ps3scale_community_index_t *index)
{
    char line[COMMUNITY_LINE_MAX];
    ps3scale_community_file_t *parsed;
    size_t count = 0;

    if (!file || !index)
        return -1;

    parsed = (ps3scale_community_file_t *)calloc(
        PS3SCALE_COMMUNITY_MAX_FILES, sizeof(*parsed));
    if (!parsed)
        return -1;

    while (fgets(line, sizeof(line), file)) {
        size_t length = strlen(line);
        ps3scale_community_file_t record;
        if (length && line[length - 1] != '\n' && !feof(file)) {
            free(parsed);
            return -1;
        }
        while (length && (line[length - 1] == '\n' ||
                          line[length - 1] == '\r'))
            line[--length] = '\0';
        if (!length || line[0] == '#')
            continue;
        if (count >= PS3SCALE_COMMUNITY_MAX_FILES ||
            parse_community_line(line, &record) != 0) {
            free(parsed);
            return -1;
        }
        parsed[count++] = record;
    }

    if (ferror(file) || !count) {
        free(parsed);
        return -1;
    }

    {
        ps3scale_community_file_t *smaller =
            (ps3scale_community_file_t *)realloc(
                parsed, count * sizeof(*parsed));
        if (smaller)
            parsed = smaller;
    }
    free(index->items);
    index->items = parsed;
    index->count = count;
    return (int)count;
}

int ps3scale_community_index_load(
    const char *path,
    ps3scale_community_index_t *index)
{
    FILE *file;
    int result;

    if (!path || !index)
        return -1;
    file = fopen(path, "rb");
    if (!file)
        return -1;
    result = community_index_load_stream(file, index);
    (void)fclose(file);
    return result;
}

int ps3scale_community_index_load_signed(
    const char *path,
    ps3scale_community_index_t *index)
{
    FILE *file = NULL;
    int result;

    if (!path || !index ||
        ps3scale_catalog_signature_open(path, &file) != 0)
        return -1;
    result = community_index_load_stream(file, index);
    (void)fclose(file);
    return result;
}

void ps3scale_community_index_free(ps3scale_community_index_t *index)
{
    if (!index)
        return;
    free(index->items);
    index->items = NULL;
    index->count = 0;
}

static size_t normalize_title(const char *source,
                              char *destination, size_t capacity)
{
    size_t input, output = 0;
    int pending_space = 0;
    if (!source || !destination || capacity < 2)
        return 0;

    for (input = 0; source[input] && output + 1 < capacity; input++) {
        unsigned char ch = (unsigned char)source[input];
        if (ch == '\'') {
            if ((source[input + 1] == 's' || source[input + 1] == 'S') &&
                (!source[input + 2] ||
                 !isalnum((unsigned char)source[input + 2])))
                input++;
            continue;
        } else if (ch == '`') {
            continue;
        } else if (ch < 0x80u && isalnum(ch)) {
            if (pending_space && output + 1 < capacity)
                destination[output++] = ' ';
            destination[output++] = (char)tolower(ch);
            pending_space = 0;
        } else if (output) {
            pending_space = 1;
        }
    }
    destination[output] = '\0';
    return output;
}

static size_t split_tokens(char *value, char **tokens, size_t capacity)
{
    size_t count = 0;
    char *cursor = value;
    while (*cursor && count < capacity) {
        while (*cursor == ' ')
            cursor++;
        if (!*cursor)
            break;
        tokens[count++] = cursor;
        while (*cursor && *cursor != ' ')
            cursor++;
        if (*cursor)
            *cursor++ = '\0';
    }
    return count;
}

static int ignored_title_word(const char *word)
{
    return strcmp(word, "the") == 0 ||
           strcmp(word, "of") == 0 ||
           strcmp(word, "and") == 0;
}

static size_t canonical_title_tokens(char *buffer,
                                     char **tokens,
                                     size_t capacity)
{
    char *raw[32];
    size_t raw_count = split_tokens(buffer, raw, 32);
    size_t count = 0, i;

    for (i = 0; i < raw_count && count < capacity; i++) {
        if (!ignored_title_word(raw[i]))
            tokens[count++] = raw[i];
    }

    /* Remove common edition labels, but never drop a numbered sequel. */
    if (count >= 2 && strcmp(tokens[count - 1], "edition") == 0) {
        const char *qualifier = tokens[count - 2];
        if (strcmp(qualifier, "ultimate") == 0 ||
            strcmp(qualifier, "complete") == 0 ||
            strcmp(qualifier, "definitive") == 0 ||
            strcmp(qualifier, "special") == 0 ||
            strcmp(qualifier, "deluxe") == 0 ||
            strcmp(qualifier, "collector") == 0 ||
            strcmp(qualifier, "gold") == 0 ||
            strcmp(qualifier, "platinum") == 0)
            count -= 2;
        else
            count--;
    }
    if (count && (strcmp(tokens[count - 1], "goty") == 0 ||
                  strcmp(tokens[count - 1], "remastered") == 0))
        count--;
    if (count >= 2 && strcmp(tokens[count - 1], "year") == 0 &&
        strcmp(tokens[count - 2], "game") == 0)
        count -= 2;

    return count;
}

static int titles_match(const char *game_title, const char *file_title)
{
    char game_buffer[PS3SCALE_COMMUNITY_TITLE_MAX * 2];
    char file_buffer[PS3SCALE_COMMUNITY_TITLE_MAX * 2];
    char *game_tokens[32];
    char *file_tokens[32];
    size_t game_length, file_length, game_count, file_count, i;

    game_length = normalize_title(game_title, game_buffer, sizeof(game_buffer));
    file_length = normalize_title(file_title, file_buffer, sizeof(file_buffer));
    if (game_length < 3 || file_length < 3)
        return 0;

    game_count = canonical_title_tokens(game_buffer, game_tokens, 32);
    file_count = canonical_title_tokens(file_buffer, file_tokens, 32);
    if (!game_count || game_count != file_count)
        return 0;

    /* Ordered equality prevents sequel/subtitle false positives. */
    for (i = 0; i < game_count; i++) {
        if (strcmp(game_tokens[i], file_tokens[i]) != 0)
            return 0;
    }
    return 1;
}

static int is_ps3_game(ps3scale_game_kind_t kind)
{
    return kind == PS3SCALE_GAME_PS3_FOLDER ||
           kind == PS3SCALE_GAME_PS3_HDD ||
           kind == PS3SCALE_GAME_PS3_ISO;
}

int ps3scale_community_file_matches_game(
    const ps3scale_community_file_t *file,
    const ps3scale_game_t *game)
{
    if (!file || !game || !is_ps3_game(game->kind))
        return 0;
    if (file->title_id[0] && game->title_id[0] &&
        strcmp(file->title_id, game->title_id) == 0)
        return 1;
    return titles_match(game->title, file->title);
}

static int title_region(const char *title_id)
{
    const char *region = ps3scale_game_region_name(title_id);

    if (strcmp(region, "NORTH AMERICA") == 0)
        return 1;
    if (strcmp(region, "EUROPE") == 0)
        return 2;
    if (strcmp(region, "JAPAN") == 0)
        return 3;
    if (strcmp(region, "ASIA") == 0)
        return 4;
    if (strcmp(region, "KOREA") == 0)
        return 5;
    return 0;
}

const char *ps3scale_community_region_label(const char *title_id)
{
    switch (title_region(title_id)) {
    case 1: return "US";
    case 2: return "EU";
    case 3: return "JAPAN";
    case 4: return "ASIA";
    case 5: return "KOREA";
    default: return "OTHER";
    }
}

static int file_contains_title_id(
    const ps3scale_community_file_t *file,
    const char *title_id)
{
    size_t i, length;
    if (!file || !title_id || !valid_title_id(title_id))
        return 0;
    if (file->title_id[0] && strcmp(file->title_id, title_id) == 0)
        return 1;

    length = strlen(file->path);
    for (i = 0; i + 9 <= length; i++) {
        char candidate[10];
        size_t j;
        if (i > 0 && isalnum((unsigned char)file->path[i - 1]))
            continue;
        if (i + 9 < length &&
            isalnum((unsigned char)file->path[i + 9]))
            continue;
        for (j = 0; j < 9; j++)
            candidate[j] = (char)toupper((unsigned char)file->path[i + j]);
        candidate[9] = '\0';
        if (valid_title_id(candidate) && strcmp(candidate, title_id) == 0)
            return 1;
    }
    return 0;
}


int ps3scale_community_file_matches_id_version(
    const ps3scale_community_file_t *file,
    const ps3scale_game_t *game)
{
    if (!file || !game || !game->title_id[0] ||
        !game->app_ver[0] || !file->app_ver[0] ||
        strcmp(file->app_ver, game->app_ver) != 0)
        return 0;

    /*
     * Exact matching requires the actual region-specific Title ID. Some
     * community files list multiple regional IDs in their path.
     */
    return file_contains_title_id(file, game->title_id);
}

int ps3scale_community_file_matches_exact_game(
    const ps3scale_community_file_t *file,
    const ps3scale_game_t *game)
{
    return file && valid_git_blob_sha1(file->git_blob_sha1) &&
           ps3scale_community_file_matches_id_version(file, game);
}

const char *ps3scale_community_category_label(const char *category)
{
    if (!category)
        return "COMMUNITY FILE";
    if (strcmp(category, "GRAPHICS_FPS") == 0)
        return "GRAPHICS / FPS";
    if (strcmp(category, "GAMEPLAY_CHEAT") == 0)
        return "GAMEPLAY CHEAT";
    if (strcmp(category, "GAMEPLAY_CODE") == 0)
        return "GAMEPLAY CODE";
    if (strcmp(category, "COMMUNITY_CODE") == 0)
        return "COMMUNITY CODE";
    return "COMMUNITY FILE";
}

const char *ps3scale_community_source_label(const char *source_kind)
{
    if (!source_kind)
        return "COMMUNITY FILE";
    if (strcmp(source_kind, "HARDWARE_TESTED_FPS") == 0)
        return "FPS PATCH REPOSITORY";
    if (strcmp(source_kind, "COMMUNITY_CONFIRMED") == 0)
        return "COMMUNITY-CONFIRMED PATCH";
    if (strcmp(source_kind, "COMMUNITY_UNVERIFIED") == 0)
        return "UNVERIFIED COMMUNITY FILE";
    if (strcmp(source_kind, "ARTEMIS_DATABASE") == 0)
        return "ARTEMIS DATABASE FILE";
    if (strcmp(source_kind, "COMMUNITY_CHEATS") == 0)
        return "COMMUNITY CHEAT FILE";
    return "COMMUNITY FILE";
}
