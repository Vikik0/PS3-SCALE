#ifndef PS3SCALE_PROFILE_APPLY_H
#define PS3SCALE_PROFILE_APPLY_H

#include "ps3scale/catalog.h"

/*
 * Returns 1 only when the installed one-launch script's complete contents
 * match the deterministic PS3 SCALE script for the exact Title ID, APP_VER
 * and catalog patch data. Returns -2 for stale, legacy or modified PS3 SCALE
 * scripts, -1 for a foreign script or invalid identity, and 0 when no script
 * exists for this Title ID.
 */
int ps3scale_profile_script_state(const char *title_id, const char *app_ver,
                                  const char *patches);

/* Exact installed-script comparison using the profile's configured delay. */
int ps3scale_profile_script_state_for_profile(
    const ps3scale_profile_t *profile);

/* Formats the exact address, expected bytes and replacement bytes for a single-write profile. */
int ps3scale_profile_patch_preview(char *output, size_t capacity,
                                    const ps3scale_profile_t *profile);

/*
 * Installs a one-launch webMAN script after explicit user confirmation.
 * Only one-write A_HARDWARE_TESTED profiles are supported in this build.
 * The script waits the profile-specific delay in two-second chunks,
 * aborts if the console returns to XMB, then checks one exact candidate
 * address and expected original bytes. It logs that the request was sent,
 * but never claims post-write verification. A modified script is stale.
 * Returns 0 on install, 1 if already installed, negative on refusal/failure.
 */
int ps3scale_profile_script_install(const ps3scale_profile_t *profile);

/* Removes only a PS3 SCALE-owned V1/V2/V3 script, never a foreign user script. */
int ps3scale_profile_script_remove(const char *title_id);

#endif
