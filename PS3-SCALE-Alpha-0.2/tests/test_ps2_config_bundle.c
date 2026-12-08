#include "ps3scale/ps2_config_bundle.h"
#include "ps3scale/ps2_config.h"
#include "ps3scale/ps2_config_store.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>


static void assert_file_equals(const char *path,
                               const unsigned char *expected,
                               size_t expected_size)
{
    unsigned char buffer[PS3SCALE_PS2_CONFIG_MAX_BYTES];
    size_t actual_size = 0;

    assert(expected_size <= sizeof(buffer));
    assert(ps3scale_ps2_config_store_read(
        path, buffer, sizeof(buffer), PS3SCALE_PS2_CONFIG_MAX_BYTES,
        &actual_size) == 0);
    assert(actual_size == expected_size);
    assert(memcmp(buffer, expected, expected_size) == 0);
}

static void test_real_file_install_and_restore(const unsigned char *payload,
                                               size_t payload_size)
{
    static const unsigned char original[] = {
        0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
        0x44, 0x00, 0x00, 0x00
    };
    char root[160];
    char target[224], backup[224], backup_temp[224];
    char rollback[224], staged[224], restore_temp[224];
    int written;

    written = snprintf(root, sizeof(root),
                       "/tmp/ps3scale_bundle_install_%ld", (long)getpid());
    assert(written > 0 && (size_t)written < sizeof(root));
    assert(mkdir(root, 0700) == 0);

#define BUNDLE_TEST_PATH(dst, suffix) do { \
    written = snprintf((dst), sizeof(dst), "%s/%s", root, (suffix)); \
    assert(written > 0 && (size_t)written < sizeof(dst)); \
} while (0)

    BUNDLE_TEST_PATH(target, "game.iso.CONFIG");
    BUNDLE_TEST_PATH(backup, "game.iso.CONFIG.bak");
    BUNDLE_TEST_PATH(backup_temp, "game.iso.CONFIG.backup.tmp");
    BUNDLE_TEST_PATH(rollback, "game.iso.CONFIG.rollback");
    BUNDLE_TEST_PATH(staged, "game.iso.CONFIG.download");
    BUNDLE_TEST_PATH(restore_temp, "game.iso.CONFIG.restore.tmp");

    /* Start with an existing config, preserve it, then atomically replace it. */
    assert(ps3scale_ps2_config_store_stage(
        target, original, sizeof(original),
        PS3SCALE_PS2_CONFIG_MAX_BYTES) == 0);
    assert(ps3scale_ps2_config_store_backup(
        target, backup, backup_temp,
        PS3SCALE_PS2_CONFIG_MAX_BYTES) == 0);
    assert_file_equals(backup, original, sizeof(original));

    assert(ps3scale_ps2_config_store_stage(
        staged, payload, payload_size,
        PS3SCALE_PS2_CONFIG_MAX_BYTES) == 0);
    assert(ps3scale_ps2_config_store_install(
        staged, target, backup, rollback,
        PS3SCALE_PS2_CONFIG_MAX_BYTES) == 0);
    assert_file_equals(target, payload, payload_size);
    assert_file_equals(backup, original, sizeof(original));
    assert_file_equals(rollback, original, sizeof(original));

    /* Restore must put the original bytes back and retain the replaced copy. */
    assert(ps3scale_ps2_config_store_restore(
        target, backup, rollback, restore_temp,
        PS3SCALE_PS2_CONFIG_MAX_BYTES) == 0);
    assert_file_equals(target, original, sizeof(original));
    assert_file_equals(rollback, payload, payload_size);
    assert(ps3scale_ps2_config_store_restore(
        target, backup, rollback, restore_temp,
        PS3SCALE_PS2_CONFIG_MAX_BYTES) == 1);

    assert(unlink(target) == 0);
    assert(unlink(backup) == 0);
    assert(unlink(rollback) == 0);
    assert(rmdir(root) == 0);
#undef BUNDLE_TEST_PATH
}

int main(int argc, char **argv)
{
    ps3scale_ps2_config_bundle_t bundle = {0};
    const unsigned char *data = NULL;
    size_t size = 0;
    char sha1[41];

    assert(argc == 2);
    assert(ps3scale_ps2_config_bundle_load(argv[1], &bundle) == 0);
    assert(ps3scale_ps2_config_bundle_count(&bundle) == 1403u);

    assert(ps3scale_ps2_config_bundle_find(
        &bundle, "CUSTOM", "SLES_553.45", &data, &size, sha1) == 1);
    assert(size == 16u);
    assert(strcmp(sha1, "1a97d276ee350454e3c415356fa4b3ed4904d844") == 0);
    assert(data[0] == 0x3du && data[1] == 0u && data[2] == 0u && data[3] == 0u);

    assert(ps3scale_ps2_config_bundle_find(
        &bundle, "CUSTOM", "SLPS_200.17", &data, &size, sha1) == 1);
    assert(size == 212u);
    assert(strcmp(sha1, "708bebc884c86af1fcc41d39c228bbf3c6d34fe1") == 0);
    assert(data[0] == 0x0au && data[1] == 0u &&
           data[2] == 0u && data[3] == 0u);
    assert(data[4] == 17u && data[5] == 0u &&
           data[6] == 0u && data[7] == 0u);
    assert(ps3scale_ps2_config_validate_external(
        data, size, "CUSTOM") == 0);
    test_real_file_install_and_restore(data, size);

    assert(ps3scale_ps2_config_bundle_find(
        &bundle, "NET", "SLPM_657.32", &data, &size, sha1) == 1);
    assert(size == 30u);
    assert(strcmp(sha1, "9b0cfba011c646e0ac8e46c63cfb79a1a0560363") == 0);

    assert(ps3scale_ps2_config_bundle_find(
        &bundle, "CUSTOM", "sles-55345", &data, &size, sha1) == 1);
    assert(size == 16u);
    assert(ps3scale_ps2_config_bundle_find(
        &bundle, "NET", "SLUS_999.99", &data, &size, sha1) == 0);
    assert(ps3scale_ps2_config_bundle_find(
        &bundle, "ENC", "SLUS_999.99", &data, &size, sha1) == -1);

    ps3scale_ps2_config_bundle_free(&bundle);
    assert(ps3scale_ps2_config_bundle_count(&bundle) == 0u);
    puts("PS3 SCALE offline PS2 CONFIG bundle lookup tests: PASS");
    return 0;
}
