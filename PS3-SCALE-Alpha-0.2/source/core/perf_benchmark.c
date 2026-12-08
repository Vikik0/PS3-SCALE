#include "ps3scale/perf_benchmark.h"
#include "ps3scale/atomic_file.h"

#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>

#define PERF_CSV_LINE_MAX 768
#define PERF_CSV_MAX_COLUMNS 32
#define PERF_MIN_ROWS 15u
#define PERF_MAX_ROWS 86400u
#define PERF_MAX_DURATION_SECONDS 86400.0f
#define PERF_STORE_LINE_MAX 1200
#define PERF_STORE_HEADER "PS3SCALE-BENCHMARK-PAIR-V1\n"

enum perf_column {
    COL_ELAPSED = 0,
    COL_FPS_AVG,
    COL_FPS_1_LOW,
    COL_FPS_01_LOW,
    COL_FPS_MIN,
    COL_FPS_MAX,
    COL_FRAME_TIME,
    COL_FRAME_TIME_STDEV,
    COL_PACING,
    COL_DROPPED,
    COL_HITCHES,
    COL_CPU_TEMP,
    COL_GPU_TEMP,
    COL_COUNT
};

static const char *const g_required_columns[COL_COUNT] = {
    "elapsed_s", "fps_avg", "fps_1low", "fps_01low", "fps_min",
    "fps_max", "ft_ms", "ft_stdev_ms", "pacing_pct", "dropped_pct",
    "hitch_count", "cpu_temp", "gpu_temp"
};

static int split_fields(char *line, char delimiter, char **fields,
                        size_t capacity)
{
    size_t count = 0;
    char *cursor = line;

    if (!line || !fields || !capacity)
        return -1;
    while (cursor) {
        char *next;
        if (count >= capacity)
            return -1;
        fields[count++] = cursor;
        next = strchr(cursor, delimiter);
        if (!next)
            break;
        *next = '\0';
        cursor = next + 1;
    }
    return (int)count;
}

static int find_column(char **columns, int count, const char *name)
{
    int i;
    int found = -1;

    for (i = 0; i < count; i++) {
        if (strcmp(columns[i], name) == 0) {
            /* Ambiguous required fields must never be resolved by position. */
            if (found >= 0)
                return -1;
            found = i;
        }
    }
    return found;
}

static int parse_float_value(const char *text, float *value)
{
    char *end = NULL;
    float parsed;

    if (!text || !text[0] || !value)
        return -1;
    errno = 0;
    parsed = strtof(text, &end);
    if (errno || !end || end == text || *end != '\0' || !isfinite(parsed))
        return -1;
    *value = parsed;
    return 0;
}

static int parse_uint_value(const char *text, unsigned int *value)
{
    char *end = NULL;
    unsigned long parsed;

    if (!text || !text[0] || !value ||
        text[0] < '0' || text[0] > '9')
        return -1;
    errno = 0;
    parsed = strtoul(text, &end, 10);
    if (errno || !end || end == text || *end != '\0' ||
        parsed > 1000000ul)
        return -1;
    *value = (unsigned int)parsed;
    return 0;
}

static int copy_bounded(char *destination, size_t capacity,
                        const char *source)
{
    size_t length;
    if (!destination || !capacity || !source)
        return -1;
    length = strlen(source);
    if (!length || length >= capacity)
        return -1;
    memcpy(destination, source, length + 1u);
    return 0;
}

static int valid_title_id(const char *title_id)
{
    size_t i;
    if (!title_id || strlen(title_id) != 9u)
        return 0;
    for (i = 0; i < 9u; i++) {
        unsigned char ch = (unsigned char)title_id[i];
        if (!((ch >= 'A' && ch <= 'Z') ||
              (ch >= '0' && ch <= '9')))
            return 0;
    }
    return 1;
}

