//! TK-X64-EXEC-STACK-HANDOFF-001. Two immutable readers, four file
//! pieces, three stack pages and a fresh observation of all six slots.

use super::{
    Caller, Command, EvaluationRequest, Interpreter, Read, Reply, Scratch, Stdio, Value, Write,
    append_words, build_caller, fs, page_transfer, policy_library, transfer_or_decision, tuple,
};
use std::fmt::Write as _;

#[path = "image_frames.rs"]
mod frames;

const HEADER: usize = 64;
const WIDTH: usize = 4096;
type Record = [u8; HEADER + WIDTH];

fn paired_library() -> Scratch {
    let root = policy_library();
    for (name, source) in [
        (
            "memory/image-frames.t",
            include_str!("../../../../kernel/memory/image-frames.t"),
        ),
        (
            "memory/image-handoff.t",
            include_str!("../../../../kernel/memory/image-handoff.t"),
        ),
        (
            "memory/image-space.t",
            include_str!("../../../../kernel/memory/image-space.t"),
        ),
        (
            "policy/exec-input.t",
            include_str!("../../../../kernel/policy/exec-input.t"),
        ),
        (
            "policy/exec-auxiliary.t",
            include_str!("../../../../kernel/arch/x86_64/policy/exec-auxiliary.t"),
        ),
        (
            "linux/elf64-auxiliary.t",
            include_str!("../../../../kernel/arch/x86_64/linux/elf64-auxiliary.t"),
        ),
        (
            "startup/exec.t",
            include_str!("../../../../kernel/arch/x86_64/startup/exec.t"),
        ),
        (
            "vfs/descriptors.t",
            include_str!("../../../../kernel/vfs/descriptors.t"),
        ),
        (
            "vfs/immutable-file.t",
            include_str!("../../../../kernel/vfs/immutable-file.t"),
        ),
        (
            "std/parse.t",
            include_str!("../../../../../library/std/parse.t"),
        ),
    ] {
        let path = root.0.join(name);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(path, source).unwrap();
    }
    root
}

// The complete binding travels unchanged to the portable decoder.
// Keep the independent model report beside it for the comparison.
struct PageRead {
    metadata: [u8; 96],
    page: frames::Observation,
}

impl PageRead {
    // Change only a copied observation after the caller has retired.
    fn replace_word(&mut self, index: usize, before: u64, after: u64) {
        let field = &mut self.metadata[index * 8..(index + 1) * 8];
        assert_eq!(field, before.to_le_bytes());
        field.copy_from_slice(&after.to_le_bytes());
    }
}

// Keep long alignment gaps inexpensive to read through the ordinary
// String input. Count every observed zero, including trailing padding.
fn application_input(
    records: &[Record],
    pages: &[PageRead],
    space: Option<&frames::Report>,
) -> String {
    let mut text = String::new();
    for record in records {
        append_bytes(&mut text, record);
    }
    for PageRead { metadata, page } in pages {
        for field in metadata {
            write!(&mut text, "{field} ").unwrap();
        }
        write!(&mut text, "{} {} ", page.instance, page.grant).unwrap();
        for field in page.target {
            write!(&mut text, "{field} ").unwrap();
        }
        append_bytes(&mut text, &page.data);
    }
    if let Some(report) = space {
        let [life, generation, first, provider, construction, inactive] = report.header;
        writeln!(
            &mut text,
            "{life} {generation} {first} {provider} {construction} {inactive}"
        )
        .unwrap();
        for [instance, grant, low, high, read, write, execute] in &report.spans {
            writeln!(
                &mut text,
                "{instance} {grant} {low} {high} {read} {write} {execute}"
            )
            .unwrap();
        }
    }
    text
}

fn append_bytes(text: &mut String, data: &[u8]) {
    let mut zeros = 0;
    for &byte in data {
        if byte == 0 {
            zeros += 1;
        } else {
            if zeros > 0 {
                write!(text, "-{zeros} ").unwrap();
                zeros = 0;
            }
            write!(text, "{byte} ").unwrap();
        }
    }
    if zeros > 0 {
        write!(text, "-{zeros}").unwrap();
    }
    text.push('\n');
}

