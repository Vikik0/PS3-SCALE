#ifndef PS3SCALE_CATALOG_SIGNATURE_H
#define PS3SCALE_CATALOG_SIGNATURE_H

#include <stdio.h>

/*
 * Verify a PS3SCALE-SIGNED-CATALOG-V1 envelope and return its open file
 * positioned at the first payload byte. The caller owns the returned FILE.
 * Any malformed header, wrong size/hash, unknown algorithm or invalid RSA
 * signature fails closed and leaves *payload_file NULL.
 */
int ps3scale_catalog_signature_open(const char *path, FILE **payload_file);

#endif
