//! TK-LINUX-ELF-SLOT-BYTES-001, TOPAL-SYSTEMS-REGION-FRAME-SOURCE-001,
//! TOPAL-SYSTEMS-REGION-UNSIGNED-001, TOPAL-SYSTEMS-REGION-INSTANCE-SOURCE-001.
//! Three closed sources and independent plain arrays.

use std::fs;
use std::io::{Read, Write};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::time::{SystemTime, UNIX_EPOCH};
use topal_compiler::{
    CompiledSystemsRegionLibrary, LlvmTools, SystemsSourceLibraryInput,
    build_systems_region_framed_action_library, build_systems_region_instance_library,
    inspect_systems_region_read_only_data, verify_systems_region_framed_action_library,
    verify_systems_region_instance_library,
};
use topal_interpreter::{EvaluationRequest, Interpreter};
use topal_language::interpreter::Value;

#[path = "x86_64/paired_slots.rs"]
mod paired_slots;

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

fn build_instance(
    tools: &LlvmTools,
    work: &Scratch,
    label: &str,
    words: u8,
    text: &str,
) -> CompiledSystemsRegionLibrary {
    let input = SystemsSourceLibraryInput {
        source: format!("memory/{label}.t"),
        source_name: format!("linux-kernel/kernel/memory/{label}.t"),
        text: text.into(),
        modules: Vec::new(),
    };
    let replay = Scratch::new();
    let built =
        build_systems_region_instance_library(&input, label, words, label, tools, &work.0).unwrap();
    verify_systems_region_instance_library(&input, label, words, label, tools, &replay.0, &built)
        .unwrap();
    assert_eq!(
        fs::read(work.0.join("kernel-region.o")).unwrap(),
        built.object
    );
    let record = &built.record;
    assert_eq!(record.instance.as_deref(), Some(label));
    assert_eq!(record.scalar_count, Some(words));
    let budget = record.allocation.numeric.maximum_bytes;
    assert!(budget <= 65536 && record.maximum_stack_bytes <= 4096);
    eprintln!(
        "{label} object {} arena={budget} stack={}",
        record.object_sha256, record.maximum_stack_bytes
    );
    built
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

    // Keep staging, application bytes and retained metadata separate.
    let object = work.0.join("kernel-region.o");
    assert_eq!(fs::read(&object).unwrap(), built.object);
    let page_work = Scratch::new();
    let page = build_instance(
        &tools,
        &page_work,
        "image-page",
        9,
        include_str!("../../../kernel/memory/image-page.t"),
    );
    let binding_work = Scratch::new();
    let binding = build_instance(
        &tools,
        &binding_work,
        "image-binding",
        15,
        include_str!("../../../kernel/memory/image-binding.t"),
    );
    let page_bound = page.record.allocation.numeric.maximum_bytes;
    let binding_bound = binding.record.allocation.numeric.maximum_bytes;
    let tests = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/x86_64");
    let program = work.0.join("slot-test");
    let linked = Command::new("cc")
        .args(["-std=c11", "-Wall", "-Wextra", "-Werror", "-O2", "-no-pie"])
        .arg(format!("-DSOURCE_BOUND={budget}"))
        .arg(format!("-DPAGE_BOUND={page_bound}"))
        .arg(format!("-DBINDING_BOUND={binding_bound}"))
        .arg(tests.join("image_slots.c"))
        .arg(tests.join("image_pages.c"))
        .arg(tests.join("image_bindings.c"))
        .arg(object)
        .arg(page_work.0.join("kernel-region.o"))
        .arg(binding_work.0.join("kernel-region.o"))
        .arg("-o")
        .arg(&program)
        .status()
        .unwrap();
    assert!(linked.success());
    let binary = fs::read(&program).unwrap();
    inspect_systems_region_read_only_data(&binary, record).unwrap();
    inspect_systems_region_read_only_data(&binary, &page.record).unwrap();
    inspect_systems_region_read_only_data(&binary, &binding.record).unwrap();
    program
}

#[test]
fn private_binding_bytes() {
    let work = Scratch::new();
    let output = Command::new(build_caller(&work))
        .arg("binding")
        .current_dir(&work.0)
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "binding caller {} {}",
        output.status,
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(output.stdout, b"binding accepted=27 refused=159\n");
}

