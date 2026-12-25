//! Owned envp bytes and above-entry payloads; TK-DEC-245.
use super::{
    ARGUMENT_BASE, AUX_CONTEXT, CompileError, E, ENTRY, ENVIRONMENT_BASE, EXECUTION_NAME,
    PLATFORM_BASE, R::*, RANDOM_BASE, X86FunctionEncoder,
};

// TK-DEC-245 and TK-DEC-370. The two copies use independent bounds.
// Keep their byte counts and offset tables inside the transient area.
pub(super) const MAX_ARGUMENTS: i32 = 8;
pub(super) const MAX_ARG_BYTES: i32 = 256;
const MAX_ENVIRONMENT: i32 = 16;
const MAX_ENV_BYTES: i32 = 1024;
const WORD: i32 = 8;

pub(super) const ARG_OFFSETS: i32 = MAX_ARG_BYTES;
pub(super) const ARG_COUNT: i32 = ARG_OFFSETS + WORD * MAX_ARGUMENTS;
pub(super) const ARG_SIZE: i32 = ARG_COUNT + WORD;
const ENV_COUNT: i32 = ARG_SIZE + WORD;
const ENV_SIZE: i32 = ENV_COUNT + WORD;
const ENV_OFFSETS: i32 = ENV_SIZE + WORD;
const ENV_BYTES: i32 = ENV_OFFSETS + WORD * MAX_ENVIRONMENT;
pub(super) const STAGING_END: i32 = ENV_BYTES + MAX_ENV_BYTES;

const AUXILIARY: [(u64, u64); 19] = [
    (6, 4096),
    (9, 0x004a_6580),
    (3, 0x0040_0040),
    (4, 56),
    (5, 11),
    (31, EXECUTION_NAME),
    (11, 0),
    (12, 0),
    (13, 0),
    (14, 0),
    (23, 0),
    (17, 100),
    (15, PLATFORM_BASE),
    (16, 0x178b_fbfd),
    (26, 0),
    (7, 0),
    (8, 0),
    (25, RANDOM_BASE),
    (0, 0),
];

// argc, two terminated vectors and all complete auxiliary pairs.
// Retain the native end check as a separate observation of actual counts.
const VECTOR_BYTES: u64 = ((3 + MAX_ARGUMENTS + MAX_ENVIRONMENT) * WORD) as u64;
const AUX_BYTES: u64 = (AUXILIARY.len() as u64) * 16;
const _: () = {
    assert!(ENTRY.is_multiple_of(16));
    assert!(ENTRY + VECTOR_BYTES + AUX_BYTES <= ARGUMENT_BASE);
    assert!(ARGUMENT_BASE + MAX_ARG_BYTES as u64 <= ENVIRONMENT_BASE);
    assert!(ENVIRONMENT_BASE + MAX_ENV_BYTES as u64 <= PLATFORM_BASE);
    assert!(PLATFORM_BASE + 8 <= RANDOM_BASE);
    assert!(RANDOM_BASE + 16 <= EXECUTION_NAME);
    assert!(EXECUTION_NAME + 16 <= 0x0080_0000);
};

