use lwbgt::{Input, Kernel, Options, Output, Phase, calculate, calculate_batch, esat};

const SINGAPORE: Input = Input {
    year: 2024,
    month: 4,
    day: 15,
    hour: 14,
    minute: 30,
    gmt_offset_hours: 8,
    averaging_minutes: 60,
    urban: 1,
    latitude_deg_north: 1.3521,
    longitude_deg_east: 103.8198,
    solar_w_m2: 742.0,
    pressure_hpa: 1008.4,
    air_temperature_c: 32.1,
    relative_humidity_percent: 68.0,
    wind_speed_m_s: 2.8,
    wind_height_m: 10.0,
    vertical_temperature_difference_c: -0.4,
};

#[test]
fn native_reference_values() {
    let row = calculate(&SINGAPORE);
    assert_eq!(row.status, 0);
    assert_eq!(row.wbgt_c.to_bits(), 0x42020259);
    assert_eq!(row.psychrometric_wet_bulb_c.to_bits(), 0x41d79ead);
    assert_eq!(esat(273.15, Phase::Water).to_bits(), 0x40c45e95);
    assert_eq!(esat(273.15, Phase::Ice).to_bits(), 0x40c459a5);
}

#[test]
fn batch_preserves_row_failures_and_order() {
    assert!(calculate_batch(&[]).is_empty());
    // A wrapping 32-bit subtraction would turn this offset into -1 hour.
    let rejected = Input {
        hour: i32::MAX,
        gmt_offset_hours: i32::MIN,
        ..SINGAPORE
    };
    let dry = Input {
        relative_humidity_percent: 0.0,
        wind_height_m: 2.0,
        ..SINGAPORE
    };
    let rows = calculate_batch(&[rejected, SINGAPORE, dry]);
    assert_eq!(
        rows[0],
        Output {
            status: -1,
            estimated_wind_speed_m_s: -9999.0,
            globe_temperature_c: -9999.0,
            natural_wet_bulb_c: -9999.0,
            psychrometric_wet_bulb_c: -9999.0,
            wbgt_c: -9999.0,
        }
    );
    assert_eq!(rows[1], calculate(&SINGAPORE));
    assert_eq!(rows[2].status, -1);
    assert_eq!(rows[2].estimated_wind_speed_m_s, dry.wind_speed_m_s as f32);
    assert_ne!(rows[2].globe_temperature_c, -9999.0);
    assert_eq!(rows[2].natural_wet_bulb_c, -9999.0);
    assert_eq!(rows[2].wbgt_c, -9999.0);
}

#[test]
fn kernel_and_psychrometric_options_are_independent() {
    let future = Input {
        year: 2099,
        relative_humidity_percent: 0.0,
        ..SINGAPORE
    };
    let inputs = [SINGAPORE, future];
    let mut outputs = [Output::default(); 2];
    for kernel in [Kernel::V1, Kernel::V2] {
        let full = Options {
            kernel,
            psychrometric: true,
        }
        .calculate_batch(&inputs);
        assert_eq!(full[1].status, if kernel == Kernel::V1 { -1 } else { 0 });
        assert_ne!(full[0].psychrometric_wet_bulb_c, -9999.0);

        let skip = Options {
            kernel,
            psychrometric: false,
        };
        skip.calculate_batch_into(&inputs, &mut outputs);
        for (i, row) in full.into_iter().enumerate() {
            assert_eq!(
                outputs[i],
                Output {
                    psychrometric_wet_bulb_c: -9999.0,
                    ..row
                }
            );
            assert_eq!(outputs[i], skip.calculate(&inputs[i]));
        }
    }
}

#[test]
#[should_panic(expected = "input and output lengths differ")]
fn short_output_slice_is_rejected_before_calling_c() {
    Options::default().calculate_batch_into(&[SINGAPORE], &mut []);
}

#[test]
#[ignore = "requires LWBGT_CASES and LWBGT_EXPECTED from the native build"]
fn compare_native_corpus() {
    let cases = std::fs::read_to_string(std::env::var("LWBGT_CASES").unwrap()).unwrap();
    let expected = std::fs::read_to_string(std::env::var("LWBGT_EXPECTED").unwrap()).unwrap();
    let mut ids = Vec::new();
    let mut inputs = Vec::new();
    for line in cases.lines().skip(1) {
        let fields: Vec<_> = line.split(',').collect();
        ids.push(fields[0]);
        let int = |i: usize| fields[i].parse().unwrap();
        let number = |i: usize| fields[i].parse().unwrap();
        inputs.push(Input {
            year: int(2),
            month: int(3),
            day: int(4),
            hour: int(5),
            minute: int(6),
            gmt_offset_hours: int(7),
            averaging_minutes: int(8),
            latitude_deg_north: number(9),
            longitude_deg_east: number(10),
            solar_w_m2: number(11),
            pressure_hpa: number(12),
            air_temperature_c: number(13),
            relative_humidity_percent: number(14),
            wind_speed_m_s: number(15),
            wind_height_m: number(16),
            vertical_temperature_difference_c: number(17),
            urban: int(18),
        });
    }

    assert!(!inputs.is_empty());
    let outputs = calculate_batch(&inputs);
    let mut reference = expected.lines().skip(1);
    for (i, row) in outputs.iter().enumerate() {
        let mut fields = reference.next().unwrap().split(',');
        assert_eq!(fields.next(), Some(ids[i]));
        assert_eq!(
            row.status,
            fields.next().unwrap().parse::<i32>().unwrap(),
            "{}",
            ids[i]
        );
        for value in [
            row.estimated_wind_speed_m_s,
            row.globe_temperature_c,
            row.natural_wet_bulb_c,
            row.psychrometric_wet_bulb_c,
            row.wbgt_c,
            esat(inputs[i].air_temperature_c + 273.15, Phase::Water),
        ] {
            let bits = u32::from_str_radix(fields.next().unwrap(), 16).unwrap();
            assert_eq!(value.to_bits(), bits, "{}", ids[i]);
        }
    }
    assert!(reference.next().is_none());
}
