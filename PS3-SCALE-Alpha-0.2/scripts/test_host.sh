#!/usr/bin/env sh
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
OUT="$ROOT/build-host"
mkdir -p "$OUT"

python3 "$ROOT/tests/test_ps2_resolution_lab.py"
python3 "$ROOT/tests/test_ps2_patch_catalog_generator.py"
PS2_PATCH_CFLAGS=""
PCSX2_PATCHES_DIR=${PCSX2_PATCHES_DIR:-"$ROOT/../pcsx2-patches/patches"}
if [ -d "$PCSX2_PATCHES_DIR" ]; then
  python3 "$ROOT/scripts/generate_ps2_patch_catalog.py" \
    --patches-dir "$PCSX2_PATCHES_DIR" \
    --output "$OUT/ps2_game_patch_generated.inc"
  PS2_PATCH_CFLAGS="-DPS3SCALE_ENABLE_GENERATED_PATCH_CATALOGUE=1"
fi

PS2_CONFIG_SOURCE_DIR=${PS2_CONFIG_SOURCE_DIR:-"$ROOT/../ps2-config-source"}
if [ -d "$PS2_CONFIG_SOURCE_DIR/.git" ]; then
  python3 "$ROOT/scripts/build_ps2_config_bundle.py" \
    --source-root "$PS2_CONFIG_SOURCE_DIR" \
    --index "$ROOT/data/ps2_config_index.tsv" \
    --output "$OUT/ps2configs.pack" \
    --license-output "$OUT/PS2CONFIGS-LICENSE.TXT" \
    --source-note-output "$OUT/PS2CONFIGS-SOURCE.txt"
  python3 "$ROOT/tests/test_ps2_config_bundle.py" \
    "$OUT/ps2configs.pack" "$ROOT/data/ps2_config_index.tsv"

  cc -std=c99 -D_XOPEN_SOURCE=700 -DPS3SCALE_HOST_TEST=1 -Wall -Wextra -Werror \
    -I"$ROOT/include" \
    "$ROOT/source/core/ps2_config_db.c" \
    "$ROOT/source/core/ps2_config.c" \
    "$ROOT/source/core/ps2_config_store.c" \
    "$ROOT/source/core/ps2_config_bundle.c" \
    "$ROOT/tests/test_ps2_config_bundle.c" \
    -o "$OUT/test_ps2_config_bundle"
  "$OUT/test_ps2_config_bundle" "$OUT/ps2configs.pack"
else
  echo "SKIP: pinned webMAN-MOD checkout not found; offline CONFIG pack tests require PS2_CONFIG_SOURCE_DIR."
fi

cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/sfo.c" \
  "$ROOT/tests/test_sfo.c" \
  -o "$OUT/test_sfo"
"$OUT/test_sfo"

cc -std=c99 -D_XOPEN_SOURCE=700 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/sfo.c" \
  "$ROOT/source/core/game.c" \
  "$ROOT/source/core/iso9660.c" \
  "$ROOT/source/ps3/scanner.c" \
  "$ROOT/tests/test_scanner.c" \
  -o "$OUT/test_scanner"
"$OUT/test_scanner"

cc -std=c99 -DPS3SCALE_HOST_TEST=1 $PS2_PATCH_CFLAGS -Wall -Wextra -Werror \
  -I"$ROOT/include" -I"$OUT" \
  "$ROOT/source/core/iso9660.c" \
  "$ROOT/source/core/ps2_game_patch.c" \
  "$ROOT/tests/test_iso9660.c" \
  -o "$OUT/test_iso9660"
"$OUT/test_iso9660"

if [ -n "$PS2_PATCH_CFLAGS" ]; then
  cc -std=c99 -DPS3SCALE_HOST_TEST=1 -DPS3SCALE_ENABLE_GENERATED_PATCH_CATALOGUE=1 \
    -Wall -Wextra -Werror -I"$ROOT/include" -I"$OUT" \
    "$ROOT/source/core/iso9660.c" \
    "$ROOT/source/core/ps2_game_patch.c" \
    "$ROOT/tests/test_ps2_game_patch_generated.c" \
    -o "$OUT/test_ps2_game_patch_generated"
  "$OUT/test_ps2_game_patch_generated"
fi

cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/ps2_config.c" \
  "$ROOT/tests/test_ps2_config.c" \
  -o "$OUT/test_ps2_config"
"$OUT/test_ps2_config"

cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/ps2_config_path.c" \
  "$ROOT/tests/test_ps2_config_path.c" \
  -o "$OUT/test_ps2_config_path"
"$OUT/test_ps2_config_path"

cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/ps2_config_db.c" \
  "$ROOT/tests/test_ps2_config_db.c" \
  -o "$OUT/test_ps2_config_db"

python3 "$ROOT/tests/test_ps2_config_index.py" "$ROOT/data/ps2_config_index.tsv"
"$OUT/test_ps2_config_db"

cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/ps2_auto_enhancer.c" \
  "$ROOT/tests/test_ps2_auto_enhancer.c" \
  -o "$OUT/test_ps2_auto_enhancer"
"$OUT/test_ps2_auto_enhancer"

