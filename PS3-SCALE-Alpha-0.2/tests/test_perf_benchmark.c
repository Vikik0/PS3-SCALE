#include "ps3scale/perf_benchmark.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static void write_freeze_fixture(const char *path)
{
    FILE *file = fopen(path, "wb");
    unsigned int i;

    assert(file != NULL);
    assert(fprintf(file,
        "# BLUS30464 - Skate 3 - 2026/12/05 15:00:00\n"
        "elapsed_s,fps,fps_avg,fps_1low,fps_01low,fps_min,fps_max,"
        "ft_ms,ft_min_ms,ft_max_ms,ft_stdev_ms,pacing_pct,dropped_pct,"
        "hitch_count,cpu_temp,gpu_temp,fan_pct,cpu_mhz,gpu_mhz,"
        "gddr3_mhz,ram_used_mb,ram_total_mb\n") > 0);

    for (i = 0; i < 20u; i++) {
        float fps = 55.0f;
        float average = 55.0f;
        float low = 48.0f;
        float low_01 = 42.0f;
        float minimum = 25.0f;
        float maximum = 60.0f;
        float frame_time = 18.2f;
        float frame_stdev = 2.1f;
        float pacing = 86.0f;
        float dropped = 1.4f;
        unsigned int hitches = 4u;
        float cpu_temp = 67.0f;
        float gpu_temp = 72.0f;

        if (i < 3u) {
            fps = average = low = low_01 = minimum = maximum = 0.0f;
            frame_time = frame_stdev = pacing = dropped = 0.0f;
            hitches = 0u;
            cpu_temp = 65.0f;
            gpu_temp = 70.0f;
        } else if (i == 19u) {
            /* A real final-sample stall must remain in the aggregate. */
            fps = average = low = low_01 = minimum = 0.0f;
            maximum = 60.0f;
            frame_time = 1000.0f;
            frame_stdev = 1000.0f;
            pacing = 0.0f;
            dropped = 100.0f;
            hitches = 500u;
            cpu_temp = 68.0f;
            gpu_temp = 73.0f;
        }

        assert(fprintf(file,
            "%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,%.1f,"
            "%.1f,16.7,%.1f,%.1f,%.1f,%.1f,%u,%.1f,%.1f,"
            "30,3200,500,650,120,512\n",
            (double)i, fps, average, low, low_01, minimum, maximum,
            frame_time, frame_time, frame_stdev, pacing, dropped,
            hitches, cpu_temp, gpu_temp) > 0);
    }

    assert(fclose(file) == 0);
}

static void write_duplicate_header_fixture(const char *path)
{
    FILE *file = fopen(path, "wb");

    assert(file != NULL);
    assert(fprintf(file,
        "# BLUS30464 - Skate 3 - 2026/12/05 15:00:00\n"
        "elapsed_s,fps_avg,fps_avg,fps_1low,fps_01low,fps_min,fps_max,"
        "ft_ms,ft_stdev_ms,pacing_pct,dropped_pct,hitch_count,"
        "cpu_temp,gpu_temp\n") > 0);
    assert(fclose(file) == 0);
}

