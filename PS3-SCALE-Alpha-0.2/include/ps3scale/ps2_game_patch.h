#ifndef PS3SCALE_PS2_GAME_PATCH_H
#define PS3SCALE_PS2_GAME_PATCH_H
#include <stddef.h>
#include <stdint.h>
typedef enum {
 PS3SCALE_PS2_PATCH_FPS=1,
 PS3SCALE_PS2_PATCH_WIDESCREEN=2,
 PS3SCALE_PS2_PATCH_480P=3,
 /* PCSX2 group EE words only; does not set netemu GS deinterlacing. */
 PS3SCALE_PS2_PATCH_NO_INTERLACING=4
} ps3scale_ps2_patch_kind_t;
typedef struct { uint32_t ee_address; uint32_t replacement_word; } ps3scale_ps2_patch_word_t;
typedef struct {
 const char *serial; uint32_t pcsx2_elf_hash; const char *title;
 const char *source_url; ps3scale_ps2_patch_kind_t kind;
 const ps3scale_ps2_patch_word_t *words; size_t word_count;
} ps3scale_ps2_game_patch_t;

typedef struct {
 size_t candidate_count;
 size_t total_word_count;
 size_t unique_word_count;
 size_t overlapping_address_pairs;
 size_t identical_overlap_pairs;
 size_t conflicting_overlap_pairs;
 int exceeds_limit;
 int identity_mismatch;
 uint32_t first_conflict_address;
 ps3scale_ps2_patch_kind_t first_conflict_kind;
 ps3scale_ps2_patch_kind_t second_conflict_kind;
} ps3scale_ps2_patch_audit_t;
const ps3scale_ps2_game_patch_t *ps3scale_ps2_game_patch_find(
 const char *serial,uint32_t pcsx2_elf_hash,ps3scale_ps2_patch_kind_t kind);
int ps3scale_ps2_game_patch_audit(
 const ps3scale_ps2_game_patch_t *const *patches,
 size_t patch_count, size_t max_unique_words,
 ps3scale_ps2_patch_audit_t *audit);
#ifdef PS3SCALE_HOST_TEST
/* Host-test-only catalogue access; not exported in the PS3 application build. */
size_t ps3scale_ps2_game_patch_catalogue_count(void);
const ps3scale_ps2_game_patch_t *ps3scale_ps2_game_patch_catalogue_at(size_t index);
size_t ps3scale_ps2_game_patch_generated_catalogue_count(void);
const ps3scale_ps2_game_patch_t *ps3scale_ps2_game_patch_generated_catalogue_at(size_t index);
#endif
int ps3scale_ps2_game_patch_elf_addresses_valid(
 const ps3scale_ps2_game_patch_t *patch,
 const unsigned char *elf_data, size_t elf_size);
#endif
