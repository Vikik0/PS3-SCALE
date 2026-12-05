#include "ps3scale/catalog_signature.h"
#include "ps3scale/catalog_public_key.h"

#include <ctype.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#define PS3SCALE_SIGNED_CATALOG_MAX_BYTES (4ul * 1024ul * 1024ul)
#define PS3SCALE_RSA_SIGNATURE_BYTES 256u
#define PS3SCALE_SHA256_BYTES 32u
#define PS3SCALE_SIGNATURE_HEX_CHARS (PS3SCALE_RSA_SIGNATURE_BYTES * 2u)

#ifdef PS3SCALE_HOST_TEST
#include <openssl/evp.h>
#include <openssl/pem.h>
#include <openssl/rsa.h>
#else
#include <mbedtls/md.h>
#include <mbedtls/pk.h>
#include <mbedtls/sha256.h>
#endif

static int is_lower_hex_string(const char *value, size_t length)
{
    size_t i;

    if (!value)
        return 0;
    for (i = 0; i < length; i++) {
        if (!((value[i] >= '0' && value[i] <= '9') ||
              (value[i] >= 'a' && value[i] <= 'f')))
            return 0;
    }
    return 1;
}

static int hex_nibble(char value)
{
    if (value >= '0' && value <= '9')
        return value - '0';
    if (value >= 'a' && value <= 'f')
        return value - 'a' + 10;
    return -1;
}

static int decode_signature(const char *line,
                            unsigned char signature[PS3SCALE_RSA_SIGNATURE_BYTES])
{
    size_t i;
    size_t length;

    if (!line)
        return -1;
    length = strlen(line);
    if (length != 10u + PS3SCALE_SIGNATURE_HEX_CHARS + 1u ||
        strncmp(line, "signature=", 10) != 0 ||
        line[length - 1] != '\n' ||
        !is_lower_hex_string(line + 10, PS3SCALE_SIGNATURE_HEX_CHARS))
        return -1;

    for (i = 0; i < PS3SCALE_RSA_SIGNATURE_BYTES; i++) {
        int high = hex_nibble(line[10u + i * 2u]);
        int low = hex_nibble(line[11u + i * 2u]);
        if (high < 0 || low < 0)
            return -1;
        signature[i] = (unsigned char)((high << 4) | low);
    }
    return 0;
}

static int parse_size_line(const char *line, unsigned long *size_out)
{
    const char *cursor;
    char *end = NULL;
    unsigned long parsed;

    if (!line || !size_out || strncmp(line, "size=", 5) != 0 ||
        line[5] < '0' || line[5] > '9')
        return -1;
    cursor = line + 5;
    while (*cursor >= '0' && *cursor <= '9')
        cursor++;
    if (*cursor != '\n' || cursor[1] != '\0')
        return -1;

    errno = 0;
    parsed = strtoul(line + 5, &end, 10);
    if (errno || !end || end != cursor || parsed == 0 ||
        parsed > PS3SCALE_SIGNED_CATALOG_MAX_BYTES)
        return -1;
    *size_out = parsed;
    return 0;
}

static int sha256_buffer(const unsigned char *data, size_t length,
                         unsigned char digest[PS3SCALE_SHA256_BYTES])
{
#ifdef PS3SCALE_HOST_TEST
    unsigned int digest_length = 0;
    if (EVP_Digest(data, length, digest, &digest_length,
                   EVP_sha256(), NULL) != 1 ||
        digest_length != PS3SCALE_SHA256_BYTES)
        return -1;
    return 0;
#else
    if (mbedtls_sha256_ret(data, length, digest, 0) != 0)
        return -1;
    return 0;
#endif
}

