#include "ps3scale/ps2_config_bundle.h"
#include "ps3scale/ps2_config.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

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