fn exchange(
    root: &Scratch,
    records: &[Record],
    pages: &[PageRead],
    space: Option<&frames::Report>,
) -> Reply<(Vec<u8>, [bool; 3])> {
    assert!(matches!(
        (records.len(), pages.len()),
        (0..=3, 0) | (7..=9, 3) | (13, 6)
    ));
    assert_eq!(space.is_some(), records.len() == 13);
    let result = evaluate(root, records, pages, space);
    let response = tuple(&result, 3);
    assert!(
        optional(&response[2]).is_none(),
        "unexpected construction request"
    );
    let reply = transfer_or_decision(&response[0], WIDTH / 8, page_transfer, check_delivery);
    let observation = optional(&response[1]);
    if space.is_some() {
        check_installation(
            observation.expect("missing descriptor decision"),
            matches!(reply, Reply::Delivered),
        );
    } else {
        assert!(observation.is_none(), "premature descriptor decision");
    }
    reply
}

fn evaluate(
    root: &Scratch,
    records: &[Record],
    pages: &[PageRead],
    space: Option<&frames::Report>,
) -> Value {
    let text = application_input(records, pages, space);
    let request = EvaluationRequest {
        source: include_str!("paired-slots.t"),
        source_name: "paired-slots.t",
        library_root: Some(&root.0),
        application_input: Some(&text),
    };
    Interpreter::new()
        .evaluate(request, &mut std::io::sink())
        .unwrap_or_else(|error| panic!("{error}"))
}

fn check_delivery(decision: &Value) {
    let fields = tuple(decision, 5);
    let mut bytes = Vec::new();
    append_words(&mut bytes, tuple(&fields[0], 6));
    append_words(&mut bytes, &fields[1..]);
    let expected = [31_u64, 7, 42, 42, 5, 2024544, 8, 41, 32768, 8];
    assert_eq!(bytes, expected.map(u64::to_le_bytes).concat());
}

fn construction(
    root: &Scratch,
    records: &[Record],
    pages: &[PageRead],
) -> Option<frames::Construction> {
    assert_eq!((records.len(), pages.len()), (13, 6));
    let result = evaluate(root, records, pages, None);
    let response = tuple(&result, 3);
    let outcome = transfer_or_decision(&response[0], WIDTH / 8, page_transfer, check_delivery);
    assert!(
        matches!(outcome, Reply::Refused),
        "unexpected transfer or approval"
    );
    assert!(
        optional(&response[1]).is_none(),
        "premature descriptor decision"
    );
    let fields = tuple(optional(&response[2])?, 5);
    let owner = tuple(&fields[0], 5);
    let domain = tuple(&fields[1], 3);
    let guards = list(&fields[2])
        .iter()
        .map(|value| {
            let row = tuple(value, 2);
            [number(&row[0]), number(&row[1])]
        })
        .collect();
    Some(frames::Construction {
        owner: std::array::from_fn(|i| number(&owner[i])),
        domain: std::array::from_fn(|i| number(&domain[i])),
        guards,
        pinned: list(&fields[3]).iter().map(target).collect(),
        targets: list(&fields[4]).iter().map(target).collect(),
    })
}

fn target(value: &Value) -> [u64; 7] {
    let fields = tuple(value, 7);
    std::array::from_fn(|i| {
        if i < 4 {
            return number(&fields[i]);
        }
        let Value::Boolean(flag) = &fields[i] else {
            panic!("expected a page permission");
        };
        u64::from(*flag)
    })
}

fn optional(value: &Value) -> Option<&Value> {
    let Value::Optional { payload, .. } = value else {
        panic!("expected an optional observation");
    };
    payload.as_deref()
}

fn list(value: &Value) -> &[Value] {
    let Value::List { entries, .. } = value else {
        panic!("expected a list of observations");
    };
    entries
}

fn number(value: &Value) -> u64 {
    let Value::Int(n) = value else {
        panic!("expected a numeric observation");
    };
    u64::try_from(n).expect("unsigned observation")
}

fn descriptor(value: &Value) -> (u64, u64, u64, bool) {
    let fields = tuple(value, 4);
    let Value::Boolean(flag) = &fields[3] else {
        panic!("expected a descriptor or release flag");
    };
    (
        number(&fields[0]),
        number(&fields[1]),
        number(&fields[2]),
        *flag,
    )
}

