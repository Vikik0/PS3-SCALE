#ifndef PS3SCALE_PERF_BENCHMARK_H
#define PS3SCALE_PERF_BENCHMARK_H

#include <stddef.h>

#define PS3SCALE_PERF_SESSION_PATH_MAX 512

typedef struct ps3scale_perf_benchmark {
    char title_id[16];
    char app_ver[16];
    char session_path[PS3SCALE_PERF_SESSION_PATH_MAX];
    unsigned int sample_count;
    unsigned int duration_seconds;
    float avg_fps;
    float fps_1_low;
    float fps_01_low;
    float min_fps;
    float max_fps;
    float avg_frame_time_ms;
    float frame_time_stdev_ms;
    float pacing_pct;
    float dropped_pct;
    unsigned int peak_window_hitches;
    float avg_cpu_temp_c;
    float max_cpu_temp_c;
    float avg_gpu_temp_c;
    float max_gpu_temp_c;
} ps3scale_perf_benchmark_t;

typedef struct ps3scale_perf_benchmark_pair {
    int has_baseline;
    int has_optimized;
    ps3scale_perf_benchmark_t baseline;
    ps3scale_perf_benchmark_t optimized;
} ps3scale_perf_benchmark_pair_t;

typedef enum ps3scale_perf_benchmark_result {
    PS3SCALE_PERF_RESULT_INCONCLUSIVE = 0,
    PS3SCALE_PERF_RESULT_IMPROVEMENT = 1,
    PS3SCALE_PERF_RESULT_REGRESSION = 2
} ps3scale_perf_benchmark_result_t;

typedef struct ps3scale_perf_benchmark_comparison {
    float avg_fps_change_pct;
    float fps_1_low_change_pct;
    float fps_01_low_change_pct;
    float frame_time_change_pct;
    float dropped_pct_delta;
    float pacing_pct_delta;
    int fps_1_low_comparable;
    int fps_01_low_comparable;
    ps3scale_perf_benchmark_result_t result;
} ps3scale_perf_benchmark_comparison_t;

/*
 * Parse a VshFpsCounter session CSV. The file must identify the expected
 * Title ID in its metadata row and contain at least 15 seconds of samples.
 * The APP_VER is captured from the currently selected game by the caller.
 */
int ps3scale_perf_benchmark_parse_vshfps_csv(
    const char *path, const char *expected_title_id, const char *app_ver,
    ps3scale_perf_benchmark_t *benchmark);

int ps3scale_perf_benchmark_compare(
    const ps3scale_perf_benchmark_t *baseline,
    const ps3scale_perf_benchmark_t *optimized,
    ps3scale_perf_benchmark_comparison_t *comparison);

int ps3scale_perf_benchmark_pair_load(
    const char *path, const char *title_id, const char *app_ver,
    ps3scale_perf_benchmark_pair_t *pair);
int ps3scale_perf_benchmark_pair_save(
    const char *path, const ps3scale_perf_benchmark_pair_t *pair);

int ps3scale_perf_benchmark_format_report(
    const char *game_title, const ps3scale_perf_benchmark_pair_t *pair,
    char *output, size_t output_capacity);

const char *ps3scale_perf_benchmark_result_name(
    ps3scale_perf_benchmark_result_t result);

#endif
