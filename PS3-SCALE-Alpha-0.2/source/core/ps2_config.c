#include "ps3scale/ps2_config.h"

#include <string.h>

static const uint8_t ps2_config_header[8] = {
    0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00
};

static int has_flag(unsigned flags, unsigned flag)
{
    return (flags & flag) != 0;
}

static void write_u32_le(uint8_t *out, uint32_t value)
{
    out[0] = (uint8_t)(value & 0xFFu);
    out[1] = (uint8_t)((value >> 8) & 0xFFu);
    out[2] = (uint8_t)((value >> 16) & 0xFFu);
    out[3] = (uint8_t)((value >> 24) & 0xFFu);
}

static uint32_t read_u32_le(const uint8_t *in)
{
    return (uint32_t)in[0] |
           ((uint32_t)in[1] << 8) |
           ((uint32_t)in[2] << 16) |
           ((uint32_t)in[3] << 24);
}

static int looks_like_title_id(const uint8_t *text, size_t length)
{
    size_t i;
    unsigned letters = 0;
    unsigned digits = 0;

    if (!text || length < 9u || length > 12u)
        return 0;

    for (i = 0; i < length; ++i) {
        uint8_t c = text[i];
        if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z')) {
            ++letters;
        } else if (c >= '0' && c <= '9') {
            ++digits;
        } else if (c != '_' && c != '-' && c != '.') {
            return 0;
        }
    }

    return letters >= 3u && digits >= 4u;
}

static int patches_valid(const ps3scale_ps2_code_patch_t *patches,
                         size_t patch_count)
{
    size_t i;
    size_t j;

    if (patch_count > PS3SCALE_PS2_CONFIG_MAX_CODE_PATCHES ||
        (patch_count != 0 && !patches))
        return 0;

    for (i = 0; i < patch_count; ++i) {
        if (patches[i].ee_address == 0u ||
            (patches[i].ee_address & 3u) != 0 ||
            patches[i].ee_address >= 0x10000000u ||
            patches[i].original_word == patches[i].replacement_word)
            return 0;
        for (j = 0; j < i; ++j) {
            if (patches[i].ee_address == patches[j].ee_address)
                return 0;
        }
    }
    return 1;
}

static int write_patch_command(uint8_t *out, size_t capacity,
                               const ps3scale_ps2_code_patch_t *patches,
                               size_t patch_count, size_t *written)
{
    size_t needed;
    size_t pos;
    size_t i;

    if (written)
        *written = 0;
    if (!out || !written || patch_count == 0 ||
        !patches_valid(patches, patch_count))
        return -1;

    needed = 8u + patch_count * 12u;
    if (capacity < needed)
        return -2;

    out[0] = 0x0A;
    out[1] = 0x00;
    out[2] = 0x00;
    out[3] = 0x00;
    write_u32_le(out + 4u, (uint32_t)patch_count);
    pos = 8u;

    for (i = 0; i < patch_count; ++i) {
        write_u32_le(out + pos, patches[i].ee_address);
        write_u32_le(out + pos + 4u, patches[i].original_word);
        write_u32_le(out + pos + 8u, patches[i].replacement_word);
        pos += 12u;
    }

    *written = pos;
    return 0;
}

