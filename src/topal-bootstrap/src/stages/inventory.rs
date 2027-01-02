//! TOPAL-SELF-COMP-001. Observe only completed checks. Directory
//! discovery happens afterwards and never supplies compiler inputs.
use std::cell::RefCell;
use std::collections::BTreeSet;
use std::fs;
use std::path::Path;

#[derive(Default)]
struct Observations {
    programs: BTreeSet<String>,
    dependencies: BTreeSet<String>,
    diagnostics: BTreeSet<String>,
}

thread_local! {
    static RUNS: RefCell<Observations> = RefCell::default();
}

pub(super) fn program(text: &str) {
    RUNS.with_borrow_mut(|runs| runs.programs.insert(text.to_owned()));
}

pub(super) fn dependency(text: &str) {
    RUNS.with_borrow_mut(|runs| runs.dependencies.insert(text.to_owned()));
}

pub(super) fn diagnostic(text: &str) {
    RUNS.with_borrow_mut(|runs| runs.diagnostics.insert(text.to_owned()));
}

pub(super) fn start_rebuilt() {
    RUNS.take();
}

pub(super) fn check_rebuilt() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../examples");
    let mut runs = RUNS.take();
    let mut dirs = vec![root.clone()];
    let mut missing = Vec::new();
    let mut shared = 0;
    while let Some(dir) = dirs.pop() {
        for entry in fs::read_dir(dir).unwrap() {
            let entry = entry.unwrap();
            let kind = entry.file_type().unwrap();
            let path = entry.path();
            let name = path.strip_prefix(&root).unwrap();
            assert!(!kind.is_symlink(), "unexpected link in examples {name:?}");
            if kind.is_dir() {
                dirs.push(path);
                continue;
            }
            if path.extension().is_none_or(|ext| ext != "t") {
                continue;
            }
            assert!(kind.is_file(), "{name:?}");
            let observed = match name.to_str().unwrap() {
                "debugger/failing-history.t"
                | "language-diagnostics/generator-consumed.t"
                | "language-diagnostics/custom-generator-yield-after-close.t" => {
                    &mut runs.diagnostics
                }
                "applications/module-loading/math.t"
                | "applications/nested-module-loading/logger/emit.t" => &mut runs.dependencies,
                _ => &mut runs.programs,
            };
            shared += usize::from(name.starts_with("language"));
            // One successful observation cannot cover a second copy.
            if !observed.remove(&fs::read_to_string(&path).unwrap()) {
                missing.push(name.to_owned());
            }
        }
    }
    missing.sort();
    assert!(
        missing.is_empty(),
        "missing rebuilt compiler checks for {missing:?}"
    );
    assert!(shared > 0, "missing shared language inventory");
}