pub(in super::super) fn emit_copy(code: &mut X86FunctionEncoder) -> Result<(), CompileError> {
    let mut e = E(code);
    e.0.bind("runtime-exec-copy-environment")?;
    e.staging();
    e.gs(0x8b, R13, 328);
    e.imm(R14, 0);
    e.imm(R15, 0);
    e.cmp(R13, 0);
    e.0.jump_if(0x84, "runtime-environment-copied");
    e.0.bind("runtime-environment-entry")?;
    e.mov(R8, R13);
    e.imm(R9, 8);
    e.0.call("runtime-readable-extent");
    e.0.jump_if(0x82, "runtime-exec-efault");
    e.load(B, R13, 0);
    e.cmp(B, 0);
    e.0.jump_if(0x84, "runtime-environment-copied");
    e.cmp(R14, MAX_ENVIRONMENT);
    e.0.jump_if(0x83, "runtime-exec-e2big");
    e.mov(Di, R14);
    e.0.bytes(&[0x48, 0xc1, 0xe7, 3]);
    e.rr(0x01, Di, R12);
    e.store(Di, ENV_OFFSETS, R15);
    e.0.bind("runtime-environment-byte")?;
    e.cmp(R15, MAX_ENV_BYTES);
    e.0.jump_if(0x83, "runtime-exec-e2big");
    e.mov(R8, B);
    e.imm(R9, 1);
    e.0.call("runtime-readable-extent");
    e.0.jump_if(0x82, "runtime-exec-efault");
    e.0.bytes(&[0x8a, 0x03, 0x43, 0x88, 0x84, 0x3c]);
    e.0.bytes(&ENV_BYTES.to_le_bytes());
    e.add(R15, 1);
    e.0.bytes(&[0x84, 0xc0]);
    e.0.jump_if(0x84, "runtime-environment-string");
    e.add(B, 1);
    e.0.jump_if(0x82, "runtime-exec-efault");
    e.0.jump("runtime-environment-byte");
    e.0.bind("runtime-environment-string")?;
    e.add(R14, 1);
    e.add(R13, 8);
    e.0.jump_if(0x82, "runtime-exec-efault");
    e.0.jump("runtime-environment-entry");
    e.0.bind("runtime-environment-copied")?;
    e.store(R12, ENV_COUNT, R14);
    e.store(R12, ENV_SIZE, R15);
    e.0.bytes(&[0xc3]);
    Ok(())
}

pub(super) fn emit_stack(code: &mut X86FunctionEncoder) -> Result<(), CompileError> {
    let mut e = E(code);
    e.staging();
    e.load(R14, R12, ARG_COUNT);
    e.load(C, R12, ARG_SIZE);
    e.mov(Si, R12);
    e.imm(Di, ARGUMENT_BASE);
    e.0.bytes(&[0xfc, 0xf3, 0xa4]);
    e.load(C, R12, ENV_SIZE);
    e.mov(Si, R12);
    e.add(Si, ENV_BYTES);
    e.imm(Di, ENVIRONMENT_BASE);
    e.0.bytes(&[0xf3, 0xa4]);
    // The admitted executable name is independent of caller-provided argv[0].
    for (offset, chunk) in b"/bin/busybox\0\0\0\0".chunks_exact(8).enumerate() {
        e.imm(A, u64::from_le_bytes(chunk.try_into().unwrap()));
        e.imm(Di, EXECUTION_NAME + offset as u64 * 8);
        e.store(Di, 0, A);
    }
    e.imm(Di, ENTRY);
    e.store(Di, 0, R14);
    e.add(Di, 8);
    e.mov(B, R12);
    e.add(B, ARG_OFFSETS);
    e.mov(C, R14);
    e.0.bind("runtime-exec-stack-argv")?;
    e.load(A, B, 0);
    e.add(A, ARGUMENT_BASE as i32);
    e.store(Di, 0, A);
    e.add(B, 8);
    e.add(Di, 8);
    e.add(C, -1);
    e.0.jump_if(0x85, "runtime-exec-stack-argv");
    e.add(Di, 8); // explicit zero argv terminator from fresh cleared stack
    e.load(C, R12, ENV_COUNT);
    e.cmp(C, 0);
    e.0.jump_if(0x84, "runtime-exec-stack-env-done");
    e.mov(B, R12);
    e.add(B, ENV_OFFSETS);
    e.0.bind("runtime-exec-stack-env")?;
    e.load(A, B, 0);
    e.add(A, ENVIRONMENT_BASE as i32);
    e.store(Di, 0, A);
    e.add(B, 8);
    e.add(Di, 8);
    e.add(C, -1);
    e.0.jump_if(0x85, "runtime-exec-stack-env");
    e.0.bind("runtime-exec-stack-env-done")?;
    e.add(Di, 8);
    e.gs(0x89, Di, AUX_CONTEXT);
    for (tag, value) in AUXILIARY {
        e.imm(A, tag);
        e.store(Di, 0, A);
        e.imm(A, value);
        e.store(Di, 8, A);
        e.add(Di, 16);
    }
    // Eight args/sixteen env entries plus nineteen aux pairs end below fa20.
    e.cmp(Di, ARGUMENT_BASE as i32);
    e.0.jump_if(0x87, "fatal");
    e.wipe();
    Ok(())
}

