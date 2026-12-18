#include "ps3scale/ps2_config_db.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv)
{
    static const char *path = "/tmp/ps3scale_ps2_config_index_test.tsv";
    static const char *duplicate_path =
        "/tmp/ps3scale_ps2_config_duplicate_test.tsv";
    ps3scale_ps2_config_db_t db = {0};
    const ps3scale_ps2_config_entry_t *found;
    char normalized[PS3SCALE_PS2_CONFIG_ID_MAX];
    char url[512];
    FILE *fp = fopen(path, "wb");

    assert(fp != NULL);
    fputs("# type\ttitle_id\ttitle\n", fp);
    fputs("CUSTOM\tSLUS_209.09\tCrash Bandicoot: Twinsanity\t156\tc3e7370171f7b82ca2a99338f9d4200fe368d132\n", fp);
    fputs("NET\tSLUS_209.09\tCrash Bandicoot: Twinsanity (NETEMU)\t38\t676eb53e6efd76adfcef994ff9bed0b7be3ba51d\n", fp);
    fputs("CUSTOM\tSLES_525.68\tCrash Twinsanity\t100\t9909562e5d07d4c775ff880c30bf0dd02f604efb\n", fp);
    fputs("ENC\tNPUD21770\tExample PS2 Classic\t49152\t37d0052c367710fa2fe930fb7308e24947f75287\n", fp);
    fputs("NET\tSLES_555.55\tBad hash entry\t38\tnot-a-sha1\n", fp);
    fputs("NET\tSLUS_210.10\tNET-only backend fixture\t38\t1234567890abcdef1234567890abcdef12345678\n", fp);
    fputs("GX\tSLUS_211.11\tGX backend fixture\t44\t0123456789abcdef0123456789abcdef01234567\n", fp);
    fputs("SOFT\tSLUS_212.12\tSOFT backend fixture\t48\t89abcdef0123456789abcdef0123456789abcdef\n", fp);
    fputs("SOFT\tSLUS_213.13\tUnpinned SOFT discovery row\n", fp);
    fclose(fp);

    assert(ps3scale_ps2_config_normalize_id(
        "slus-20909", normalized, sizeof(normalized)) == 0);
    assert(strcmp(normalized, "SLUS_209.09") == 0);
    assert(ps3scale_ps2_config_normalize_id(
        "NPUD21770", normalized, sizeof(normalized)) == 0);
    assert(strcmp(normalized, "NPUD21770") == 0);

    assert(ps3scale_ps2_config_db_load(path, &db) == 8);
    found = ps3scale_ps2_config_db_find(&db, "SLUS-20909", "NET");
    assert(found != NULL);
    assert(strcmp(found->type, "NET") == 0);
    assert(found->file_size == 38u);
    assert(strcmp(found->git_blob_sha1,
        "676eb53e6efd76adfcef994ff9bed0b7be3ba51d") == 0);
    assert(strcmp(found->title,
        "Crash Bandicoot: Twinsanity (NETEMU)") == 0);

    found = ps3scale_ps2_config_db_find(&db, "NPUD21770", "ENC");
    assert(found != NULL && strcmp(found->type, "ENC") == 0);
    assert(found->file_size == 49152u);
    assert(strlen(found->git_blob_sha1) == 40u);
    assert(ps3scale_ps2_config_build_url(found, url, sizeof(url)) == 0);
    assert(strstr(url, "/ENC/NPUD21770.ENC") != NULL);

    found = ps3scale_ps2_config_db_find(&db, "SLUS_209.09", "NET");
    assert(found != NULL && strcmp(found->type, "NET") == 0);
    assert(ps3scale_ps2_config_build_url(found, url, sizeof(url)) == 0);
    assert(strstr(url, "/NET/SLUS_209.09.CONFIG") != NULL);
    assert(strstr(url, PS3SCALE_PS2_CONFIG_SOURCE_COMMIT) != NULL);
    assert(ps3scale_ps2_config_db_find(&db, "SLES_555.55", "NET") == NULL);

    found = ps3scale_ps2_config_db_find(&db, "SLES52568", "NET");
    assert(found != NULL && strcmp(found->type, "CUSTOM") == 0);
    /* CUSTOM is not a safe fallback until a supported backend is known. */
    assert(ps3scale_ps2_config_db_find(&db, "SLES52568", NULL) == NULL);
    assert(ps3scale_ps2_config_db_find(
        &db, "SLES52568", "UNKNOWN") == NULL);
    assert(found->file_size == 100u);
    assert(strlen(found->git_blob_sha1) == 40u);
    assert(ps3scale_ps2_config_build_url(found, url, sizeof(url)) == 0);
    assert(strstr(url, "/CUSTOM/SLES_525.68.CONFIG") != NULL);
    assert(strstr(url, PS3SCALE_PS2_CONFIG_SOURCE_COMMIT) != NULL);

    /* A detected GX/SOFT console may use CUSTOM, but never a NET fallback. */
    found = ps3scale_ps2_config_db_find(&db, "SLUS_209.09", "GX");
    assert(found != NULL && strcmp(found->type, "CUSTOM") == 0);
    found = ps3scale_ps2_config_db_find(&db, "SLUS_209.09", "SOFT");
    assert(found != NULL && strcmp(found->type, "CUSTOM") == 0);
    assert(ps3scale_ps2_config_db_find(&db, "SLUS_210.10", "GX") == NULL);
    assert(ps3scale_ps2_config_db_find(&db, "SLUS_210.10", "SOFT") == NULL);

    found = ps3scale_ps2_config_db_find(&db, "SLUS_211.11", "GX");
    assert(found != NULL && strcmp(found->type, "GX") == 0);
    assert(found->file_size == 44u && strlen(found->git_blob_sha1) == 40u);
    assert(ps3scale_ps2_config_build_url(found, url, sizeof(url)) == 0);
    assert(strstr(url, "/GX/SLUS_211.11.CONFIG") != NULL);

    found = ps3scale_ps2_config_db_find(&db, "SLUS_212.12", "SOFT");
    assert(found != NULL && strcmp(found->type, "SOFT") == 0);
    assert(found->file_size == 48u && strlen(found->git_blob_sha1) == 40u);
    assert(ps3scale_ps2_config_build_url(found, url, sizeof(url)) == 0);
    assert(strstr(url, "/SOFT/SLUS_212.12.CONFIG") != NULL);

    /* Legacy discovery-only rows remain visible but cannot pass download's
       required size/SHA-1 integrity gate. */
    found = ps3scale_ps2_config_db_find(&db, "SLUS_213.13", "SOFT");
    assert(found != NULL && found->file_size == 0u);
    assert(found->git_blob_sha1[0] == '\0');

    /* Normalized duplicate IDs for one backend must not select by file order. */
    fp = fopen(duplicate_path, "wb");
    assert(fp != NULL);
    fputs("CUSTOM\tSLUS_209.09\tFirst duplicate\t38\t"
          "676eb53e6efd76adfcef994ff9bed0b7be3ba51d\n", fp);
    fputs("CUSTOM\tslus-20909\tSecond duplicate\t38\t"
          "676eb53e6efd76adfcef994ff9bed0b7be3ba51d\n", fp);
    assert(fclose(fp) == 0);
    assert(ps3scale_ps2_config_db_load(duplicate_path, &db) < 0);
    assert(db.count == 8u);
    found = ps3scale_ps2_config_db_find(&db, "SLUS-20909", "NET");
    assert(found != NULL && strcmp(found->type, "NET") == 0);
    remove(duplicate_path);

    ps3scale_ps2_config_db_free(&db);
    remove(path);

    if (argc > 1) {
        size_t i;
        size_t net_count = 0;
        size_t custom_count = 0;
        size_t enc_count = 0;
        assert(ps3scale_ps2_config_db_load(argv[1], &db) == 3522);
        for (i = 0; i < db.count; ++i) {
            assert(db.items[i].file_size > 0);
            assert(strlen(db.items[i].git_blob_sha1) == 40u);
            if (strcmp(db.items[i].type, "NET") == 0)
                ++net_count;
            else if (strcmp(db.items[i].type, "CUSTOM") == 0)
                ++custom_count;
            else if (strcmp(db.items[i].type, "ENC") == 0)
                ++enc_count;
        }
        assert(net_count == 131u);
        assert(custom_count == 1272u);
        assert(enc_count == 2119u);

        /*
         * Exercise every generated lookup entry, not just representative IDs.
         * Exact backend preference must return the original indexed record.
         */
        for (i = 0; i < db.count; ++i) {
            const ps3scale_ps2_config_entry_t *expected = &db.items[i];
            found = ps3scale_ps2_config_db_find(
                &db, expected->title_id, expected->type);
            assert(found == expected);
        }

        found = ps3scale_ps2_config_db_find(&db, "SLES_553.45", "ENC");
        assert(found != NULL && found->file_size == 49152u);
        assert(strlen(found->git_blob_sha1) == 40u);
        found = ps3scale_ps2_config_db_find(&db, "SLPM_657.32", "NET");
        assert(found != NULL && found->file_size == 30u);
        assert(strlen(found->git_blob_sha1) == 40u);
        ps3scale_ps2_config_db_free(&db);
    }
    puts("PS3 SCALE PS2 CONFIG database tests: PASS");
    return 0;
}