static int sha256_file_payload(FILE *file, unsigned long expected_size,
                               unsigned char digest[PS3SCALE_SHA256_BYTES])
{
    unsigned char buffer[4096];
    size_t total = 0;
#ifdef PS3SCALE_HOST_TEST
    EVP_MD_CTX *context = EVP_MD_CTX_new();
    unsigned int digest_length = 0;
    int result = -1;

    if (!context)
        return -1;
    if (EVP_DigestInit_ex(context, EVP_sha256(), NULL) != 1)
        goto cleanup;
    for (;;) {
        size_t count = fread(buffer, 1, sizeof(buffer), file);
        if (count) {
            if (total > (size_t)expected_size ||
                count > (size_t)expected_size - total ||
                EVP_DigestUpdate(context, buffer, count) != 1)
                goto cleanup;
            total += count;
        }
        if (count < sizeof(buffer)) {
            if (ferror(file))
                goto cleanup;
            break;
        }
    }
    if (total != (size_t)expected_size ||
        EVP_DigestFinal_ex(context, digest, &digest_length) != 1 ||
        digest_length != PS3SCALE_SHA256_BYTES)
        goto cleanup;
    result = 0;

cleanup:
    EVP_MD_CTX_free(context);
    return result;
#else
    mbedtls_sha256_context context;
    int result = -1;

    mbedtls_sha256_init(&context);
    if (mbedtls_sha256_starts_ret(&context, 0) != 0)
        goto cleanup;
    for (;;) {
        size_t count = fread(buffer, 1, sizeof(buffer), file);
        if (count) {
            if (total > (size_t)expected_size ||
                count > (size_t)expected_size - total ||
                mbedtls_sha256_update_ret(&context, buffer, count) != 0)
                goto cleanup;
            total += count;
        }
        if (count < sizeof(buffer)) {
            if (ferror(file))
                goto cleanup;
            break;
        }
    }
    if (total != (size_t)expected_size ||
        mbedtls_sha256_finish_ret(&context, digest) != 0)
        goto cleanup;
    result = 0;

cleanup:
    mbedtls_sha256_free(&context);
    return result;
#endif
}

static void digest_to_hex(const unsigned char digest[PS3SCALE_SHA256_BYTES],
                          char output[PS3SCALE_SHA256_BYTES * 2u + 1u])
{
    static const char hex[] = "0123456789abcdef";
    size_t i;

    for (i = 0; i < PS3SCALE_SHA256_BYTES; i++) {
        output[i * 2u] = hex[digest[i] >> 4];
        output[i * 2u + 1u] = hex[digest[i] & 0x0fu];
    }
    output[PS3SCALE_SHA256_BYTES * 2u] = '\0';
}

static int verify_manifest_signature(
    const unsigned char manifest_digest[PS3SCALE_SHA256_BYTES],
    const unsigned char signature[PS3SCALE_RSA_SIGNATURE_BYTES])
{
#ifdef PS3SCALE_HOST_TEST
    BIO *bio = NULL;
    EVP_PKEY *key = NULL;
    EVP_PKEY_CTX *context = NULL;
    int result = -1;

    bio = BIO_new_mem_buf(PS3SCALE_CATALOG_PUBLIC_KEY_PEM, -1);
    if (!bio)
        goto cleanup;
    key = PEM_read_bio_PUBKEY(bio, NULL, NULL, NULL);
    if (!key || EVP_PKEY_base_id(key) != EVP_PKEY_RSA ||
        EVP_PKEY_bits(key) != 2048)
        goto cleanup;
    context = EVP_PKEY_CTX_new(key, NULL);
    if (!context || EVP_PKEY_verify_init(context) <= 0 ||
        EVP_PKEY_CTX_set_rsa_padding(context, RSA_PKCS1_PADDING) <= 0 ||
        EVP_PKEY_CTX_set_signature_md(context, EVP_sha256()) <= 0)
        goto cleanup;
    if (EVP_PKEY_verify(context, signature,
                        PS3SCALE_RSA_SIGNATURE_BYTES,
                        manifest_digest, PS3SCALE_SHA256_BYTES) == 1)
        result = 0;

cleanup:
    EVP_PKEY_CTX_free(context);
    EVP_PKEY_free(key);
    BIO_free(bio);
    return result;
#else
    mbedtls_pk_context key;
    int result = -1;

    mbedtls_pk_init(&key);
    if (mbedtls_pk_parse_public_key(
            &key,
            (const unsigned char *)PS3SCALE_CATALOG_PUBLIC_KEY_PEM,
            sizeof(PS3SCALE_CATALOG_PUBLIC_KEY_PEM)) != 0)
        goto cleanup;
    if (!mbedtls_pk_can_do(&key, MBEDTLS_PK_RSA) ||
        mbedtls_pk_get_bitlen(&key) != 2048u)
        goto cleanup;
    if (mbedtls_pk_verify(&key, MBEDTLS_MD_SHA256,
                          manifest_digest, PS3SCALE_SHA256_BYTES,
                          signature, PS3SCALE_RSA_SIGNATURE_BYTES) == 0)
        result = 0;

cleanup:
    mbedtls_pk_free(&key);
    return result;
#endif
}