#[test]
fn private_page_bytes() {
    let work = Scratch::new();
    let output = Command::new(build_caller(&work))
        .arg("page")
        .current_dir(&work.0)
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "page caller {} {}",
        output.status,
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(output.stdout, b"page accepted=10 refused=17\n");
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

fn policy_library() -> Scratch {
    let root = Scratch::new();
    let policy = root.0.join("policy");
    fs::create_dir(&policy).unwrap();
    fs::write(
        policy.join("elf-loads.t"),
        include_str!("../../../kernel/policy/elf-loads.t"),
    )
    .unwrap();
    root
}

enum Reply<T = Vec<u8>> {
    Transfer(T),
    Inventory(Vec<u8>),
    Delivered,
    Refused,
}

// TK-LINUX-ELF-SLOT-RECEIPT-001. Only the application input varies.
// The storage arrays never supply source, file names or operations.
fn loader_values(root: &Scratch, records: &[[u8; 192]]) -> Reply {
    assert!(records.len() <= 6);
    loader_bytes(root, records.as_flattened())
}

fn loader_bytes(root: &Scratch, observations: &[u8]) -> Reply {
    use std::fmt::Write as _;
    assert!(observations.len() <= 6 * 192);
    let mut text = String::new();
    for byte in observations {
        write!(&mut text, "{byte:03}").unwrap();
    }
    let request = EvaluationRequest {
        source: include_str!("x86_64/slot-offers.t"),
        source_name: "slot-offers.t",
        library_root: Some(&root.0),
        application_input: Some(&text),
    };
    let result = Interpreter::new()
        .evaluate(request, &mut std::io::sink())
        .unwrap_or_else(|error| panic!("{error}"));
    let response = tuple(&result, 2);
    let reply = transfer_or_decision(
        &response[0],
        16,
        |header, words| {
            let (frame, rights) = page_transfer(header, words);
            assert_eq!(rights, [true, false, true]);
            frame
        },
        |storage| {
            let mut bytes = Vec::new();
            append_words(&mut bytes, tuple(storage, 4));
            assert_eq!(bytes, [31_u64, 8, 21, 2].map(u64::to_le_bytes).concat());
        },
    );
    let Value::Optional { payload, .. } = &response[1] else {
        panic!("expected an inventory request or None");
    };
    let Some(request) = payload else {
        return reply;
    };
    assert!(matches!(reply, Reply::Refused));
    let request = tuple(request, 2);
    let mut bytes = Vec::new();
    append_words(&mut bytes, tuple(&request[0], 4));
    append_words(&mut bytes, &request[1..]);
    assert_eq!(
        bytes,
        [31_u64, 8, 21, 2, 128].map(u64::to_le_bytes).concat()
    );
    Reply::Inventory(bytes)
}

fn page_transfer(header: &Value, words: &[Value]) -> (Vec<u8>, [bool; 3]) {
    let fields = tuple(header, 2);
    let rights = tuple(&fields[1], 3);
    let requested = std::array::from_fn(|i| {
        let Value::Boolean(flag) = &rights[i] else {
            panic!("expected a requested page permission");
        };
        *flag
    });
    (transfer_bytes(&fields[0], words), requested)
}

fn transfer_bytes(header: &Value, entries: &[Value]) -> Vec<u8> {
    let mut frame = Vec::new();
    append_words(&mut frame, tuple(header, 8));
    for entry in entries {
        append_words(&mut frame, tuple(entry, 3));
    }
    assert_eq!(frame.len(), (8 + entries.len() * 3) * 8);
    frame
}

fn transfer_or_decision<T>(
    result: &Value,
    words: usize,
    decode: impl FnOnce(&Value, &[Value]) -> T,
    check: impl FnOnce(&Value),
) -> Reply<T> {
    let reply = tuple(result, 2);
    let fields = tuple(&reply[0], 2);
    let Value::Optional { payload: facts, .. } = &fields[0] else {
        panic!("expected transfer facts");
    };
    let Value::List { entries, .. } = &fields[1] else {
        panic!("expected a list of words");
    };
    let Value::Optional { payload: held, .. } = &reply[1] else {
        panic!("expected a storage decision");
    };
    if let Some(data) = facts {
        assert!(held.is_none());
        assert_eq!(entries.len(), words);
        return Reply::Transfer(decode(data, entries));
    }
    assert!(entries.is_empty());
    if let Some(storage) = held {
        check(storage);
        return Reply::Delivered;
    }
    Reply::Refused
}

// Close the pipes on an assertion failure as well. The caller only
// waits for the next fixed-size frame or EOF before retiring storage.
struct Caller(Child);

impl Drop for Caller {
    fn drop(&mut self) {
        drop(self.0.stdin.take());
        drop(self.0.stdout.take());
        let _ = self.0.wait();
    }
}

fn expected_records() -> [[u8; 192]; 4] {
    let mut prefix = [0_u8; 128];
    prefix[4..68].copy_from_slice(&b"abcdefgh".repeat(8));
    let mut page = prefix;
    page[68..124].copy_from_slice(&b"klmnopqr".repeat(7));
    page[124..126].copy_from_slice(b"st");
    let mut records = [[0_u8; 192]; 4];
    for (i, bytes) in [prefix, page, page, [0; 128]].iter().enumerate() {
        let (slot, first, base) = if i == 3 { (1, 24, 384) } else { (0, 21, 256) };
        let header = [31_u64, 8, 21, slot, first, base, 21 + i as u64, 256];
        records[i][..64].copy_from_slice(&header.map(u64::to_le_bytes).concat());
        records[i][64..].copy_from_slice(bytes);
    }
    records
}

fn start_loader(work: &Scratch, program: &std::path::Path) -> Caller {
    Caller(
        Command::new(program)
            .arg("loader")
            .current_dir(&work.0)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap(),
    )
}

#[test]
fn loader_to_private_slots() {
    let root = policy_library();
    let mut records = [[0_u8; 192]; 6];
    let mut reply = loader_values(&root, &[]);
    assert!(matches!(reply, Reply::Transfer(_)));
    let work = Scratch::new();
    let program = build_caller(&work);
    let mut caller = start_loader(&work, &program);
    let mut sent = Vec::new();
    let expected = expected_records();
    let mut input = caller.0.stdin.take().unwrap();
    let mut output = caller.0.stdout.take().unwrap();
    for piece in 0..4 {
        let Reply::Transfer(frame) = &reply else {
            panic!("missing file transfer {piece}");
        };
        input.write_all(frame).unwrap();
        sent.extend_from_slice(frame);
        output.read_exact(&mut records[piece]).unwrap();
        assert_eq!(records[piece], expected[piece]);
        reply = loader_values(&root, &records[..=piece]);
    }
    // The final inventory comes from new observations of both arrays.
    let Reply::Inventory(request) = reply else {
        panic!("missing inventory request after the last write");
    };
    input.write_all(&request).unwrap();
    for slot in 0..2 {
        output.read_exact(&mut records[4 + slot]).unwrap();
        assert_eq!(records[4 + slot], expected[2 + slot]);
    }
    assert!(matches!(loader_values(&root, &records), Reply::Delivered));
    drop(input);
    assert_eq!(output.read(&mut [0]).unwrap(), 0);
    assert!(caller.0.wait().unwrap().success());

    // TK-LINUX-ELF-IMAGE-INVENTORY-001. A missing, short or mismatched
    // request leaves only the four write acknowledgements on the pipe.
    let reject = |bytes: &[u8], code| {
        let mut caller = start_loader(&work, &program);
        let mut input = caller.0.stdin.take().unwrap();
        input.write_all(&sent).unwrap();
        input.write_all(bytes).unwrap();
        drop(input);
        let mut replies = Vec::new();
        caller
            .0
            .stdout
            .take()
            .unwrap()
            .read_to_end(&mut replies)
            .unwrap();
        assert_eq!(caller.0.wait().unwrap().code(), Some(code));
        assert_eq!(replies, expected.as_flattened());
    };
    reject(&[], 1);
    reject(&request[..request.len() - 1], 1);
    for field in 0..5 {
        let mut changed = request.clone();
        changed[8 * field] ^= 1;
        reject(&changed, 2);
    }

    // Alter only copies in the comparison. A stale zero-fill ticket
    // must block the next transfer even when both pages look identical.
    for length in [1, 191, 193, 383, 575, 767, 1151] {
        assert!(matches!(
            loader_bytes(&root, &records.as_flattened()[..length]),
            Reply::Refused
        ));
    }
    let mut stale = records;
    stale[2] = records[1];
    assert!(matches!(loader_values(&root, &stale[..3]), Reply::Refused));
    assert!(matches!(loader_values(&root, &stale), Reply::Refused));
    let mut wrong_last = records;
    wrong_last[3][24] = 0;
    assert!(matches!(
        loader_values(&root, &wrong_last[..4]),
        Reply::Refused
    ));
    assert!(matches!(loader_values(&root, &wrong_last), Reply::Refused));
    assert!(matches!(
        loader_values(&root, &records[..5]),
        Reply::Refused
    ));
    let mut dirty = records;
    dirty[4][64] = 1;
    assert!(matches!(loader_values(&root, &dirty), Reply::Refused));
    let mut swapped = records;
    swapped.swap(4, 5);
    assert!(matches!(loader_values(&root, &swapped), Reply::Refused));
}