int ps3scale_ps2_config_build_with_patches(
    uint8_t *out, size_t capacity, unsigned flags,
    const ps3scale_ps2_code_patch_t *patches, size_t patch_count,
    size_t *out_size)
{
    size_t needed = sizeof(ps2_config_header) + 4u;
    size_t pos;
    const unsigned allowed =
        PS3SCALE_PS2_CFG_DISABLE_SMOOTHING |
        PS3SCALE_PS2_CFG_ENABLE_L2H |
        PS3SCALE_PS2_CFG_FRAME_PACING |
        PS3SCALE_PS2_CFG_ENABLE_PRESSURE |
        PS3SCALE_PS2_CFG_SKIP_ICACHE;

    if (out_size)
        *out_size = 0;
    if (!out || !out_size || (flags & ~allowed) != 0 ||
        (flags == 0 && patch_count == 0) ||
        !patches_valid(patches, patch_count))
        return -1;

    if (has_flag(flags, PS3SCALE_PS2_CFG_DISABLE_SMOOTHING))
        needed += 4u;
    if (has_flag(flags, PS3SCALE_PS2_CFG_ENABLE_L2H))
        needed += 4u;
    if (has_flag(flags, PS3SCALE_PS2_CFG_SKIP_ICACHE))
        needed += 8u;
    if (has_flag(flags, PS3SCALE_PS2_CFG_FRAME_PACING))
        needed += 12u;
    if (has_flag(flags, PS3SCALE_PS2_CFG_ENABLE_PRESSURE))
        needed += 4u;
    if (patch_count != 0)
        needed += 8u + patch_count * 12u;

    if (capacity < needed || capacity > PS3SCALE_PS2_CONFIG_MAX_BYTES ||
        needed > PS3SCALE_PS2_CONFIG_MAX_BYTES)
        return -2;

    memcpy(out, ps2_config_header, sizeof(ps2_config_header));
    pos = sizeof(ps2_config_header);

    if (has_flag(flags, PS3SCALE_PS2_CFG_DISABLE_SMOOTHING)) {
        out[pos++] = 0x44;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
    }

    if (has_flag(flags, PS3SCALE_PS2_CFG_ENABLE_L2H)) {
        out[pos++] = 0x46;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
    }

    if (has_flag(flags, PS3SCALE_PS2_CFG_SKIP_ICACHE)) {
        out[pos++] = 0x21;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
        /* Value 0 skips costly EE instruction-cache analysis/emulation. */
        write_u32_le(out + pos, 0u);
        pos += 4u;
    }

    if (has_flag(flags, PS3SCALE_PS2_CFG_FRAME_PACING)) {
        out[pos++] = 0x48;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
        write_u32_le(out + pos, PS3SCALE_PS2_CFG_VSYNC_MODE_NO_IPU);
        pos += 4u;
        write_u32_le(out + pos, PS3SCALE_PS2_CFG_VSYNC_DELAY_20MS);
        pos += 4u;
    }

    if (has_flag(flags, PS3SCALE_PS2_CFG_ENABLE_PRESSURE)) {
        out[pos++] = 0x50;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
        out[pos++] = 0x00;
    }

    if (patch_count != 0) {
        size_t patch_written = 0;
        if (write_patch_command(out + pos, capacity - pos, patches,
                                patch_count, &patch_written) != 0)
            return -3;
        pos += patch_written;
    }

    /* Empty 0x00 command terminates the CONFIG command stream. */
    out[pos++] = 0x00;
    out[pos++] = 0x00;
    out[pos++] = 0x00;
    out[pos++] = 0x00;

    *out_size = pos;
    return 0;
}

int ps3scale_ps2_config_build(uint8_t *out, size_t capacity,
                              unsigned flags, size_t *out_size)
{
    return ps3scale_ps2_config_build_with_patches(
        out, capacity, flags, NULL, 0, out_size);
}

