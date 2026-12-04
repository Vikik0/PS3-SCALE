#include "ps3scale/iso9660.h"

#include <ctype.h>
#include <stdint.h>
#include <limits.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

#define ISO_SECTOR_SIZE 2048u
#define ISO_PVD_LBA    16u
#define ISO_MAX_ROOT_BYTES (1024u * 1024u)
#define ISO_MAX_SYSTEM_CNF  (16u * 1024u)
#define ISO_MAX_FILE_EXTENTS 32u

typedef struct {
    uint32_t lba;
    uint32_t size;
} iso_file_extent_t;

typedef struct {
    iso_file_extent_t extents[ISO_MAX_FILE_EXTENTS];
    size_t extent_count;
    size_t total_size;
    unsigned char flags;
} iso_file_t;

static int find_root_file(const unsigned char *root, size_t root_size,
                          const char *wanted, size_t max_size,
                          iso_file_t *file, unsigned char *flags);
static int read_iso_file(FILE *fp, const iso_file_t *file,
                         unsigned char *out, size_t capacity);
static int boot_filename_from_cnf(const unsigned char *data, size_t size,
                                  char *out, size_t out_size)
{
    size_t pass;

    if (!data || !out || out_size < 8u)
        return -1;
    out[0] = '\0';

    /*
     * PS2 discs may contain both BOOT and BOOT2 entries. BOOT2 is the PS2
     * executable and must win regardless of the order of lines in SYSTEM.CNF;
     * BOOT is retained only as a compatibility fallback.
     */
    for (pass = 0; pass < 2u; ++pass) {
        size_t pos = 0;

        while (pos < size) {
            size_t line_start = pos;
            size_t line_end;
            size_t key_start;
            size_t key_len;
            size_t value_start;
            size_t value_end;
            size_t colon;
            size_t i;
            size_t output_len = 0;
            size_t component_start = 0;
            unsigned int depth = 0;
            int is_boot2_key;
            int is_boot_key;

            while (pos < size && data[pos] != '\n' && data[pos] != '\r')
                ++pos;
            line_end = pos;
            while (pos < size && (data[pos] == '\n' || data[pos] == '\r'))
                ++pos;

            key_start = line_start;
            while (key_start < line_end &&
                   (data[key_start] == ' ' || data[key_start] == '\t'))
                ++key_start;
            key_len = line_end - key_start;
            is_boot2_key =
                key_len >= 5u &&
                equal_ci_n((const char *)data + key_start, "BOOT2", 5u) &&
                (key_len == 5u || data[key_start + 5u] == ' ' ||
                 data[key_start + 5u] == '\t' || data[key_start + 5u] == '=');
            is_boot_key =
                !is_boot2_key && key_len >= 4u &&
                equal_ci_n((const char *)data + key_start, "BOOT", 4u) &&
                (key_len == 4u || data[key_start + 4u] == ' ' ||
                 data[key_start + 4u] == '\t' || data[key_start + 4u] == '=');
            if ((pass == 0u && !is_boot2_key) ||
                (pass == 1u && !is_boot_key))
                continue;

            while (key_start < line_end && data[key_start] != '=')
                ++key_start;
            if (key_start == line_end)
                return -1;

            value_start = key_start + 1u;
            while (value_start < line_end &&
                   (data[value_start] == ' ' || data[value_start] == '\t'))
                ++value_start;

            colon = value_start;
            while (colon < line_end && data[colon] != ':')
                ++colon;
            if (colon == line_end)
                return -1;

            value_start = colon + 1u;
            while (value_start < line_end &&
                   (data[value_start] == '\\' || data[value_start] == '/'))
                ++value_start;

            value_end = line_end;
            while (value_end > value_start &&
                   (data[value_end - 1u] == ' ' ||
                    data[value_end - 1u] == '\t'))
                --value_end;
            if (value_start >= value_end)
                return -1;

            /* Keep the full relative path; reject traversal and bad separators. */
            for (i = value_start; i < value_end; ++i) {
                unsigned char ch = data[i];
                if (ch == '\\' || ch == '/') {
                    if (output_len == 0u || out[output_len - 1u] == '/')
                        return -1;
                    if (output_len + 1u >= out_size)
                        return -1;
                    out[output_len++] = '/';
                } else {
                    if (ch == ':' || ch < 0x20u || ch == 0x7Fu ||
                        output_len + 1u >= out_size)
                        return -1;
                    out[output_len++] = (char)toupper(ch);
                }
            }

            if (output_len == 0u || out[output_len - 1u] == '/')
                return -1;
            out[output_len] = '\0';

            for (i = 0; i <= output_len; ++i) {
                if (i == output_len || out[i] == '/') {
                    size_t component_len = i - component_start;
                    if (component_len == 0u ||
                        (component_len == 1u && out[component_start] == '.') ||
                        (component_len == 2u && out[component_start] == '.' &&
                         out[component_start + 1u] == '.'))
                        return -1;
                    if (++depth > 16u)
                        return -1;
                    component_start = i + 1u;
                }
            }

            /* Add ISO9660's common ;1 version only to the final component. */
            {
                const char *last_separator = strrchr(out, '/');
                size_t final_start = last_separator
                    ? (size_t)(last_separator - out) + 1u : 0u;
                if (memchr(out + final_start, ';',
                           output_len - final_start) == NULL) {
                    if (output_len + 3u > out_size)
                        return -1;
                    out[output_len++] = ';';
                    out[output_len++] = '1';
                    out[output_len] = '\0';
                }
            }
            return 0;
        }
    }

    return -1;
}

