/* Exercise the private date and energy-balance helpers alongside the public ABI. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/wbgt_v2.c"

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "kernel_v2.c:%d: %s\n", __LINE__, #condition); \
        exit(1); \
    } \
} while (0)

static const lwbgt_input_v1 night = {
    .year = 2023, .month = 3, .day = 20, .latitude_deg_north = 0.0,
    .pressure_hpa = 1013.25, .relative_humidity_percent = 50.0,
    .wind_speed_m_s = 25.0, .wind_height_m = 2.0
};

static lwbgt_output_v1 calculate(lwbgt_input_v1 row)
{
    lwbgt_output_v1 out;
    CHECK(lwbgt_calc_batch_ex_v2(&row, &out, 1, 0) == LWBGT_BATCH_OK);
    return out;
}

static void check_dates(void)
{
    /* Day indices from Python datetime.date arithmetic relative to 2000-01-01. */
    static const struct { int year, month, day, ordinal, index; } dates[] = {
        {1999, 12, 31, 365, -1}, {2000, 1, 1, 1, 0}, {2000, 2, 29, 60, 59},
        {2001, 3, 1, 60, 425}, {2024, 1, 1, 1, 8766}, {2024, 2, 29, 60, 8825},
        {2024, 3, 1, 61, 8826}, {2024, 12, 31, 366, 9131}, {2025, 1, 1, 1, 9132},
        {2049, 12, 31, 365, 18262}, {2050, 1, 1, 1, 18263}, {2099, 12, 31, 365, 36524}
    };
    double days, hour;
    for (size_t i = 0; i < sizeof(dates) / sizeof(*dates); ++i) {
        CHECK(centered_utc(dates[i].year, dates[i].month, dates[i].day, 12, 0, 0, 0,
                           &days, &hour) == 0);
        CHECK(days == dates[i].index - 0.5 && hour == 12.0);
        CHECK(centered_utc(dates[i].year, 0, dates[i].ordinal, 12, 0, 0, 0, &days, &hour) == 0);
        CHECK(days == dates[i].index - 0.5 && hour == 12.0);
    }

    CHECK(centered_utc(2024, 3, 1, 0, 0, 0, 1, &days, &hour) == 0);
    CHECK(days == 8825 - 0.5 && hour == 86370.0 / 3600.0);
    CHECK(centered_utc(1950, 1, 1, 0, 0, 1, 0, &days, &hour) == -1);
    CHECK(centered_utc(2099, 12, 31, 23, 0, -1, 0, &days, &hour) == -1);
    CHECK(centered_utc(2100, 1, 1, 0, 0, 0, 0, &days, &hour) == -1);
    CHECK(centered_utc(2050, 2, 29, 0, 0, 0, 0, &days, &hour) == -1);

    lwbgt_input_v1 local = night;
    local.year = 2026;
    local.month = local.day = 1;
    local.gmt_offset_hours = 14;
    local.averaging_minutes = 1440;
    local.latitude_deg_north = 1.87;
    local.longitude_deg_east = -157.43;
    local.solar_w_m2 = 200.0;
    local.air_temperature_c = 25.0;
    local.wind_speed_m_s = 2.0;
    lwbgt_input_v1 utc = local;
    utc.year = 2025;
    utc.month = 12;
    utc.day = 30;
    utc.hour = 22;
    utc.gmt_offset_hours = utc.averaging_minutes = 0;
    lwbgt_output_v1 a = calculate(local), b = calculate(utc);
    CHECK(a.status == 0 && memcmp(&a, &b, sizeof(a)) == 0);
    local.month = utc.month = 0;
    utc.day = 364;
    a = calculate(local);
    b = calculate(utc);
    CHECK(a.status == 0 && memcmp(&a, &b, sizeof(a)) == 0);
}

static void check_wind(void)
{
    const float speed[] = {nextafterf(2.0f, 0.0f), 2.0f, nextafterf(2.5f, 0.0f), 2.5f};
    const int classes[][2] = {{5, 6}, {4, 5}, {4, 5}, {4, 4}};
    const double exponents[][3] = {{0.15, 0.35, 0.55}, {0.25, 0.30, 0.30}};
    lwbgt_input_v1 row = night;
    row.wind_height_m = 10.0;
    for (size_t i = 0; i < sizeof(speed) / sizeof(*speed); ++i) {
        row.wind_speed_m_s = speed[i];
        for (int sign = 0; sign <= 1; ++sign) {
            row.vertical_temperature_difference_c = sign - 1;
            CHECK(lwbgt_stability_v2(0, speed[i], 0.0f, (float)(sign - 1)) == classes[i][sign]);
            for (int urban = 0; urban <= 1; ++urban) {
                row.urban = urban;
                lwbgt_output_v1 out = calculate(row);
                double expected = speed[i] * pow(0.2, exponents[urban][classes[i][sign] - 4]);
                CHECK(out.status == 0 && fabs(out.estimated_wind_speed_m_s - expected) < 1e-6);
            }
        }
    }
}

static double linear_residual(double trial, const struct energy_balance *balance)
{
    return balance->air_k - trial;
}

static double step_residual(double trial, const struct energy_balance *balance)
{
    return trial < balance->air_k ? 1.0 : -2.0;
}

