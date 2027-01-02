use std::{fs, path::Path};
fn main() {
    println!("cargo:rerun-if-changed=../studio");
    println!("cargo:rerun-if-changed=../auralyrics_v10_engine.html");
    for dir in ["studio", "studio/emoji", "studio/emoji/noto"] {
        let target = Path::new("assets").join(dir);
        fs::create_dir_all(&target).unwrap();
        for entry in fs::read_dir(Path::new("..").join(dir)).unwrap().flatten() {
            if entry.path().is_file() {
                fs::copy(entry.path(), target.join(entry.file_name())).unwrap();
            }
        }
    }
    fs::copy("../auralyrics_v10_engine.html", "assets/index.html").unwrap();
    tauri_build::build()
}
