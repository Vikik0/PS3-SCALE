#ifndef _XOPEN_SOURCE
#define _XOPEN_SOURCE 700
#endif

#include "ps3scale/profile_apply.h"

#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define TEST_ROOT "/tmp/ps3scale-profile-apply-test"
#define TEST_SCRIPT_DIR TEST_ROOT "/wm_ingame"
#define TEST_SCRIPT_PATH TEST_SCRIPT_DIR "/BLUS30464.bat"
#define TEST_TEMP_PATH TEST_SCRIPT_PATH ".part"
#define TEST_VICTIM_PATH TEST_ROOT "/user-owned-file.txt"

static int write_text(const char *path, const char *value)
{
    FILE *file = fopen(path, "wb");
    size_t length = strlen(value);
    if (!file)
        return -1;
    if (fwrite(value, 1, length, file) != length) {
        fclose(file);
        return -1;
    }
    return fclose(file) == 0 ? 0 : -1;
}

static int read_text(const char *path, char *buffer, size_t capacity)
{
    FILE *file = fopen(path, "rb");
    size_t used;
    if (!file)
        return -1;
    used = fread(buffer, 1, capacity - 1, file);
    buffer[used] = '\0';
    if (ferror(file)) {
        fclose(file);
        return -1;
    }
    fclose(file);
    return 0;
}

static size_t count_occurrences(const char *haystack, const char *needle)
{
    size_t count = 0;
    size_t needle_length = strlen(needle);
    const char *cursor = haystack;

    if (!needle_length)
        return 0;
    while ((cursor = strstr(cursor, needle)) != NULL) {
        count++;
        cursor += needle_length;
    }
    return count;
}

static void cleanup(void)
{
    (void)unlink(TEST_SCRIPT_PATH);
    (void)unlink(TEST_TEMP_PATH);
    (void)unlink(TEST_VICTIM_PATH);
    (void)rmdir(TEST_SCRIPT_DIR);
    (void)rmdir(TEST_ROOT);
}