// TK-DEC-656 through TK-DEC-658. Compare the release order, surviving
// alias, waiting request, visible identities and published vector.
fn check_installation(value: &Value, accepted: bool) {
    let fields = tuple(value, 5);
    let drops: Vec<_> = list(&fields[0]).iter().map(descriptor).collect();
    let slots: Vec<_> = list(&fields[1])
        .iter()
        .map(|v| optional(v).map(descriptor))
        .collect();
    let images: Vec<_> = list(&fields[2])
        .iter()
        .map(|v| optional(v).map(|id| tuple(id, 6).iter().map(number).collect::<Vec<_>>()))
        .collect();
    let vector = optional(&fields[3]);
    let request = optional(&fields[4]);
    let alias = Some((1, 1, 2, false));
    if !accepted {
        assert!(drops.is_empty());
        assert_eq!(slots, [Some((0, 1, 1, true)), alias, Some((2, 2, 1, true))]);
        assert_eq!(images, vec![Some(vec![31, 7, 42, 42, 5, 2024544]); 6]);
        assert!(vector.is_none());
        assert!(request.is_none());
        return;
    }
    assert_eq!(drops, [(0, 1, 1, false), (2, 2, 1, true)]);
    assert_eq!(slots, [None, alias, None]);
    assert_eq!(
        images,
        [
            None,
            None,
            None,
            None,
            None,
            Some(vec![31, 8, 42, 42, 8, 32768])
        ]
    );
    let launch = tuple(request.expect("missing startup positions"), 3);
    let owner: Vec<_> = tuple(&launch[0], 5).iter().map(number).collect();
    assert_eq!(owner, [31, 8, 11, 73, 91]);
    // The interpreter begins two bytes into its page. The program's
    // main entry 20481 remains in the auxiliary vector below.
    assert_eq!([number(&launch[1]), number(&launch[2])], [28674, 56848]);
    let auxv = tuple(vector.expect("missing confirmed vector"), 3);
    assert_eq!([number(&auxv[0]), number(&auxv[1])], [31, 8]);
    let bytes: Vec<_> = list(&auxv[2])
        .iter()
        .map(|v| u8::try_from(number(v)).expect("auxiliary byte"))
        .collect();
    // The seven argc, argv and envp words precede the 24 auxiliary pairs.
    let start = 56848 - 53248 + 7 * 8;
    assert_eq!(bytes, &stack_pages()[start..start + 24 * 16]);
}

// Independent layout for an 8,191-byte adjustment. Only the lower
// frame moves down by 8,192 bytes. The strings remain next to 65,536.
fn stack_pages() -> [u8; WIDTH * 3] {
    let mut pages = [0; WIDTH * 3];
    let mut pos = 56848 - 53248;
    let words = [2_u64, 65517, 65518, 0, 65521, 65525, 0];
    let pairs = [
        (33, 32768),
        (51, 4096),
        (16, 0x80000001),
        (6, 4096),
        (17, 100),
        (3, 12352),
        (4, 56),
        (5, 3),
        (7, 20480),
        (8, 1),
        (9, 20481),
        (11, 101),
        (12, 102),
        (13, 103),
        (14, 104),
        (23, 1),
        (25, 57289),
        (26, 2),
        (31, 65526),
        (15, 57305),
        (2, 0),
        (27, 33),
        (28, 64),
        (0, 0),
    ];
    for word in words
        .into_iter()
        .chain(pairs.into_iter().flat_map(|(k, v)| [k, v]))
    {
        pages[pos..pos + 8].copy_from_slice(&word.to_le_bytes());
        pos += 8;
    }
    for byte in 0_u8..16 {
        pages[57289 - 53248 + usize::from(byte)] = byte;
    }
    pages[57305 - 53248..57312 - 53248].copy_from_slice(b"x86_64\0");
    pages[65517 - 53248..].copy_from_slice(b"\0\xff\x80\0K=A\0\0/bin/demo\0");
    pages
}

fn expected(piece: usize) -> Record {
    let slot = [0, 1, 2, 2, 3, 4, 5][piece];
    let page = [11, 12, 13, 15, 16, 17][slot];
    let base = [12288, 20480, 28672, 53248, 57344, 61440][slot];
    let fields = [
        31_u64,
        8,
        11,
        slot as u64,
        page,
        base,
        11 + piece as u64,
        8192,
    ];
    let mut record = [0; HEADER + WIDTH];
    record[..HEADER].copy_from_slice(&fields.map(u64::to_le_bytes).concat());
    let data = &mut record[HEADER..];
    match piece {
        0 => data[..232].copy_from_slice(&b"abcdefgh".repeat(29)),
        1 => {}
        2 | 3 => data[..2].copy_from_slice(b"ok"),
        4..=6 => {
            let start = (piece - 4) * WIDTH;
            data.copy_from_slice(&stack_pages()[start..start + WIDTH]);
        }
        _ => unreachable!(),
    }
    record
}