static int validate_ps2_elf(const unsigned char *elf, size_t size)
{
    if (!elf || size < 52u ||
        memcmp(elf, "\x7F" "ELF", 4u) != 0 ||
        elf[4] != 1u || elf[5] != 1u || elf[6] != 1u ||
        read_le16(elf + 18u) != 8u)
        return -1;
    return 0;
}

int ps3scale_ps2_iso_load_boot_elf(const char *iso_path,
                                  unsigned char **elf_data,
                                  size_t *elf_size,
                                  char *serial, size_t serial_size,
                                  uint32_t *pcsx2_elf_hash)
{
    FILE *fp = NULL;
    unsigned char pvd[ISO_SECTOR_SIZE];
    unsigned char *root = NULL;
    unsigned char *system_cnf = NULL;
    unsigned char *elf = NULL;
    uint32_t root_lba, root_size;
    iso_file_t cnf_file, boot_file;
    unsigned char cnf_flags = 0;
    char boot_name[128];
    size_t pos;
    uint32_t hash = 0;
    int result = -1;

    if (elf_data)
        *elf_data = NULL;
    if (elf_size)
        *elf_size = 0;
    if (pcsx2_elf_hash)
        *pcsx2_elf_hash = 0;
    if (!iso_path || !elf_data || !elf_size || !serial ||
        serial_size < 12u || !pcsx2_elf_hash)
        return -1;
    serial[0] = '\0';

    fp = fopen(iso_path, "rb");
    if (!fp)
        return -2;

    if (read_at(fp, (uint64_t)ISO_PVD_LBA * ISO_SECTOR_SIZE,
                pvd, sizeof(pvd)) != 0)
        goto cleanup;
    if (pvd[0] != 1 || memcmp(pvd + 1, "CD001", 5) != 0 || pvd[6] != 1)
        goto cleanup;
    if (pvd[156] < 34u)
        goto cleanup;

    root_lba = read_le32(pvd + 158u);
    root_size = read_le32(pvd + 166u);
    if (!root_lba || root_size == 0 || root_size > ISO_MAX_ROOT_BYTES)
        goto cleanup;

    root = (unsigned char *)malloc(root_size);
    if (!root)
        goto cleanup;
    if (read_at(fp, (uint64_t)root_lba * ISO_SECTOR_SIZE,
                root, root_size) != 0)
        goto cleanup;

    if (find_root_file(root, root_size, "SYSTEM.CNF;1",
                       ISO_MAX_SYSTEM_CNF, &cnf_file, &cnf_flags) != 0 ||
        (cnf_flags & 0x02u) != 0u || cnf_file.total_size == 0u)
        goto cleanup;

    system_cnf = (unsigned char *)malloc(cnf_file.total_size);
    if (!system_cnf)
        goto cleanup;
    if (read_iso_file(fp, &cnf_file, system_cnf, cnf_file.total_size) != 0)
        goto cleanup;

    if (serial_at(system_cnf, cnf_file.total_size, serial, serial_size) != 0 ||
        boot_filename_from_cnf(system_cnf, cnf_file.total_size,
                               boot_name, sizeof(boot_name)) != 0)
        goto cleanup;

    if (find_iso_path(fp, root_lba, root_size, boot_name,
                      &boot_file) != 0 ||
        boot_file.total_size < 52u ||
        boot_file.total_size > ISO_MAX_BOOT_ELF_BYTES)
        goto cleanup;

    elf = (unsigned char *)malloc(boot_file.total_size);
    if (!elf)
        goto cleanup;
    if (read_iso_file(fp, &boot_file, elf, boot_file.total_size) != 0 ||
        validate_ps2_elf(elf, boot_file.total_size) != 0)
        goto cleanup;

    /*
     * Match PCSX2's ElfObject::GetCRC(): despite the historical name,
     * this is a 32-bit XOR of little-endian words, not polynomial CRC32.
     * Replacing it with a standard CRC would break every pinned .pnach hash.
     */
    for (pos = 0; pos + 4u <= boot_file.total_size; pos += 4u)
        hash ^= read_le32(elf + pos);

    *elf_data = elf;
    *elf_size = boot_file.total_size;
    *pcsx2_elf_hash = hash;
    elf = NULL;
    result = 0;

cleanup:
    free(elf);
    free(system_cnf);
    free(root);
    if (fp)
        fclose(fp);
    if (result != 0)
        serial[0] = '\0';
    return result;
}

