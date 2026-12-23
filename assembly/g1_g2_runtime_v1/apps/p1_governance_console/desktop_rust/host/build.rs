//! Inscrit le commit des sources dans le programme, pour que sa version se vérifie sans supposition.
fn main() {
    let git = |a: &[&str]| std::process::Command::new("git").args(a).output().ok().filter(|o| o.status.success()).map(|o| String::from_utf8_lossy(&o.stdout).trim().to_string()).unwrap_or_default();
    let (c, d) = (git(&["rev-parse", "--short=10", "HEAD"]), git(&["status", "--porcelain", "--untracked-files=no", "--", ".."]));
    println!("cargo:rustc-env=OBSIDIA_COMMIT={}{}", if c.is_empty() { "inconnu" } else { &c }, if d.is_empty() { "" } else { " (modifié)" });
    println!("cargo:rerun-if-changed=src"); println!("cargo:rerun-if-changed={}", git(&["rev-parse", "--path-format=absolute", "--git-path", "logs/HEAD"]));
}