int main(void)
{
    ps3scale_profile_t profile;
    char script[8192];
    size_t length;

    cleanup();
    if (mkdir(TEST_ROOT, 0777) != 0 && errno != EEXIST)
        return 1;
    if (mkdir(TEST_SCRIPT_DIR, 0777) != 0 && errno != EEXIST)
        return 1;

    memset(&profile, 0, sizeof(profile));
    strcpy(profile.title_id, "BLUS30464");
    strcpy(profile.app_ver, "01.05");
    strcpy(profile.title, "Skate 3");
    strcpy(profile.effect, "60 FPS");
    strcpy(profile.trust, "A_HARDWARE_TESTED");
    strcpy(profile.patches, "94713A,06,00");
    strcpy(profile.source_url, "https://github.com/example/profiles");
    profile.patch_count = 1;
    profile.delay_seconds = 120;

    assert(ps3scale_profile_is_auto_apply_eligible(&profile));
    /* Preview uses the same strict parser as the one-launch script. */
    assert(ps3scale_profile_patch_preview(script, sizeof(script), &profile) == 0);
    assert(strcmp(script,
        "PATCH PREVIEW: 0x0094713A | EXPECT 06 | REPLACE 00") == 0);
    profile.patch_count = 2;
    assert(ps3scale_profile_patch_preview(script, sizeof(script), &profile) == -1);
    profile.patch_count = 1;
    strcpy(profile.patches, "94713A,0G,00");
    assert(ps3scale_profile_patch_preview(script, sizeof(script), &profile) == -1);
    strcpy(profile.patches, "94713A,06,00;947140,00,01");
    assert(ps3scale_profile_patch_preview(script, sizeof(script), &profile) == -1);
    strcpy(profile.patches, "94713A,06,00");

    /* A pre-existing temporary symlink must not be followed or removed. */
    assert(write_text(TEST_VICTIM_PATH, "USER DATA MUST SURVIVE\\n") == 0);
    assert(symlink(TEST_VICTIM_PATH, TEST_TEMP_PATH) == 0);
    assert(ps3scale_profile_script_install(&profile) == -5);
    assert(read_text(TEST_VICTIM_PATH, script, sizeof(script)) == 0);
    assert(strcmp(script, "USER DATA MUST SURVIVE\\n") == 0);
    assert(unlink(TEST_TEMP_PATH) == 0);

    /* An existing regular temporary file is also preserved. */
    assert(write_text(TEST_TEMP_PATH, "PRE-EXISTING TEMP DATA\\n") == 0);
    assert(ps3scale_profile_script_install(&profile) == -5);
    assert(read_text(TEST_TEMP_PATH, script, sizeof(script)) == 0);
    assert(strcmp(script, "PRE-EXISTING TEMP DATA\\n") == 0);
    assert(unlink(TEST_TEMP_PATH) == 0);

    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         profile.patches) == 0);
    assert(ps3scale_profile_script_install(&profile) == 0);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         profile.patches) == 1);
    assert(ps3scale_profile_script_state_for_profile(&profile) == 1);

    /* A matching header is not enough: any edited script body is stale. */
    assert(write_text(TEST_SCRIPT_PATH,
        "# PS3 SCALE AUTO PROFILE V2 TITLE_ID=BLUS30464 APP_VER=01.05 PATCHES=94713A,06,00\n"
        "# MANUAL EDIT: body differs from the generated script\n") == 0);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         profile.patches) == -2);
    assert(ps3scale_profile_script_install(&profile) == 0);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         profile.patches) == 1);

    assert(ps3scale_profile_script_state(profile.title_id, "01.06",
                                         profile.patches) == -2);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         NULL) == -2);
    assert(ps3scale_profile_script_install(&profile) == 1);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         "947130,06,00") == -2);

    /* Address alignment must not widen the search to neighboring bytes. */
    strcpy(profile.patches, "947130,06,00");
    assert(ps3scale_profile_script_install(&profile) == 0);
    assert(read_text(TEST_SCRIPT_PATH, script, sizeof(script)) == 0);
    assert(strstr(script,
        "/patch.ps3?addr=00947130&stop=00947150&step=64&find=06&rep=1&val=00") != NULL);
    strcpy(profile.patches, "94713F,06,00");
    assert(ps3scale_profile_script_install(&profile) == 0);
    assert(read_text(TEST_SCRIPT_PATH, script, sizeof(script)) == 0);
    assert(strstr(script,
        "/patch.ps3?addr=0094713F&stop=0094715F&step=64&find=06&rep=1&val=00") != NULL);
    strcpy(profile.patches, "94713A,06,00");
    assert(ps3scale_profile_script_install(&profile) == 0);

    assert(read_text(TEST_SCRIPT_PATH, script, sizeof(script)) == 0);
    assert(strstr(script,
        "# PS3 SCALE AUTO PROFILE V3 TITLE_ID=BLUS30464 APP_VER=01.05 "
        "PATCHES=94713A,06,00 DELAY=120") != NULL);
    assert(strstr(script,
        "/patch.ps3?addr=0094713A&stop=0094715A&step=64&find=06&rep=1&val=00") != NULL);
    assert(strstr(script, "logfile /dev_hdd0/game/PS3SCALE1/USRDIR/profile_apply.log") != NULL);
    assert(strstr(script, "log PS3 SCALE: submitting guarded memory patch request.") != NULL);
    assert(strstr(script, "abort if not titleid BLUS30464") != NULL);
    assert(count_occurrences(script,
        "wait 2\nabort if xmb\nabort if not titleid BLUS30464\n") == 60);
    assert(strstr(script, "del " TEST_SCRIPT_PATH) != NULL);
    assert(strstr(script, "end if\nend if\n") != NULL);
    assert(strstr(script, "popup") == NULL);
    assert(strstr(script, "beep") == NULL);
    length = strlen(script);
    assert(length >= 2 && script[length - 1] == '\n' &&
           script[length - 2] == '\n');

    /* A previous V1 script is owned but stale and can be safely removed. */
    assert(write_text(TEST_SCRIPT_PATH,
        "# PS3 SCALE AUTO PROFILE V1 TITLE_ID=BLUS30464 APP_VER=01.05\n") == 0);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         profile.patches) == -2);
    assert(ps3scale_profile_script_remove(profile.title_id) == 0);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         profile.patches) == 0);

    /* A marker-prefix collision is still a user-owned script, not ours. */
    assert(write_text(TEST_SCRIPT_PATH,
        "# PS3 SCALE AUTO PROFILE V2X TITLE_ID=BLUS30464\n") == 0);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         profile.patches) == -1);
    assert(ps3scale_profile_script_install(&profile) == -2);
    assert(ps3scale_profile_script_remove(profile.title_id) == -2);
    assert(read_text(TEST_SCRIPT_PATH, script, sizeof(script)) == 0);
    assert(strcmp(script,
        "# PS3 SCALE AUTO PROFILE V2X TITLE_ID=BLUS30464\n") == 0);

    /* A script that is not owned by PS3 SCALE must never be overwritten/deleted. */
    assert(write_text(TEST_SCRIPT_PATH, "# USER WEBMAN SCRIPT\n") == 0);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         profile.patches) == -1);
    assert(ps3scale_profile_script_install(&profile) == -2);
    assert(ps3scale_profile_script_remove(profile.title_id) == -2);
    assert(read_text(TEST_SCRIPT_PATH, script, sizeof(script)) == 0);
    assert(strcmp(script, "# USER WEBMAN SCRIPT\n") == 0);

    /* A foreign script reached through a symlink is still user-owned. */
    assert(unlink(TEST_SCRIPT_PATH) == 0);
    assert(write_text(TEST_VICTIM_PATH, "# USER WEBMAN SCRIPT\n") == 0);
    assert(symlink(TEST_VICTIM_PATH, TEST_SCRIPT_PATH) == 0);
    assert(ps3scale_profile_script_state(profile.title_id, profile.app_ver,
                                         profile.patches) == -1);
    assert(ps3scale_profile_script_install(&profile) == -2);
    assert(ps3scale_profile_script_remove(profile.title_id) == -2);
    assert(read_text(TEST_VICTIM_PATH, script, sizeof(script)) == 0);
    assert(strcmp(script, "# USER WEBMAN SCRIPT\n") == 0);
    assert(unlink(TEST_SCRIPT_PATH) == 0);
    strcpy(profile.trust, "B_COMMUNITY_MANUAL");
    assert(!ps3scale_profile_is_auto_apply_eligible(&profile));
    assert(ps3scale_profile_script_install(&profile) == -1);
    strcpy(profile.trust, "B_COMMUNITY");
    assert(!ps3scale_profile_is_auto_apply_eligible(&profile));
    assert(ps3scale_profile_script_install(&profile) == -1);
    strcpy(profile.trust, "A_HARDWARE_TESTED");

    /* Multi-write, invalid delay, non-community and unsafe source entries are refused. */
    profile.patch_count = 0;
    assert(!ps3scale_profile_is_auto_apply_eligible(&profile));
    assert(ps3scale_profile_script_install(&profile) == -3);
    profile.patch_count = 2;
    assert(!ps3scale_profile_is_auto_apply_eligible(&profile));
    assert(ps3scale_profile_script_install(&profile) == -3);
    profile.patch_count = 1;
    profile.delay_seconds = 601;
    assert(ps3scale_profile_script_install(&profile) == -1);
    profile.delay_seconds = 120;
    strcpy(profile.trust, "C_UNVERIFIED");
    assert(ps3scale_profile_script_install(&profile) == -1);
    strcpy(profile.trust, "A_HARDWARE_TESTED");
    strcpy(profile.source_url, "https://example.invalid/\nbeep1");
    assert(ps3scale_profile_script_install(&profile) == -1);

    cleanup();
    puts("PS3 SCALE one-launch profile script tests: PASS");
    return 0;
}