cc -std=c99 -D_XOPEN_SOURCE=700 -DPS3SCALE_HOST_TEST=1 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/ps2_config.c" \
  "$ROOT/source/core/ps2_config_store.c" \
  "$ROOT/tests/test_ps2_config_store.c" \
  -o "$OUT/test_ps2_config_store"
"$OUT/test_ps2_config_store"

# Exercise the same directory-entry symlink check used by the PS3 PPU build.
cc -std=c99 -D_XOPEN_SOURCE=700 -DPS3SCALE_HOST_TEST=1 \
  -DPS3SCALE_PS3_DIRTYPE_TEST=1 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/ps2_config.c" \
  "$ROOT/source/core/ps2_config_store.c" \
  "$ROOT/tests/test_ps2_config_store.c" \
  -o "$OUT/test_ps2_config_store_ps3_dirtype"
"$OUT/test_ps2_config_store_ps3_dirtype"

cc -std=c99 -D_XOPEN_SOURCE=700 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/atomic_file.c" \
  "$ROOT/tests/test_atomic_file.c" \
  -o "$OUT/test_atomic_file"
"$OUT/test_atomic_file"

cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/support_payload.c" \
  "$ROOT/tests/test_support_payload.c" \
  -o "$OUT/test_support_payload"
"$OUT/test_support_payload"

cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/locale.c" \
  "$ROOT/tests/test_locale.c" \
  -o "$OUT/test_locale"
"$OUT/test_locale"

cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/hardware_info.c" \
  "$ROOT/tests/test_hardware_info.c" \
  -o "$OUT/test_hardware_info"
"$OUT/test_hardware_info"

cc -std=c99 -DPS3SCALE_HOST_TEST=1 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/game.c" \
  "$ROOT/source/core/catalog.c" \
  "$ROOT/source/core/catalog_signature.c" \
  "$ROOT/tests/test_catalog.c" \
  -lcrypto -o "$OUT/test_catalog"
"$OUT/test_catalog" "$ROOT/data/online_profiles.tsv"

cc -std=c99 -DPS3SCALE_HOST_TEST=1 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/community.c" \
  "$ROOT/source/core/game.c" \
  "$ROOT/source/core/catalog_signature.c" \
  "$ROOT/tests/test_community.c" \
  -lcrypto -o "$OUT/test_community"
"$OUT/test_community" "$ROOT/data/community_game_files.tsv"

python3 "$ROOT/tests/test_community_index_builder.py"
python3 "$ROOT/tests/test_catalog_signing.py"
cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/perf_benchmark.c" \
  "$ROOT/source/core/atomic_file.c" \
  "$ROOT/tests/test_perf_benchmark.c" \
  -lm -o "$OUT/test_perf_benchmark"
"$OUT/test_perf_benchmark" \
  "$ROOT/tests/fixtures/vshfpscounter_baseline.csv" \
  "$ROOT/tests/fixtures/vshfpscounter_optimized.csv"

cc -std=c99 -Wall -Wextra -Werror \
  -I"$ROOT/include" \
  "$ROOT/source/core/webman_command.c" \
  "$ROOT/tests/test_webman_command.c" \
  -o "$OUT/test_webman_command"
"$OUT/test_webman_command"

cc -std=c99 -D_XOPEN_SOURCE=700 -DPS3SCALE_HOST_TEST=1 \
  -DWEBMAN_HTTP_PORT=19876 -DWEBMAN_CONNECT_TIMEOUT_SEC=1 \
  -DWEBMAN_IO_TIMEOUT_SEC=1 -Wall -Wextra -Werror -pthread \
  -I"$ROOT/include" \
  "$ROOT/source/core/webman_command.c" \
  "$ROOT/source/ps3/webman_control.c" \
  "$ROOT/tests/test_webman_http.c" \
  -o "$OUT/test_webman_http"
"$OUT/test_webman_http"

cc -std=c99 -DPS3SCALE_HOST_TEST=1 -Wall -Wextra -Werror \
  -DPS3SCALE_WEBMAN_TMP_DIR='"/tmp/ps3scale-profile-apply-test"' \
  -DPS3SCALE_WEBMAN_SCRIPT_DIR='"/tmp/ps3scale-profile-apply-test/wm_ingame"' \
  -I"$ROOT/include" \
  "$ROOT/source/core/game.c" \
  "$ROOT/source/core/catalog.c" \
  "$ROOT/source/core/catalog_signature.c" \
  "$ROOT/source/ps3/profile_apply.c" \
  "$ROOT/tests/test_profile_apply.c" \
  -lcrypto -o "$OUT/test_profile_apply"
"$OUT/test_profile_apply"

python3 "$ROOT/tests/test_ui_contract.py" "$ROOT/source/ps3/main.c"
python3 "$ROOT/tests/test_launch_responsiveness.py" "$ROOT/source/ps3/main.c"
python3 "$ROOT/tests/test_online_download_progress.py" "$ROOT"
python3 "$ROOT/tests/test_support_service.py" "$ROOT"
python3 "$ROOT/tests/test_theme_bundle.py" "$ROOT"