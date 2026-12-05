#include "ps3scale/perf_benchmark.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    ps3scale_perf_benchmark_t baseline;
    ps3scale_perf_benchmark_t optimized;
    ps3scale_perf_benchmark_t rejected;
    ps3scale_perf_benchmark_pair_t pair;
    ps3scale_perf_benchmark_pair_t loaded;
    ps3scale_perf_benchmark_pair_t rejected_pair;
    ps3scale_perf_benchmark_comparison_t comparison;
    char report[4096];
    const char *store_path = "/tmp/ps3scale_perf_benchmark_pair.tsv";

    assert(argc == 3);
    memset(&baseline, 0, sizeof(baseline));
    memset(&optimized, 0, sizeof(optimized));
    memset(&rejected, 0, sizeof(rejected));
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

    assert(ps3scale_perf_benchmark_compare(
        &baseline, &optimized, &comparison) == 0);
    assert(comparison.result == PS3SCALE_PERF_RESULT_IMPROVEMENT);
    assert(comparison.avg_fps_change_pct > 7.0f);
    assert(comparison.dropped_pct_delta < 0.0f);

    pair.baseline = baseline;
    pair.optimized = optimized;
    pair.has_baseline = 1;
    pair.has_optimized = 1;
    unlink(store_path);
    assert(ps3scale_perf_benchmark_pair_save(store_path, &pair) == 0);
    assert(ps3scale_perf_benchmark_pair_load(
        store_path, "BLUS30464", "01.05", &loaded) == 0);
    assert(loaded.has_baseline && loaded.has_optimized);
    assert(loaded.baseline.sample_count == 20);
    assert(loaded.optimized.avg_fps > optimized.avg_fps - 0.001f &&
           loaded.optimized.avg_fps < optimized.avg_fps + 0.001f);
    assert(ps3scale_perf_benchmark_format_report(
        "Skate 3", &loaded, report, sizeof(report)) > 0);
    assert(strstr(report, "RESULT: IMPROVEMENT") != NULL);
    assert(strstr(report, "INTERPRETATION LIMITS") != NULL);
    assert(ps3scale_perf_benchmark_pair_load(
        store_path, "BLUS30464", "01.06", &rejected_pair) != 0);
    unlink(store_path);

    puts("PS3 SCALE performance benchmark parser/tests: PASS");
    return 0;
}