fn observed(output: &mut impl Read, piece: usize, page: frames::Observation) -> (Record, PageRead) {
    let mut record = [0; HEADER + WIDTH];
    output.read_exact(&mut record).unwrap();
    let wanted = expected(piece);
    if let Some(i) = record.iter().zip(wanted).position(|(a, b)| *a != b) {
        panic!(
            "piece {piece}, byte {i}, expected {}, observed {}",
            wanted[i], record[i]
        );
    }
    // Keep the Rust mapping, first assignment and proposal as independent
    // expectations. Return the compiled reads to the Topal comparison.
    let mut actual = vec![0; WIDTH];
    output.read_exact(&mut actual).unwrap();
    assert_eq!(actual, page.data, "model read for piece {piece}");
    assert_eq!(actual, record[HEADER..], "staged payload for piece {piece}");
    let mut metadata = [0; 96];
    output.read_exact(&mut metadata).unwrap();
    let fields: [u64; 12] =
        std::array::from_fn(|i| u64::from_le_bytes(metadata[8 * i..8 * i + 8].try_into().unwrap()));
    let retained: [u64; 8] = fields[..8].try_into().unwrap();
    assert_eq!(
        retained, page.retained,
        "first assignment for piece {piece}"
    );
    // The target comes entirely from the unaligned binding read. The
    // independent live provider and grant still come from the model.
    assert_eq!(fields[8], (WIDTH - 1) as u64);
    let stop = fields[5]
        .checked_add(fields[8])
        .unwrap()
        .checked_add(1)
        .unwrap();
    let target = [
        fields[6], fields[7], fields[5], stop, fields[9], fields[10], fields[11],
    ];
    assert_eq!(target, page.target, "stored proposal for piece {piece}");
    (
        record,
        PageRead {
            metadata,
            page: frames::Observation {
                data: actual,
                ..page
            },
        },
    )
}

fn send_piece(input: &mut impl Write, frame: &[u8], page: &frames::Observation, rights: [bool; 3]) {
    let binding = [
        page.retained[6],
        page.retained[7],
        page.instance,
        page.grant,
    ];
    input.write_all(frame).unwrap();
    input
        .write_all(&binding.map(u64::to_le_bytes).concat())
        .unwrap();
    input
        .write_all(&rights.map(u64::from).map(u64::to_le_bytes).concat())
        .unwrap();
}

// Generate only the fixed byte fixture for early withdrawal. Keep
// the successful load below dependent on actual Topal transfer offers.
fn synthetic_offer(piece: usize) -> Vec<u8> {
    let record = expected(piece);
    let prior = if piece == 3 {
        expected(2)
    } else {
        [0; HEADER + WIDTH]
    };
    let mut frame = record[..48].to_vec();
    frame.extend(((WIDTH - 1) as u64).to_le_bytes());
    frame.extend_from_slice(&record[48..56]);
    for offset in (0..WIDTH).step_by(8) {
        let start = HEADER + offset;
        frame.extend((offset as u64).to_le_bytes());
        frame.extend_from_slice(&prior[start..start + 8]);
        frame.extend_from_slice(&record[start..start + 8]);
    }
    frame
}

// Independent expectations for the fixed fixture only. Two pieces
// of the interpreter page must carry the same request.
const EXPECTED_RIGHTS: [[bool; 3]; 7] = [
    [true, false, false],
    [true, false, true],
    [true, false, true],
    [true, false, true],
    [true, true, false],
    [true, true, false],
    [true, true, false],
];