int ps3scale_ps2_config_append_patches(
    const uint8_t *base, size_t base_size,
    const ps3scale_ps2_code_patch_t *patches, size_t patch_count,
    uint8_t *out, size_t capacity, size_t *out_size)
{
    size_t insertion_offset = 0;
    size_t patch_offset = (size_t)-1;
    size_t terminator_offset = (size_t)-1;
    size_t patch_size = 0;
    size_t needed;
    size_t i;
    int title_footer_found = 0;

    if (out_size)
        *out_size = 0;
    if (!base || !out || !out_size ||
        base_size < sizeof(ps2_config_header) + 4u ||
        base_size > PS3SCALE_PS2_CONFIG_MAX_BYTES ||
        read_u32_le(base) != 0x3Du ||
        !patches_valid(patches, patch_count) || patch_count == 0)
        return -1;

    /*
     * Official/community CONFIGs may carry a Title ID footer:
     *   00 00 00 00 "SCUS-97101"
     * Keep that footer byte-for-byte at the end, but insert the EE patch
     * command immediately before it. Older configs may use a different
     * revision word in the second DWORD; preserve it unchanged.
     */
    for (i = sizeof(ps2_config_header); i + 4u <= base_size; i += 4u) {
        size_t id_length;
        if (read_u32_le(base + i) != 0)
            continue;
        for (id_length = 9u; id_length <= 12u; ++id_length) {
            if (i + 4u + id_length == base_size &&
                looks_like_title_id(base + i + 4u, id_length)) {
                insertion_offset = i;
                title_footer_found = 1;
                break;
            }
        }
        if (title_footer_found)
            break;
    }

    if (!title_footer_found) {
        if (read_u32_le(base + base_size - 4u) != 0)
            return -2;
        terminator_offset = base_size - 4u;
        insertion_offset = terminator_offset;
    }

    /*
     * A second 0x0A command in an arbitrary official CONFIG is not assumed
     * to be composable. The generated PS3 SCALE subset has a strict parser
     * and can be merged; other existing patch streams are refused safely.
     */
    for (i = sizeof(ps2_config_header); i + 4u <= insertion_offset; i += 4u) {
        if (read_u32_le(base + i) == 0x0Au) {
            patch_offset = i;
            break;
        }
    }

    if (patch_offset != (size_t)-1) {
        ps3scale_ps2_code_patch_t merged[PS3SCALE_PS2_CONFIG_MAX_CODE_PATCHES];
        size_t pos = sizeof(ps2_config_header);
        size_t command_end = terminator_offset;
        size_t old_count;
        size_t old_patch_size;
        size_t new_count;
        size_t new_patch_size;
        size_t old_patch_end;
        size_t j;

        if (title_footer_found ||
            memcmp(base, ps2_config_header, sizeof(ps2_config_header)) != 0 ||
            terminator_offset != base_size - 4u ||
            ps3scale_ps2_config_validate_generated(base, base_size) != 0)
            return -3;

        while (pos < command_end && pos != patch_offset) {
            uint32_t command = read_u32_le(base + pos);
            if (command == 0x44u || command == 0x46u || command == 0x50u)
                pos += 4u;
            else if (command == 0x21u)
                pos += 8u;
            else if (command == 0x48u)
                pos += 12u;
            else
                return -3;
        }
        if (pos != patch_offset || command_end - patch_offset < 8u)
            return -3;

        old_count = read_u32_le(base + patch_offset + 4u);
        if (old_count == 0 ||
            old_count > PS3SCALE_PS2_CONFIG_MAX_CODE_PATCHES ||
            patch_count > PS3SCALE_PS2_CONFIG_MAX_CODE_PATCHES - old_count)
            return -4;

        old_patch_size = 8u + old_count * 12u;
        old_patch_end = patch_offset + old_patch_size;
        if (old_patch_end > command_end)
            return -3;

        for (j = 0; j < old_count; ++j) {
            size_t entry = patch_offset + 8u + j * 12u;
            merged[j].ee_address = read_u32_le(base + entry);
            merged[j].original_word = read_u32_le(base + entry + 4u);
            merged[j].replacement_word = read_u32_le(base + entry + 8u);
        }

        {
            int any_existing = 0;
            int all_existing = 1;

            for (j = 0; j < patch_count; ++j) {
                size_t k;
                int found = 0;
                for (k = 0; k < old_count; ++k) {
                    if (merged[k].ee_address == patches[j].ee_address) {
                        found = 1;
                        any_existing = 1;
                        if (merged[k].original_word != patches[j].original_word ||
                            merged[k].replacement_word != patches[j].replacement_word)
                            return -3;
                        break;
                    }
                }
                if (!found)
                    all_existing = 0;
            }
            if (any_existing)
                return all_existing ? -6 : -3;
        }

        for (j = 0; j < patch_count; ++j)
            merged[old_count + j] = patches[j];

        new_count = old_count + patch_count;
        new_patch_size = 8u + new_count * 12u;
        needed = base_size - old_patch_size + new_patch_size;
        if (needed > capacity ||
            needed > PS3SCALE_PS2_CONFIG_MAX_BYTES)
            return -4;

        memcpy(out, base, patch_offset);
        if (write_patch_command(out + patch_offset, capacity - patch_offset,
                merged, new_count, &patch_size) != 0 ||
            patch_size != new_patch_size)
            return -5;
        memcpy(out + patch_offset + patch_size, base + old_patch_end,
               base_size - old_patch_end);
        *out_size = needed;
        if (ps3scale_ps2_config_validate_generated(out, *out_size) != 0) {
            *out_size = 0;
            return -5;
        }
        return 0;
    }

    patch_size = 8u + patch_count * 12u;
    needed = base_size + patch_size;
    if (needed > capacity || needed > PS3SCALE_PS2_CONFIG_MAX_BYTES)
        return -4;

    memcpy(out, base, insertion_offset);
    if (write_patch_command(out + insertion_offset,
            capacity - insertion_offset, patches, patch_count,
            &patch_size) != 0)
        return -5;
    memcpy(out + insertion_offset + patch_size,
           base + insertion_offset, base_size - insertion_offset);

    *out_size = needed;
    return 0;
}

