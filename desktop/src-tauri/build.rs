use std::env;

fn main() {
    println!("cargo:rerun-if-env-changed=CREWSAIDARR_RUNTIME_SPEC");

    let spec =
        env::var("CREWSAIDARR_RUNTIME_SPEC").unwrap_or_else(|_| "crewsaidarr==0.1.0".to_string());
    println!("cargo:rustc-env=CREWSAIDARR_RUNTIME_SPEC={spec}");

    tauri_build::build()
}
