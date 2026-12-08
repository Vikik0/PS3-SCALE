#ifndef _XOPEN_SOURCE
#define _XOPEN_SOURCE 700
#endif

#include "ps3scale/ps2_config_store.h"
#include "ps3scale/ps2_config.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define TEST_LIMIT 64u

static void write_file(const char *path, const char *contents)
{
    FILE *fp = fopen(path, "wb");
    size_t length = strlen(contents);

    assert(fp != NULL);
    assert(fwrite(contents, 1, length, fp) == length);
    assert(fclose(fp) == 0);
}

static void expect_file(const char *path, const char *expected)
{
    char buffer[128];
    FILE *fp = fopen(path, "rb");
    size_t length = strlen(expected);

    assert(fp != NULL);
    assert(length < sizeof(buffer));
    assert(fread(buffer, 1, sizeof(buffer), fp) == length);
    assert(memcmp(buffer, expected, length) == 0);
    assert(fclose(fp) == 0);
}

int main(void)
{
    char root[128];
    char target[192], backup[192], backup_temp[192];
    char rollback[192], restore_temp[192], download_temp[192];
    char target2[192], backup2[192], rollback2[192], download2[192];
    char staged[192];
    char oversized[192], oversized_backup[192], oversized_temp[192];
    char symlink_path[192], symlink_backup[192], symlink_temp[192];
    char real_dir[192], alias_dir[192], nested_target[192], alias_target[192];
    char large[TEST_LIMIT + 2u];
    int written;

    written = snprintf(root, sizeof(root), "/tmp/ps3scale_ps2_store_%ld",
                       (long)getpid());
    assert(written > 0 && (size_t)written < sizeof(root));
    assert(mkdir(root, 0700) == 0);

#define MAKE_PATH(destination, suffix) do { \
    written = snprintf((destination), sizeof(destination), "%s/%s", root, (suffix)); \
    assert(written > 0 && (size_t)written < sizeof(destination)); \
} while (0)

    MAKE_PATH(target, "game.iso.CONFIG");
    MAKE_PATH(backup, "game.iso.CONFIG.bak");
    MAKE_PATH(backup_temp, "game.iso.CONFIG.backup.tmp");
    MAKE_PATH(rollback, "game.iso.CONFIG.rollback");
    MAKE_PATH(restore_temp, "game.iso.CONFIG.restore.tmp");
    MAKE_PATH(download_temp, "game.iso.CONFIG.download");
    MAKE_PATH(target2, "new.iso.CONFIG");
    MAKE_PATH(backup2, "new.iso.CONFIG.bak");
    MAKE_PATH(rollback2, "new.iso.CONFIG.rollback");
    MAKE_PATH(download2, "new.iso.CONFIG.download");
    MAKE_PATH(staged, "staged.CONFIG");
    MAKE_PATH(oversized, "large.CONFIG");
    MAKE_PATH(oversized_backup, "large.CONFIG.bak");
    MAKE_PATH(oversized_temp, "large.CONFIG.tmp");
    MAKE_PATH(symlink_path, "linked.CONFIG");
    MAKE_PATH(symlink_backup, "linked.CONFIG.bak");
    MAKE_PATH(symlink_temp, "linked.CONFIG.tmp");
    MAKE_PATH(real_dir, "real-config-dir");
    MAKE_PATH(alias_dir, "linked-config-dir");
    MAKE_PATH(nested_target, "real-config-dir/nested.CONFIG");
    MAKE_PATH(alias_target, "linked-config-dir/nested.CONFIG");

    {
        static const unsigned char external_config[] = {
            0x3D, 0x00, 0x00, 0x00, 0x57, 0x44, 0x00, 0x00,
            0x0B, 0x00, 0x00, 0x00
        };
        unsigned char generated_config[64];
        size_t generated_size = 0;

        assert(ps3scale_ps2_config_build(
            generated_config, sizeof(generated_config),
            PS3SCALE_PS2_CFG_ENABLE_L2H, &generated_size) == 0);
        assert(ps3scale_ps2_config_store_stage(
            staged, generated_config, generated_size, TEST_LIMIT) == 0);
        unsigned char readback[64];
        size_t readback_size = 0;

        assert(ps3scale_ps2_config_store_is_generated(staged, TEST_LIMIT) == 1);
        assert(ps3scale_ps2_config_store_read(
            staged, readback, sizeof(readback), TEST_LIMIT,
            &readback_size) == 0);
        assert(readback_size == generated_size);
        assert(memcmp(readback, generated_config, generated_size) == 0);
        assert(unlink(staged) == 0);

        assert(ps3scale_ps2_config_store_stage(
            staged, external_config, sizeof(external_config), TEST_LIMIT) == 0);
        assert(ps3scale_ps2_config_store_is_generated(staged, TEST_LIMIT) == 0);
        assert(unlink(staged) == 0);
    }

    assert(ps3scale_ps2_config_store_stage(
        staged, "staged-config", strlen("staged-config"), TEST_LIMIT) == 0);
    expect_file(staged, "staged-config");
    assert(ps3scale_ps2_config_store_stage(
        staged, "must-not-overwrite", strlen("must-not-overwrite"),
        TEST_LIMIT) == -2);
    assert(ps3scale_ps2_config_store_stage(
        staged, "oversized", TEST_LIMIT + 1u, TEST_LIMIT) == -1);

    write_file(target, "original-config");
    assert(ps3scale_ps2_config_store_probe(target, TEST_LIMIT, NULL) == 1);
    assert(ps3scale_ps2_config_store_backup(
        target, backup, backup_temp, TEST_LIMIT) == 0);
    expect_file(backup, "original-config");
    assert(ps3scale_ps2_config_store_can_replace(
        target, backup, TEST_LIMIT) == 1);
    assert(ps3scale_ps2_config_store_backup(
        target, backup, backup_temp, TEST_LIMIT) == -2);

    write_file(target, "changed-config");
    assert(ps3scale_ps2_config_store_can_replace(
        target, backup, TEST_LIMIT) == -1);
    write_file(download_temp, "downloaded-config");
    assert(ps3scale_ps2_config_store_install(
        download_temp, target, backup, rollback, TEST_LIMIT) == -2);
    expect_file(target, "changed-config");
    expect_file(download_temp, "downloaded-config");

    assert(ps3scale_ps2_config_store_restore(
        target, backup, rollback, restore_temp, TEST_LIMIT) == 0);
    expect_file(target, "original-config");
    expect_file(rollback, "changed-config");
    assert(ps3scale_ps2_config_store_restore(
        target, backup, rollback, restore_temp, TEST_LIMIT) == 1);
    assert(unlink(rollback) == 0);

    assert(ps3scale_ps2_config_store_can_replace(
        target, backup, TEST_LIMIT) == 1);
    write_file(download_temp, "downloaded-config");
    assert(ps3scale_ps2_config_store_install(
        download_temp, target, backup, rollback, TEST_LIMIT) == 0);
    expect_file(target, "downloaded-config");
    expect_file(rollback, "original-config");
    assert(ps3scale_ps2_config_store_restore(
        target, backup, rollback, restore_temp, TEST_LIMIT) == 0);
    expect_file(target, "original-config");
    expect_file(rollback, "downloaded-config");
    assert(ps3scale_ps2_config_store_restore(
        target, backup, rollback, restore_temp, TEST_LIMIT) == 1);

    /*
     * A stale rollback from an earlier transaction must block replacement.
     * Otherwise install could succeed while leaving restore permanently
     * blocked by a rollback file that differs from the saved backup.
     */
    write_file(download_temp, "second-download");
    assert(ps3scale_ps2_config_store_install(
        download_temp, target, backup, rollback, TEST_LIMIT) == -3);
    expect_file(target, "original-config");
    expect_file(download_temp, "second-download");
    expect_file(rollback, "downloaded-config");
    assert(ps3scale_ps2_config_store_restore(
        target, backup, rollback, restore_temp, TEST_LIMIT) == 1);

    /* A stale backup must not be attached to a new CONFIG at the same path. */
    write_file(backup2, "backup-from-previous-game");
    write_file(download2, "new-title-config");
    assert(ps3scale_ps2_config_store_install(
        download2, target2, backup2, rollback2, TEST_LIMIT) == -3);
    assert(ps3scale_ps2_config_store_probe(
        target2, TEST_LIMIT, NULL) == 0);
    expect_file(download2, "new-title-config");
    expect_file(backup2, "backup-from-previous-game");
    assert(unlink(backup2) == 0);

    assert(ps3scale_ps2_config_store_install(
        download2, target2, backup2, rollback2, TEST_LIMIT) == 0);
    expect_file(target2, "new-title-config");

    /* Restore must not ignore a stale rollback when the active target is gone. */
    write_file(backup2, "new-title-config");
    assert(unlink(target2) == 0);
    write_file(rollback2, "stale-rollback");
    assert(ps3scale_ps2_config_store_restore(
        target2, backup2, rollback2, restore_temp, TEST_LIMIT) == -3);
    assert(ps3scale_ps2_config_store_probe(target2, TEST_LIMIT, NULL) == 0);
    expect_file(backup2, "new-title-config");
    expect_file(rollback2, "stale-rollback");
    assert(unlink(rollback2) == 0);
    assert(ps3scale_ps2_config_store_restore(
        target2, backup2, rollback2, restore_temp, TEST_LIMIT) == 0);
    expect_file(target2, "new-title-config");

    /* A missing target with a leftover rollback is also a conflict. */
    assert(unlink(target2) == 0);
    write_file(rollback2, "stale-rollback");
    write_file(download2, "retry-title-config");
    assert(ps3scale_ps2_config_store_install(
        download2, target2, backup2, rollback2, TEST_LIMIT) == -3);
    assert(ps3scale_ps2_config_store_probe(target2, TEST_LIMIT, NULL) == 0);
    expect_file(download2, "retry-title-config");
    expect_file(rollback2, "stale-rollback");

    memset(large, 'X', sizeof(large));
    {
        FILE *fp = fopen(oversized, "wb");
        assert(fp != NULL);
        assert(fwrite(large, 1, sizeof(large), fp) == sizeof(large));
        assert(fclose(fp) == 0);
    }
    assert(ps3scale_ps2_config_store_probe(
        oversized, TEST_LIMIT, NULL) == -1);
    assert(ps3scale_ps2_config_store_backup(
        oversized, oversized_backup, oversized_temp, TEST_LIMIT) == -4);

    /* Symlinks are not accepted as CONFIG files or writable temp paths. */
    assert(symlink(target, symlink_path) == 0);
    assert(ps3scale_ps2_config_store_probe(
        symlink_path, TEST_LIMIT, NULL) == -1);
    assert(ps3scale_ps2_config_store_backup(
        symlink_path, symlink_backup, symlink_temp, TEST_LIMIT) == -4);
    /* Staging must also refuse a symlink and leave its referent untouched. */
    assert(ps3scale_ps2_config_store_stage(
        symlink_path, "must-not-follow-link",
        strlen("must-not-follow-link"), TEST_LIMIT) == -2);
    expect_file(target, "original-config");
    assert(ps3scale_ps2_config_store_probe(
        symlink_path, TEST_LIMIT, NULL) == -1);
    assert(ps3scale_ps2_config_store_probe(
        target, TEST_LIMIT, NULL) == 1);
    assert(unlink(symlink_path) == 0);

    /* Reject a symlink in a parent directory, not just the final filename. */
    assert(mkdir(real_dir, 0700) == 0);
    write_file(nested_target, "nested-original");
    assert(symlink(real_dir, alias_dir) == 0);
    assert(ps3scale_ps2_config_store_probe(
        nested_target, TEST_LIMIT, NULL) == 1);
    assert(ps3scale_ps2_config_store_probe(
        alias_target, TEST_LIMIT, NULL) == -1);
    assert(ps3scale_ps2_config_store_stage(
        alias_target, "must-not-follow-parent-link",
        strlen("must-not-follow-parent-link"), TEST_LIMIT) == -2);
    expect_file(nested_target, "nested-original");
    assert(unlink(alias_dir) == 0);
    assert(unlink(nested_target) == 0);
    assert(rmdir(real_dir) == 0);

    assert(symlink(target, symlink_temp) == 0);
    assert(ps3scale_ps2_config_store_backup(
        target, symlink_backup, symlink_temp, TEST_LIMIT) == -3);
    expect_file(target, "original-config");
    assert(unlink(symlink_temp) == 0);

    /* The conflicting rollback and staged replacement remain untouched. */
    expect_file(target, "original-config");
    expect_file(download_temp, "second-download");
    expect_file(rollback, "downloaded-config");
    expect_file(backup, "original-config");

    assert(unlink(target) == 0);
    assert(unlink(download_temp) == 0);
    assert(unlink(backup) == 0);
    assert(unlink(rollback) == 0);
    assert(unlink(rollback2) == 0);
    assert(unlink(backup2) == 0);
    assert(unlink(download2) == 0);
    assert(unlink(staged) == 0);
    assert(unlink(oversized) == 0);
    assert(rmdir(root) == 0);

    puts("PS3 SCALE PS2 CONFIG backup/restore tests: PASS");
    return 0;
}
