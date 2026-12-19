fn main() {
    println!("cargo:rerun-if-changed=include/lwbgt.h");
    println!("cargo:rerun-if-changed=src");

    let mut build = cc::Build::new();
    build
        .std("c11")
        .include("include")
        .files(["src/wbgt.c", "src/wbgt_v2.c", "src/lwbgt_ffi.c"]);

    // Match the native floating-point settings in CMakeLists.txt.
    let msvc = build.get_compiler().is_like_msvc();
    if msvc {
        build.flag("/fp:strict").flag("/wd4244").flag("/wd4305");
    } else {
        build
            .flag("-fno-fast-math")
            .flag("-ffp-contract=off")
            .flag("-fno-strict-aliasing");
    }
    build.compile("lwbgt");
    if !msvc {
        println!("cargo:rustc-link-lib=m");
    }
}