int ps3scale_ps2_config_validate_generated(const uint8_t *data, size_t size)
{
    size_t pos;
    size_t command_end;
    unsigned seen = 0;

    if (!data || size < sizeof(ps2_config_header) + 4u ||
        size > PS3SCALE_PS2_CONFIG_MAX_BYTES)
        return -1;

    if (memcmp(data, ps2_config_header, sizeof(ps2_config_header)) != 0)
        return -2;
    if (read_u32_le(data + size - 4u) != 0)
        return -9;

    command_end = size - 4u;
    pos = sizeof(ps2_config_header);
    while (pos < command_end) {
        unsigned flag;
        uint8_t command;

        if (command_end - pos < 4u)
            return -3;
        if (data[pos + 1u] != 0 || data[pos + 2u] != 0 ||
            data[pos + 3u] != 0)
            return -4;

        command = data[pos];
        if (command == 0x21) {
            if (command_end - pos < 8u ||
                read_u32_le(data + pos + 4u) != 0u)
                return -8;
            flag = PS3SCALE_PS2_CFG_SKIP_ICACHE;
            pos += 8u;
        } else if (command == 0x44) {
            flag = PS3SCALE_PS2_CFG_DISABLE_SMOOTHING;
            pos += 4u;
        } else if (command == 0x46) {
            flag = PS3SCALE_PS2_CFG_ENABLE_L2H;
            pos += 4u;
        } else if (command == 0x48) {
            uint32_t mode;
            uint32_t delay;

            if (command_end - pos < 12u)
                return -3;
            mode = read_u32_le(data + pos + 4u);
            delay = read_u32_le(data + pos + 8u);
            if (mode != PS3SCALE_PS2_CFG_VSYNC_MODE_NO_IPU ||
                delay != PS3SCALE_PS2_CFG_VSYNC_DELAY_20MS)
                return -8;
            flag = PS3SCALE_PS2_CFG_FRAME_PACING;
            pos += 12u;
        } else if (command == 0x50) {
            flag = PS3SCALE_PS2_CFG_ENABLE_PRESSURE;
            pos += 4u;
        } else if (command == 0x0A) {
            uint32_t count;
            size_t patch_pos;
            size_t i;
            size_t j;

            if (command_end - pos < 8u)
                return -3;
            count = read_u32_le(data + pos + 4u);
            if (count == 0 ||
                count > PS3SCALE_PS2_CONFIG_MAX_CODE_PATCHES ||
                command_end - pos < 8u + (size_t)count * 12u)
                return -3;

            patch_pos = pos + 8u;
            for (i = 0; i < count; ++i) {
                uint32_t address = read_u32_le(data + patch_pos);
                uint32_t original = read_u32_le(data + patch_pos + 4u);
                uint32_t replacement = read_u32_le(data + patch_pos + 8u);

                if (address == 0u || (address & 3u) != 0 ||
                    address >= 0x10000000u ||
                    original == replacement)
                    return -10;
                for (j = 0; j < i; ++j) {
                    uint32_t prior = read_u32_le(
                        data + patch_pos - (i - j) * 12u);
                    if (prior == address)
                        return -11;
                }
                patch_pos += 12u;
            }
            flag = 0x10u;
            pos += 8u + (size_t)count * 12u;
        } else {
            return -5;
        }

        if (seen & flag)
            return -6;
        seen |= flag;
    }

    return pos == command_end && seen ? 0 : -7;
}