// TOPAL-SYSTEMS-STATIC-PROCESS-EXEC-ENVIRONMENT-001. Check the
// layout data directly, without invoking the native provider.
#[test]
fn vector_staging_fits_both_process_owners() {
    assert_eq!((MAX_ARGUMENTS, MAX_ARG_BYTES), (8, 256));
    assert_eq!((MAX_ENVIRONMENT, MAX_ENV_BYTES), (16, 1024));
    assert_eq!((ARG_OFFSETS, ARG_COUNT, ARG_SIZE), (256, 320, 328));
    assert_eq!(
        (ENV_COUNT, ENV_SIZE, ENV_OFFSETS, ENV_BYTES),
        (336, 344, 352, 480)
    );
    assert_eq!(STAGING_END, 1504);
    assert_eq!(super::OWNED_STAGING_SIZE - STAGING_END, 32);
    assert_eq!(super::STAGING_SIZE - super::OWNED_STAGING_SIZE, 512);
}

// TK-X64-EXEC-AUXILIARY-001. Compare the production table as data.
// The included policy is standalone and takes no application input.
#[test]
fn replacement_auxiliary_matches_topal() {
    use topal_language::{Session, Value};

    let input = concat!(
        include_str!("../../../linux-kernel/kernel/arch/x86_64/policy/exec-auxiliary.t"),
        "\narea is regions ()\n",
        "((area base, area arguments, area environment, area platform, area random, ",
        "area filename, area limit), auxiliary (), auxiliary-size ())\n",
    );
    let result = Session::new()
        .evaluate_source_file(input, &mut std::io::sink())
        .expect("standalone startup policy");
    let Value::Tuple(fields) = result else {
        panic!("missing replacement layout")
    };
    let [regions, Value::List { entries, .. }, bytes] = fields.as_slice() else {
        panic!("expected regions, auxiliary pairs and their size")
    };
    let layout = [
        ENTRY,
        ARGUMENT_BASE - ENTRY,
        ENVIRONMENT_BASE - ENTRY,
        PLATFORM_BASE - ENTRY,
        RANDOM_BASE - ENTRY,
        EXECUTION_NAME - ENTRY,
        0x0080_0000 - ENTRY,
    ];
    let number = |word: u64| Value::Int(word.into());
    assert_eq!(*regions, Value::Tuple(layout.map(number).into()));
    assert_eq!(*bytes, number(AUX_BYTES));
    assert_eq!(entries.len(), AUXILIARY.len());
    for (index, ((tag, value), row)) in AUXILIARY.into_iter().zip(entries).enumerate() {
        assert_eq!(
            *row,
            Value::Tuple(vec![number(tag), number(value)]),
            "pair {index}"
        );
    }
}

// TOPAL-SYSTEMS-STATIC-PROCESS-EXEC-PAYLOAD-001. Use the same
// entry-relative convention as the hosted Topal comparison.
#[test]
fn startup_vectors_fit_below_disjoint_payloads() {
    assert_eq!((VECTOR_BYTES, AUX_BYTES), (216, 304));
    assert_eq!(ARGUMENT_BASE - ENTRY, 544);
    assert_eq!(ENVIRONMENT_BASE - ENTRY, 800);
    assert_eq!(PLATFORM_BASE - ENTRY, 1824);
    let (terminator, entries) = AUXILIARY.split_last().unwrap();
    assert_eq!(*terminator, (0, 0));
    for (index, (tag, _)) in entries.iter().enumerate() {
        assert_ne!(*tag, 0);
        assert!(entries[..index].iter().all(|(prior, _)| prior != tag));
    }
    for entry in [(31, EXECUTION_NAME), (15, PLATFORM_BASE), (25, RANDOM_BASE)] {
        assert!(entries.contains(&entry));
    }
}