int ps3scale_ps2_elf_read_exec_word(const unsigned char *elf_data,
                                   size_t elf_size,
                                   uint32_t ee_address,
                                   uint32_t *word_out)
{
    uint32_t phoff;
    uint16_t phentsize;
    uint16_t phnum;
    uint16_t i;

    if (!word_out || validate_ps2_elf(elf_data, elf_size) != 0 ||
        (ee_address & 3u) != 0 || ee_address >= 0x10000000u)
        return -1;

    phoff = read_le32(elf_data + 28u);
    phentsize = read_le16(elf_data + 42u);
    phnum = read_le16(elf_data + 44u);
    if (phentsize < 32u || phnum == 0 || phnum > 64u ||
        (uint64_t)phoff + (uint64_t)phentsize * phnum > elf_size)
        return -2;

    for (i = 0; i < phnum; ++i) {
        const unsigned char *ph = elf_data + phoff + (size_t)i * phentsize;
        uint32_t type = read_le32(ph);
        uint32_t offset = read_le32(ph + 4u);
        uint32_t vaddr = read_le32(ph + 8u);
        uint32_t filesz = read_le32(ph + 16u);
        uint32_t flags = read_le32(ph + 24u);
        uint64_t end_address = (uint64_t)vaddr + filesz;
        uint64_t file_offset;

        if (type != 1u || (flags & 1u) == 0 ||
            ee_address < vaddr ||
            (uint64_t)ee_address + 4u > end_address)
            continue;

        file_offset = (uint64_t)offset + (ee_address - vaddr);
        if (file_offset + 4u > elf_size)
            return -3;

        *word_out = read_le32(elf_data + file_offset);
        return 0;
    }

    return -4;
}