int ps3scale_ps2_config_validate_external(const uint8_t *data, size_t size,
                                          const char *type)
{
    size_t i;

    if (!data || !type)
        return -1;
    if (strcmp(type, "ENC") == 0) {
        if (size < 16u || size > PS3SCALE_PS2_CLASSICS_CONFIG_MAX_BYTES ||
            memcmp(data, "PS2\0", 4) != 0)
            return -2;
        return 0;
    }
    if (strcmp(type, "CUSTOM") != 0 && strcmp(type, "NET") != 0 &&
        strcmp(type, "GX") != 0 && strcmp(type, "SOFT") != 0)
        return -3;
    if (size == 0u || size > PS3SCALE_PS2_CONFIG_MAX_BYTES)
        return -4;

    /*
     * Some official CUSTOM profiles consist solely of netemu command 0x0A
     * (EE_INSN_REPLACE32), without the optional 0x3D revision header.
     * Accept only mode-0, aligned EE replacements with an exact bounded
     * record count. Modes 1 and 2 are deliberately rejected.
     */
    if (size >= 8u && read_u32_le(data) == 0x0Au) {
        uint32_t count = read_u32_le(data + 4u);

        if (count == 0u || count > PS3SCALE_PS2_CONFIG_MAX_CODE_PATCHES ||
            size != 8u + (size_t)count * 12u)
            return -5;

        for (i = 0; i < count; ++i) {
            uint32_t mode_address = read_u32_le(data + 8u + i * 12u);
            uint32_t mode = mode_address >> 28;
            uint32_t address = mode_address & 0x0FFFFFFFu;

            if (mode != 0u || address == 0u || (address & 3u) != 0u)
                return -6;
        }
        return 0;
    }

    if (size < sizeof(ps2_config_header) ||
        memcmp(data, ps2_config_header, 4) != 0)
        return -4;
    return 0;
}

/*
 * EE_INSN_REPLACE32 (CONFIG command 0x0A) is available only in ps2_netemu.
 * Walk headered CONFIG command boundaries instead of scanning every DWORD:
 * parameter values and title-ID footer bytes are not command opcodes.
 *
 * Returns 1 when a netemu-only command is found, 0 when a terminated,
 * understood command stream contains none, and -1 when the stream cannot be
 * classified safely. Raw CUSTOM 0x0A patch-only files are recognized too.
 */
static int config_netemu_patch_state(const uint8_t *data, size_t size)
{
    size_t pos;

    if (!data || size < 4u)
        return -1;

    if (read_u32_le(data) == 0x0Au)
        return 1;

    /* The second header DWORD is a revision field; older official CONFIGs
       use other values and must remain eligible for CUSTOM fallback checks. */
    if (size < sizeof(ps2_config_header) + 4u ||
        read_u32_le(data) != 0x3Du)
        return -1;

    pos = sizeof(ps2_config_header);
    while (pos <= size && size - pos >= 4u) {
        uint32_t command = read_u32_le(data + pos);
        size_t command_size;

        if (command == 0u)
            return 0;
        if (command == 0x0Au)
            return 1;

        switch (command) {
            case 0x44u:
            case 0x46u:
            case 0x50u:
                command_size = 4u;
                break;
            case 0x21u:
                command_size = 8u;
                break;
            case 0x48u:
                command_size = 12u;
                break;
            default:
                return -1;
        }

        if (size - pos < command_size)
            return -1;
        pos += command_size;
    }

    return -1;
}

int ps3scale_ps2_config_validate_external_for_backend(
    const uint8_t *data, size_t size, const char *type,
    const char *backend_type)
{
    if (!type || !backend_type || !backend_type[0] ||
        ps3scale_ps2_config_validate_external(data, size, type) != 0)
        return -1;

    if (strcmp(backend_type, "ENC") == 0)
        return strcmp(type, "ENC") == 0 ? 0 : -2;
    if (strcmp(type, "ENC") == 0)
        return -2;

    if (strcmp(backend_type, "NET") == 0)
        return (strcmp(type, "NET") == 0 ||
                strcmp(type, "CUSTOM") == 0) ? 0 : -3;

    if (strcmp(backend_type, "GX") == 0 ||
        strcmp(backend_type, "SOFT") == 0) {
        if (strcmp(type, "NET") == 0)
            return -3;
        if ((strcmp(type, "GX") == 0 || strcmp(type, "SOFT") == 0) &&
            strcmp(type, backend_type) != 0)
            return -3;
        {
            int patch_state = config_netemu_patch_state(data, size);

            if (patch_state == 1 ||
                (strcmp(type, "CUSTOM") == 0 && patch_state != 0))
                return -4;
        }
        return (strcmp(type, "CUSTOM") == 0 ||
                strcmp(type, backend_type) == 0) ? 0 : -3;
    }

    return -3;
}
