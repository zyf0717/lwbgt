/*
 * Shared Liljegren constants and declarations. Modified by Yifei Zheng, 2026.
 * See wbgt.c for the UChicago Argonne, LLC license and copyright notice.
 */
#ifndef LWBGT_WBGT_INTERNAL_H
#define LWBGT_WBGT_INTERNAL_H

/* Preserve floating-point semantics in source-built consumers, including SwiftPM. */
#if defined(__FAST_MATH__) || defined(_M_FP_FAST) || (defined(__FINITE_MATH_ONLY__) && __FINITE_MATH_ONLY__ > 0)
#error "lwbgt requires floating-point semantics without fast-math or finite-math-only"
#endif
#ifdef __clang__
#pragma STDC FP_CONTRACT OFF
#endif

#if (defined(__GNUC__) || defined(__clang__)) && !defined(_WIN32)
#define LWBGT_INTERNAL __attribute__((visibility("hidden")))
#else
#define LWBGT_INTERNAL
#endif

#define	PI		3.1415926535897932
#define	DEG_RAD	0.017453292519943295
#define	RAD_DEG	57.295779513082323
/*
 *  define physical constants
 */
#define	SOLAR_CONST	1367.
#define	STEFANB	5.6696E-8
#define	Cp		1003.5
#define	M_AIR		28.97
#define	M_H2O		18.015
#define	RATIO		( Cp*M_AIR/M_H2O )
#define	R_GAS		8314.34
#define	R_AIR		( R_GAS/M_AIR )
#define	Pr		( Cp / ( Cp + 1.25*R_AIR ) )
/*
 *  define wick constants
 */
#define	EMIS_WICK	0.95
#define	ALB_WICK	0.4
#define	D_WICK	0.007
#define	L_WICK	0.0254
/*
 *  define globe constants
 */
#define	EMIS_GLOBE	0.95
#define	ALB_GLOBE	0.05
#define	D_GLOBE	0.0508
/*
 *  define surface constants
 */
#define	EMIS_SFC	0.999
#define	ALB_SFC	0.45
/*
 *  define computational and physical limits
 */
#define	CZA_MIN	0.00873
#define	NORMSOLAR_MAX 0.85
#define	REF_HEIGHT	2.0
#define	MIN_SPEED	0.13

LWBGT_INTERNAL float lwbgt_esat_internal(float tk, int phase);
LWBGT_INTERNAL float lwbgt_h_cylinder_from_properties(float diameter, float speed,
		float density, float mu);
LWBGT_INTERNAL float lwbgt_h_sphere_in_air(float diameter, float Tair, float Pair, float speed);
LWBGT_INTERNAL float lwbgt_viscosity(float Tair);
LWBGT_INTERNAL float lwbgt_diffusivity(float Tair, float Pair);
LWBGT_INTERNAL float lwbgt_est_wind_speed(float speed, float zspeed, int stability_class, int urban);
LWBGT_INTERNAL int lwbgt_daynum(int year, int month, int day);
LWBGT_INTERNAL int lwbgt_stability_v2(int daytime, float speed, float solar, float dT);
LWBGT_INTERNAL void lwbgt_solar_at_utc(double days_at_midnight, double utc_hours,
        float latitude, float longitude, float *solar, float *cza, float *fdir);

#endif
