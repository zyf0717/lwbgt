/*
 * Modified by Yifei Zheng, 2026, from James C. Liljegren's WBGT v1.1.
 * See wbgt.c and LicenseRef-UChicago-Argonne-WBGT-1.1.txt for the license.
 */
#include <math.h>
#include <stdint.h>

#include "lwbgt.h"
#include "wbgt_internal.h"

#define FAILED_TEMPERATURE (-9999.0f)
#define ROOT_TOLERANCE_K 1e-4
#define ROOT_ITERATIONS 64
#define SECANT_ITERATIONS 8
#define BRACKET_EXPANSIONS 24
/* The Buck liquid-water equation has a singularity at 32.18 K. */
#define WICK_MIN_K 32.18

struct energy_balance {
    float air_k;
    float pressure;
    float wind;
    float ambient_vapor;
    double mean_surface_and_sky_k4;
    double absorbed_solar_w_m2;
    int radiating;
};

typedef double (*residual_fn)(double temperature, const struct energy_balance *balance);

static int leap_year(int year)
{
    return year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
}

static int days_before_year(int year)
{
    int y = year - 1;
    return 365 * y + y / 4 - y / 100 + y / 400;
}

static int centered_utc(int year, int month, int day, int hour, int minute, int gmt,
                        int averaging_minutes, double *days_at_midnight, double *utc_hours)
{
    static const int month_days[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    int maximum, ordinal;
    int64_t utc_day, seconds;
    const int seconds_per_day = 86400;

    if (year < 1950 || year > 2099 || month < 0 || month > 12 ||
        hour < 0 || hour > 23 || minute < 0 || minute > 59 || averaging_minutes < 0)
        return -1;
    if (month == 0)
        maximum = 365 + leap_year(year);
    else
        maximum = month_days[month - 1] + (month == 2 && leap_year(year));
    if (day < 1 || day > maximum) return -1;

    ordinal = month == 0 ? day : lwbgt_daynum(year, month, day);
    seconds = 3600 * ((int64_t)hour - gmt) + 60 * minute - 30 * (int64_t)averaging_minutes;
    utc_day = days_before_year(year) + ordinal - 1 + seconds / seconds_per_day;
    seconds %= seconds_per_day;
    if (seconds < 0) {
        --utc_day;
        seconds += seconds_per_day;
    }
    if (utc_day < days_before_year(1950) || utc_day >= days_before_year(2100)) return -1;
    *days_at_midnight = (double)(utc_day - days_before_year(2000)) - 0.5;
    *utc_hours = (double)seconds / 3600.0;
    return 0;
}

static double latent_heat(double film_k)
{
    return 2407300.0 + 2370.0 * (313.15 - film_k);
}

static double fourth_power(double x)
{
    double square = x * x;
    return square * square;
}

/* Positive values heat the sensor. Each residual is in W/m². */
static double globe_residual(double trial, const struct energy_balance *balance)
{
    float film = (float)(0.5 * (trial + balance->air_k));
    float h;
    if (trial <= 0.0 || film <= 0.0f) return NAN;
    h = lwbgt_h_sphere_in_air(D_GLOBE, film, balance->pressure, balance->wind);
    if (!(h > 0.0f) || !isfinite(h)) return NAN;
    return STEFANB * EMIS_GLOBE * (balance->mean_surface_and_sky_k4 - fourth_power(trial))
        + balance->absorbed_solar_w_m2 - h * (trial - balance->air_k);
}

static double wet_bulb_residual(double trial, const struct energy_balance *balance)
{
    float film = (float)(0.5 * (trial + balance->air_k));
    float wick_vapor, mu, density, schmidt, h;
    double evaporation, radiation = 0.0, heat = latent_heat(film);

    if (trial <= WICK_MIN_K || film <= 0.0f || !(heat > 0.0)) return NAN;
    wick_vapor = lwbgt_esat_internal((float)trial, 0);
    if (!(wick_vapor < balance->pressure)) return NAN;
    density = (float)(balance->pressure * 100.0 / (R_AIR * film));
    mu = lwbgt_viscosity(film);
    schmidt = mu / (density * lwbgt_diffusivity(film, balance->pressure));
    if (!(schmidt > 0.0f) || !isfinite(schmidt)) return NAN;
    h = lwbgt_h_cylinder_from_properties(D_WICK, balance->wind, density, mu);
    if (!(h > 0.0f) || !isfinite(h)) return NAN;
    if (balance->radiating)
        radiation = STEFANB * EMIS_WICK * (balance->mean_surface_and_sky_k4 - fourth_power(trial))
                  + balance->absorbed_solar_w_m2;
    evaporation = heat / RATIO * ((double)wick_vapor - balance->ambient_vapor)
                / ((double)balance->pressure - wick_vapor) * pow(Pr / schmidt, 0.56f);
    return h * (balance->air_k - trial - evaporation) + radiation;
}

struct sample {
    double temperature;
    double flux;
};

static struct sample evaluate(residual_fn residual, const struct energy_balance *balance,
                              double temperature)
{
    struct sample point = {temperature, residual(temperature, balance)};
    return point;
}

static int brackets_root(struct sample a, struct sample b)
{
    return a.flux == 0.0 || b.flux == 0.0 || (a.flux < 0.0) != (b.flux < 0.0);
}

/* Retain the last admissible point when a trial steps past a domain boundary. */
static struct sample approach_boundary(residual_fn residual, const struct energy_balance *balance,
                                       struct sample valid, double invalid)
{
    int i;
    for (i = 0; i < ROOT_ITERATIONS; ++i) {
        double middle = 0.5 * (valid.temperature + invalid);
        struct sample trial;
        if (middle == valid.temperature || middle == invalid) break;
        trial = evaluate(residual, balance, middle);
        if (isfinite(trial.flux))
            valid = trial;
        else
            invalid = middle;
    }
    return valid;
}

static float bisect(residual_fn residual, const struct energy_balance *balance,
                    struct sample lower, struct sample upper)
{
    int i;
    for (i = 0; i < ROOT_ITERATIONS; ++i) {
        double mid = 0.5 * (lower.temperature + upper.temperature);
        struct sample middle = evaluate(residual, balance, mid);
        if (!isfinite(middle.flux)) break;
        if (middle.flux == 0.0 || upper.temperature - lower.temperature <= ROOT_TOLERANCE_K)
            return (float)(middle.temperature - 273.15);
        if (brackets_root(lower, middle))
            upper = middle;
        else
            lower = middle;
    }
    return FAILED_TEMPERATURE;
}

static double secant(struct sample a, struct sample b)
{
    if (a.flux == b.flux) return NAN;
    return a.temperature - a.flux * (b.temperature - a.temperature) / (b.flux - a.flux);
}

/* Try the last two samples, then the bracket endpoints. Keep a finite sign
 * bracket so bisection can finish if the secant steps stall or leave the domain. */
static float refine(residual_fn residual, const struct energy_balance *balance,
                    struct sample lower, struct sample upper)
{
    struct sample previous = lower, current = upper;
    const double min_step = 0.5 * ROOT_TOLERANCE_K;

    if (lower.flux == 0.0) return (float)(lower.temperature - 273.15);
    if (upper.flux == 0.0) return (float)(upper.temperature - 273.15);
    for (int i = 0; i < SECANT_ITERATIONS; ++i) {
        double lo = lower.temperature, hi = upper.temperature;
        double x;
        struct sample trial;
        if (hi - lo <= ROOT_TOLERANCE_K) {
            x = secant(lower, upper);
            if (x >= lo && x <= hi && isfinite(residual(x, balance)))
                return (float)(x - 273.15);
            break;
        }
        x = secant(previous, current);
        if (!(x > lo && x < hi)) x = secant(lower, upper);
        if (!(x > lo && x < hi)) break;

        /* Probe across a near-zero endpoint instead of repeatedly approaching it. */
        if (x - lo < min_step) x = lo + min_step;
        else if (hi - x < min_step) x = hi - min_step;
        trial = evaluate(residual, balance, x);
        if (!isfinite(trial.flux)) break;
        if (trial.flux == 0.0) return (float)(x - 273.15);
        if (brackets_root(lower, trial))
            upper = trial;
        else
            lower = trial;
        previous = current;
        current = trial;
    }
    return bisect(residual, balance, lower, upper);
}

static float solve_temperature(residual_fn residual, const struct energy_balance *balance,
                               double initial, double lower_limit)
{
    struct sample center = evaluate(residual, balance, initial);
    struct sample lower, upper;
    int i, at_lower_boundary = 0, at_upper_boundary = 0;
    double radius = 2.0;

    if (!isfinite(center.flux)) {
        struct sample floor = evaluate(residual, balance, lower_limit);
        if (!isfinite(floor.flux) || initial <= lower_limit) return FAILED_TEMPERATURE;
        center = approach_boundary(residual, balance, floor, initial);
        at_upper_boundary = 1;
    }
    if (center.flux == 0.0) return (float)(center.temperature - 273.15);
    lower = upper = center;
    for (i = 0; i < BRACKET_EXPANSIONS && !(at_lower_boundary && at_upper_boundary); ++i) {
        if (!at_lower_boundary) {
            double temperature = fmax(lower_limit, center.temperature - radius);
            struct sample trial = evaluate(residual, balance, temperature);
            at_lower_boundary = temperature == lower_limit || !isfinite(trial.flux);
            if (!isfinite(trial.flux))
                trial = approach_boundary(residual, balance, lower, temperature);
            if (brackets_root(trial, lower)) return refine(residual, balance, trial, lower);
            lower = trial;
        }
        if (!at_upper_boundary) {
            double temperature = center.temperature + radius;
            struct sample trial = evaluate(residual, balance, temperature);
            at_upper_boundary = !isfinite(trial.flux);
            if (at_upper_boundary)
                trial = approach_boundary(residual, balance, upper, temperature);
            if (brackets_root(upper, trial)) return refine(residual, balance, upper, trial);
            upper = trial;
        }
        radius *= 2.0;
    }
    return FAILED_TEMPERATURE;
}

int calc_wbgt_v2(int year, int month, int day, int hour, int minute, int gmt,
        int averaging_minutes, double latitude_deg_north, double longitude_deg_east,
        double solar_w_m2, double pressure_hpa, double air_temperature_c,
        double relative_humidity_percent, double wind_speed_m_s, double wind_height_m,
        double vertical_temperature_difference_c, int urban, float *estimated_wind_speed_m_s,
        float *globe_temperature_c, float *natural_wet_bulb_c, float *psychrometric_wet_bulb_c,
        float *wbgt_c)
{
    double days, utc_hours, air4;
    float cza, direct, solar = (float)solar_w_m2;
    float latitude = (float)latitude_deg_north, longitude = (float)longitude_deg_east;
    float air_c = (float)air_temperature_c, rh = (float)relative_humidity_percent;
    float wind_height = (float)wind_height_m;
    float emissivity;
    struct energy_balance balance = {
        .air_k = (float)(air_c + 273.15),
        .pressure = (float)pressure_hpa,
        .wind = (float)wind_speed_m_s
    };

    *estimated_wind_speed_m_s = *globe_temperature_c = *natural_wet_bulb_c = *wbgt_c =
        FAILED_TEMPERATURE;
    if (psychrometric_wet_bulb_c != NULL) *psychrometric_wet_bulb_c = FAILED_TEMPERATURE;

    if (!isfinite(latitude) || fabsf(latitude) > 90.0f ||
        !isfinite(longitude) || fabsf(longitude) > 180.0f ||
        centered_utc(year, month, day, hour, minute, gmt, averaging_minutes, &days, &utc_hours))
        return -1;
    lwbgt_solar_at_utc(days, utc_hours, latitude, longitude, &solar, &cza, &direct);
    if (wind_height != REF_HEIGHT) {
        int stability = lwbgt_stability_v2(cza > 0.0f, balance.wind, solar,
                                          (float)vertical_temperature_difference_c);
        balance.wind = lwbgt_est_wind_speed(balance.wind, wind_height, stability, urban);
    }
    *estimated_wind_speed_m_s = balance.wind;
    if (!(balance.air_k > 0.0f) || !isfinite(balance.air_k) ||
        !(balance.pressure > 0.0f) || !isfinite(balance.pressure) ||
        !isfinite(balance.wind) || !(rh >= 0.0f && rh <= 100.0f))
        return -1;
    balance.ambient_vapor = rh == 0.0f ? 0.0f : (float)(0.01 * rh) *
                           lwbgt_esat_internal(balance.air_k, 0);
    emissivity = (float)(0.575 * pow(balance.ambient_vapor, 0.143));
    air4 = fourth_power(balance.air_k);
    balance.mean_surface_and_sky_k4 = 0.5 * (emissivity * air4 + EMIS_SFC * air4);
    balance.absorbed_solar_w_m2 = solar * 0.5 * (1.0 - ALB_GLOBE) *
        ((direct == 0.0f ? 0.0 : direct * (1.0 / (2.0 * cza) - 1.0)) + 1.0 + ALB_SFC);
    *globe_temperature_c = solve_temperature(globe_residual, &balance, balance.air_k, 1e-6);

    if (balance.ambient_vapor < balance.pressure) {
        double direct_wick = direct == 0.0f ? 0.0 : direct * tan(acos(cza)) / PI;
        double wick_floor = (double)nextafterf((float)WICK_MIN_K, INFINITY);
        double start = fmax(balance.air_k, wick_floor);
        balance.absorbed_solar_w_m2 = (1.0 - ALB_WICK) * solar *
            (1.0 - direct + direct_wick + 0.25 * D_WICK / L_WICK + ALB_SFC);
        balance.radiating = 1;
        *natural_wet_bulb_c = solve_temperature(wet_bulb_residual, &balance, start, wick_floor);
        if (psychrometric_wet_bulb_c != NULL) {
            balance.radiating = 0;
            *psychrometric_wet_bulb_c = solve_temperature(
                wet_bulb_residual, &balance, start, wick_floor);
        }
    }

    if (*globe_temperature_c == FAILED_TEMPERATURE || *natural_wet_bulb_c == FAILED_TEMPERATURE)
        return -1;
    *wbgt_c = (float)(0.1 * air_c + 0.2 * *globe_temperature_c + 0.7 * *natural_wet_bulb_c);
    return 0;
}