int main(int argc, char **argv)
{
    ps3scale_perf_benchmark_t baseline;
    ps3scale_perf_benchmark_t optimized;
    ps3scale_perf_benchmark_t rejected;
    ps3scale_perf_benchmark_t freeze;
    ps3scale_perf_benchmark_pair_t pair;
    ps3scale_perf_benchmark_pair_t loaded;
    ps3scale_perf_benchmark_pair_t rejected_pair;
    ps3scale_perf_benchmark_comparison_t comparison;
    char report[4096];
    const char *store_path = "/tmp/ps3scale_perf_benchmark_pair.tsv";
    const char *freeze_path = "/tmp/ps3scale_perf_benchmark_freeze.csv";
    const char *duplicate_header_path =
        "/tmp/ps3scale_perf_benchmark_duplicate_header.csv";

    assert(argc == 3);
    memset(&baseline, 0, sizeof(baseline));
    memset(&optimized, 0, sizeof(optimized));
    memset(&rejected, 0, sizeof(rejected));
    memset(&freeze, 0, sizeof(freeze));
    memset(&pair, 0, sizeof(pair));
    memset(&loaded, 0, sizeof(loaded));
    memset(&rejected_pair, 0, sizeof(rejected_pair));

    assert(ps3scale_perf_benchmark_parse_vshfps_csv(
        argv[1], "BLUS30464", "01.05", &baseline) == 0);
    assert(baseline.sample_count == 20);
    assert(baseline.duration_seconds == 19);
    assert(baseline.avg_fps > 54.9f && baseline.avg_fps < 55.1f);
    assert(baseline.fps_1_low == 48.0f);
    assert(baseline.fps_01_low == 42.0f);
    assert(baseline.min_fps == 25.0f);
    assert(baseline.max_fps == 60.0f);

    assert(ps3scale_perf_benchmark_parse_vshfps_csv(
        argv[2], "BLUS30464", "01.05", &optimized) == 0);
    assert(optimized.sample_count == 20);
    assert(optimized.avg_fps > 58.9f && optimized.avg_fps < 59.1f);
    assert(optimized.fps_1_low == 55.0f);
    assert(optimized.fps_01_low == 50.0f);
    assert(ps3scale_perf_benchmark_parse_vshfps_csv(
        argv[1], "BLES00000", "01.05", &rejected) != 0);

    unlink(duplicate_header_path);
    write_duplicate_header_fixture(duplicate_header_path);
    assert(ps3scale_perf_benchmark_parse_vshfps_csv(
        duplicate_header_path, "BLUS30464", "01.05", &rejected) != 0);
    unlink(duplicate_header_path);

    unlink(freeze_path);
    write_freeze_fixture(freeze_path);
    assert(ps3scale_perf_benchmark_parse_vshfps_csv(
        freeze_path, "BLUS30464", "01.05", &freeze) == 0);
    assert(freeze.sample_count == 20);
    assert(freeze.min_fps == 0.0f);
    assert(freeze.max_fps == 60.0f);
    assert(freeze.fps_1_low == 0.0f);
    assert(freeze.fps_01_low == 0.0f);
    /* 16 x 55 FPS plus one zero-FPS stall across 17 usable samples. */
    assert(freeze.avg_fps > 51.7f && freeze.avg_fps < 51.9f);
    assert(ps3scale_perf_benchmark_compare(
        &baseline, &freeze, &comparison) == 0);
    assert(comparison.result == PS3SCALE_PERF_RESULT_REGRESSION);
    assert(comparison.fps_1_low_change_pct == -100.0f);
    assert(comparison.fps_01_low_change_pct == -100.0f);
    unlink(freeze_path);

    assert(ps3scale_perf_benchmark_compare(
        &baseline, &optimized, &comparison) == 0);
    assert(ps3scale_perf_benchmark_compare(
        &baseline, &baseline, &comparison) != 0);
    assert(comparison.result == PS3SCALE_PERF_RESULT_IMPROVEMENT);
    assert(comparison.fps_1_low_comparable == 1);
    assert(comparison.fps_01_low_comparable == 1);
    assert(comparison.avg_fps_change_pct > 7.0f);
    assert(comparison.dropped_pct_delta < 0.0f);
    assert(comparison.fps_01_low_change_pct > 0.0f);
    assert(comparison.pacing_pct_delta > 0.0f);

    {
        ps3scale_perf_benchmark_t stressed = optimized;

        /* A higher average must not hide a material 0.1% low regression. */
        stressed.fps_01_low = 38.0f;
        assert(ps3scale_perf_benchmark_compare(
            &baseline, &stressed, &comparison) == 0);
        assert(comparison.result == PS3SCALE_PERF_RESULT_REGRESSION);

        /* A large frame-pacing decline is a regression even with higher FPS. */
        stressed = optimized;
        stressed.pacing_pct = baseline.pacing_pct - 6.0f;
        assert(ps3scale_perf_benchmark_compare(
            &baseline, &stressed, &comparison) == 0);
        assert(comparison.result == PS3SCALE_PERF_RESULT_REGRESSION);

        /* A moderate pacing decline is inconclusive, never an improvement. */
        stressed = optimized;
        stressed.pacing_pct = baseline.pacing_pct - 3.0f;
        assert(ps3scale_perf_benchmark_compare(
            &baseline, &stressed, &comparison) == 0);
        assert(comparison.result == PS3SCALE_PERF_RESULT_INCONCLUSIVE);
    }

    {
        ps3scale_perf_benchmark_t zero_low_baseline = baseline;
        strcpy(zero_low_baseline.session_path,
               "/tmp/ps3scale_zero_low_baseline.csv");
        zero_low_baseline.fps_1_low = 0.0f;
        zero_low_baseline.fps_01_low = 0.0f;
        zero_low_baseline.min_fps = 0.0f;
        assert(ps3scale_perf_benchmark_compare(
            &zero_low_baseline, &optimized, &comparison) == 0);
        ps3scale_perf_benchmark_pair_t zero_pair;
        assert(comparison.result == PS3SCALE_PERF_RESULT_INCONCLUSIVE);
        assert(comparison.fps_1_low_comparable == 0);
        assert(comparison.fps_01_low_comparable == 0);
        assert(comparison.fps_1_low_change_pct == 0.0f);
        assert(comparison.fps_01_low_change_pct == 0.0f);

        memset(&zero_pair, 0, sizeof(zero_pair));
        zero_pair.baseline = zero_low_baseline;
        zero_pair.optimized = optimized;
        zero_pair.has_baseline = 1;
        zero_pair.has_optimized = 1;
        assert(ps3scale_perf_benchmark_format_report(
            "Skate 3", &zero_pair, report, sizeof(report)) > 0);
        assert(strstr(report, "1% low FPS: N/A (zero baseline)") != NULL);
        assert(strstr(report, "0.1% low FPS: N/A (zero baseline)") != NULL);
    }

    pair.baseline = baseline;
    pair.optimized = optimized;
    pair.has_baseline = 1;
    pair.has_optimized = 1;
    unlink(store_path);
    assert(ps3scale_perf_benchmark_pair_save(store_path, &pair) == 0);

    rejected_pair = pair;
    strcpy(rejected_pair.optimized.session_path,
           rejected_pair.baseline.session_path);
    assert(ps3scale_perf_benchmark_pair_save(
        store_path, &rejected_pair) != 0);
    rejected_pair = pair;
    strcpy(rejected_pair.baseline.session_path, "/tmp/valid\nforged");
    assert(ps3scale_perf_benchmark_pair_save(
        store_path, &rejected_pair) != 0);
    rejected_pair = pair;
    strcpy(rejected_pair.baseline.app_ver, "..");
    assert(ps3scale_perf_benchmark_pair_save(
        store_path, &rejected_pair) != 0);
    rejected_pair = pair;
    rejected_pair.optimized.avg_fps = -1.0f;
    assert(ps3scale_perf_benchmark_pair_save(
        store_path, &rejected_pair) != 0);

    assert(ps3scale_perf_benchmark_pair_load(
        store_path, "BLUS30464", "01.05", &loaded) == 0);
    assert(loaded.has_baseline && loaded.has_optimized);
    assert(loaded.baseline.sample_count == 20);
    assert(loaded.optimized.avg_fps > optimized.avg_fps - 0.001f &&
           loaded.optimized.avg_fps < optimized.avg_fps + 0.001f);
    assert(ps3scale_perf_benchmark_format_report(
        "Skate 3", &loaded, report, sizeof(report)) > 0);
    assert(strstr(report, "RESULT: IMPROVEMENT") != NULL);
    assert(strstr(report, "Frame pacing change:") != NULL);
    assert(strstr(report, "INTERPRETATION LIMITS") != NULL);
    assert(ps3scale_perf_benchmark_pair_load(
        store_path, "BLUS30464", "01.06", &rejected_pair) != 0);
    assert(ps3scale_perf_benchmark_pair_load(
        store_path, "BLUS30464", "../01.05", &rejected_pair) != 0);
    unlink(store_path);

    puts("PS3 SCALE performance benchmark parser/tests: PASS");
    return 0;
}