static void check_refinement(void)
{
    struct energy_balance balance = {.air_k = 298.25f};
    double expected = balance.air_k - 273.15;

    /* Exact roots at either bracket endpoint and at the first secant trial. */
    CHECK(solve_temperature(linear_residual, &balance, 300.25, 1e-6) == (float)expected);
    CHECK(solve_temperature(linear_residual, &balance, 296.25, 1e-6) == (float)expected);
    CHECK(solve_temperature(linear_residual, &balance, 297.25, 1e-6) == (float)expected);

    /* A root closer than the minimum step requires final interpolation. */
    float root = solve_temperature(linear_residual, &balance, balance.air_k - 1e-5, 1e-6);
    CHECK(fabs(root - expected) < 2e-6);

    /* Repeated flux values stall the secant steps. Bisection resolves the jump. */
    root = solve_temperature(step_residual, &balance, 298.0, 1e-6);
    CHECK(fabs(root - expected) <= ROOT_TOLERANCE_K);
}

static void check_balances(void)
{
    CHECK(fabs(latent_heat(283.15) - 2477200.0) < 2000.0);
    CHECK(fabs(latent_heat(298.15) - 2441700.0) < 2000.0);
    CHECK(fabs(latent_heat(313.15) - 2406000.0) < 2000.0);

    /* Reference roots from the corrected balances evaluated independently in double precision. */
    lwbgt_output_v1 cold = calculate(night);
    CHECK(cold.status == 0 && fabs(cold.globe_temperature_c - (-0.592247)) < 0.001);
    CHECK(fabs(cold.natural_wet_bulb_c - (-3.156112)) < 0.001);
    CHECK(fabs(cold.psychrometric_wet_bulb_c - (-3.066403)) < 0.001);
    CHECK(cold.estimated_wind_speed_m_s == 25.0f);

    lwbgt_input_v1 row = night;
    row.hour = 12;
    row.air_temperature_c = 50.0;
    row.pressure_hpa = 700.0;
    row.solar_w_m2 = 500.0;
    row.relative_humidity_percent = 90.0;
    row.wind_speed_m_s = 0.13;
    lwbgt_output_v1 hot = calculate(row);
    CHECK(hot.status == 0 && fabs(hot.natural_wet_bulb_c - 50.981112) < 0.001);
    CHECK(fabs(hot.globe_temperature_c - 76.528194) < 0.001);
    CHECK(fabs(hot.psychrometric_wet_bulb_c - 48.020831) < 0.001);
    row.pressure_hpa = 100.0;   /* Ambient vapor below the pole, air saturation above it. */
    row.relative_humidity_percent = 20.0;
    lwbgt_output_v1 low_pressure = calculate(row);
    CHECK(low_pressure.status == 0 && low_pressure.natural_wet_bulb_c < 50.0f);
    row.relative_humidity_percent = 100.0;
    lwbgt_output_v1 pole = calculate(row);
    CHECK(pole.status == -1 && pole.globe_temperature_c != FAILED_TEMPERATURE);
    CHECK(pole.natural_wet_bulb_c == FAILED_TEMPERATURE &&
          pole.psychrometric_wet_bulb_c == FAILED_TEMPERATURE && pole.wbgt_c == FAILED_TEMPERATURE);

    row = night;
    row.year = 2024;
    row.latitude_deg_north = 45.0;
    row.air_temperature_c = 30.0;
    row.wind_speed_m_s = 2.0;
    row.relative_humidity_percent = 0.0;
    lwbgt_output_v1 dry = calculate(row);
    CHECK(dry.status == 0 && fabs(dry.natural_wet_bulb_c - 8.701020) < 0.001);
    CHECK(fabs(dry.psychrometric_wet_bulb_c - 9.616895) < 0.001);
    CHECK(fabs(dry.wbgt_c - 13.48387) < 0.001);
    float wind, globe, wet, wbgt;
    CHECK(calc_wbgt_v2(2024, 3, 20, 0, 0, 0, 0, 45, 0, 0, 1013.25, 30, 0,
                      2, 2, 0, 0, &wind, &globe, &wet, NULL, &wbgt) == 0);
    CHECK(wind == dry.estimated_wind_speed_m_s && globe == dry.globe_temperature_c &&
          wet == dry.natural_wet_bulb_c && wbgt == dry.wbgt_c);
    lwbgt_output_v1 skipped;
    CHECK(lwbgt_calc_batch_ex_v2(&row, &skipped, 1, LWBGT_SKIP_PSYCHROMETRIC_WET_BULB) == LWBGT_BATCH_OK);
    CHECK(skipped.psychrometric_wet_bulb_c == FAILED_TEMPERATURE);
    dry.psychrometric_wet_bulb_c = FAILED_TEMPERATURE;
    CHECK(memcmp(&skipped, &dry, sizeof(dry)) == 0);
    row.relative_humidity_percent = 0.001;
    lwbgt_output_v1 small = calculate(row);
    CHECK(small.status == 0 && fabs(small.wbgt_c - 14.02835) < 0.001);
    CHECK(fabs(small.psychrometric_wet_bulb_c - 9.617198) < 0.001);

    CHECK(lwbgt_calc_batch_ex_v2(NULL, NULL, 0, 0) == LWBGT_BATCH_OK);
    CHECK(lwbgt_calc_batch_ex_v2(NULL, NULL, 1, 0) == LWBGT_BATCH_INVALID_ARGUMENT);
    CHECK(lwbgt_calc_batch_ex_v2(&row, &skipped, 1, 2) == LWBGT_BATCH_INVALID_ARGUMENT);
    CHECK(memcmp(&skipped, &dry, sizeof(dry)) == 0);
    CHECK(lwbgt_calc_batch_ex_v2(NULL, NULL, 0, 2) == LWBGT_BATCH_INVALID_ARGUMENT);
}

int main(void)
{
    check_dates();
    check_wind();
    check_refinement();
    check_balances();
    return 0;
}
