//! TK-LINUX-ELF-SLOT-BYTES-001, TOPAL-SYSTEMS-REGION-FRAME-SOURCE-001,
//! TOPAL-SYSTEMS-REGION-UNSIGNED-001. One closed source file and plain arrays.

use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::process::{Command, Stdio};
use std::time::{SystemTime, UNIX_EPOCH};
use topal_compiler::{
    LlvmTools, SystemsSourceLibraryInput, build_systems_region_framed_action_library,
    inspect_systems_region_read_only_data, verify_systems_region_framed_action_library,
};
use topal_language::interpreter::{Session, Value};
use topal_language::modules::resolve_source_file;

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

fn build_caller(work: &Scratch) -> PathBuf {
    const WORDS: u8 = 12;
    const EXPORT: &str = "image-slot";
    let tools = LlvmTools::discover(None).unwrap();
    let input = SystemsSourceLibraryInput {
        source: "memory/image-slots.t".into(),
        source_name: "linux-kernel/kernel/memory/image-slots.t".into(),
        text: include_str!("../../../kernel/memory/image-slots.t").into(),
        modules: Vec::new(),
    };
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
    program
}

#[test]
fn private_slot_bytes() {
    let work = Scratch::new();
    let program = build_caller(&work);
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

fn tuple(value: &Value, size: usize) -> &[Value] {
    let Value::Tuple(items) = value else {
        panic!("expected a tuple");
    };
    assert_eq!(items.len(), size);
    items
}

fn append_words(frame: &mut Vec<u8>, values: &[Value]) {
    for field in values {
        let Value::Int(number) = field else {
            panic!("expected an integer");
        };
        let word = u64::try_from(number).expect("exact unsigned frame input");
        frame.extend(word.to_le_bytes());
    }
}

// TK-LINUX-ELF-SLOT-WORDS-001. Resolve only the fixed application and
// the single policy module. Transfer values directly, without text parsing.
fn loader_values() -> Vec<u8> {
    let root = Scratch::new();
    let policy = root.0.join("policy");
    fs::create_dir(&policy).unwrap();
    fs::write(
        policy.join("elf-loads.t"),
        include_str!("../../../kernel/policy/elf-loads.t"),
    )
    .unwrap();
    let mut trace = std::io::sink();
    let source = include_str!("x86_64/slot-offers.t");
    let file = resolve_source_file(source, Some(&root.0), &mut trace).unwrap();
    let result = file
        .evaluate(&mut Session::default(), &mut trace)
        .unwrap_or_else(|error| panic!("{}", error.render("slot-offers.t")));
    let mut frame = Vec::new();
    for offer in tuple(&result, 4) {
        let fields = tuple(offer, 2);
        let Value::Optional {
            payload: Some(data),
            ..
        } = &fields[0]
        else {
            panic!("missing file transfer");
        };
        append_words(&mut frame, tuple(data, 8));
        let Value::List { entries, .. } = &fields[1] else {
            panic!("expected a list of words");
        };
        assert_eq!(entries.len(), 16);
        for entry in entries {
            append_words(&mut frame, tuple(entry, 3));
        }
    }
    assert_eq!(frame.len(), 4 * (8 + 16 * 3) * 8);
    frame
}

#[test]
fn loader_to_private_slots() {
    let frame = loader_values();
    let work = Scratch::new();
    let mut child = Command::new(build_caller(&work))
        .arg("loader")
        .current_dir(&work.0)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    let sent = child.stdin.take().unwrap().write_all(&frame);
    let result = child.wait_with_output().unwrap();
    sent.unwrap();
    assert!(result.status.success(), "{}", result.status);

    let mut prefix = [0_u8; 128];
    prefix[4..68].copy_from_slice(&b"abcdefgh".repeat(8));
    let mut page = prefix;
    page[68..124].copy_from_slice(&b"klmnopqr".repeat(7));
    page[124..126].copy_from_slice(b"st");
    assert_eq!(result.stdout, [prefix, page, page, [0; 128]].concat());
}