int ps3scale_catalog_signature_open(const char *path, FILE **payload_file)
{
    FILE *file = NULL;
    struct stat info;
    char line[600];
    char expected_sha256[65];
    char actual_sha256[65];
    char manifest[128];
    unsigned char signature[PS3SCALE_RSA_SIGNATURE_BYTES];
    unsigned char payload_digest[PS3SCALE_SHA256_BYTES];
    unsigned char manifest_digest[PS3SCALE_SHA256_BYTES];
    unsigned long payload_size = 0;
    long payload_offset;
    int manifest_length;
    size_t i;
    int result = -1;

    if (payload_file)
        *payload_file = NULL;
    if (!path || !path[0] || !payload_file)
        return -1;
    if (stat(path, &info) != 0 || !S_ISREG(info.st_mode) ||
        info.st_size <= 0)
        return -1;

    file = fopen(path, "rb");
    if (!file)
        return -1;

    if (!fgets(line, sizeof(line), file) ||
        strcmp(line, "PS3SCALE-SIGNED-CATALOG-V1\n") != 0)
        goto cleanup;
    if (!fgets(line, sizeof(line), file) ||
        strcmp(line, "algorithm=RSA-PKCS1-SHA256\n") != 0)
        goto cleanup;
    if (!fgets(line, sizeof(line), file) ||
        parse_size_line(line, &payload_size) != 0)
        goto cleanup;

    if (!fgets(line, sizeof(line), file) ||
        strlen(line) != 72u || strncmp(line, "sha256=", 7) != 0 ||
        line[71] != '\n' ||
        !is_lower_hex_string(line + 7, PS3SCALE_SHA256_BYTES * 2u))
        goto cleanup;
    memcpy(expected_sha256, line + 7, 64);
    expected_sha256[64] = '\0';

    if (!fgets(line, sizeof(line), file) ||
        decode_signature(line, signature) != 0)
        goto cleanup;
    if (!fgets(line, sizeof(line), file) || strcmp(line, "\n") != 0)
        goto cleanup;

    payload_offset = ftell(file);
    if (payload_offset < 0 ||
        (unsigned long long)info.st_size <
            (unsigned long long)payload_offset ||
        (unsigned long long)info.st_size -
            (unsigned long long)payload_offset !=
            (unsigned long long)payload_size)
        goto cleanup;

    if (sha256_file_payload(file, payload_size, payload_digest) != 0)
        goto cleanup;
    digest_to_hex(payload_digest, actual_sha256);
    if (strcmp(actual_sha256, expected_sha256) != 0)
        goto cleanup;

    manifest_length = snprintf(
        manifest, sizeof(manifest),
        "PS3SCALE-CATALOG-MANIFEST-V1\nsize=%lu\nsha256=%s\n",
        payload_size, expected_sha256);
    if (manifest_length <= 0 ||
        (size_t)manifest_length >= sizeof(manifest) ||
        sha256_buffer((const unsigned char *)manifest,
                      (size_t)manifest_length, manifest_digest) != 0)
        goto cleanup;

    if (verify_manifest_signature(manifest_digest, signature) != 0)
        goto cleanup;

    if (fseek(file, payload_offset, SEEK_SET) != 0)
        goto cleanup;
    for (i = 0; i < 1u; i++) {
        /* Keep the verified stream positioned at the signed payload. */
    }
    *payload_file = file;
    file = NULL;
    result = 0;

cleanup:
    if (file)
        (void)fclose(file);
    return result;
}
