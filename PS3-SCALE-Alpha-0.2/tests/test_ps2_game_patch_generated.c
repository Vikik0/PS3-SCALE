#include "ps3scale/ps2_game_patch.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    size_t count = ps3scale_ps2_game_patch_generated_catalogue_count();
    size_t counts[5] = {0u, 0u, 0u, 0u, 0u};
    size_t i;

    assert(count > 0u);
    for (i = 0; i < count; ++i) {
        const ps3scale_ps2_game_patch_t *patch =
            ps3scale_ps2_game_patch_generated_catalogue_at(i);
        size_t j;

        assert(patch != NULL);
        assert(patch->serial != NULL && patch->serial[0] != '\0');
        assert(patch->title != NULL && patch->title[0] != '\0');
        assert(patch->source_url != NULL);
        assert(strstr(patch->source_url,
            "835dc05900b9d2360eaccda5f7d75e94ed1241a3") != NULL);
        assert(patch->kind >= PS3SCALE_PS2_PATCH_FPS &&
               patch->kind <= PS3SCALE_PS2_PATCH_NO_INTERLACING);
        counts[(size_t)patch->kind]++;
        assert(patch->words != NULL);
        assert(patch->word_count > 0u && patch->word_count <= 32u);
        assert(ps3scale_ps2_game_patch_find(
            patch->serial, patch->pcsx2_elf_hash, patch->kind) != NULL);

        for (j = 0; j < patch->word_count; ++j) {
            assert(patch->words[j].ee_address != 0u);
            assert(patch->words[j].ee_address < 0x10000000u);
            assert((patch->words[j].ee_address & 3u) == 0u);
        }

        for (j = 0; j < i; ++j) {
            const ps3scale_ps2_game_patch_t *prior =
                ps3scale_ps2_game_patch_generated_catalogue_at(j);
            assert(strcmp(patch->serial, prior->serial) != 0 ||
                   patch->pcsx2_elf_hash != prior->pcsx2_elf_hash ||
                   patch->kind != prior->kind);
        }
    }

    /* The upstream source is pinned: fail CI if a category silently changes. */
    assert(count == 3316u);
    assert(counts[PS3SCALE_PS2_PATCH_FPS] == 61u);
    assert(counts[PS3SCALE_PS2_PATCH_WIDESCREEN] == 3076u);
    assert(counts[PS3SCALE_PS2_PATCH_480P] == 94u);
    assert(counts[PS3SCALE_PS2_PATCH_NO_INTERLACING] == 85u);

    printf("Generated PS2 game patch catalogue: PASS (%lu entries)\n",
           (unsigned long)count);
    return 0;
}