static int valid_app_version(const char *app_ver)
{
    size_t i;
    size_t length;
    if (!app_ver || !app_ver[0])
        return 0;
    length = strlen(app_ver);
    if (length >= 16u || strstr(app_ver, "..") != NULL ||
        !((app_ver[0] >= '0' && app_ver[0] <= '9') ||
          (app_ver[0] >= 'A' && app_ver[0] <= 'Z') ||
          (app_ver[0] >= 'a' && app_ver[0] <= 'z')))
        return 0;
    for (i = 0; i < length; i++) {
        unsigned char ch = (unsigned char)app_ver[i];
        if (!((ch >= '0' && ch <= '9') || ch == '.' ||
              (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') ||
              ch == '-' || ch == '_'))
            return 0;
    }
    return 1;
}

static int valid_benchmark_record(
    const ps3scale_perf_benchmark_t *record)
{
    size_t path_length;
    size_t i;

    if (!record || !valid_title_id(record->title_id) ||
        !valid_app_version(record->app_ver) ||
        !memchr(record->session_path, '\0', sizeof(record->session_path)))
        return 0;

    path_length = strlen(record->session_path);
    if (!path_length)
        return 0;
    for (i = 0; i < path_length; i++) {
        unsigned char ch = (unsigned char)record->session_path[i];
        if (ch < 0x20u || ch == 0x7fu)
            return 0;
    }

    if (record->sample_count < PERF_MIN_ROWS ||
        record->sample_count > PERF_MAX_ROWS ||
        record->duration_seconds < PERF_MIN_ROWS ||
        record->duration_seconds > PERF_MAX_DURATION_SECONDS ||
        !isfinite(record->avg_fps) || record->avg_fps <= 0.0f ||
        record->avg_fps > 240.0f ||
        !isfinite(record->fps_1_low) || record->fps_1_low < 0.0f ||
        record->fps_1_low > 240.0f ||
        !isfinite(record->fps_01_low) || record->fps_01_low < 0.0f ||
        record->fps_01_low > record->fps_1_low ||
        !isfinite(record->min_fps) || record->min_fps < 0.0f ||
        record->min_fps > 240.0f ||
        !isfinite(record->max_fps) || record->max_fps <= 0.0f ||
        record->max_fps > 240.0f ||
        record->min_fps > record->avg_fps ||
        record->avg_fps > record->max_fps ||
        record->fps_1_low > record->max_fps ||
        record->fps_01_low > record->max_fps ||
        !isfinite(record->avg_frame_time_ms) ||
        record->avg_frame_time_ms <= 0.0f ||
        record->avg_frame_time_ms > 1000.0f ||
        !isfinite(record->frame_time_stdev_ms) ||
        record->frame_time_stdev_ms < 0.0f ||
        record->frame_time_stdev_ms > 1000.0f ||
        !isfinite(record->pacing_pct) || record->pacing_pct < 0.0f ||
        record->pacing_pct > 100.0f ||
        !isfinite(record->dropped_pct) || record->dropped_pct < 0.0f ||
        record->dropped_pct > 100.0f ||
        !isfinite(record->avg_cpu_temp_c) ||
        record->avg_cpu_temp_c < 0.0f || record->avg_cpu_temp_c > 120.0f ||
        !isfinite(record->max_cpu_temp_c) ||
        record->max_cpu_temp_c < record->avg_cpu_temp_c ||
        record->max_cpu_temp_c > 120.0f ||
        !isfinite(record->avg_gpu_temp_c) ||
        record->avg_gpu_temp_c < 0.0f || record->avg_gpu_temp_c > 120.0f ||
        !isfinite(record->max_gpu_temp_c) ||
        record->max_gpu_temp_c < record->avg_gpu_temp_c ||
        record->max_gpu_temp_c > 120.0f ||
        record->peak_window_hitches > 1000000u)
        return 0;

    return 1;
}

int ps3scale_perf_benchmark_parse_vshfps_csv(
    const char *path, const char *expected_title_id, const char *app_ver,
    ps3scale_perf_benchmark_t *benchmark)
{
    FILE *file;
    char line[PERF_CSV_LINE_MAX];
    char *columns[PERF_CSV_MAX_COLUMNS];
    int column_map[COL_COUNT];
    int column_count;
    unsigned int rows = 0;
    unsigned int valid_average_rows = 0;
    double average_fps_sum = 0.0;
    double frame_stdev_sum = 0.0;
    double pacing_sum = 0.0;
    double dropped_sum = 0.0;
    double cpu_temp_sum = 0.0;
    double gpu_temp_sum = 0.0;
    float previous_elapsed = -1.0f;
    float last_elapsed = 0.0f;
    float last_1_low = 0.0f;
    float last_01_low = 0.0f;
    float min_fps = 9999.0f;
    float max_fps = 0.0f;
    float max_cpu_temp = 0.0f;
    float max_gpu_temp = 0.0f;
    unsigned int peak_hitches = 0;
    ps3scale_perf_benchmark_t parsed;
    int result = -1;
    int i;

    if (!path || !path[0] || !valid_title_id(expected_title_id) ||
        !valid_app_version(app_ver) || !benchmark)
        return -1;
    file = fopen(path, "rb");
    if (!file)
        return -1;

    if (!fgets(line, sizeof(line), file))
        goto cleanup;
    {
        size_t length = strlen(line);
        if (length < 12u || line[0] != '#' || line[1] != ' ' ||
            strncmp(line + 2, expected_title_id, 9u) != 0 ||
            line[11] != ' ' || line[length - 1u] != '\n')
            goto cleanup;
    }

    if (!fgets(line, sizeof(line), file))
        goto cleanup;
    {
        size_t length = strlen(line);
        if (!length || line[length - 1u] != '\n')
            goto cleanup;
        line[--length] = '\0';
        if (length && line[length - 1u] == '\r')
            line[--length] = '\0';
    }
    if (strchr(line, '"'))
        goto cleanup;
    column_count = split_fields(line, ',', columns,
                                PERF_CSV_MAX_COLUMNS);
    if (column_count <= 0)
        goto cleanup;
    for (i = 0; i < COL_COUNT; i++) {
        column_map[i] = find_column(columns, column_count,
                                    g_required_columns[i]);
        if (column_map[i] < 0)
            goto cleanup;
    }

    while (fgets(line, sizeof(line), file)) {
        char *fields[PERF_CSV_MAX_COLUMNS];
        float values[COL_COUNT];
        unsigned int hitches;
        size_t length = strlen(line);
        int field_count;

        if (!length)
            continue;
        if (line[length - 1u] != '\n' && !feof(file))
            goto cleanup;
        while (length && (line[length - 1u] == '\n' ||
                          line[length - 1u] == '\r'))
            line[--length] = '\0';
        if (!length)
            continue;
        if (strchr(line, '"'))
            goto cleanup;
        field_count = split_fields(line, ',', fields,
                                   PERF_CSV_MAX_COLUMNS);
        if (field_count != column_count || rows >= PERF_MAX_ROWS)
            goto cleanup;

        for (i = 0; i < COL_COUNT; i++) {
            if (i == COL_HITCHES)
                continue;
            if (column_map[i] >= field_count ||
                parse_float_value(fields[column_map[i]], &values[i]) != 0)
                goto cleanup;
        }
        if (column_map[COL_HITCHES] >= field_count ||
            parse_uint_value(fields[column_map[COL_HITCHES]], &hitches) != 0)
            goto cleanup;

        if (values[COL_ELAPSED] < 0.0f ||
            values[COL_ELAPSED] > PERF_MAX_DURATION_SECONDS ||
            values[COL_ELAPSED] <= previous_elapsed ||
            values[COL_FPS_AVG] < 0.0f || values[COL_FPS_AVG] > 240.0f ||
            values[COL_FPS_1_LOW] < 0.0f ||
            values[COL_FPS_1_LOW] > 240.0f ||
            values[COL_FPS_01_LOW] < 0.0f ||
            values[COL_FPS_01_LOW] > 240.0f ||
            values[COL_FPS_MIN] < 0.0f || values[COL_FPS_MIN] > 240.0f ||
            values[COL_FPS_MAX] < 0.0f || values[COL_FPS_MAX] > 240.0f ||
            values[COL_FRAME_TIME] < 0.0f ||
            values[COL_FRAME_TIME] > 1000.0f ||
            values[COL_FRAME_TIME_STDEV] < 0.0f ||
            values[COL_FRAME_TIME_STDEV] > 1000.0f ||
            values[COL_PACING] < 0.0f || values[COL_PACING] > 100.0f ||
            values[COL_DROPPED] < 0.0f || values[COL_DROPPED] > 100.0f ||
            values[COL_CPU_TEMP] < 0.0f || values[COL_CPU_TEMP] > 120.0f ||
            values[COL_GPU_TEMP] < 0.0f || values[COL_GPU_TEMP] > 120.0f)
            goto cleanup;

        if (values[COL_FPS_MIN] > values[COL_FPS_MAX] ||
            values[COL_FPS_AVG] < values[COL_FPS_MIN] ||
            values[COL_FPS_AVG] > values[COL_FPS_MAX] ||
            values[COL_FPS_1_LOW] > values[COL_FPS_MAX] ||
            values[COL_FPS_01_LOW] > values[COL_FPS_1_LOW])
            goto cleanup;

        previous_elapsed = values[COL_ELAPSED];
        last_elapsed = values[COL_ELAPSED];
        last_1_low = values[COL_FPS_1_LOW];
        last_01_low = values[COL_FPS_01_LOW];

        /* Skip the first three seconds of sensor warm-up, but retain real
           zero-FPS samples after warm-up so stalls are not averaged away. */
        if (rows >= 3u) {
            if (values[COL_FPS_MIN] < min_fps)
                min_fps = values[COL_FPS_MIN];
            if (values[COL_FPS_MAX] > max_fps)
                max_fps = values[COL_FPS_MAX];
            if (values[COL_CPU_TEMP] > max_cpu_temp)
                max_cpu_temp = values[COL_CPU_TEMP];
            if (values[COL_GPU_TEMP] > max_gpu_temp)
                max_gpu_temp = values[COL_GPU_TEMP];
            if (hitches > peak_hitches)
                peak_hitches = hitches;

            average_fps_sum += values[COL_FPS_AVG];
            frame_stdev_sum += values[COL_FRAME_TIME_STDEV];
            pacing_sum += values[COL_PACING];
            dropped_sum += values[COL_DROPPED];
            cpu_temp_sum += values[COL_CPU_TEMP];
            gpu_temp_sum += values[COL_GPU_TEMP];
            valid_average_rows++;
        }
        rows++;
    }

    if (ferror(file) || rows < PERF_MIN_ROWS ||
        last_elapsed < (float)PERF_MIN_ROWS ||
        valid_average_rows < 8u || min_fps >= 9999.0f ||
        max_fps <= 0.0f || average_fps_sum <= 0.0)
        goto cleanup;

    memset(&parsed, 0, sizeof(parsed));
    if (copy_bounded(parsed.title_id, sizeof(parsed.title_id),
                     expected_title_id) != 0 ||
        copy_bounded(parsed.app_ver, sizeof(parsed.app_ver), app_ver) != 0 ||
        copy_bounded(parsed.session_path, sizeof(parsed.session_path),
                     path) != 0)
        goto cleanup;

    parsed.sample_count = rows;
    parsed.duration_seconds = (unsigned int)(last_elapsed + 0.5f);
    parsed.avg_fps = (float)(average_fps_sum /
                             (double)valid_average_rows);
    parsed.fps_1_low = last_1_low;
    parsed.fps_01_low = last_01_low;
    parsed.min_fps = min_fps;
    parsed.max_fps = max_fps;
    parsed.avg_frame_time_ms = 1000.0f / parsed.avg_fps;
    parsed.frame_time_stdev_ms =
        (float)(frame_stdev_sum / (double)valid_average_rows);
    parsed.pacing_pct =
        (float)(pacing_sum / (double)valid_average_rows);
    parsed.dropped_pct =
        (float)(dropped_sum / (double)valid_average_rows);
    parsed.peak_window_hitches = peak_hitches;
    parsed.avg_cpu_temp_c =
        (float)(cpu_temp_sum / (double)valid_average_rows);
    parsed.max_cpu_temp_c = max_cpu_temp;
    parsed.avg_gpu_temp_c =
        (float)(gpu_temp_sum / (double)valid_average_rows);
    parsed.max_gpu_temp_c = max_gpu_temp;

    *benchmark = parsed;
    result = 0;

cleanup:
    (void)fclose(file);
    return result;
}

int ps3scale_perf_benchmark_compare(
    const ps3scale_perf_benchmark_t *baseline,
    const ps3scale_perf_benchmark_t *optimized,
    ps3scale_perf_benchmark_comparison_t *comparison)
{
    ps3scale_perf_benchmark_comparison_t result;

    if (!valid_benchmark_record(baseline) ||
        !valid_benchmark_record(optimized) || !comparison ||
        strcmp(baseline->title_id, optimized->title_id) != 0 ||
        strcmp(baseline->app_ver, optimized->app_ver) != 0 ||
        strcmp(baseline->session_path, optimized->session_path) == 0)
        return -1;

    memset(&result, 0, sizeof(result));
    result.avg_fps_change_pct =
        (optimized->avg_fps - baseline->avg_fps) /
        baseline->avg_fps * 100.0f;
    result.fps_1_low_comparable = baseline->fps_1_low > 0.0f;
    result.fps_01_low_comparable = baseline->fps_01_low > 0.0f;
    result.fps_1_low_change_pct = result.fps_1_low_comparable ?
        (optimized->fps_1_low - baseline->fps_1_low) /
        baseline->fps_1_low * 100.0f : 0.0f;
    result.fps_01_low_change_pct = result.fps_01_low_comparable ?
        (optimized->fps_01_low - baseline->fps_01_low) /
        baseline->fps_01_low * 100.0f : 0.0f;
    result.frame_time_change_pct =
        (optimized->avg_frame_time_ms - baseline->avg_frame_time_ms) /
        baseline->avg_frame_time_ms * 100.0f;
    result.dropped_pct_delta =
        optimized->dropped_pct - baseline->dropped_pct;
    result.pacing_pct_delta =
        optimized->pacing_pct - baseline->pacing_pct;

    if (result.avg_fps_change_pct <= -3.0f ||
        result.fps_1_low_change_pct <= -5.0f ||
        result.fps_01_low_change_pct <= -5.0f ||
        result.dropped_pct_delta >= 2.0f ||
        result.pacing_pct_delta <= -5.0f) {
        result.result = PS3SCALE_PERF_RESULT_REGRESSION;
    } else if (baseline->fps_1_low <= 0.0f ||
               baseline->fps_01_low <= 0.0f) {
        /* A zero baseline low has no safe percentage denominator. */
        result.result = PS3SCALE_PERF_RESULT_INCONCLUSIVE;
    } else if (result.avg_fps_change_pct >= 3.0f &&
               result.fps_1_low_change_pct >= 0.0f &&
               result.fps_01_low_change_pct >= 0.0f &&
               result.dropped_pct_delta <= 1.0f &&
               result.pacing_pct_delta >= -2.0f) {
        result.result = PS3SCALE_PERF_RESULT_IMPROVEMENT;
    } else {
        result.result = PS3SCALE_PERF_RESULT_INCONCLUSIVE;
    }

    *comparison = result;
    return 0;
}

const char *ps3scale_perf_benchmark_result_name(
    ps3scale_perf_benchmark_result_t result)
{
    switch (result) {
    case PS3SCALE_PERF_RESULT_IMPROVEMENT:
        return "IMPROVEMENT";
    case PS3SCALE_PERF_RESULT_REGRESSION:
        return "REGRESSION";
    case PS3SCALE_PERF_RESULT_INCONCLUSIVE:
    default:
        return "INCONCLUSIVE";
    }
}

static int append_text(char *buffer, size_t capacity, size_t *used,
                       const char *format, ...)
{
    va_list args;
    int written;

    if (!buffer || !capacity || !used || *used >= capacity)
        return -1;
    va_start(args, format);
    written = vsnprintf(buffer + *used, capacity - *used, format, args);
    va_end(args);
    if (written < 0 || (size_t)written >= capacity - *used)
        return -1;
    *used += (size_t)written;
    return 0;
}

int ps3scale_perf_benchmark_format_report(
    const char *game_title, const ps3scale_perf_benchmark_pair_t *pair,
    char *output, size_t output_capacity)
{
    ps3scale_perf_benchmark_comparison_t comparison;
    size_t used = 0;
    const ps3scale_perf_benchmark_t *baseline;
    const ps3scale_perf_benchmark_t *optimized;
    char low_1_change[40];
    char low_01_change[40];

    if (!game_title || !pair || !output || !output_capacity ||
        !pair->has_baseline || !pair->has_optimized)
        return -1;
    baseline = &pair->baseline;
    optimized = &pair->optimized;
    if (ps3scale_perf_benchmark_compare(baseline, optimized,
                                        &comparison) != 0)
        return -1;
    if (comparison.fps_1_low_comparable)
        (void)snprintf(low_1_change, sizeof(low_1_change), "%+.2f%%",
                       comparison.fps_1_low_change_pct);
    else
        (void)snprintf(low_1_change, sizeof(low_1_change),
                       "N/A (zero baseline)");
    if (comparison.fps_01_low_comparable)
        (void)snprintf(low_01_change, sizeof(low_01_change), "%+.2f%%",
                       comparison.fps_01_low_change_pct);
    else
        (void)snprintf(low_01_change, sizeof(low_01_change),
                       "N/A (zero baseline)");

    output[0] = '\0';
    if (append_text(output, output_capacity, &used,
        "PS3 SCALE - PERFORMANCE BENCHMARK REPORT\n"
        "========================================\n"
        "GAME: %.100s\nTITLE ID: %.9s\nAPP VERSION: %.15s\n"
        "SOURCE: USER-IMPORTED VSH FPS COUNTER SESSION CSV\n\n",
        game_title, baseline->title_id, baseline->app_ver) != 0)
        return -1;

    if (append_text(output, output_capacity, &used,
        "BASELINE (ORIGINAL)\n"
        "  Session: %.450s\n"
        "  Duration / samples: %u sec / %u\n"
        "  Average FPS: %.2f | 1%% low: %.2f | 0.1%% low: %.2f\n"
        "  FPS min/max: %.2f / %.2f\n"
        "  Average frame time: %.2f ms | stdev: %.2f ms\n"
        "  Frame pacing: %.1f%% | dropped: %.2f%%\n"
        "  Peak hitches in a rolling window: %u\n"
        "  CPU/GPU average temperature: %.1f / %.1f C\n"
        "  CPU/GPU max temperature: %.1f / %.1f C\n\n",
        baseline->session_path, baseline->duration_seconds,
        baseline->sample_count, baseline->avg_fps, baseline->fps_1_low,
        baseline->fps_01_low, baseline->min_fps, baseline->max_fps,
        baseline->avg_frame_time_ms, baseline->frame_time_stdev_ms,
        baseline->pacing_pct, baseline->dropped_pct,
        baseline->peak_window_hitches, baseline->avg_cpu_temp_c,
        baseline->avg_gpu_temp_c, baseline->max_cpu_temp_c,
        baseline->max_gpu_temp_c) != 0)
        return -1;

    if (append_text(output, output_capacity, &used,
        "OPTIMIZED (PS3 SCALE PROFILE)\n"
        "  Session: %.450s\n"
        "  Duration / samples: %u sec / %u\n"
        "  Average FPS: %.2f | 1%% low: %.2f | 0.1%% low: %.2f\n"
        "  FPS min/max: %.2f / %.2f\n"
        "  Average frame time: %.2f ms | stdev: %.2f ms\n"
        "  Frame pacing: %.1f%% | dropped: %.2f%%\n"
        "  Peak hitches in a rolling window: %u\n"
        "  CPU/GPU average temperature: %.1f / %.1f C\n"
        "  CPU/GPU max temperature: %.1f / %.1f C\n\n",
        optimized->session_path, optimized->duration_seconds,
        optimized->sample_count, optimized->avg_fps, optimized->fps_1_low,
        optimized->fps_01_low, optimized->min_fps, optimized->max_fps,
        optimized->avg_frame_time_ms, optimized->frame_time_stdev_ms,
        optimized->pacing_pct, optimized->dropped_pct,
        optimized->peak_window_hitches, optimized->avg_cpu_temp_c,
        optimized->avg_gpu_temp_c, optimized->max_cpu_temp_c,
        optimized->max_gpu_temp_c) != 0)
        return -1;

    if (append_text(output, output_capacity, &used,
        "CHANGE (OPTIMIZED VS BASELINE)\n"
        "  Average FPS: %+.2f%%\n"
        "  1%% low FPS: %s\n"
        "  0.1%% low FPS: %s\n"
        "  Average frame time: %+.2f%% (negative is better)\n"
        "  Dropped-frame percentage: %+.2f percentage points\n"
        "  Frame pacing change: %+.2f percentage points\n"
        "  RESULT: %s\n\n"
        "INTERPRETATION LIMITS\n"
        "This comparison is meaningful only when both sessions use the same "
        "game build, route, scene, display mode, patch settings and similar "
        "console temperatures. VshFpsCounter CSV metadata identifies Title ID "
        "but does not record APP_VER; PS3 SCALE associates each CSV with the "
        "currently selected game's APP_VER, so confirm both captures used "
        "that exact build. The CSV does not prove that a profile caused the "
        "difference. The FPS sensor is a separate user-installed "
        "measurement tool; PS3 SCALE does not inject or modify its code. "
        "Average FPS is the mean of logged rolling-window averages after "
        "the first three warm-up samples. 1%% and 0.1%% lows are taken from "
        "the final session-wide sensor values. Hitch count is the maximum "
        "observed rolling-window count, not a session total.\n",
        comparison.avg_fps_change_pct,
        low_1_change,
        low_01_change,
        comparison.frame_time_change_pct,
        comparison.dropped_pct_delta,
        comparison.pacing_pct_delta,
        ps3scale_perf_benchmark_result_name(comparison.result)) != 0)
        return -1;

    return (int)used;
}

static int parse_record_line(char *line, const char *expected_role,
                             const char *title_id, const char *app_ver,
                             ps3scale_perf_benchmark_t *benchmark)
{
    char *fields[20];
    int count;
    ps3scale_perf_benchmark_t parsed;
    unsigned int sample_count, duration, hitches;
    float values[13];
    int i;

    count = split_fields(line, '\t', fields, 20u);
    if (count != 20 || strcmp(fields[0], expected_role) != 0 ||
        strcmp(fields[1], title_id) != 0 ||
        strcmp(fields[2], app_ver) != 0)
        return -1;
    memset(&parsed, 0, sizeof(parsed));
    if (copy_bounded(parsed.title_id, sizeof(parsed.title_id), fields[1]) != 0 ||
        copy_bounded(parsed.app_ver, sizeof(parsed.app_ver), fields[2]) != 0 ||
        copy_bounded(parsed.session_path, sizeof(parsed.session_path),
                     fields[3]) != 0 ||
        parse_uint_value(fields[4], &sample_count) != 0 ||
        parse_uint_value(fields[5], &duration) != 0)
        return -1;
    for (i = 0; i < 13; i++) {
        if (parse_float_value(fields[6 + i], &values[i]) != 0)
            return -1;
    }
    if (parse_uint_value(fields[19], &hitches) != 0)
        return -1;

    parsed.sample_count = sample_count;
    parsed.duration_seconds = duration;
    parsed.avg_fps = values[0];
    parsed.fps_1_low = values[1];
    parsed.fps_01_low = values[2];
    parsed.min_fps = values[3];
    parsed.max_fps = values[4];
    parsed.avg_frame_time_ms = values[5];
    parsed.frame_time_stdev_ms = values[6];
    parsed.pacing_pct = values[7];
    parsed.dropped_pct = values[8];
    parsed.avg_cpu_temp_c = values[9];
    parsed.max_cpu_temp_c = values[10];
    parsed.avg_gpu_temp_c = values[11];
    parsed.max_gpu_temp_c = values[12];
    parsed.peak_window_hitches = hitches;
    if (!valid_benchmark_record(&parsed))
        return -1;
    *benchmark = parsed;
    return 0;
}

int ps3scale_perf_benchmark_pair_load(
    const char *path, const char *title_id, const char *app_ver,
    ps3scale_perf_benchmark_pair_t *pair)
{
    FILE *file;
    char line[PERF_STORE_LINE_MAX];
    ps3scale_perf_benchmark_pair_t parsed;
    int result = -1;

    if (!path || !title_id || !app_ver || !pair ||
        !valid_title_id(title_id) || !valid_app_version(app_ver))
        return -1;
    memset(&parsed, 0, sizeof(parsed));
    file = fopen(path, "rb");
    if (!file) {
        if (errno == ENOENT) {
            *pair = parsed;
            return 0;
        }
        return -1;
    }
    if (!fgets(line, sizeof(line), file) ||
        strcmp(line, PERF_STORE_HEADER) != 0)
        goto cleanup;

    while (fgets(line, sizeof(line), file)) {
        size_t length = strlen(line);
        char *role;
        ps3scale_perf_benchmark_t record;
        if (!length || line[length - 1u] != '\n')
            goto cleanup;
        line[--length] = '\0';
        if (length && line[length - 1u] == '\r')
            line[--length] = '\0';
        role = line;
        if (strncmp(role, "BASELINE\t", 9u) == 0) {
            if (parsed.has_baseline ||
                parse_record_line(role, "BASELINE", title_id, app_ver,
                                  &record) != 0)
                goto cleanup;
            parsed.baseline = record;
            parsed.has_baseline = 1;
        } else if (strncmp(role, "OPTIMIZED\t", 10u) == 0) {
            if (parsed.has_optimized ||
                parse_record_line(role, "OPTIMIZED", title_id, app_ver,
                                  &record) != 0)
                goto cleanup;
            parsed.optimized = record;
            parsed.has_optimized = 1;
        } else if (length != 0) {
            goto cleanup;
        }
    }
    if (ferror(file) ||
        (parsed.has_baseline && parsed.has_optimized &&
         strcmp(parsed.baseline.session_path,
                parsed.optimized.session_path) == 0))
        goto cleanup;
    *pair = parsed;
    result = 0;

cleanup:
    (void)fclose(file);
    return result;
}

int ps3scale_perf_benchmark_pair_save(
    const char *path, const ps3scale_perf_benchmark_pair_t *pair)
{
    char buffer[4096];
    size_t used = 0;
    int written;
    const ps3scale_perf_benchmark_t *records[2];
    const char *roles[2] = {"BASELINE", "OPTIMIZED"};
    int present[2];
    int i;

    if (!path || !pair ||
        (pair->has_baseline != 0 && pair->has_baseline != 1) ||
        (pair->has_optimized != 0 && pair->has_optimized != 1))
        return -1;
    records[0] = &pair->baseline;
    records[1] = &pair->optimized;
    present[0] = pair->has_baseline;
    present[1] = pair->has_optimized;
    if (present[0] && present[1] &&
        strcmp(pair->baseline.session_path,
               pair->optimized.session_path) == 0)
        return -1;
    written = snprintf(buffer, sizeof(buffer), "%s", PERF_STORE_HEADER);
    if (written < 0 || (size_t)written >= sizeof(buffer))
        return -1;
    used = (size_t)written;

    for (i = 0; i < 2; i++) {
        const ps3scale_perf_benchmark_t *record = records[i];
        if (!present[i])
            continue;
        if (!valid_benchmark_record(record))
            return -1;
        if (i == 0 && pair->has_optimized &&
            (strcmp(record->title_id, pair->optimized.title_id) != 0 ||
             strcmp(record->app_ver, pair->optimized.app_ver) != 0))
            return -1;
        if (i == 1 && pair->has_baseline &&
            (strcmp(record->title_id, pair->baseline.title_id) != 0 ||
             strcmp(record->app_ver, pair->baseline.app_ver) != 0))
            return -1;
        written = snprintf(
            buffer + used, sizeof(buffer) - used,
            "%s\t%s\t%s\t%s\t%u\t%u\t"
            "%.3f\t%.3f\t%.3f\t%.3f\t%.3f\t"
            "%.3f\t%.3f\t%.3f\t%.3f\t%.3f\t"
            "%.3f\t%.3f\t%.3f\t%u\n",
            roles[i], record->title_id, record->app_ver,
            record->session_path, record->sample_count,
            record->duration_seconds, record->avg_fps,
            record->fps_1_low, record->fps_01_low,
            record->min_fps, record->max_fps,
            record->avg_frame_time_ms, record->frame_time_stdev_ms,
            record->pacing_pct, record->dropped_pct,
            record->avg_cpu_temp_c, record->max_cpu_temp_c,
            record->avg_gpu_temp_c, record->max_gpu_temp_c,
            record->peak_window_hitches);
        if (written < 0 || (size_t)written >= sizeof(buffer) - used)
            return -1;
        used += (size_t)written;
    }

    return ps3scale_atomic_file_write(path, buffer, used);
}
