#include "ps3scale/ps2_game_patch.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static int compare_patch_keys(
    const ps3scale_ps2_game_patch_t *left,
    const ps3scale_ps2_game_patch_t *right)
{
    int serial_order = strcmp(left->serial, right->serial);

    if (serial_order != 0)
        return serial_order;
    if (left->pcsx2_elf_hash < right->pcsx2_elf_hash)
        return -1;
    if (left->pcsx2_elf_hash > right->pcsx2_elf_hash)
        return 1;
    if (left->kind < right->kind)
        return -1;
    if (left->kind > right->kind)
        return 1;
    return 0;
}

int main(void)
{
static void test_patch_set_audit(void)
{
    static const ps3scale_ps2_patch_word_t fps_words[] = {
        {0x1000u, 0x11111111u}, {0x1004u, 0x22222222u}
    };
    static const ps3scale_ps2_patch_word_t wide_words[] = {
        {0x1004u, 0x22222222u}, {0x1008u, 0x33333333u}
    };
    static const ps3scale_ps2_patch_word_t p480_words[] = {
        {0x1004u, 0x99999999u}
    };
    static const ps3scale_ps2_patch_word_t invalid_words[] = {
        {0x1000u, 0x11111111u}, {0x1000u, 0x22222222u}
    };
    static const ps3scale_ps2_game_patch_t fps = {
        "SLUS_999.99", 0x12345678u, "Audit FPS", "test", 
        PS3SCALE_PS2_PATCH_FPS, fps_words, 2u
    };
    static const ps3scale_ps2_game_patch_t wide = {
        "SLUS_999.99", 0x12345678u, "Audit widescreen", "test",
        PS3SCALE_PS2_PATCH_WIDESCREEN, wide_words, 2u
    };
    static const ps3scale_ps2_game_patch_t p480 = {
        "SLUS_999.99", 0x12345678u, "Audit 480p", "test",
        PS3SCALE_PS2_PATCH_480P, p480_words, 1u
    };
    static const ps3scale_ps2_game_patch_t wrong_identity = {
        "SLUS_999.98", 0x12345678u, "Wrong identity", "test",
        PS3SCALE_PS2_PATCH_480P, p480_words, 1u
    };
    static const ps3scale_ps2_game_patch_t invalid = {
        "SLUS_999.99", 0x12345678u, "Invalid duplicate", "test",
        PS3SCALE_PS2_PATCH_480P, invalid_words, 2u
    };
    const ps3scale_ps2_game_patch_t *set[3];
    ps3scale_ps2_patch_audit_t audit;

    set[0] = &fps;
    set[1] = &wide;
    assert(ps3scale_ps2_game_patch_audit(set, 2u, 32u, &audit) == 0);
    assert(audit.candidate_count == 2u);
    assert(audit.total_word_count == 4u);
    assert(audit.unique_word_count == 3u);
    assert(audit.overlapping_address_pairs == 1u);
    assert(audit.identical_overlap_pairs == 1u);
    assert(audit.conflicting_overlap_pairs == 0u);
    assert(audit.exceeds_limit == 0);

    set[2] = &p480;
    assert(ps3scale_ps2_game_patch_audit(set, 3u, 2u, &audit) == 0);
    assert(audit.total_word_count == 5u);
    assert(audit.unique_word_count == 3u);
    assert(audit.overlapping_address_pairs == 3u);
    assert(audit.identical_overlap_pairs == 1u);
    assert(audit.conflicting_overlap_pairs == 2u);
    assert(audit.first_conflict_address == 0x1004u);
    assert(audit.first_conflict_kind == PS3SCALE_PS2_PATCH_FPS);
    assert(audit.second_conflict_kind == PS3SCALE_PS2_PATCH_480P);
    assert(audit.exceeds_limit == 1);

    set[2] = &wrong_identity;
    assert(ps3scale_ps2_game_patch_audit(set, 3u, 32u, &audit) == -2);
    assert(audit.identity_mismatch == 1);

    set[2] = &invalid;
    assert(ps3scale_ps2_game_patch_audit(set, 3u, 32u, &audit) == -1);

    set[2] = &fps;
    assert(ps3scale_ps2_game_patch_audit(set, 3u, 32u, &audit) == -3);
}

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

        /* Strict key ordering proves uniqueness and the binary-search invariant. */
        if (i > 0u) {
            const ps3scale_ps2_game_patch_t *prior =
                ps3scale_ps2_game_patch_generated_catalogue_at(i - 1u);
            assert(compare_patch_keys(prior, patch) < 0);
        }
    }

    /* Audit every exact-match game group in the generated catalogue. */
    for (i = 0; i < count; ++i) {
        const ps3scale_ps2_game_patch_t *base =
            ps3scale_ps2_game_patch_generated_catalogue_at(i);
        const ps3scale_ps2_game_patch_t *group[4];
        const ps3scale_ps2_patch_kind_t kinds[4] = {
            PS3SCALE_PS2_PATCH_FPS,
            PS3SCALE_PS2_PATCH_WIDESCREEN,
            PS3SCALE_PS2_PATCH_480P,
            PS3SCALE_PS2_PATCH_NO_INTERLACING
        };
        ps3scale_ps2_patch_audit_t audit;
        size_t group_count = 0u;
        size_t k;

        if (i > 0u) {
            const ps3scale_ps2_game_patch_t *prior =
                ps3scale_ps2_game_patch_generated_catalogue_at(i - 1u);
            if (strcmp(prior->serial, base->serial) == 0 &&
                prior->pcsx2_elf_hash == base->pcsx2_elf_hash)
                continue;
        }

        for (k = 0; k < 4u; ++k) {
            const ps3scale_ps2_game_patch_t *candidate =
                ps3scale_ps2_game_patch_find(
                    base->serial, base->pcsx2_elf_hash, kinds[k]);
            if (candidate)
                group[group_count++] = candidate;
        }
        assert(group_count > 0u);
        assert(ps3scale_ps2_game_patch_audit(
            group, group_count, 32u, &audit) == 0);
        assert(audit.candidate_count == group_count);
        assert(audit.unique_word_count <= audit.total_word_count);
        assert(audit.overlapping_address_pairs ==
               audit.identical_overlap_pairs +
               audit.conflicting_overlap_pairs);
    }

    test_patch_set_audit();

    /* Missing and invalid keys must fail closed. */
    assert(ps3scale_ps2_game_patch_find(
        "SLUS_999.99", 0u, PS3SCALE_PS2_PATCH_FPS) == NULL);
    assert(ps3scale_ps2_game_patch_find(
        "SLUS_999.99", 0u, (ps3scale_ps2_patch_kind_t)99) == NULL);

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
