#![doc = include_str!("README.md")]

use std::ffi::c_int;
use std::slice;

/// A weather observation in local standard time, matching `lwbgt_input_v1`.
///
/// The timestamp marks the end of the averaging interval. Use zero minutes
/// for instantaneous or already centered observations.
#[derive(Clone, Copy, Debug, PartialEq)]
#[repr(C)]
pub struct Input {
    pub year: i32,
    /// Calendar month (1–12), or 0 for an ordinal date.
    pub month: i32,
    /// Day of month, or day of year when `month == 0`.
    pub day: i32,
    pub hour: i32,
    pub minute: i32,
    /// Local standard time minus GMT, in whole hours.
    pub gmt_offset_hours: i32,
    pub averaging_minutes: i32,
    /// Wind scaling for rural (0) or urban (1) sites.
    pub urban: i32,
    pub latitude_deg_north: f64,
    pub longitude_deg_east: f64,
    pub solar_w_m2: f64,
    pub pressure_hpa: f64,
    pub air_temperature_c: f64,
    pub relative_humidity_percent: f64,
    pub wind_speed_m_s: f64,
    pub wind_height_m: f64,
    /// Upper minus lower air temperature. Only the sign affects wind scaling.
    pub vertical_temperature_difference_c: f64,
}

/// One native result, matching `lwbgt_output_v1`. Unavailable values are -9999.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
#[repr(C)]
pub struct Output {
    /// 0 on WBGT success, -1 on solar rejection or a failed component solve.
    pub status: i32,
    /// Effective wind speed at 2 m.
    pub estimated_wind_speed_m_s: f32,
    pub globe_temperature_c: f32,
    pub natural_wet_bulb_c: f32,
    /// -9999 if skipped or unsuccessful, independently of WBGT status.
    pub psychrometric_wet_bulb_c: f32,
    pub wbgt_c: f32,
}

// The C build checks the same record sizes and all field offsets.
const _: () = {
    assert!(size_of::<Input>() == 104);
    assert!(size_of::<Output>() == 24);
};

/// Numerical kernel to use for a calculation.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kernel {
    /// Reference-compatible kernel for 1950–2049.
    V1,
    /// Under development. Local and centered UTC dates must be in 1950–2099.
    V2,
}

/// Calculation settings. The default uses v1 and computes all outputs.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Options {
    pub kernel: Kernel,
    /// Set to false to skip the independent psychrometric wet-bulb solve.
    pub psychrometric: bool,
}

impl Default for Options {
    fn default() -> Self {
        Self {
            kernel: Kernel::V1,
            psychrometric: true,
        }
    }
}

/// Calculate one observation with the default settings.
pub fn calculate(input: &Input) -> Output {
    Options::default().calculate(input)
}

/// Calculate observations in input order with the default settings.
pub fn calculate_batch(inputs: &[Input]) -> Vec<Output> {
    Options::default().calculate_batch(inputs)
}

impl Options {
    /// Calculate one observation without allocating.
    pub fn calculate(self, input: &Input) -> Output {
        let mut output = Output::default();
        self.calculate_batch_into(slice::from_ref(input), slice::from_mut(&mut output));
        output
    }

    /// Calculate a batch in input order. Each row has its own status.
    pub fn calculate_batch(self, inputs: &[Input]) -> Vec<Output> {
        let mut outputs = vec![Output::default(); inputs.len()];
        self.calculate_batch_into(inputs, &mut outputs);
        outputs
    }

    /// Write one result per observation into caller-provided storage.
    ///
    /// # Panics
    ///
    /// Panics if the input and output slices have different lengths.
    pub fn calculate_batch_into(self, inputs: &[Input], outputs: &mut [Output]) {
        assert_eq!(
            inputs.len(),
            outputs.len(),
            "input and output lengths differ"
        );
        let solve = match self.kernel {
            Kernel::V1 => lwbgt_calc_batch_ex_v1,
            Kernel::V2 => lwbgt_calc_batch_ex_v2,
        };
        let flags = if self.psychrometric {
            0
        } else {
            SKIP_PSYCHROMETRIC_WET_BULB
        };
        // SAFETY: The repr(C) slices are disjoint and equally long. The C
        // function retains no pointers and accepts a count of zero.
        let status = unsafe { solve(inputs.as_ptr(), outputs.as_mut_ptr(), inputs.len(), flags) };
        assert_eq!(status, 0, "lwbgt rejected a valid batch call");
    }
}

/// Saturation surface for [`esat`].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase {
    Water = 0,
    Ice = 1,
}

/// Saturation vapor pressure in hPa at a temperature in kelvin.
pub fn esat(temperature_k: f64, phase: Phase) -> f32 {
    // SAFETY: Phase restricts the integer argument to the two supported values.
    unsafe { c_esat(temperature_k, phase as c_int) }
}

const SKIP_PSYCHROMETRIC_WET_BULB: u32 = 1;

unsafe extern "C" {
    fn lwbgt_calc_batch_ex_v1(
        inputs: *const Input,
        outputs: *mut Output,
        count: usize,
        flags: u32,
    ) -> c_int;
    fn lwbgt_calc_batch_ex_v2(
        inputs: *const Input,
        outputs: *mut Output,
        count: usize,
        flags: u32,
    ) -> c_int;

    #[link_name = "esat"]
    fn c_esat(temperature_k: f64, phase: c_int) -> f32;
}