#[test]
fn mismatched_rights_leave_the_page_unchanged() {
    let first = synthetic_offer(0);
    // Keep the address and bytes identical across independent owners.
    for (rights, expected) in [
        ([true, false, false], [1, 0, 0]),
        ([true, true, false], [1, 1, 0]),
        ([true, false, true], [1, 0, 1]),
    ] {
        let mut owner = frames::Owner::reserve(6).unwrap();
        assert_eq!(owner.apply(&first, rights), Some(0));
        assert_eq!(owner.observe(0).target[4..], expected);
        owner.retire();
    }

    let mut owner = frames::Owner::reserve(6).unwrap();
    for rejected in [
        [false, false, false],
        [false, false, true],
        [false, true, false],
        [false, true, true],
        [true, true, true],
    ] {
        assert_eq!(owner.apply(&first, rejected), None);
    }
    for (piece, rights) in EXPECTED_RIGHTS[..3].iter().enumerate() {
        assert_eq!(owner.apply(&synthetic_offer(piece), *rights), Some(piece));
    }
    let held = owner.observe(2);
    let mut next = synthetic_offer(3);
    // Distinguish a refused write from an accepted zero fill.
    next[HEADER + 16] ^= 1;
    for rejected in [
        [true, false, false],
        [true, true, false],
        [true, true, true],
    ] {
        assert_eq!(owner.apply(&next, rejected), None);
        assert_eq!(owner.observe(2), held);
    }
    assert_eq!(
        owner.apply(&synthetic_offer(3), EXPECTED_RIGHTS[3]),
        Some(2)
    );
    assert_eq!(owner.observe(2), held);
    owner.retire();
}

// The last packet is cut short or refused. Its grant is the same
// synthetic assignment that the model would have used at this step.
fn final_packet(piece: usize, rights: [u64; 3], crossed: bool) -> Vec<u8> {
    let grant = [401_u64, 17, 211, 211, 32, 803, 71][piece];
    let mut packet = synthetic_offer(piece);
    let supplied = if crossed { grant + 1 } else { grant };
    packet.extend([73, supplied, 73, grant].map(u64::to_le_bytes).concat());
    packet.extend(rights.map(u64::to_le_bytes).concat());
    packet
}

fn verify_withdrawal(
    work: &Scratch,
    program: &std::path::Path,
    completed: usize,
    tail: &[u8],
    status: i32,
) {
    let mut owner = frames::Owner::reserve(6).unwrap();
    let mut caller = Caller(
        Command::new(program)
            .arg("paired")
            .current_dir(&work.0)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .unwrap(),
    );
    let mut input = caller.0.stdin.take().unwrap();
    let mut output = caller.0.stdout.take().unwrap();
    for (piece, &rights) in EXPECTED_RIGHTS[..completed].iter().enumerate() {
        let frame = synthetic_offer(piece);
        let slot = owner.apply(&frame, rights).unwrap();
        let page = owner.observe(slot);
        send_piece(&mut input, &frame, &page, rights);
        observed(&mut output, piece, page);
        if piece >= 3 {
            for (slot, last) in [0, 1, 3].into_iter().enumerate() {
                observed(&mut output, last, owner.observe(slot));
            }
        }
    }
    input.write_all(tail).unwrap();
    drop(input);
    assert_eq!(
        output.read(&mut [0]).unwrap(),
        0,
        "unexpected record after {completed} transfers"
    );
    let mut receipt = String::new();
    caller
        .0
        .stderr
        .take()
        .unwrap()
        .read_to_string(&mut receipt)
        .unwrap();
    assert_eq!(caller.0.wait().unwrap().code(), Some(status), "{receipt}");
    let held = [0, 1, 2, 3, 3, 4, 5][completed];
    assert_eq!(
        receipt,
        format!("retired {held} slots after {completed} transfers\n")
    );
    owner.retire();
}

#[test]
fn incomplete_transfer_retires_held_slots() {
    let work = Scratch::new();
    let program = build_caller(&work);
    for (completed, rights) in EXPECTED_RIGHTS.iter().enumerate() {
        let next = final_packet(completed, rights.map(u64::from), false);
        let permissions = next.len() - 3 * 8;
        let offer = permissions - 4 * 8;
        // The three original cuts, then no permissions and a missing
        // final byte of each of the three permission fields.
        for stop in [
            0,
            offer - 1,
            offer + 8,
            permissions,
            permissions + 7,
            permissions + 15,
            permissions + 23,
        ] {
            verify_withdrawal(&work, &program, completed, &next[..stop], 1);
        }
    }
}

