#include "ps3scale/ps2_config.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void)
{
    static const uint8_t expected_all[] = {
        0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
        0x44, 0x00, 0x00, 0x00,
        0x46, 0x00, 0x00, 0x00,
        0x21, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00,
        0x48, 0x00, 0x00, 0x00,
        0x01, 0x00, 0x00, 0x00,
        0x20, 0x4E, 0x00, 0x00,
        0x50, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00
    };
    static const uint8_t expected_frame_pacing[] = {
        0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
        0x48, 0x00, 0x00, 0x00,
        0x01, 0x00, 0x00, 0x00,
        0x20, 0x4E, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00
    };
    static const uint8_t expected_icache[] = {
        0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
        0x21, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00
    };
    static const uint8_t expected_pressure[] = {
        0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
        0x50, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00
    };
    static const uint8_t expected_patch[] = {
        0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
        0x0A, 0x00, 0x00, 0x00,
        0x01, 0x00, 0x00, 0x00,
        0x60, 0x18, 0x16, 0x00,
        0x01, 0x02, 0x03, 0x04,
        0x00, 0x00, 0x62, 0x2C,
        0x00, 0x00, 0x00, 0x00
    };
    uint8_t data[128];
    size_t size = 0;
    ps3scale_ps2_code_patch_t patch = {
        0x00161860u, 0x04030201u, 0x2C620000u
    };

    assert(ps3scale_ps2_config_build(
        data, sizeof(data),
        PS3SCALE_PS2_CFG_DISABLE_SMOOTHING |
        PS3SCALE_PS2_CFG_ENABLE_L2H |
        PS3SCALE_PS2_CFG_SKIP_ICACHE |
        PS3SCALE_PS2_CFG_FRAME_PACING |
        PS3SCALE_PS2_CFG_ENABLE_PRESSURE,
        &size) == 0);
    assert(size == sizeof(expected_all));
    assert(memcmp(data, expected_all, sizeof(expected_all)) == 0);
    assert(ps3scale_ps2_config_validate_generated(data, size) == 0);

    assert(ps3scale_ps2_config_build(
        data, sizeof(data), PS3SCALE_PS2_CFG_SKIP_ICACHE, &size) == 0);
    assert(size == sizeof(expected_icache));
    assert(memcmp(data, expected_icache, sizeof(expected_icache)) == 0);
    assert(ps3scale_ps2_config_validate_generated(data, size) == 0);
    data[12] = 1u;
    assert(ps3scale_ps2_config_validate_generated(data, size) != 0);
    data[12] = 0u;

    assert(ps3scale_ps2_config_build(
        data, sizeof(data), PS3SCALE_PS2_CFG_ENABLE_PRESSURE, &size) == 0);
    assert(size == sizeof(expected_pressure));
    assert(memcmp(data, expected_pressure, sizeof(expected_pressure)) == 0);
    assert(ps3scale_ps2_config_validate_generated(data, size) == 0);

    assert(ps3scale_ps2_config_build(
        data, sizeof(data),
        PS3SCALE_PS2_CFG_FRAME_PACING, &size) == 0);
    assert(size == sizeof(expected_frame_pacing));
    assert(memcmp(data, expected_frame_pacing,
                  sizeof(expected_frame_pacing)) == 0);
    assert(ps3scale_ps2_config_validate_generated(data, size) == 0);

    assert(ps3scale_ps2_config_build_with_patches(
        data, sizeof(data), 0, &patch, 1, &size) == 0);
    assert(size == sizeof(expected_patch));
    assert(memcmp(data, expected_patch, sizeof(expected_patch)) == 0);
    assert(ps3scale_ps2_config_validate_generated(data, size) == 0);
    {
        uint8_t zero_address_data[sizeof(expected_patch)];
        memcpy(zero_address_data, expected_patch, sizeof(expected_patch));
        memset(zero_address_data + 16u, 0, 4u);
        assert(ps3scale_ps2_config_validate_generated(
            zero_address_data, sizeof(zero_address_data)) != 0);
    }

    {
        uint8_t base[64];
        uint8_t merged[128];
        uint8_t patch_base[64];
        uint8_t patch_merged[128];
        size_t base_size = 0;
        size_t merged_size = 0;
        size_t patch_base_size = 0;
        size_t patch_merged_size = 0;
        ps3scale_ps2_code_patch_t second_patch = {
            0x00161864u, 0x11223344u, 0x55667788u
        };

        assert(ps3scale_ps2_config_build(
            base, sizeof(base),
            PS3SCALE_PS2_CFG_ENABLE_L2H | PS3SCALE_PS2_CFG_SKIP_ICACHE,
            &base_size) == 0);
        assert(ps3scale_ps2_config_append_patches(
            base, base_size, &patch, 1, merged, sizeof(merged),
            &merged_size) == 0);
        assert(merged_size == base_size + 20u);
        assert(memcmp(merged, base, base_size - 4u) == 0);
        assert(ps3scale_ps2_config_validate_generated(
            merged, merged_size) == 0);
        assert(ps3scale_ps2_config_append_patches(
            merged, merged_size, &patch, 1, base, sizeof(base),
            &base_size) == -6);

        assert(ps3scale_ps2_config_build_with_patches(
            patch_base, sizeof(patch_base), PS3SCALE_PS2_CFG_ENABLE_L2H,
            &patch, 1, &patch_base_size) == 0);
        assert(ps3scale_ps2_config_append_patches(
            patch_base, patch_base_size, &second_patch, 1,
            patch_merged, sizeof(patch_merged), &patch_merged_size) == 0);
        assert(patch_merged_size == patch_base_size + 12u);
        assert(ps3scale_ps2_config_validate_generated(
            patch_merged, patch_merged_size) == 0);
        assert(patch_merged[12] == 0x0A && patch_merged[16] == 0x02);
        assert(patch_merged[20] == 0x60 && patch_merged[21] == 0x18);
        assert(patch_merged[32] == 0x64 && patch_merged[33] == 0x18);
        {
            uint8_t already_output[128];
            size_t already_size = 0;
            memset(already_output, 0xA5, sizeof(already_output));
            assert(ps3scale_ps2_config_append_patches(
                patch_merged, patch_merged_size, &second_patch, 1,
                already_output, sizeof(already_output), &already_size) == -6);
            assert(already_size == 0);
            assert(already_output[0] == 0xA5 &&
                   already_output[sizeof(already_output) - 1u] == 0xA5);
        }
        {
            ps3scale_ps2_code_patch_t conflicting_patch = {
                0x00161860u, 0x04030201u, 0x2C620001u
            };
            ps3scale_ps2_code_patch_t partial_patches[2] = {
                patch, second_patch
            };
            assert(ps3scale_ps2_config_append_patches(
                patch_base, patch_base_size, &conflicting_patch, 1,
                patch_merged, sizeof(patch_merged), &patch_merged_size) == -3);
            assert(ps3scale_ps2_config_append_patches(
                patch_base, patch_base_size, partial_patches, 2,
                patch_merged, sizeof(patch_merged), &patch_merged_size) == -3);
        }

        {
            static const uint8_t title_id_config[] = {
                0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
                0x00, 0x00, 0x00, 0x00,
                'S', 'L', 'U', 'S', '-', '2', '1', '2', '6', '0'
            };
            assert(ps3scale_ps2_config_append_patches(
                title_id_config, sizeof(title_id_config),
                &patch, 1, merged, sizeof(merged), &merged_size) == 0);
            assert(merged_size == sizeof(title_id_config) + 20u);
            assert(memcmp(merged, title_id_config, 8u) == 0);
            assert(merged[8] == 0x0A && merged[12] == 0x01);
            assert(memcmp(merged + 28u, title_id_config + 8u,
                          sizeof(title_id_config) - 8u) == 0);
        }

        {
            static const uint8_t official_config[] = {
                0x3D, 0x00, 0x00, 0x00, 0x89, 0x3D, 0x00, 0x00,
                0x1C, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
                0x1D, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
                0x00, 0x00, 0x00, 0x00,
                'S', 'C', 'U', 'S', '-', '9', '7', '1', '0', '1'
            };
            uint8_t official_merged[128];
            size_t official_merged_size = 0;
            ps3scale_ps2_code_patch_t official_second = {
                0x00161864u, 0x11223344u, 0x55667788u
            };

            assert(ps3scale_ps2_config_validate_external(
                official_config, sizeof(official_config), "NET") == 0);
            assert(ps3scale_ps2_config_append_patches(
                official_config, sizeof(official_config),
                &patch, 1, official_merged, sizeof(official_merged),
                &official_merged_size) == 0);
            assert(official_merged_size == sizeof(official_config) + 20u);
            assert(memcmp(official_merged, official_config, 24u) == 0);
            assert(official_merged[24] == 0x0A &&
                   official_merged[28] == 0x01);
            assert(memcmp(official_merged + 44u, official_config + 24u,
                          sizeof(official_config) - 24u) == 0);
            assert(ps3scale_ps2_config_validate_external(
                official_merged, official_merged_size, "NET") == 0);

            assert(ps3scale_ps2_config_append_patches(
                official_merged, official_merged_size, &official_second, 1,
                merged, sizeof(merged), &merged_size) == -3);
        }
    }

    {
        static const uint8_t community_config[] = {
            0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
            0x21, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00
        };
        uint8_t merged[128];
        size_t merged_size = 0;

        assert(ps3scale_ps2_config_append_patches(
            community_config, sizeof(community_config),
            &patch, 1, merged, sizeof(merged), &merged_size) == 0);
        assert(merged_size == sizeof(community_config) + 20u);
        assert(memcmp(merged, community_config,
                      sizeof(community_config) - 4u) == 0);
        assert(ps3scale_ps2_config_validate_external(
            merged, merged_size, "CUSTOM") == 0);

        assert(ps3scale_ps2_config_append_patches(
            community_config, sizeof(community_config) - 4u,
            &patch, 1, merged, sizeof(merged), &merged_size) == -2);
    }

    patch.ee_address = 0x00161861u;
    assert(ps3scale_ps2_config_build_with_patches(
        data, sizeof(data), 0, &patch, 1, &size) < 0);
    patch.ee_address = 0x00161860u;
    patch.original_word = patch.replacement_word;
    assert(ps3scale_ps2_config_build_with_patches(
        data, sizeof(data), 0, &patch, 1, &size) < 0);
    patch.original_word = 0x04030201u;
    patch.ee_address = 0x10161860u;
    assert(ps3scale_ps2_config_build_with_patches(
        data, sizeof(data), 0, &patch, 1, &size) < 0);
    patch.ee_address = 0u;
    assert(ps3scale_ps2_config_build_with_patches(
        data, sizeof(data), 0, &patch, 1, &size) < 0);

    assert(ps3scale_ps2_config_build(data, sizeof(data), 0, &size) < 0);
    assert(ps3scale_ps2_config_build(data, sizeof(data), 0x80, &size) < 0);
    assert(ps3scale_ps2_config_build(data, 8,
        PS3SCALE_PS2_CFG_DISABLE_SMOOTHING, &size) < 0);

    data[8] = 0x45;
    assert(ps3scale_ps2_config_validate_generated(data, 12) < 0);

    assert(ps3scale_ps2_config_build(
        data, sizeof(data), PS3SCALE_PS2_CFG_FRAME_PACING, &size) == 0);
    data[12] = 0x02;
    assert(ps3scale_ps2_config_validate_generated(data, size) < 0);
    assert(ps3scale_ps2_config_build(
        data, sizeof(data), PS3SCALE_PS2_CFG_FRAME_PACING, &size) == 0);
    data[16] = 0x21;
    assert(ps3scale_ps2_config_validate_generated(data, size) < 0);

    {
        static const uint8_t external_config[] = {
            0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
            0x44, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00
        };
        static const uint8_t custom_headered_parameter_0a[] = {
            0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
            0x48, 0x00, 0x00, 0x00,
            0x0A, 0x00, 0x00, 0x00,
            0x20, 0x4E, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00
        };
        static const uint8_t custom_headered_old_revision[] = {
            0x3D, 0x00, 0x00, 0x00, 0x12, 0x34, 0x56, 0x78,
            0x44, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00
        };
        static const uint8_t custom_headered_unknown_command[] = {
            0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
            0x77, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00
        };
        static const uint8_t custom_headered_title_footer[] = {
            0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
            0x44, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00,
            'S', 'C', 'U', 'S', '-', '9', '7', '1', '0', '1'
        };
        static const uint8_t external_ee_patch[] = {
            0x0A, 0x00, 0x00, 0x00,
            0x01, 0x00, 0x00, 0x00,
            0x04, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00,
            0x08, 0x00, 0x00, 0x00
        };
        static const uint8_t external_ee_patch_bad_mode[] = {
            0x0A, 0x00, 0x00, 0x00,
            0x01, 0x00, 0x00, 0x00,
            0x04, 0x00, 0x00, 0x10,
            0x00, 0x00, 0x00, 0x00,
            0x08, 0x00, 0x00, 0x00
        };
        static const uint8_t external_ee_patch_truncated[] = {
            0x0A, 0x00, 0x00, 0x00,
            0x01, 0x00, 0x00, 0x00,
            0x04, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00
        };
        static const uint8_t custom_headered_ee_patch[] = {
            0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
            0x0A, 0x00, 0x00, 0x00,
            0x01, 0x00, 0x00, 0x00,
            0x04, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00,
            0x08, 0x00, 0x00, 0x00,
            0x00, 0x00, 0x00, 0x00
        };
        static const uint8_t external_enc[] = {
            0x50, 0x53, 0x32, 0x00, 0x01, 0x02, 0x03, 0x04,
            0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C
        };
        assert(ps3scale_ps2_config_validate_external(
            external_config, sizeof(external_config), "CUSTOM") == 0);
        assert(ps3scale_ps2_config_validate_external(
            external_ee_patch, sizeof(external_ee_patch), "CUSTOM") == 0);
        assert(ps3scale_ps2_config_validate_external(
            external_ee_patch_bad_mode,
            sizeof(external_ee_patch_bad_mode), "CUSTOM") == -6);
        assert(ps3scale_ps2_config_validate_external(
            external_ee_patch_truncated,
            sizeof(external_ee_patch_truncated), "CUSTOM") == -5);
        /* CUSTOM fallback is allowed on NET, but 0x0A is netemu-only. */
        assert(ps3scale_ps2_config_validate_external_for_backend(
            external_ee_patch, sizeof(external_ee_patch),
            "CUSTOM", "NET") == 0);
        assert(ps3scale_ps2_config_validate_external_for_backend(
            external_ee_patch, sizeof(external_ee_patch),
            "CUSTOM", "GX") == -4);
        assert(ps3scale_ps2_config_validate_external_for_backend(
            external_ee_patch, sizeof(external_ee_patch),
            "CUSTOM", "SOFT") == -4);
        assert(ps3scale_ps2_config_validate_external_for_backend(
            custom_headered_ee_patch, sizeof(custom_headered_ee_patch),
            "CUSTOM", "GX") == -4);
        assert(ps3scale_ps2_config_validate_external_for_backend(
            custom_headered_ee_patch, sizeof(custom_headered_ee_patch),
            "CUSTOM", "NET") == 0);
        /* Safe CUSTOM files remain valid fallbacks; exact backend types win. */
        assert(ps3scale_ps2_config_validate_external_for_backend(
            external_config, sizeof(external_config), "CUSTOM", "GX") == 0);
        /* 0x0A inside a 0x48 parameter is data, not a command opcode. */
        assert(ps3scale_ps2_config_validate_external_for_backend(
            custom_headered_parameter_0a,
            sizeof(custom_headered_parameter_0a), "CUSTOM", "GX") == 0);
        assert(ps3scale_ps2_config_validate_external_for_backend(
            custom_headered_parameter_0a,
            sizeof(custom_headered_parameter_0a), "CUSTOM", "SOFT") == 0);
        /* The second header DWORD is a revision value, not a fixed signature. */
        assert(ps3scale_ps2_config_validate_external_for_backend(
            custom_headered_old_revision,
            sizeof(custom_headered_old_revision), "CUSTOM", "GX") == 0);
        /* Unknown CUSTOM streams cannot be proven portable across backends. */
        assert(ps3scale_ps2_config_validate_external_for_backend(
            custom_headered_unknown_command,
            sizeof(custom_headered_unknown_command), "CUSTOM", "GX") == -4);
        /* Title-ID footer bytes after the terminator are not command data. */
        assert(ps3scale_ps2_config_validate_external_for_backend(
            custom_headered_title_footer,
            sizeof(custom_headered_title_footer), "CUSTOM", "GX") == 0);
        assert(ps3scale_ps2_config_validate_external_for_backend(
            external_config, sizeof(external_config), "NET", "GX") == -3);
        assert(ps3scale_ps2_config_validate_external_for_backend(
            external_config, sizeof(external_config), "GX", "SOFT") == -3);
        assert(ps3scale_ps2_config_validate_external_for_backend(
            external_config, sizeof(external_config), "GX", "GX") == 0);
        assert(ps3scale_ps2_config_validate_external_for_backend(
            external_enc, sizeof(external_enc), "ENC", "ENC") == 0);
        assert(ps3scale_ps2_config_validate_external(
            external_enc, sizeof(external_enc), "ENC") == 0);
        {
            uint8_t *large_enc = (uint8_t *)malloc(
                PS3SCALE_PS2_CLASSICS_CONFIG_MAX_BYTES + 1u);
            assert(large_enc != NULL);
            memset(large_enc, 0, PS3SCALE_PS2_CLASSICS_CONFIG_MAX_BYTES + 1u);
            memcpy(large_enc, "PS2\0", 4u);
            assert(ps3scale_ps2_config_validate_external(
                large_enc, 49152u, "ENC") == 0);
            assert(ps3scale_ps2_config_validate_external(
                large_enc, PS3SCALE_PS2_CLASSICS_CONFIG_MAX_BYTES, "ENC") == 0);
            assert(ps3scale_ps2_config_validate_external(
                large_enc, PS3SCALE_PS2_CLASSICS_CONFIG_MAX_BYTES + 1u,
                "ENC") == -2);
            free(large_enc);
        }
        assert(ps3scale_ps2_config_validate_external(
            external_config, sizeof(external_config), "UNKNOWN") < 0);
    }

    puts("PS3 SCALE PS2 CONFIG builder tests: PASS");
    return 0;
}
