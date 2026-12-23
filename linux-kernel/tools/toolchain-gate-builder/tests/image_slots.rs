//! TK-LINUX-ELF-SLOT-BYTES-001, TOPAL-SYSTEMS-REGION-FRAME-SOURCE-001,
//! TOPAL-SYSTEMS-REGION-UNSIGNED-001. One closed source file and plain arrays.

use std::fs;
use std::path::PathBuf;
use std::process::Command;
use std::time::{SystemTime, UNIX_EPOCH};
use topal_compiler::{
    LlvmTools, SystemsSourceLibraryInput, build_systems_region_framed_action_library,
    inspect_systems_region_read_only_data, verify_systems_region_framed_action_library,
};

struct Scratch(PathBuf);

impl Scratch {
    fn new() -> Self {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!("topal-slot-{}-{nonce}", std::process::id()));
        fs::create_dir(&root).unwrap();
        Self(root)
    }
}

impl Drop for Scratch {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[test]
fn private_slot_bytes() {
    const WORDS: u8 = 12;
    const EXPORT: &str = "image-slot";
    let tools = LlvmTools::discover(None).unwrap();
    let input = SystemsSourceLibraryInput {
        source: "memory/image-slots.t".into(),
        source_name: "linux-kernel/kernel/memory/image-slots.t".into(),
        text: include_str!("../../../kernel/memory/image-slots.t").into(),
        modules: Vec::new(),
    };
    let work = Scratch::new();
    let replay = Scratch::new();
    let built =
        build_systems_region_framed_action_library(&input, EXPORT, WORDS, &tools, &work.0).unwrap();
    verify_systems_region_framed_action_library(&input, EXPORT, WORDS, &tools, &replay.0, &built)
        .unwrap();
    let record = &built.record;
    assert_eq!(record.scalar_count, Some(WORDS));
    let budget = record.allocation.numeric.maximum_bytes;
    assert!(budget <= 65536 && record.maximum_stack_bytes <= 4096);
    eprintln!(
        "slot object {} arena={budget} stack={}",
        record.object_sha256, record.maximum_stack_bytes
    );

    // The test caller links the verified static x86-64 object. No lab runner.
    let object = work.0.join("kernel-region.o");
    assert_eq!(fs::read(&object).unwrap(), built.object);
    let caller = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/x86_64/image_slots.c");
    let program = work.0.join("slot-test");
    let linked = Command::new("cc")
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-no-pie"])
        .arg(format!("-DSOURCE_BOUND={budget}"))
        .arg(caller)
        .arg(object)
        .arg("-o")
        .arg(&program)
        .status()
        .unwrap();
    assert!(linked.success());
    inspect_systems_region_read_only_data(&fs::read(&program).unwrap(), record).unwrap();
    let output = Command::new(&program)
        .current_dir(&work.0)
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "slot caller {} {}",
        output.status,
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(output.stdout, b"accepted=2206 refused=58\n");
}
