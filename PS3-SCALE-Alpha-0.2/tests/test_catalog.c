#include "ps3scale/catalog.h"

#include <stdio.h>
#include <string.h>
#include <unistd.h>

static int write_catalog(const char *path, const char *contents)
{
    FILE *file = fopen(path, "wb");
    size_t length;
    if (!file) return -1;
    length = strlen(contents);
    if (fwrite(contents, 1, length, file) != length) {
        fclose(file);
        return -1;
    }
    return fclose(file) == 0 ? 0 : -1;
}

int main(int argc, char **argv)
{
    static const char valid[] =
        "# PS3 SCALE catalogue test\n"
        "BLUS30464\t01.05\tSkate 3\t60 FPS\tA_HARDWARE_TESTED\t"
        "94713A,06,00\tCommunity hardware-tested.\t"
        "https://github.com/example/profiles\t120\n"
        "BCUS98174\t01.11\tThe Last of Us\t60 FPS\tB_COMMUNITY_MANUAL\t"
        "1571A6F,02,01;1571A70,04,05\tTwo writes.\t"
        "https://github.com/example/profiles\t120\n"
        "BLUS30330\t01.02\tBrutal Legend\tManual only\tB_COMMUNITY_MANUAL\t"
        "C479F,02,01\tReapply required in the main menu.\t"
        "https://github.com/example/profiles\t0\n"
        "BLUS30127\t01.00\tGrand Theft Auto IV\t60 FPS\tB_COMMUNITY\t"
        "F18830,3D,00\tLegacy eight-column row.\t"
        "https://github.com/example/profiles\n"
        "BLUS30262\t01.00\tWheelman\tUpdate to 01.01 first\tB_COMMUNITY_MANUAL\t"
        "\tPSUF reports 01.00 is not supported; update to 01.01.\t"
        "https://github.com/example/profiles\t120\n"
        "BLUS30591\t*\tCall of Duty: Black Ops\tNative 60 FPS target - no patch\t"
        "NATIVE_60_ADVISORY\t\tPSUF native60 Title ID advisory; version scope not published.\t"
        "https://github.com/example/native60\t0\n";
    static const char invalid[] =
        "BLUS30464\t01.05\tSkate 3\t60 FPS\tB_COMMUNITY\t"
        "94713A,06,GG\tBad replacement byte.\t"
        "https://github.com/example/profiles\n";
    static const char invalid_zero_address[] =
        "BLUS30464\t01.05\tSkate 3\t60 FPS\tB_COMMUNITY\t"
        "0,06,00\tZero address.\t"
        "https://github.com/example/profiles\n";
    static const char invalid_noop[] =
        "BLUS30464\t01.05\tSkate 3\t60 FPS\tB_COMMUNITY\t"
        "94713A,06,06\tNo-op patch.\t"
        "https://github.com/example/profiles\n";
    static const char invalid_source_url[] =
        "BLUS30464\t01.05\tSkate 3\t60 FPS\tB_COMMUNITY\t"
        "94713A,06,00\tControl character in source.\t"
        "https://example.com/\001bad\n";
    static const char invalid_high_address[] =
        "BLUS30464\t01.05\tSkate 3\t60 FPS\tB_COMMUNITY\t"
        "FFFFFFE0,06,00\tAddress overflows safe search window.\t"
        "https://github.com/example/profiles\n";
    static const char invalid_delay[] =
        "BLUS30464\t01.05\tSkate 3\t60 FPS\tA_HARDWARE_TESTED\t"
        "94713A,06,00\tDelay exceeds limit.\t"
        "https://github.com/example/profiles\t601\n";
    static const char invalid_empty_auto[] =
        "BLUS30464\t01.05\tSkate 3\t60 FPS\tA_HARDWARE_TESTED\t"
        "\tNo guarded signature.\t"
        "https://github.com/example/profiles\t120\n";
    const char *path = "/tmp/ps3scale_catalog_test.tsv";
    ps3scale_catalog_t catalog;
    ps3scale_game_list_t games;
    ps3scale_game_t game;

    memset(&catalog, 0, sizeof(catalog));
    if (write_catalog(path, valid) != 0)
        return 1;
    if (ps3scale_catalog_load(path, &catalog) != 6)
        return 2;
    if (catalog.count != 6 || catalog.items[0].patch_count != 1 ||
        catalog.items[1].patch_count != 2 ||
        strcmp(catalog.items[2].trust, "B_COMMUNITY_MANUAL") != 0 ||
        catalog.items[0].delay_seconds != 120 ||
        catalog.items[2].delay_seconds != 0 ||
        catalog.items[3].delay_seconds != 120 ||
        catalog.items[4].patch_count != 0 ||
        catalog.items[4].delay_seconds != 120 ||
        catalog.items[5].patch_count != 0 ||
        catalog.items[5].delay_seconds != 0 ||
        strcmp(catalog.items[5].trust, "NATIVE_60_ADVISORY") != 0)
        return 3;
    if (strcmp(catalog.items[0].region, "NORTH AMERICA") != 0 ||
        strcmp(catalog.items[1].region, "NORTH AMERICA") != 0 ||
        strcmp(catalog.items[5].region, "NORTH AMERICA") != 0)
        return 35;
    if (!ps3scale_profile_is_auto_apply_eligible(&catalog.items[0]) ||
        ps3scale_profile_is_auto_apply_eligible(&catalog.items[1]) ||
        ps3scale_profile_is_auto_apply_eligible(&catalog.items[2]) ||
        ps3scale_profile_is_auto_apply_eligible(&catalog.items[3]) ||
        ps3scale_profile_is_auto_apply_eligible(&catalog.items[4]) ||
        ps3scale_profile_is_auto_apply_eligible(&catalog.items[5]) ||
        !ps3scale_profile_is_native_60(&catalog.items[5]) ||
        ps3scale_profile_is_native_60(&catalog.items[4]))
        return 27;
    if (!ps3scale_catalog_match(&catalog, "BLUS30464", "01.05"))
        return 4;
    if (ps3scale_catalog_match(&catalog, "BLUS30591", "01.13") !=
        &catalog.items[5])
        return 34;
    if (ps3scale_catalog_match(&catalog, "BLUS30464", "01.06"))
        return 5;
    if (ps3scale_catalog_match(&catalog, "BLUS30464", ""))
        return 6;

    ps3scale_game_list_init(&games);
    memset(&game, 0, sizeof(game));
    game.kind = PS3SCALE_GAME_PS3_FOLDER;
    strcpy(game.title_id, "BLUS30464");
    strcpy(game.app_ver, "01.05");
    strcpy(game.title, "Skate 3");
    strcpy(game.region, "NORTH AMERICA");
    if (!ps3scale_catalog_match_game(&catalog, &game))
        return 25;
    strcpy(game.region, "EUROPE");
    if (ps3scale_catalog_match_game(&catalog, &game))
        return 26;
    strcpy(game.region, "NORTH AMERICA");
    if (ps3scale_game_list_add(&games, &game) != 1)
        return 7;
    game.kind = PS3SCALE_GAME_PS2_ISO;
    strcpy(game.title_id, "BCUS98174");
    strcpy(game.app_ver, "01.11");
    if (ps3scale_game_list_add(&games, &game) != 0)
        return 8;
    if (ps3scale_catalog_count_matches(&catalog, &games) != 1)
        return 9;

    if (write_catalog(path, invalid) != 0)
        return 10;
    if (ps3scale_catalog_load(path, &catalog) >= 0)
        return 11;
    if (catalog.count != 6)
        return 12;

    if (write_catalog(path, invalid_zero_address) != 0)
        return 13;
    if (ps3scale_catalog_load(path, &catalog) >= 0)
        return 14;
    if (catalog.count != 6)
        return 15;

    if (write_catalog(path, invalid_noop) != 0)
        return 16;
    if (ps3scale_catalog_load(path, &catalog) >= 0)
        return 17;
    if (catalog.count != 6)
        return 18;

    if (write_catalog(path, invalid_high_address) != 0)
        return 19;
    if (ps3scale_catalog_load(path, &catalog) >= 0)
        return 20;
    if (catalog.count != 6)
        return 21;

    if (write_catalog(path, invalid_source_url) != 0)
        return 22;
    if (ps3scale_catalog_load(path, &catalog) >= 0)
        return 23;
    if (catalog.count != 6)
        return 24;

    if (write_catalog(path, invalid_delay) != 0)
        return 28;
    if (ps3scale_catalog_load(path, &catalog) >= 0)
        return 29;
    if (catalog.count != 6)
        return 30;

    if (write_catalog(path, invalid_empty_auto) != 0)
        return 31;
    if (ps3scale_catalog_load(path, &catalog) >= 0)
        return 32;
    if (catalog.count != 6)
        return 33;

    unlink(path);

    if (argc > 1) {
        ps3scale_catalog_t signed_catalog;
        int signed_count;
        memset(&signed_catalog, 0, sizeof(signed_catalog));
        signed_count = ps3scale_catalog_load_signed(argv[1], &signed_catalog);
        if (signed_count <= 0 || signed_catalog.count != (size_t)signed_count ||
            !ps3scale_catalog_match(&signed_catalog, "BCUS98174", "01.11"))
            return 36;
    }

    puts("PS3 SCALE online catalog tests: PASS");
    return 0;
}