#[test]
fn refused_transfer_retires_held_slots() {
    let work = Scratch::new();
    let program = build_caller(&work);
    for (completed, rights) in EXPECTED_RIGHTS.iter().enumerate() {
        // The provider must refuse unsupported requests before the binding call.
        for unsupported in [[0, 0, 1], [1, 1, 1], [1, 2, 0]] {
            let next = final_packet(completed, unsupported, false);
            verify_withdrawal(&work, &program, completed, &next, 2);
        }
        // Keep the live grant intact. Cross only the submitted assignment.
        let crossed = final_packet(completed, rights.map(u64::from), true);
        verify_withdrawal(&work, &program, completed, &crossed, 3);
    }
    // A representable change on the interpreter continuation must
    // reach the compiled comparison and preserve the original RX ticket.
    for replacement in [[1, 0, 0], [1, 1, 0]] {
        let next = final_packet(3, replacement, false);
        verify_withdrawal(&work, &program, 3, &next, 3);
    }
}

#[test]
fn paired_file_and_stack() {
    let root = paired_library();
    let mut owner = frames::Owner::reserve(6).unwrap();
    let mut reply = exchange(&root, &[], &[], None);
    assert!(matches!(reply, Reply::Transfer(_)));
    let work = Scratch::new();
    let mut caller = Caller(
        Command::new(build_caller(&work))
            .arg("paired")
            .current_dir(&work.0)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap(),
    );
    let mut input = caller.0.stdin.take().unwrap();
    let mut output = caller.0.stdout.take().unwrap();
    let mut records = Vec::with_capacity(13);
    let mut pages = Vec::with_capacity(6);
    for (piece, expected) in EXPECTED_RIGHTS.iter().enumerate() {
        let Reply::Transfer((frame, rights)) = &reply else {
            panic!("missing paired transfer {piece}");
        };
        assert_eq!(rights, expected, "requested permissions on piece {piece}");
        let slot = owner.apply(frame, *rights).unwrap();
        let page = owner.observe(slot);
        send_piece(&mut input, frame, &page, *rights);
        let (record, _) = observed(&mut output, piece, page);
        records.push(record);
        pages.clear();
        if piece >= 3 {
            // Replace the file inventory on every stack decision.
            if piece == 3 {
                records.resize(7, [0; HEADER + WIDTH]);
            }
            for (slot, last) in [0, 1, 3].into_iter().enumerate() {
                let (record, page) = observed(&mut output, last, owner.observe(slot));
                records[4 + slot] = record;
                pages.push(page);
            }
        }
        if piece == 6 {
            for last in 4..=6 {
                let (record, page) = observed(&mut output, last, owner.observe(last - 1));
                records.push(record);
                pages.push(page);
            }
        }
        eprintln!("checked paired transfer {}", piece + 1);
        if piece < 6 {
            reply = exchange(&root, &records, &pages, None);
        }
    }
    let request = construction(&root, &records, &pages).expect("missing construction request");
    let inactive = owner.prepare(request);
    let inventory: Vec<_> = pages.iter().map(|read| &read.page).collect();
    let report = inactive.readback(&inventory);
    // Independent address order and permissions for the seven present
    // pages and four gaps. No slot arithmetic chooses application rights.
    assert_eq!(report.header, [31, 8, 11, 73, 91, 1]);
    assert_eq!(
        report.spans,
        [
            [0, 0, 4096, 12288, 0, 0, 0],
            [73, 401, 12288, 16384, 1, 0, 0],
            [0, 0, 16384, 20480, 0, 0, 0],
            [73, 17, 20480, 24576, 1, 0, 1],
            [0, 0, 24576, 28672, 0, 0, 0],
            [73, 211, 28672, 32768, 1, 0, 1],
            [83, 201, 32768, 36864, 1, 0, 1],
            [0, 0, 36864, 53248, 0, 0, 0],
            [73, 32, 53248, 57344, 1, 1, 0],
            [73, 803, 57344, 61440, 1, 1, 0],
            [73, 71, 61440, 65536, 1, 1, 0],
        ]
    );
    eprintln!("checked the construction request and all eleven independent spans");
    assert!(matches!(
        exchange(&root, &records, &pages, Some(&report)),
        Reply::Delivered
    ));
    // Keep every grant live through erasure of all three compiled arrays.
    drop(input);
    assert_eq!(output.read(&mut [0]).unwrap(), 0);
    assert!(caller.0.wait().unwrap().success());
    inactive.retire();
    eprintln!(
        "checked launch positions, releases, confirmed executable, saved vector and retirement"
    );

    // TK-DEC-666. The continuation left the interpreter page unchanged.
    // The later receipt must never authorize the earlier transfer.
    assert_eq!(&records[2][HEADER..], &records[3][HEADER..]);
    let mut early = records[..3].to_vec();
    early[2] = records[3];
    assert!(matches!(exchange(&root, &early, &[], None), Reply::Refused));
    eprintln!("withheld the continuation on a premature zero-fill receipt");

    // Alter only copies after retirement. Keep the walk contiguous
    // while filling the guard. All six expected grants are unchanged.
    let mut extra = report.clone();
    assert_eq!(extra.spans[7], [0, 0, 36864, 53248, 0, 0, 0]);
    extra.spans[7][3] = 45056;
    extra.spans.insert(8, [73, 107, 45056, 49152, 1, 0, 0]);
    extra.spans.insert(9, [0, 0, 49152, 53248, 0, 0, 0]);
    assert!(matches!(
        exchange(&root, &records, &pages, Some(&extra)),
        Reply::Refused
    ));
    let mut previous = report.clone();
    previous.header[4] -= 1;
    assert!(matches!(
        exchange(&root, &records, &pages, Some(&previous)),
        Reply::Refused
    ));
    eprintln!("rejected an occupied guard and a stale construction");

    // The provider, staged record and page still agree. Only the
    // saved inclusive final byte index is inconsistent.
    pages[2].replace_word(8, 4095, 4094);
    assert!(construction(&root, &records, &pages).is_none());
    pages[2].replace_word(8, 4094, 4095);
    eprintln!("rejected an inconsistent stored page extent");

    // The read, proposal and walk agree, but dropping execute from
    // the interpreter page disagrees with the verified load segment.
    let mut changed = report.clone();
    assert_eq!(changed.spans[5], pages[2].page.target);
    assert_eq!(pages[2].page.target, [73, 211, 28672, 32768, 1, 0, 1]);
    pages[2].replace_word(11, 1, 0);
    pages[2].page.target[6] = 0;
    changed.spans[5][6] = 0;
    assert!(construction(&root, &records, &pages).is_none());
    assert!(matches!(
        exchange(&root, &records, &pages, Some(&changed)),
        Reply::Refused
    ));
    pages[2].replace_word(11, 0, 1);
    pages[2].page.target[6] = 1;

    // A stale ticket still fails when the page bytes in both reports match exactly.
    let mut stale = records.clone();
    stale[6] = records[2];
    assert!(matches!(
        exchange(&root, &stale, &pages, Some(&report)),
        Reply::Refused
    ));
    // The second interpreter piece advances the staging ticket only.
    // Its bytes match, but its ticket cannot replace the first assignment.
    pages[2].replace_word(4, 13, 14);
    assert!(matches!(
        exchange(&root, &records, &pages, Some(&report)),
        Reply::Refused
    ));
    pages[2].replace_word(4, 14, 13);
    eprintln!("rejected the latest transfer ticket as a first assignment");
    // A blank segment and the alignment page cannot share a grant.
    assert_eq!(pages[1].page.data, pages[4].page.data);
    let original = pages[4].page.grant;
    let repeated = pages[1].page.grant;
    pages[4].page.grant = repeated;
    pages[4].page.target[1] = repeated;
    pages[4].replace_word(7, original, repeated);
    assert!(matches!(
        exchange(&root, &records, &pages, Some(&report)),
        Reply::Refused
    ));
    // A distinct grant preserves uniqueness but disagrees with the
    // target provider's proposed binding for this same virtual page.
    pages[4].page.grant = 107;
    pages[4].page.target[1] = original;
    pages[4].replace_word(7, repeated, 107);
    assert!(matches!(
        exchange(&root, &records, &pages, Some(&report)),
        Reply::Refused
    ));
    pages[4].page.grant = original;
    pages[4].replace_word(7, 107, original);
    // A changed file inventory and page read can agree with each
    // other while contradicting the original file confirmation.
    let mut changed_file = records.clone();
    changed_file[4][HEADER] ^= 1;
    pages[0].page.data[0] ^= 1;
    assert!(matches!(
        exchange(&root, &changed_file, &pages, Some(&report)),
        Reply::Refused
    ));
    pages[0].page.data[0] ^= 1;
    // The stack plan still has to agree even if both reads change.
    records[11][HEADER + WIDTH - 1] = 1;
    pages[4].page.data[WIDTH - 1] = 1;
    assert!(construction(&root, &records, &pages).is_none());
    eprintln!("withheld construction on changed permissions and a changed stack read");
    assert!(matches!(
        exchange(&root, &records, &pages, Some(&report)),
        Reply::Refused
    ));
}
