//! TOPAL-BOOT-PROFILE-001 through 008 and TOPAL-BOOT-NATIVE-001.
//! Compile only the reviewed compiler source and controlled examples.
//! Never forward arbitrary stdin, a fixture path or a failed stage to LLVM.
use crate::{
    check, emit,
    tools::{Entry, Work, publish},
};
use std::io::Write;
use std::path::Path;
use std::process::{Command, Output, Stdio};

mod applications;
mod callables;
mod exits;
mod function_containers;
mod function_products;
mod generators;
mod interfaces;
mod inventory;
mod libraries;
mod lint_examples;
mod list_queries;
mod locations;
mod nested;
mod products;
mod rational;
mod reader;
mod record_boundaries;
mod recursion;
mod results;
mod roots;
mod serialization;
mod singletons;
mod standard;
mod tasks;
mod transfer;
mod traversals;
mod unicode;
mod unions;
mod units;

const SOURCE: &str = include_str!("../../compiler/compiler.t");
const HEADER: &str = "use language (version is v0.1)\n";
const PROFILE: check::Revision = check::Revision::Eight;
const PREVIOUS_COMPILER: Entry = Entry::Compiler(check::Revision::Seven);
const COMPILER: Entry = Entry::Compiler(PROFILE);

fn compiler_program() -> check::Program {
    check::for_revision(SOURCE, PROFILE).unwrap()
}

fn work() -> Work {
    let parent = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../target");
    std::fs::create_dir_all(&parent).unwrap();
    Work::reserve(&parent).unwrap()
}

fn run(exe: &Path, input: &[u8]) -> Output {
    let mut child = Command::new(exe)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    child.stdin.take().unwrap().write_all(input).unwrap();
    child.wait_with_output().unwrap()
}

#[test]
fn rejects_beyond_profile_even_if_unreachable() {
    let identity = "solve is fn (source : String) -> String\n  source\n";
    for invalid in [
        "use library std (version is v0.1)\n",
        "f is fn (a : Int) -> Int\n  a\n",
        "f is fn (a : String) -> String\n  f a\n",
        "f is fn (a : String) -> String\n  mystery\n",
        "f is fn (a : String) -> String\n  a\n    = \"\" then a\n",
        "f is fn (a : String) -> String\n  a\n    = \"\" then a\n    otherwise (a, a)\n",
        "f is fn (a : String) -> String\n  (unicode-scalar-characters a) fold a { x, y } (x, x)\n",
        "f is fn (a : String) -> String\n  a is \"text\"\n  a\n",
        "f is fn (a : String) -> String\n  \"é\"\n",
        "f is fn (a : String) -> String\n  \"unterminated\n",
        "f is fn (a : String) -> String\n  a\nf is fn (b : String) -> String\n  b\n",
        "f is fn (a : String) -> String\n  a\ng is fn (b : String) -> String\n  f (b, b)\n",
    ] {
        assert!(
            check::check(&format!("{HEADER}{invalid}{identity}")).is_err(),
            "{invalid}"
        );
    }
    for source in [
        identity.to_owned(),
        HEADER.to_owned(),
        format!("use language (version is v0.2)\n{identity}"),
        format!("{HEADER}{identity}{identity}"),
        format!("{HEADER}{identity}true\n"),
    ] {
        assert!(check::check(&source).is_err(), "{source}");
    }
}

#[test]
fn compiler_build_and_fresh_programs() {
    let work = work();
    let compiler = work.0.join("compiler");
    let module = emit::module(&compiler_program());
    publish(&module, &compiler, COMPILER).unwrap();
    let first = std::fs::read(&compiler).unwrap();
    let rebuilt = emit::module(&compiler_program());
    publish(&rebuilt, &compiler, COMPILER).unwrap();
    assert_eq!(module, rebuilt);
    assert!(
        first == std::fs::read(&compiler).unwrap(),
        "stage 1 changed on rebuild"
    );
    let application = work.0.join("application");
    for (source, expected) in [
        (include_str!("../tests/fixtures/order.t"), "false\n"),
        (include_str!("../tests/fixtures/xor.t"), "true\n"),
        ("use language (version is v0.1)\nnot true", "false\n"),
        ("use language (version is v0.1)\ntrue and true\n", "true\n"),
        ("use language (version is v0.2)\nfalse\n", "false\n"),
    ] {
        let translated = run(&compiler, source.as_bytes());
        assert!(translated.status.success(), "{translated:?}");
        let ir = String::from_utf8(translated.stdout).unwrap();
        assert!(ir.starts_with(emit::TARGET));
        assert!(ir.contains("define i1 @answer()"));
        let repeated = run(&compiler, source.as_bytes());
        assert!(repeated.status.success());
        assert_eq!(repeated.stdout, ir.as_bytes());
        publish(&ir, &application, Entry::Closed).unwrap();
        let value = run(&application, b"");
        assert!(value.status.success());
        assert_eq!(value.stdout, expected.as_bytes());
    }

    for invalid in [
        "",
        "true",
        "use language (version is v0.3)\nfalse\n",
        "use language (version is v0.1)\n",
        "use language (version is v0.1)\ntrue and\n",
        "use language (version is v0.1)\nfalse or 1\n",
        "use language (version is v0.1)\nfalse false\n",
        "use language (version is v0.1)\nnot not true\n",
        "use language (version is v0.1)\ntrue\nfalse\n",
        "use language (version is v0.1)\ntrüe\n",
        "use language (version is v0.1)\nsolve is fn (x : String) -> String\n  solve x\n",
    ] {
        let result = run(&compiler, invalid.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{invalid}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-BOOT-COMP-001. A pair returned by a function and the result
// of a repeated nested fold must remain independent of local scratch.
#[test]
fn private_fold_pairs_have_distinct_lifetimes() {
    let source = r#"use language (version is v0.1)
step is fn ((a : String, b : String), x : String) -> (String, String)
  (b, a concat x)
both is fn ((a : String, b : String)) -> String
  a concat ":" concat b
keep is fn (source : String) -> (String, String)
  (unicode-scalar-characters source) fold ("a", "b") { saved, ch } saved step ("" concat ch)
solve is fn (source : String) -> String
  initial is keep source
  direct is (unicode-scalar-characters source) fold initial { state, x } state step ("" concat x)
  entries is (Empty String) prepend "2" prepend "1"
  listed is entries fold initial { previous, item } previous step item
  nested is entries fold initial { last, text } (unicode-scalar-characters text) fold last { pair, letter } pair step ("" concat letter)
  (both initial) concat "/" concat (both direct) concat "/" concat (both listed) concat "/" concat (both nested)
"#;
    let module = emit::module(&check::for_revision(source, PROFILE).unwrap());
    // A caller-owned result for keep and two independent fold destinations.
    let (helpers, caller) = module.split_once("define internal ptr @f3(").unwrap();
    assert!(!helpers.contains("alloca [2 x ptr]"));
    assert_eq!(caller.matches("alloca [2 x ptr]").count(), 3);
    let work = work();
    let compiler = work.0.join("compiler");
    publish(&module, &compiler, COMPILER).unwrap();
    for (input, expected) in [
        ("", "a:b/a:b/a1:b2/a1:b2"),
        ("x", "b:ax/ax:bx/b1:ax2/b1:ax2"),
    ] {
        let output = run(&compiler, input.as_bytes());
        assert!(output.status.success());
        assert_eq!(output.stdout, expected.as_bytes());
    }
}

// TOPAL-STRING-CONCAT-001, TOPAL-BOOT-PROFILE-003. Each outcome alone
// would retain over 128 MiB if comparisons leaked both flattened values.
#[test]
fn comparison_space_is_reusable_in_both_runtimes() {
    let work = work();
    let application = work.0.join("application");
    let compiler = work.0.join("compiler");
    let source = include_str!("../tests/fixtures/comparison-space.t");
    let check_output = |module: &str| {
        publish(module, &application, PREVIOUS_COMPILER).unwrap();
        let output = run(&application, &vec![b'x'; 1_048_575]);
        assert!(output.status.success(), "{}", output.status);
        assert_eq!(output.stdout, "yn".repeat(65).as_bytes());
    };
    let program = check::for_revision(source, PROFILE).unwrap();
    check_output(&emit::module(&program));
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    check_output(&translate(&compiler, source));
}

// TOPAL-STRING-CONCAT-001 and TOPAL-BOOT-PROFILE-005. Copying
// the 33-byte labels into 48-byte allocations on even three passes
// requires 144 MiB. Six passes require reuse of linked nodes too.
#[test]
fn repeated_labels_share_their_prefix_in_both_runtimes() {
    let work = work();
    let compiler = work.0.join("compiler");
    let application = work.0.join("application");
    let source = include_str!("../tests/fixtures/join-space.t");
    let bootstrap = emit::module(&check::for_revision(source, PROFILE).unwrap());
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let native = translate(&compiler, source);
    let mut input = vec![b'x'; 1 << 20];
    *input.last_mut().unwrap() = b'Z';
    for module in [&bootstrap, &native] {
        publish(module, &application, PREVIOUS_COMPILER).unwrap();
        for (text, last) in [(input.as_slice(), "Z"), ("x🦊".as_bytes(), "🦊")] {
            let output = run(&application, text);
            assert!(output.status.success(), "{}", output.status);
            let expected = format!("0123456789abcdef0123456789abcdef{last}").repeat(6);
            assert_eq!(output.stdout, expected.as_bytes());
        }
    }
}

// TOPAL-LIST-PREPEND-001, TOPAL-BOOT-PROFILE-007. Nine full
// traversals require 144 MiB if immutable entries cannot be reused.
#[test]
fn repeated_entries_share_only_initialized_cells() {
    let work = work();
    let compiler = work.0.join("compiler");
    let application = work.0.join("application");
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let source = include_str!("../tests/fixtures/entry-space.t");
    let ir = translate(&compiler, source);
    // The two immutable-cell tables precede linked and short Strings.
    // Ensure the List and product wrappers still use distinct regions.
    for (wrapper, offset) in [("cons", 0), ("p", 65536)] {
        let (_, definition) = ir
            .split_once(&format!(
                "define internal ptr @{wrapper}(ptr %x, ptr %y) {{"
            ))
            .unwrap();
        let (body, _) = definition.split_once("\n}").unwrap();
        assert!(body.contains(&format!(
            "call ptr @immutable.cell(ptr %x, ptr %y, i64 {offset})"
        )));
    }
    assert!(ir.contains("@used = internal global i64 524288, align 8"));
    assert!(!ir.contains("call ptr @cons(ptr null,"));
    let bootstrap = emit::module(&check::for_revision(source, PROFILE).unwrap());
    assert!(bootstrap.contains("call ptr @cons("));
    assert!(bootstrap.contains("getelementptr i8, ptr @arena, i64 393216"));
    assert!(bootstrap.contains("@used = internal global i64 458752, align 8"));
    let mut input = vec![b'x'; 1 << 20];
    *input.last_mut().unwrap() = b'Z';
    for module in [&bootstrap, &ir] {
        publish(module, &application, PREVIOUS_COMPILER).unwrap();
        for (text, last) in [
            (input.as_slice(), "Z"),
            ("xyx🦊".as_bytes(), "🦊"),
            (b"", "-"),
        ] {
            let output = run(&application, text);
            assert!(output.status.success(), "{}", output.status);
            assert_eq!(output.stdout, last.repeat(9).as_bytes());
        }
    }
}

// TOPAL-STRING-CONCAT-001. Ab and BA have the same base-33 index.
// Replacing a slot cannot change an earlier binding. Six passes
// allocating a fresh aligned 24-byte value per byte exceed 128 MiB.
fn check_short_joins(compiler: &Path, application: &Path) {
    let source = include_str!("../tests/fixtures/short-joins.t");
    let bootstrap = emit::module(&check::for_revision(source, PROFILE).unwrap());
    // Both occurrences of "A" must use one String descriptor. Check
    // that the linked String table follows the complete short table.
    assert_eq!(bootstrap.matches(r#"c"\41""#).count(), 1);
    assert!(bootstrap.contains("%index = and i64 %updated, 32767"));
    assert!(bootstrap.contains("getelementptr i8, ptr @arena, i64 262144"));
    let native = translate(compiler, source);
    let mut input = vec![b'x'; 1 << 20];
    *input.last_mut().unwrap() = b'Z';
    for module in [&bootstrap, &native] {
        publish(module, application, PREVIOUS_COMPILER).unwrap();
        for (text, last) in [(input.as_slice(), "Z"), ("x🦊".as_bytes(), "🦊")] {
            let output = run(application, text);
            assert!(output.status.success(), "{}", output.status);
            let labels = format!("0123456789ab{last}").repeat(6);
            assert_eq!(output.stdout, format!("AbBAAb{labels}").as_bytes());
        }
    }
}

// TOPAL-BOOT-PROFILE-003. Nine traversals of a full ASCII input
// would require 144 MiB if each scalar occupied another aligned cell.
#[test]
fn repeated_ascii_traversal_fits_both_private_arenas() {
    let work = work();
    let compiler = work.0.join("compiler");
    let application = work.0.join("application");
    let source = include_str!("../tests/fixtures/scalar-space.t");
    let bootstrap = emit::module(&check::for_revision(source, PROFILE).unwrap());
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let native = translate(&compiler, source);
    let mut input = vec![b'x'; 1 << 20];
    *input.last_mut().unwrap() = b'Z';
    for module in [&bootstrap, &native] {
        publish(module, &application, PREVIOUS_COMPILER).unwrap();
        let output = run(&application, &input);
        assert!(output.status.success(), "{}", output.status);
        assert_eq!(output.stdout, b"ZZZZZZZZZ");
        let mixed = run(&application, "xyx🦊".as_bytes());
        assert!(mixed.status.success());
        assert_eq!(mixed.stdout, "🦊".repeat(9).as_bytes());
    }
}

#[test]
fn compiled_transform_consumes_fresh_data() {
    let work = work();
    let compiler = work.0.join("compiler");
    let module = emit::module(&compiler_program());
    publish(&module, &compiler, COMPILER).unwrap();
    let application = work.0.join("application");
    let example = include_str!("../tests/fixtures/transform.t");
    let translation = run(&compiler, example.as_bytes());
    assert!(translation.status.success(), "{translation:?}");
    let ir = String::from_utf8(translation.stdout).unwrap();
    assert!(ir.starts_with(emit::TARGET));
    assert_eq!(ir.matches(", ptr %x.source)").count(), 2);
    publish(&ir, &application, Entry::Transform).unwrap();
    for data in ["", "Topal", "source concat \"a\"\n", "a\\b"] {
        let value = run(&application, data.as_bytes());
        assert!(value.status.success());
        assert_eq!(value.stdout, format!("[{data}] {data}\\").as_bytes());
    }
    let full = run(&application, &vec![b'a'; 524_286]);
    assert!(full.status.success());
    assert_eq!(full.stdout.len(), 1_048_576);
    let overflow = run(&application, &vec![b'a'; 524_287]);
    assert_eq!(overflow.status.code(), Some(71));
    assert!(overflow.stdout.is_empty());
    let signature = format!("{HEADER}solve is fn (source : String) -> String\n  ");
    for body in [
        "unknown",
        "source concat",
        "source source",
        "\"open",
        "\"x\"junk",
        "source\n  source",
        "\"a\0b\"",
    ] {
        let result = run(&compiler, format!("{signature}{body}").as_bytes());
        assert_eq!(result.status.code(), Some(65), "{body}");
        assert!(result.stdout.is_empty());
    }
    let identity = run(&compiler, format!("{signature}source").as_bytes());
    assert!(identity.status.success());
    publish(
        &String::from_utf8(identity.stdout).unwrap(),
        &application,
        Entry::Transform,
    )
    .unwrap();
    for data in ["", "example"] {
        let value = run(&application, data.as_bytes());
        assert!(value.status.success());
        assert_eq!(value.stdout, data.as_bytes());
    }
}

fn translate(compiler: &Path, source: &str) -> String {
    let result = run(compiler, source.as_bytes());
    assert!(
        result.status.success(),
        "translation exited with {} for {:.300}: {}",
        result.status,
        source,
        String::from_utf8_lossy(&result.stderr)
    );
    let ir = String::from_utf8(result.stdout).unwrap();
    assert!(ir.starts_with(emit::TARGET));
    ir
}

#[test]
fn rebuild_the_compiler_to_a_fixed_point() {
    let work = work();
    let compiler = work.0.join("compiler");
    let application = work.0.join("application");
    assert!(check::for_revision(SOURCE, check::Revision::Two).is_err());
    assert!(check::for_revision(SOURCE, check::Revision::Five).is_err());
    let program = compiler_program();
    let first = emit::module(&program);
    publish(&first, &compiler, COMPILER).unwrap();
    let second = translate(&compiler, SOURCE);
    // TOPAL-BOOT-PROFILE-005. Word and literal characters update only
    // pending text. Keep the control stack by identity and return both
    // fields directly without allocating even the final product cell.
    let lexer = second
        .split_once("define internal fastcc {ptr,ptr} @f.lex-step(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    let updates = lexer
        .split("call ptr @join(ptr %x.pending, ptr %x.symbol)")
        .skip(1);
    let mut shared = 0;
    for update in updates {
        let arm = update.split_once("ret {ptr,ptr}").unwrap().0;
        if arm.contains("ptr %x.frame, 1") {
            assert!(!arm.contains("@p("));
            assert!(!arm.contains("@cons("));
            shared += 1;
        }
    }
    assert_eq!(shared, 2);
    // A comment preserves the pending text and control stack as well.
    assert!(lexer.contains("insertvalue {ptr,ptr} poison, ptr %x.pending, 0"));
    assert_eq!(lexer.matches("ptr %x.frame, 1").count(), 3);
    // Both ordinary-token arms allocate just the new output list node
    // and its final product cell. Keep the four-field prefix by identity.
    for pass in ["layout-step", "intern-step"] {
        let arm = second
            .split_once(&format!("define internal ptr @f.{pass}("))
            .unwrap()
            .1
            .split_once("ret ptr")
            .unwrap()
            .0;
        assert!(arm.contains("@cons(ptr %x.x, ptr %x.out)"), "{pass}");
        assert!(arm.contains("@p(ptr %p,"), "{pass}");
        assert_eq!(arm.matches("call ptr @cons(").count(), 1, "{pass}");
        assert_eq!(arm.matches("call ptr @p(").count(), 1, "{pass}");
    }
    // Prevent LLVM from inferring a stage-dependent source name from
    // the temporary IR path and retaining it in the ELF file table.
    assert!(
        second
            .lines()
            .any(|line| line == r#"source_filename = "stdin.t""#)
    );
    check_programs(&compiler, &application);
    // A tagged String may itself contain a complete library. Count
    // declarations from the independent parse, never matches in data.
    let names = program.functions.iter().map(|f| f.name.as_str());
    let emitted = second
        .lines()
        .filter_map(|line| {
            line.strip_prefix("define internal ptr @f.")
                .or_else(|| line.strip_prefix("define internal fastcc ptr @f."))
                .or_else(|| line.strip_prefix("define internal fastcc {ptr,ptr} @f."))
        })
        .map(|line| line.split_once('(').unwrap().0);
    assert!(names.eq(emitted), "function identities or order changed");
    assert_eq!(
        second
            .lines()
            .filter_map(|line| line.split_once(" = "))
            .filter(|(name, rhs)| name.starts_with('@')
                && rhs.starts_with("private constant {i64, [0 x i8]}"))
            .count(),
        1,
        "all empty literals and matchers should share one constant"
    );
    crate::tools::self_host(&first, SOURCE, &compiler, COMPILER).unwrap();
    assert!(
        second == translate(&compiler, SOURCE),
        "published compiler did not reproduce the module"
    );
    inventory::start_rebuilt();
    check_programs(&compiler, &application);
    recursion::check(&compiler, &application);
    rational::check(&compiler, &application);
    results::check(&compiler, &application);
    generators::check(&compiler, &application);
    inventory::check_rebuilt();
    let ir = translate(&compiler, include_str!("../tests/fixtures/transform.t"));
    publish(&ir, &application, Entry::Transform).unwrap();
    let value = run(&application, b"fresh");
    assert!(value.status.success());
    assert_eq!(value.stdout, b"[fresh] fresh\\");
}

// TOPAL-BOOT-COMP-001. A pair of wide packages per iteration used
// to require 144 MiB for argument arrays alone on a 1 MiB input.
#[test]
fn unpacked_bootstrap_operands_keep_list_nodes_and_evaluate_once() {
    let work = work();
    let compiler = work.0.join("compiler");
    let source = r#"use language (version is v0.1)
last is fn ((a : String, b : String, c : String, d : String, e : String, f : String, g : String, h : String, i : String)) -> String
  i
step is fn (prior : String, x : String) -> String
  y is last (prior, "", "", "", "", "", "", "", x)
  last ("", "", "", "", "", "", "", "", y)
solve is fn (source : String) -> String
  (unicode-scalar-characters source) fold "" { state, ch } state step ("" concat ch)
"#;
    let ir = emit::module(&check::for_revision(source, PROFILE).unwrap());
    let step = ir
        .split_once("define internal ptr @f1(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    assert_eq!(step.matches("call ptr @f0(").count(), 2);
    assert!(!step.contains("@reserve("));
    publish(&ir, &compiler, PREVIOUS_COMPILER).unwrap();
    let mut bytes = vec![b'a'; 1 << 20];
    *bytes.last_mut().unwrap() = b'z';
    let result = run(&compiler, &bytes);
    assert!(result.status.success());
    assert_eq!(result.stdout, b"z");

    // The self-hosted builder passes the two products as immutable
    // cells. Sixteen fresh cells per scalar would need 256 MiB.
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let application = work.0.join("application");
    let native = translate(&compiler, source);
    let step = native
        .split_once("@f.step(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    assert_eq!(step.matches("call ptr @p(").count(), 16);
    publish(&native, &application, PREVIOUS_COMPILER).unwrap();
    let result = run(&application, &bytes);
    assert!(result.status.success(), "{}", result.status);
    assert_eq!(result.stdout, b"z");

    let source = r#"use language (version is v0.1)
values is fn (x : String) -> (String, List String)
  (x, (Empty String) prepend "!")
join is fn ((prefix : String, items : List String), suffix : String) -> String
  items
    Empty then prefix
    Entry (head, rest) then prefix concat head concat suffix
solve is fn (source : String) -> String
  before is (values source) join "?"
  (before, (Empty String) prepend "x") join "y"
"#;
    let ir = emit::module(&check::for_revision(source, PROFILE).unwrap());
    assert_eq!(ir.matches("call ptr @f0(").count(), 1);
    publish(&ir, &compiler, PREVIOUS_COMPILER).unwrap();
    let result = run(&compiler, b"a");
    assert!(result.status.success());
    assert_eq!(result.stdout, b"a!?xy");
}

// TOPAL-BOOT-COMP-001. Nine full traversals creating two-field
// states would reserve 144 MiB. Check the original and the earlier
// result after a second fold, including empty and List folds.
#[test]
fn product_steps_keep_the_initial_and_last_values() {
    let source = r#"use language (version is v0.1)
swap is fn ((a : String, b : String)) -> (String, String)
  (b, a)
turn is fn (pair : (String, String), x : String) -> (String, String)
  x
    = "!" then pair
    otherwise swap pair
walk is fn (pair : (String, String), text : String) -> (String, String)
  (unicode-scalar-characters text) fold pair { prior, ch } prior turn ("" concat ch)
join is fn ((a : String, b : String)) -> String
  a concat b
solve is fn (text : String) -> String
  initial is ("a", "b")
  first is initial walk text
  second is first walk text
  third is second walk text
  fourth is third walk text
  fifth is fourth walk text
  sixth is fifth walk text
  seventh is sixth walk text
  eighth is seventh walk text
  last is eighth walk text
  entries is (Empty String) prepend "x" prepend "!" prepend "y" prepend "z"
  listed is entries fold last { state, x } state turn x
  (join initial) concat (join first) concat (join second) concat (join last) concat (join listed)
"#;
    let work = work();
    let compiler = work.0.join("compiler");
    let ir = emit::module(&check::for_revision(source, PROFILE).unwrap());
    publish(&ir, &compiler, PREVIOUS_COMPILER).unwrap();
    for (input, expected) in [
        ("", "ababababba"),
        ("a!b!", "ababababba"),
        ("abc", "abbaabbaab"),
    ] {
        let result = run(&compiler, input.as_bytes());
        assert!(result.status.success());
        assert_eq!(result.stdout, expected.as_bytes());
    }
    let mut input = vec![b'x'; 1 << 20];
    input[1] = b'!';
    let result = run(&compiler, &input);
    assert!(result.status.success());
    assert_eq!(result.stdout, b"abbaabbaab");
}

// TOPAL-COMPILER-TUPLE-PARAMETER-001. Reusing an immutable operand
// must preserve field order, evaluation and private function boundaries.
fn check_product_reuse(compiler: &Path, application: &Path) {
    let source = "use language (version is v0.1)
next is fn (x : Int) -> Int
  x + 1
unchanged is fn ((x : Int, y : Int, z : Int)) -> (Int, Int, Int)
  (x, y, z)
change is fn ((x : Int, y : Int, z : Int)) -> (Int, Int, Int)
  (x, y, (next z))
change (unchanged (10, 20, 41))";
    let ir = translate(compiler, source);
    let definition = |name| ir.split_once(name).unwrap().1.split_once("\n}").unwrap().0;
    let same = definition("define internal ptr @f.unchanged(");
    assert!(same.contains("%p=load ptr,ptr %arg\n"));
    assert!(same.contains("%x.x=load ptr,ptr %p\n"));
    assert!(!same.contains("call ptr @left("));
    assert!(!same.contains("getelementptr"));
    assert!(same.contains("ret ptr %arg\n") || same.ends_with("ret ptr %arg"));
    assert!(!same.contains("call ptr @cons("));
    assert!(!same.contains("call ptr @p("));
    let change = definition("define internal ptr @f.change(");
    assert_eq!(change.matches("call ptr @f.next(").count(), 1);
    assert_eq!(change.matches("call ptr @p(ptr %p,").count(), 1);
    check_closed(compiler, application, source, "(10, 20, 42)\n");
    check_closed(
        compiler,
        application,
        "use language (version is v0.1)
swap is fn ((x : Int, y : Int)) -> (Int, Int)
  pair is { x, y } (x, y)
  pair (y, x)
swap (20, 22)",
        "(22, 20)\n",
    );
}

// TOPAL-COMPILER-TUPLE-RESULT-001, TOPAL-COMPILER-TUPLE-PARAMETER-001
// and TOPAL-COMPILER-TUPLE-EQUALITY-001. Both calls must complete before
// the first comparison. The pair itself requires no runtime allocation.
fn check_pair_equality(compiler: &Path, application: &Path) {
    let source = include_str!("../tests/fixtures/pair-equality.t");
    let ir = translate(compiler, source);
    let definition = |name| ir.split_once(name).unwrap().1.split_once("\n}").unwrap().0;
    let make = definition("define internal fastcc {ptr,ptr} @f.make(");
    assert_eq!(make.matches("insertvalue {ptr,ptr}").count(), 2);
    assert!(!make.contains("@cons("));
    assert!(!make.contains("@p("));
    let same = definition("define internal fastcc ptr @f.same-fields({ptr,ptr} %arg)");
    assert!(same.contains("extractvalue {ptr,ptr} %arg, 0"));
    assert!(same.contains("extractvalue {ptr,ptr} %arg, 1"));
    let check = definition("define internal ptr @f.check(");
    let (before, after) = check.split_once("extractvalue").unwrap();
    assert_eq!(before.matches("call fastcc {ptr,ptr} @f.make(").count(), 2);
    assert_eq!(after.matches("call i1 @equal(").count(), 2);
    assert!(!check.contains("@cons("));
    assert!(!check.contains("@p("));
    check_closed(
        compiler,
        application,
        source,
        "(true, true, true, false, true, true, false, false)\n",
    );
    for bad in [
        "(1, 2) = (1, true)",
        "(1, 2) != (1, 2, 3)",
        "(Some 1, 2) = (None String, 2)",
        "operation : Function is +\n(operation, 0) = (operation, 0)",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-FUNCTION-LOCAL-SCOPE-001 and TOPAL-COLLECTION-FOLD-001.
// Matchers, folds and individual decision arms must all see the same
// initializer operand. Passing data to another frame still needs a name.
fn check_binding_reuse(compiler: &Path, application: &Path) {
    let source = include_str!("../tests/fixtures/binding-reuse.t");
    let ir = translate(compiler, source);
    let describe = ir
        .split_once("@f.describe(")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    assert_eq!(describe.matches("call ptr @f.label(").count(), 1);
    for alias in ["%x.key", "%x.alias", "%x.words", "%x.result"] {
        assert!(!describe.contains(alias), "{alias}");
    }
    check_closed(
        compiler,
        application,
        source,
        "(\"Topal!\", \"none!\", \"firstnone!\")\n",
    );
    let capturing = r#"use language (version is v0.1)
suffix is fn (item : String) -> String
  ending is item concat "!"
  add is { prefix } prefix concat ending
  add "first"
suffix "last""#;
    check_closed(compiler, application, capturing, "\"firstlast!\"\n");
    for bad in [
        "f is fn (n : String) -> String\n  x is n\n  x is n\n  x\n1",
        "f is fn (n : String) -> String\n  x is n\n  x\nx",
        "f is fn (n : String) -> String\n  x is x\n  x\n1",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// Exercise the same source through the original and rebuilt translators.
// TOPAL-COLLECTION-FOLD-001, TOPAL-STRING-CONCAT-001, TOPAL-SYN-STRING-001.
fn check_programs(compiler: &Path, application: &Path) {
    check_short_joins(compiler, application);
    reader::check_diagnostics(compiler);
    reader::check_controls(compiler, application);
    check_binding_reuse(compiler, application);
    products::check(compiler, application);
    record_boundaries::check(compiler, application);
    units::check(compiler, application);
    lint_examples::check(compiler, application);
    transfer::check(compiler, application);
    libraries::check(compiler, application);
    standard::check(compiler, application);
    applications::check(compiler, application);
    function_products::check(compiler, application);
    function_containers::check(compiler, application);
    check_pair_equality(compiler, application);
    unions::check(compiler, application);
    unicode::check(compiler, application);
    roots::check(compiler, application);
    check_product_reuse(compiler, application);
    callables::check(compiler, application);
    locations::check(compiler, application);
    serialization::check(compiler, application);
    nested::check(compiler, application);
    interfaces::check(compiler, application);
    traversals::check(compiler, application);
    list_queries::check(compiler, application);
    tasks::check(compiler, application);
    singletons::check(compiler, application);
    check_blocks(compiler, application);
    check_literal_sharing(compiler, application);
    exits::check(compiler, application);
    check_completed(compiler, application);
    reader::compare(compiler, application);
    check_lists(compiler, application);
    check_optionals(compiler, application);
    check_revisions(compiler, application);
    check_booleans(compiler, application);
    check_integers(compiler, application);
    check_arithmetic(compiler, application);
    check_examples(compiler, application);
    check_forward_calls(compiler, application);
    check_overloads(compiler, application);
    check_static_calls(compiler, application);
    check_returns(compiler, application);
    check_enums(compiler, application);
    check_classified_bindings(compiler, application);
    check_direct_recursion(compiler, application);
    check_string_size(compiler, application);
    check_utf8(compiler, application);
    let names = include_str!("../tests/fixtures/names.t");
    let fold = include_str!("../tests/fixtures/fold.t");
    let captures = include_str!("../tests/fixtures/captures.t");
    for (source, cases) in [
        (names, [("a", "names:found"), ("c", "names:missing")]),
        (fold, [("", ":"), ("axb", "axb:a!b")]),
        (
            captures,
            [("", "\"#{\n}:"), ("ab", "\"#{\n}:\"#{\n}a\"#{\n}bab")],
        ),
    ] {
        check::check(source).unwrap();
        let ir = translate(compiler, source);
        publish(&ir, application, Entry::Transform).unwrap();
        for (input, expected) in cases {
            let value = run(application, input.as_bytes());
            assert!(value.status.success());
            assert_eq!(value.stdout, expected.as_bytes());
        }
    }

    for invalid in [
        fold.replace("= \"x\" then", "= \"x\" then text\n    = q\"x\"q then"),
        names.replace("= needle then", "= needle then previous\n    = needle then"),
        names.replace("needle, prior, word", "words, prior, word"),
        names.replace("prior, word }", "prior, prior }"),
        names.replace("prior, word }", "needle, word }"),
        names.replace("choose (needle, prior, word)", "words"),
        names.replace("Empty then \"none\"", "Empty then remaining"),
        names.replace("describe (source, names)", "lookup/arg"),
        fold.replace("(\"\" concat character)", "character"),
        fold.replace("concat mapped", "concat character"),
        captures.replace("fold \"\"", "fold"),
        captures.replace("acc, item", "acc item"),
        captures.replace("concat prefix", "concat unknown"),
    ] {
        let result = run(compiler, invalid.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{invalid}");
        assert!(result.stdout.is_empty());
    }
}

// TOPAL-SYN-CONTEXT-001 and TOPAL-EVIDENCE-NAME-001. Accept the common
// subset without silently dropping an obligation or a feature selection.
fn check_revisions(compiler: &Path, application: &Path) {
    let example = include_str!("../../../examples/language/forward-function-declarations.t");
    for version in ["v0.1", "v0.2"] {
        let short = example.replace("v0.1", version);
        let full = format!("{version}.0-0");
        let ir = translate(compiler, &short);
        assert!(ir.contains(&format!("; Topal {full}, Unicode 17.0.0")));
        for spelling in [full, format!("{version}.0")] {
            let expanded = translate(compiler, &example.replace("v0.1", &spelling));
            assert!(
                ir == expanded,
                "module changed for equivalent revision {spelling}"
            );
        }
        check_closed(compiler, application, &short, "\"[Topal]\"\n");
    }
    let context = HEADER.replace("v0.1", "v0.2");
    let name = "State is Enum (RetrySafe, Other)\nRetrySafe";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{name}"),
        "RetrySafe\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{context}atomic is 40\nlock is 2\natomic + lock"),
        "42\n",
    );
    for bad in [
        format!("{context}{name}"),
        format!("{context}Progress is Enum (One, Two)\nOne"),
        format!("{context}f is fn (x : Int) requires (x > 0) -> Int\n  x\nf 1"),
        format!("{context}f is fn (x : Int) -> Int : Effects ()\n  x\nf 1"),
        format!("{}1", HEADER.replace("v0.1", "v0.2.0-1")),
        format!("{}1", HEADER.replace("v0.1", "v0.2, features is (debug)")),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-STRING-EMPTY-PREDICATE-001 and TOPAL-STRING-UTF8-BYTE-COUNT-001.
fn check_string_size(compiler: &Path, application: &Path) {
    let prefix = format!("{HEADER}length is fn (value : String) -> Int\n  value byte-count Utf8\n");
    let source = format!(
        "{prefix}left is \"{}\"\ntext is left concat \"ab\"\n(length \"\", length left, length text, empty? \"\", empty? text, (length text) + 1)",
        "x".repeat(98)
    );
    check_closed(
        compiler,
        application,
        &source,
        "(0, 98, 100, true, false, 101)\n",
    );
    for bad in [
        "empty? 0",
        "empty?",
        "true byte-count Utf8",
        "\"a\" byte-count",
        "\"a\" byte-count Utf16",
        "byte-count Utf8",
        "\"a\" byte-count \"Utf8\"",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-SYN-SOURCE-001, TOPAL-STRING-CONCAT-001 and
// TOPAL-COMPILER-STRING-UTF8-BYTE-COUNT-001.
fn check_utf8(compiler: &Path, application: &Path) {
    reject_encoding(compiler);
    check_closed(
        compiler,
        application,
        include_str!("../../../examples/language/string-utf8-byte-count.t"),
        "(5, 2, 11)\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../examples/language/string-construction.t"),
        "(\"\", true, false, true, \"e\u{301}\", text\"say \"hello\"!\"text, text__\"value \"text and \"text_ marker!\"text__, \"ab\", \"adjacent literals\")\n",
    );
    let text =
        format!("{HEADER}# 日本語\ns is \"é\n🦊\"\n(s, s byte-count Utf8, \"é\" = \"e\u{301}\")");
    let crlf = format!("\u{feff}{}", text.replace('\n', "\r\n"));
    let ir = translate(compiler, &text);
    assert!(
        ir == translate(compiler, &crlf),
        "source normalization changed LLVM"
    );
    check_closed(compiler, application, &crlf, "(\"é\n🦊\", 7, false)\n");
    // Frozen Unicode scalar traversal differs from both byte traversal
    // and grapheme segmentation. Exercise the generated loop on fresh data.
    let source = include_str!("../tests/fixtures/scalar-width.t");
    let ir = translate(compiler, source);
    publish(&ir, application, COMPILER).unwrap();
    let output = run(application, "aé月🦊e\u{301}".as_bytes());
    assert!(output.status.success());
    assert_eq!(output.stdout, "1a2é3月4🦊1e2\u{301}".as_bytes());
    for bad in [
        "\u{feff}\u{feff}",
        "e\u{301}\"x\"e\u{301}",
        "e\u{301} is 1\ne\u{301}",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-EXEC-COMPLETED-001 and TOPAL-COMPILER-COMPLETED-001.
// The call remains an ordering dependency even when display needs
// only the singleton spelling. Check the carrier before LLVM lowering.
fn check_completed(compiler: &Path, application: &Path) {
    let example = include_str!("../../../examples/language/completed-evidence.t");
    let ir = translate(compiler, example);
    assert!(ir.contains("define internal i8 @f.finish-work("));
    assert_eq!(ir.matches("call i8 @f.finish-work(").count(), 1);
    assert!(ir.contains("ret i8 0\n"));
    check_closed(compiler, application, example, "Completed\n");

    let calls = "use language (version is v0.1)
finish-work is fn () -> Completed
  Completed
carry is fn (done : Completed) -> Completed
  return done
choose is fn (flag : Boolean, done : Completed) -> Completed
  flag
    true then done
    false then Completed
observe is fn (done : Completed, flag : Boolean) -> Boolean
  done = Completed
a : Completed is finish-work ()
b is carry a
((true choose b) = a, b observe false, Completed != a)";
    check_closed(compiler, application, calls, "(true, true, false)\n");
    let fold = format!("{HEADER}xs is one 1\nxs fold Completed {{ done, x }} done");
    check_closed(compiler, application, &fold, "Completed\n");
    let discard = format!(
        "{HEADER}f is fn (_ : Completed, _ : Completed) -> Completed\n  Completed\nCompleted f Completed"
    );
    check_closed(compiler, application, &discard, "Completed\n");
    for bad in [
        example.replace("  Completed\n", "  ()\n"),
        example.replace("-> Completed", "-> Unit"),
        calls.replace("a : Completed", "a : Unit"),
        calls.replace("carry a", "carry ()"),
        calls.replace("true choose b", "true choose ()"),
        calls.replace("Completed != a", "Completed != ()"),
        fold.replace("} done", "} ()"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-TYPE-LIST-CONSTRUCT-001, TOPAL-LIST-PREPEND-001,
// TOPAL-COLLECTION-FOLD-001, TOPAL-LIST-ENTRY-COUNT-001,
// TOPAL-LIST-EMPTY-PREDICATE-001 and TOPAL-DECISION-LIST-001.
fn check_lists(compiler: &Path, application: &Path) {
    check_list_operations(compiler, application);
    let lists = include_str!("../tests/fixtures/typed-lists.t");
    check_closed(
        compiler,
        application,
        lists,
        "(21, 0, 1, 2, true, false, false, 2, false)\n",
    );
    let actions =
        include_str!("../../../examples/language/function-return-list-decision-actions.t");
    check_closed(compiler, application, actions, "(43, 40)\n");
    let fallback = actions.replace("Empty then", "otherwise");
    check_closed(compiler, application, &fallback, "(43, 40)\n");
    let unit = format!(
        "{HEADER}singleton is fn (x : Unit) -> List Unit\n  Entry (x, Empty)\nentry-count (singleton ())"
    );
    check_closed(compiler, application, &unit, "1\n");
    for bad in [
        actions.replace("Entry (9, Empty)", "Entry (false, Empty)"),
        actions.replace("Entry (9, Empty)", "9"),
        actions.replace("Entry (9, Empty)", "Entry (9, Empty, Empty)"),
        actions.replace("Entry (9, Empty)", "Entry (9)"),
        actions.replace("return 40", "return first"),
        actions.replace("return 40", "return entry-count rest"),
        actions.replace("Entry (first, rest)", "Entry (first, first)"),
        actions.replace("Empty then", "Entry (x, xs) then"),
        lists.replace("empty prepend 9", "empty prepend false"),
        lists.replace("select flags", "select items"),
        lists.replace("total + n", "total + false"),
        lists.replace("sum more", "entry-count 1"),
        lists.replace("sum more", "empty? true"),
        format!("{HEADER}x is Entry (1, Empty)\nentry-count x"),
        format!("{HEADER}x is Empty\nentry-count x"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-TYPE-LIST-EQUALITY-001, TOPAL-LIST-FIRST-001, TOPAL-LIST-ONE-001,
// TOPAL-LIST-APPEND-001, TOPAL-LIST-CONCAT-001 and TOPAL-LIST-REVERSE-001.
fn check_list_operations(compiler: &Path, application: &Path) {
    let source = include_str!("../tests/fixtures/list-values.t");
    check_closed(
        compiler,
        application,
        source,
        "(Entry ( 7, Entry ( 12, Empty ) ), true, true, Entry ( \"a\", Entry ( \"Topal\", Empty ) ), Entry ( false, Empty ), Entry ( (), Empty ), Empty, Some 7, None, true, true, Entry ( 12, Entry ( 7, Empty ) ), Some false, Entry ( true, Empty ), Some (), true, true)\n",
    );
    for (expression, expected) in [
        ("one \"🦊\"", "Entry ( \"🦊\", Empty )\n"),
        ("empty List Boolean", "Empty\n"),
        (
            "(one 99999999999999999999) append 1",
            "Entry ( 99999999999999999999, Entry ( 1, Empty ) )\n",
        ),
        (
            "a is one 1\nb is a append 2\n(a = b, b = a, b = (b reverse), a = (one 1), a concat b)",
            "(false, false, false, true, Entry ( 1, Entry ( 1, Entry ( 2, Empty ) ) ))\n",
        ),
        ("(first (one false)) = (Some false)", "true\n"),
    ] {
        check_closed(
            compiler,
            application,
            &format!("{HEADER}{expression}"),
            expected,
        );
    }
    for bad in [
        "first false",
        "one (one 1)",
        "(one 42) append true",
        "(one 42) concat 42",
        "(one 42) concat (one true)",
        "(one false) = (one 0)",
        "(one false) = (Some false)",
        "(empty List Boolean) = (empty List Unit)",
        "true reverse",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-TYPE-OPTIONAL-CONSTRUCT-001, TOPAL-TYPE-OPTIONAL-CONTEXT-001,
// TOPAL-TYPE-OPTIONAL-BOUNDARY-001, TOPAL-TYPE-OPTIONAL-EQUALITY-001,
// TOPAL-DECISION-OPTIONAL-001 and TOPAL-COMPILER-STRING-EQUALITY-001.
fn check_optionals(compiler: &Path, application: &Path) {
    let values = include_str!("../../../examples/language/optional-values.t");
    for (source, expected) in [
        (
            values,
            "(Some 42, Some \"present\", None, None, None, Some 7, None, None, \"present\", \"absent\", true, true, false, true)\n",
        ),
        (
            include_str!("../../../examples/language/optional-boolean-values.t"),
            "(Some true, Some false, None, \"enabled\", \"disabled\", \"unknown\", true, true, true, true, true, true)\n",
        ),
        (
            include_str!("../../../examples/language/string-exact-equality.t"),
            "(false, true, true, true, true, true, true, false)\n",
        ),
        (
            include_str!("../../../examples/language/function-return-optional-decision-actions.t"),
            "(43, 40, 44, 45)\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    for (expression, expected) in [
        ("Some false", "Some false\n"),
        (
            "absence is fn () -> Optional Boolean\n  return None\nabsence ()",
            "None\n",
        ),
        ("None String", "None\n"),
        ("Some \"é\"", "Some \"é\"\n"),
        (
            "(Some (), None Unit, (Some ()) = (Some ()))",
            "(Some (), None, true)\n",
        ),
        (
            "choose is fn (x : Boolean, y : Optional Int) -> Optional Int\n  x\n    true then y\n    otherwise None\n(true choose (Some 4), false choose (Some 8))",
            "(Some 4, None)\n",
        ),
        (
            "f is fn (x : Optional Int) -> Optional Int\n  z : Optional Int is None\n  x\n    Some v then z\n    None then Some 3\n(f (Some 8), f (None Int))",
            "(None, Some 3)\n",
        ),
    ] {
        check_closed(
            compiler,
            application,
            &format!("{HEADER}{expression}"),
            expected,
        );
    }
    let table = format!("{HEADER}read is fn (x : Optional Int) -> Int\n  x\n    ");
    for bad in [
        format!("{HEADER}None"),
        format!("{HEADER}Some"),
        format!("{HEADER}missing is None\nmissing"),
        format!("{HEADER}x : Optional String is Some 2\nx"),
        format!("{HEADER}(None Int) = (None String)"),
        format!("{HEADER}(Some false) = false"),
        values.replace("preserve (Some 7)", "preserve (None String)"),
        format!("{table}Some v then v"),
        format!("{table}Some v then v\n    None then v"),
        format!("{table}Some v then v\n    otherwise v"),
        format!("{table}None then 1\n    None then 2"),
        format!("{table}Some n then n\n    Some k then k"),
        format!("{table}Some x then x\n    None then 0"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-FUNCTION-OVERLOAD-001. Choose from the argument classifiers,
// never parameter names or the requested result classifier.
fn check_overloads(compiler: &Path, application: &Path) {
    let unary = include_str!("../../../examples/language/function-overloads.t");
    check_closed(compiler, application, unary, "(\"integer\", \"Topal\")\n");
    let binary = format!(
        "{HEADER}combine is fn (x : Int, y : Int) -> Int\n  x + y\ncombine is fn (x : Int, y : Boolean) -> Int\n  y\n    true then x\n    otherwise 0\n(2 combine 3, 42 combine true, 42 combine false)"
    );
    check_closed(compiler, application, &binary, "(5, 42, 0)\n");
    for bad in [
        unary.replace("describe 42", "describe true"),
        unary
            .replace("value : String", "value : Int")
            .replace("  value\n", "  \"fallback\"\n"),
        binary.replace("2 combine 3", "2 combine \"3\""),
        format!("{HEADER}f is fn (x : Int) -> Boolean\n  true\nf is fn (y : Int) -> Int\n  y\nf 1"),
        format!(
            "{HEADER}f is fn (x : Int) -> Boolean\n  true\nf is fn (y : String) -> Int\n  1\n(f 1) + 2"
        ),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-FUNCTION-STATIC-NULLARY-001, TOPAL-FUNCTION-STATIC-UNARY-001,
// TOPAL-FUNCTION-STATIC-BINARY-001, TOPAL-FUNCTION-CALL-CHAIN-001
// and TOPAL-FUNCTION-OVERLOAD-001.
fn check_static_calls(compiler: &Path, application: &Path) {
    let ordinary = "pick is fn (x : Int) -> Int\n  x\n";
    let constant = "pick is fn static (x : Int) -> Int\n  20\n";
    let caller = "fixed is fn static (n : Int) -> Int\n  pick n\n";
    let calls = "(pick 7, fixed 7)";
    for (first, second, result) in [
        (ordinary, constant, "(7, 20)\n"),
        (constant, ordinary, "(20, 20)\n"),
    ] {
        let source = format!("{HEADER}{first}{second}{caller}{calls}");
        check_closed(compiler, application, &source, result);
        let forward = format!("{HEADER}{caller}{first}{second}{calls}");
        check_closed(compiler, application, &forward, result);
    }
    let nullary = format!(
        "{HEADER}pick is fn () -> Int\n  7\npick is fn static () -> Int\n  20\nfixed is fn static () -> Int\n  pick ()\n(pick (), fixed ())"
    );
    check_closed(compiler, application, &nullary, "(7, 20)\n");
    for bad in [
        format!("{HEADER}{ordinary}{caller}{calls}"),
        format!("{HEADER}{constant}{constant}{caller}{calls}"),
        format!("{HEADER}{ordinary}{constant}{caller}fixed false"),
        nullary.replace("pick is fn static", "pick is fn"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-FUNCTION-BLOCK-001 and TOPAL-FUNCTION-RETURN-001.
fn check_returns(compiler: &Path, application: &Path) {
    for source in [
        include_str!("../../../examples/language/ordinary-functions.t"),
        include_str!("../../../examples/language/function-return.t"),
        include_str!("../../../examples/language/function-return-from-block.t"),
        include_str!("../../../examples/language/function-return-block-operand.t"),
    ] {
        check_closed(compiler, application, source, "42\n");
    }
    let boolean =
        include_str!("../../../examples/language/function-return-boolean-decision-actions.t");
    let ordered = include_str!(
        "../../../examples/language/function-return-ordered-comparison-decision-actions.t"
    );
    check_closed(compiler, application, boolean, "(40, 41)\n");
    check_closed(compiler, application, ordered, "(40, 41, 42)\n");
    let source = format!(
        "{HEADER}later is fn (x : Int) -> Int\n  x\nf is fn (x : Int) -> Int\n  return x\n  later 7\nf 1"
    );
    let ir = translate(compiler, &source);
    assert!(!ir.contains("call ptr @f.later("));
    for bad in [
        format!("{HEADER}return 1"),
        source.replace("return x", "return"),
        source.replace("return x", "return false"),
        source.replace("later 7", "later false"),
        boolean.replace("return 40", "return true"),
        boolean.replace("{ return 40 }", "40"),
        ordered.replace("return 42", "return missing"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-TYPE-ENUM-001, TOPAL-DECISION-ENUM-001,
// TOPAL-NUM-THREE-WAY-COMPARE-001.
fn check_enums(compiler: &Path, application: &Path) {
    let decide = include_str!("../../../examples/language/enum-decisions.t");
    let identity = include_str!("../../../examples/language/enum-functions.t");
    let order = include_str!(
        "../../../examples/language/function-return-comparison-value-decision-actions.t"
    );
    for (source, expected) in [
        (decide, "(\"red\", \"green\")\n"),
        (identity, "(Red, Green)\n"),
        (order, "(40, 41, 42)\n"),
        (
            include_str!("../../../examples/language/enum-values.t"),
            "(Red, Green, true, false)\n",
        ),
        (
            include_str!(
                "../../../examples/language/function-return-exhaustive-enum-decision-actions.t"
            ),
            "(43, 44, 45)\n",
        ),
        (
            include_str!(
                "../../../examples/language/function-return-enum-fallback-decision-actions.t"
            ),
            "(40, 41, 42)\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let colors = format!("{HEADER}Color is Enum (Red, Green)\nSignal is Enum (Stop, Go)\n");
    let overloads =
        "pass is fn (x : Color) -> Color\n  x\npass is fn (x : Signal) -> Signal\n  x\n";
    check_closed(
        compiler,
        application,
        &format!("{colors}{overloads}(pass Go, pass Red, Stop != Go, \"ok\")"),
        "(Go, Red, true, \"ok\")\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{HEADER}((-999999999999999999999 <=> 0), 0 <=> -0, 3 <=> 2, (0 <=> 1) = Less)"),
        "(Less, Equal, Greater, true)\n",
    );
    for bad in [
        decide.replace("Green then", "Red then"),
        decide.replace("Green then", "Equal then"),
        decide.replace("    Green then \"green\"\n", ""),
        decide.replace("Red, Green", "Red, Red"),
        identity.replace("identity Red", "identity Greater"),
        identity.replace("-> Color", "-> Comparison"),
        order.replace("Greater then", "Less then"),
        order.replace("1 <=> 2", "true <=> 2"),
        format!("{colors}Red = Stop"),
        format!("{colors}Red = \"Red\""),
        format!("{colors}Color is Enum (Third)\nThird"),
        format!("{colors}Other is Enum (Red, Blue)\nRed"),
        format!("{colors}Other is Enum ()\nRed"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-SYN-BIND-001 and TOPAL-FUNCTION-OVERLOAD-001.
fn check_classified_bindings(compiler: &Path, application: &Path) {
    let discard = include_str!("../../../examples/language/discard-function-pattern.t");
    check_closed(compiler, application, discard, "42\n");
    let source = format!(
        "{HEADER}Color is Enum (Red, Green)\n\
         skip is fn (_ : Boolean, _ : String) -> Int\n  local : Int is 42\n  local\n\
         last is fn ((_ : Int, _ : Int, z : Color)) -> Color\n  z\n\
         pair : (Boolean, String) is (true, \"unused\")\n\
         color : Color is Green\n\
         words : List String is Empty String\n\
         (skip pair, false skip \"x\", last (1, 2, color))"
    );
    check_closed(compiler, application, &source, "(42, 42, Green)\n");
    let binary = "pick is fn (n : Int, flag : Boolean) -> Int\n  n\n";
    let packed = "pick is fn ((n : Int, flag : Boolean)) -> Int\n  2\n";
    for (first, second, result) in [(binary, packed, "(1, 1)\n"), (packed, binary, "(2, 1)\n")] {
        let both = format!("{HEADER}{first}{second}(pick (1, true), 1 pick true)");
        check_closed(compiler, application, &both, result);
    }
    for bad in [
        discard.replace("0, 42", "false, 42"),
        discard.replace("0, 42", "42"),
        discard.replace("  value\n", "  _\n"),
        source.replace("local : Int", "local : Boolean"),
        source.replace("color : Color", "color : Comparison"),
        source.replace("words : List String", "words : String"),
        source.replace("Boolean, String", "String, Boolean"),
        source.replace("words :", "_ :"),
        source.replace("skip pair", "skip (true, false)"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-RECURSION-INT-001 and its increasing dual.
// TOPAL-FUNCTION-RECURSION-INT-POSITIVE-STEP-001,
// TOPAL-FUNCTION-RECURSION-ALL-CALLS-001.
fn check_direct_recursion(compiler: &Path, application: &Path) {
    let down = include_str!("../../../examples/language/decreasing-int-recursion.t");
    let up = include_str!("../../../examples/language/increasing-int-recursion.t");
    let multiple = include_str!("../../../examples/language/multiple-recursive-calls.t");
    for (source, expected) in [
        (down, "15\n"),
        (up, "5\n"),
        (multiple, "5\n"),
        (
            include_str!("../../../examples/language/positive-recursion-steps.t"),
            "(3, 3)\n",
        ),
        (
            include_str!("../../../examples/language/overload-recursion-identity.t"),
            "\"integer:Topal\"\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let module = translate(compiler, multiple);
    assert_eq!(
        module
            .matches("define internal ptr @f.branch-count(")
            .count(),
        1
    );
    assert_eq!(module.matches("call ptr @f.branch-count(").count(), 3);
    assert!(!module.contains("norecurse"));
    // A caller with a constant argument cannot excuse an unproven edge.
    // Check rejection before verification or linking.
    for bad in [
        down.replace("value - 1", "value - 0"),
        down.replace("value - 1", "value - -1"),
        down.replace("value - 1", "value - 0x0"),
        down.replace("value - 1", "value - value"),
        down.replace("value - 1", "value + 1"),
        down.replace("value - 1", "value - 1 + 1"),
        down.replace("<= 0", "< 0"),
        down.replace("<= 0", "<= value"),
        down.replace("then 0", "then sum-down (value - 1)"),
        down.replace("  value\n", "  value + 1\n"),
        down.replace("  value\n", "  _ is 0\n  value\n"),
        down.replace("    otherwise", "    = 1 then 1\n    otherwise"),
        down.replace("sum-down 5", "sum-down 0")
            .replace("value - 1", "value"),
        up.replace("value + 1", "value - 1"),
        multiple.replace("value - 2", "value - 0"),
        multiple.replace("value - 1", "value + 1"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-FUNCTION-FORWARD-DECLARATION-001, TOPAL-FUNCTION-ORDINARY-001
// and TOPAL-FUNCTION-CALL-CHAIN-001.
fn check_forward_calls(compiler: &Path, application: &Path) {
    let forward = include_str!("../../../examples/language/forward-function-declarations.t");
    let chain = include_str!("../../../examples/language/function-call-chains.t");
    check_closed(compiler, application, forward, "\"[Topal]\"\n");
    check_closed(compiler, application, chain, "42\n");
    let longer = chain.replace(
        "increment 41",
        "twice 40\ntwice is fn (n : Int) -> Int\n  increment (increment n)",
    );
    check_closed(compiler, application, &longer, "42\n");
    let interleaved = format!(
        "{HEADER}first is 20\nsecond is first + 1\ndouble is fn (n : Int) -> Int\n  n + n\ndouble second"
    );
    check_closed(compiler, application, &interleaved, "42\n");
    for bad in [
        interleaved.replace("first is 20", "first is second"),
        interleaved
            .replace("n + n", "n + later")
            .replace("double second", "later is 1\ndouble second"),
        interleaved.replace("second is first + 1", "second is first + 1\n  42"),
        chain.replace("answer ()", "answer 41"),
        chain.replace("answer ()", "answer (())"),
        chain.replace("input + 1", "answer ()"),
        chain.replace("increment 41", "increment false"),
        chain
            .replace("increment 41", "later")
            .replace("answer ()", "later is 1\nanswer ()"),
        chain.replace("answer ()", "answer"),
        forward.replace("decorate text", "decorate true"),
        forward.replace("decorate text", "render text"),
        forward.replace("render \"Topal\"", "early is later\nlater is \"x\"\nearly"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// Shared, unchanged examples. TOPAL-SYN-CONTEXT-001, TOPAL-SYN-BIND-001,
// TOPAL-TYPE-BOOLEAN-LOGIC-001, TOPAL-NUM-INT-001 and TOPAL-DECISION-BOOLEAN-001.
fn check_examples(compiler: &Path, application: &Path) {
    for (source, expected) in [
        (
            include_str!("../../../examples/language/boolean-logic.t"),
            "(false, true, true, false, false, false, true, true, true, false, false, true, true, false)\n",
        ),
        (
            include_str!("../../../examples/language/boolean-decisions.t"),
            "(42, 0)\n",
        ),
        (
            include_str!("../../../examples/language/comparison-decisions.t"),
            "(42, 50)\n",
        ),
        (
            include_str!("../../../examples/language/decision-operand-expressions.t"),
            "(true, false)\n",
        ),
        (
            include_str!("../../../examples/language/exhaustive-boolean-decisions.t"),
            "(\"enabled\", \"disabled\")\n",
        ),
        (
            include_str!("../../../examples/language/bindings-and-discard.t"),
            "((), 7)\n",
        ),
        (
            include_str!("../../../examples/language/static-nullary-functions.t"),
            "(42, 42)\n",
        ),
        (
            include_str!("../../../examples/language/static-product-functions.t"),
            "42\n",
        ),
        (
            include_str!("../../../examples/language/string-display-delimiters.t"),
            "(text\"He said \"hello\".\"text, text_\"This contains \"text delimiters\"text.\"text_)\n",
        ),
        (
            include_str!("../../../examples/language/arbitrary-integer-arithmetic.t"),
            concat!(
                "(123456789012345678901234567890, -123456789012345678901234567890, ",
                "864197532086419753208641975320, 1111111110111111111011111111100, ",
                "-864197532086419753208641975320, 0, ",
                "121932631137021795226185032733622923332237463801111263526900, ",
                "-121932631137021795226185032733622923332237463801111263526900, true, true, true, true)\n"
            ),
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }

    // TOPAL-STRING-LITERAL-COMPOSE-001, TOPAL-STRING-EMPTY-001.
    check_closed(
        compiler,
        application,
        &format!("{HEADER}x is empty String\n(\"a\"\n \"b\", x, \"/text\", 1 + 1)"),
        "(\"ab\", \"\", \"/text\", 2)\n",
    );
    check_closed(
        compiler,
        application,
        &format!("{HEADER}q\"tag \"text_\"q concat \"!\""),
        "text__\"tag \"text_!\"text__\n",
    );

    // TOPAL-DECISION-COMPARISON-001 and TOPAL-DECISION-OPERAND-EXPRESSION-001.
    let rule = format!(
        "{HEADER}range is fn (x : Int) -> Int\n  x\n    < 4 - 1 then 0\n    = 3 then 1\n    otherwise 2\n(range 2, range 3, range 4)"
    );
    check_closed(compiler, application, &rule, "(0, 1, 2)\n");
    for bad in [
        "< 4 - 1",
        "< true then 0",
        "< 4 then",
        "+ 1 then 0",
        "< then 0",
    ] {
        let output = run(compiler, rule.replace("< 4 - 1 then 0", bad).as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }

    for expr in [
        "_ is 1\n_",
        "_ is missing\ntrue",
        "() and true",
        "true\n#! late",
        "(1, )",
    ] {
        let output = run(compiler, format!("{HEADER}{expr}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{expr}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-NUM-ADD-001, TOPAL-NUM-SUB-001, TOPAL-NUM-MUL-001,
// TOPAL-NUM-ABS-001, TOPAL-NUM-NEG-001 and TOPAL-NUM-COMPARE-001.
fn check_arithmetic(compiler: &Path, application: &Path) {
    let source = include_str!("../tests/fixtures/arithmetic.t");
    check_closed(
        compiler,
        application,
        source,
        "340282366920938463463374607431768211456\n",
    );
    for (expression, expected) in [
        ("-999 + -1", "-1000"),
        ("-8 - -16", "8"),
        ("3 - 10", "-7"),
        ("(absolute -10) + (- 10)", "0"),
        ("-3 * -40", "120"),
        ("-3 * 40", "-120"),
        ("0 * -7", "0"),
        ("2 + 3 * 4", "20"),
        ("(-2 <= -2) and ((7 > 6) and (3 >= 3))", "true"),
        ("add is fn (x : Int) -> Int\n  x + 1\nadd 41", "42"),
    ] {
        check_closed(
            compiler,
            application,
            &format!("{HEADER}{expression}"),
            &format!("{expected}\n"),
        );
    }
    for expr in [
        "1 + false",
        "true * 2",
        "1 >= \"2\"",
        "absolute true",
        "negate",
        "1 add 2",
    ] {
        let output = run(compiler, format!("{HEADER}{expr}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{expr}");
        assert!(output.stdout.is_empty());
    }
}

fn check_closed(compiler: &Path, application: &Path, source: &str, expected: &str) {
    let ir = translate(compiler, source);
    publish(&ir, application, Entry::Closed).unwrap();
    let output = run(application, b"");
    assert!(output.status.success());
    assert_eq!(output.stdout, expected.as_bytes());
    inventory::program(source);
}

// TOPAL-STRING-LITERAL-COMPOSE-001. A generated label must never be
// interpreted as a name in source, even inside another literal.
fn check_literal_sharing(compiler: &Path, application: &Path) {
    let source = r#"use language (version is v0.1)
choose is fn (x : String) -> String
  x
    = tag"ä月"tag then "ä" "月"
    otherwise "@s.0"
other is fn () -> String
  "ä月"
(choose (other ()), choose "/intern", "/empty-string")"#;
    let ir = translate(compiler, source);
    assert_eq!(ir.matches("c\"ä月\"").count(), 1);
    check_closed(
        compiler,
        application,
        source,
        "(\"ä月\", \"@s.0\", \"/empty-string\")\n",
    );
    let forged = format!("{HEADER}/intern @s.0");
    let invalid = run(compiler, forged.as_bytes());
    assert_eq!(invalid.status.code(), Some(65));
    assert!(invalid.stdout.is_empty());

    let returning =
        format!("{HEADER}f is fn () -> String\n  return \"done\"\n  \"never emitted\"\nf ()");
    let ir = translate(compiler, &returning);
    assert!(!ir.contains("never emitted"));
    check_closed(compiler, application, &returning, "\"done\"\n");
}

// TOPAL-EXEC-BLOCK-001 and TOPAL-COMPILER-BLOCK-001.
fn check_blocks(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../../../examples/language/empty-block.t"),
        "((), 42)\n",
    );
    check_closed(
        compiler,
        application,
        include_str!("../../../examples/language/function-local-shadowing.t"),
        "(42, 40)\n",
    );
    let source = r"use language (version is v0.1)
read is fn (x : Int) -> (Int, Int)
  y is {
    x : Int is x + 1
    ()
    # Shadowing is visible in both the seed and the body.
    xs : List Int is Empty
    entries is xs prepend 1
    _ is x
    entries fold x { acc, item } acc + x + item
  }
  (x, y)
read 20";
    check_closed(compiler, application, source, "(20, 43)\n");
    for (input, expected) in [
        ("{}", "()\n"),
        ("{ # Blank\n\n}", "()\n"),
        ("{ text is \"abc\"\n text }", "\"abc\"\n"),
        ("f is fn () -> Int\n  { x is 42\n    x }\nf ()", "42\n"),
        ("f is fn () -> Int\n  return { 42 }\nf ()", "42\n"),
        ("x : Optional Int is { None }\nx", "None\n"),
    ] {
        check_closed(compiler, application, &format!("{HEADER}{input}"), expected);
    }
    for bad in [
        "{ x is x\n x }",
        "{ x is 40\n x is 42\n x }",
        "{ 40\n 42 }",
        "{ x : Int is false\n x }",
        "result is { hidden is 42\n hidden }\nhidden",
        "{ nested is fn () -> Int\n 42 }",
        "x : Int is {} \nx",
        "{ x is missing\n 42 }",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-SYN-NUM-001, TOPAL-NUM-LITERAL-001 and TOPAL-TYPE-EQUALITY-001.
fn check_integers(compiler: &Path, application: &Path) {
    check_closed(
        compiler,
        application,
        include_str!("../tests/fixtures/radix.t"),
        "(2755, 493, 3405691582, 0, -255, 18446744073709551616, 18446744073709551615, true)\n",
    );
    let source = include_str!("../tests/fixtures/integers.t");
    check_closed(
        compiler,
        application,
        source,
        "-123456789012345678901234567890\n",
    );
    check_closed(compiler, application, &format!("{HEADER}-0"), "0\n");
    for invalid in [
        "00",
        "0x",
        "0b102",
        "0o78",
        "-0xG",
        "0XFF",
        "0b10_10",
        "0xCA_FEBABE",
        "0x_1234",
        "0o12345_1234",
        "0x1__0000",
        "0x1_0000_",
        "-01",
        "_1",
        "1234_567",
        "12_34",
        "0_123",
        "1__000",
        "1_000_",
        "1_0000",
        "1x",
        "--2",
        "1 = \"1\"",
        "true != 1",
        "1 concat \"x\"",
    ] {
        let output = run(compiler, format!("{HEADER}{invalid}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{invalid}");
        assert!(output.stdout.is_empty());
    }
    let wrong = source.replace(
        "0 pick -123_456_789_012_345_678_901_234_567_890",
        "0 pick false",
    );
    let output = run(compiler, wrong.as_bytes());
    assert_eq!(output.status.code(), Some(65));
    assert!(output.stdout.is_empty());
}

// TOPAL-TYPE-BOOLEAN-001, TOPAL-TYPE-BOOLEAN-LOGIC-001, TOPAL-DECISION-BOOLEAN-001.
// The Topal compiler can compile these programs even though its private
// source profile cannot express a Boolean classifier.
fn check_booleans(compiler: &Path, application: &Path) {
    let bindings = include_str!("../tests/fixtures/bindings.t");
    let decisions = include_str!("../tests/fixtures/decisions.t");
    for source in [bindings, decisions] {
        assert!(check::check(source).is_err());
    }
    let ir = translate(compiler, bindings);
    for op in ["and", "or", "xor"] {
        assert!(ir.contains(&format!(" = {op} i1 ")));
    }
    publish(&ir, application, Entry::Closed).unwrap();
    let value = run(application, b"");
    assert!(value.status.success());
    assert_eq!(value.stdout, b"true\n");

    let ir = translate(compiler, decisions);
    // TOPAL-SYN-LEX-001 and TOPAL-SYN-INDENT-001. Layout and comments
    // must not change the checked expression or its lowering.
    let layout = include_str!("../tests/fixtures/layout.t");
    assert!(translate(compiler, layout) == ir, "layout changed lowering");
    publish(&ir, application, Entry::Transform).unwrap();
    for (input, expected) in [("yes", "enabled"), ("no", "disabled")] {
        let value = run(application, input.as_bytes());
        assert!(value.status.success());
        assert_eq!(value.stdout, expected.as_bytes());
    }

    // TOPAL-EXEC-BLOCK-001 and TOPAL-SYN-BIND-001. A final binding
    // has no result expression. Its initializer must still be complete.
    let declarations = bindings.replace("b xor (a and true)", "");
    check_closed(compiler, application, &declarations, "()\n");
    for invalid in [
        bindings.replace("flip true", "flip \"true\""),
        bindings.replace("a and true", "a and \"true\""),
        bindings.replace("b xor", "b concat"),
        bindings.replace("b is", "a is"),
        declarations.replace("b is not (false or a)", "b is"),
        decisions.replace("true then false", "false then false"),
        decisions.replace("true then false", ""),
        decisions.replace("true then false", "true then \"false\""),
        decisions.replace("choice, false", "choice, source"),
        decisions.replace("source : String", "source:String"),
        decisions.replace("choice", "v2"),
        layout.replace("         true then", "      true then"),
        layout.replace("    changed is", "   changed is"),
        layout.replace(" false)", " false}"),
        layout.replace("# Neither", "#Neither"),
        layout.replace("first : Boolean,", "first : Boolean"),
    ] {
        let result = run(compiler, invalid.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{invalid}");
        assert!(result.stdout.is_empty());
    }
}

#[test]
fn profile_two_adds_immutable_lists_and_bound_matches() {
    let source = include_str!("../tests/fixtures/names.t");
    assert!(check::for_revision(source, check::Revision::One).is_err());
    let work = work();
    let compiler = work.0.join("compiler");
    publish(
        &emit::module(&check::check(source).unwrap()),
        &compiler,
        Entry::Compiler(check::Revision::Two),
    )
    .unwrap();
    for bytes in ["é", "a\r\n"] {
        let output = run(&compiler, bytes.as_bytes());
        assert_eq!(output.status.code(), Some(65));
        assert!(output.stdout.is_empty());
    }
    for (input, expected) in [
        ("a", "names:found"),
        ("b", "names:found"),
        ("names", "names:missing"),
        ("", "names:missing"),
    ] {
        let output = run(&compiler, input.as_bytes());
        assert!(output.status.success());
        assert_eq!(output.stdout, expected.as_bytes());
    }
    for invalid in [
        source.replace("= needle", "= absent"),
        source.replace("prepend \"a\"", "prepend initial"),
        source.replace("Empty then \"none\"", "Empty then remaining"),
        source.replace("Empty then \"none\"", "Empty then words"),
    ] {
        assert!(check::check(&invalid).is_err());
    }
}

#[test]
fn profile_three_counts_complete_scalars() {
    let source = include_str!("../tests/fixtures/scalar-width.t");
    let revision = check::Revision::Three;
    for old in [check::Revision::One, check::Revision::Two] {
        assert!(check::for_revision(source, old).is_err());
    }
    for bad in [
        source.replace("Utf8", "Utf16"),
        source.replace("= 1", "= 0"),
        source.replace("= 1", "= 2"),
        source.replace("= 1", "= \"1\""),
        source.replace("text byte-count Utf8", "text"),
        source.replace("text byte-count Utf8", "(Empty String) byte-count Utf8"),
        source.replace("= 1 then \"1\"", "= 1 then text byte-count Utf8"),
    ] {
        assert!(check::for_revision(&bad, revision).is_err(), "{bad}");
        assert!(check::for_revision(&bad, PROFILE).is_err(), "{bad}");
    }
    let work = work();
    let compiler = work.0.join("compiler");
    let program = check::for_revision(source, revision).unwrap();
    publish(
        &emit::module(&program),
        &compiler,
        Entry::Compiler(revision),
    )
    .unwrap();
    for (input, expected) in [
        ("aé月🦊", "1a2é3月4🦊"),
        (
            "\u{feff}e\u{301}\r\n😃\u{feff}",
            "1e2\u{301}1\n4😃3\u{feff}",
        ),
        ("👩‍🔬", "4👩3\u{200d}4🔬"),
    ] {
        let output = run(&compiler, input.as_bytes());
        assert!(output.status.success());
        assert_eq!(output.stdout, expected.as_bytes());
    }
    reject_encoding(&compiler);
}

// TOPAL-BOOT-PROFILE-006. Literal contents and decision keys keep
// the original scalar sequence, including in the bootstrap compiler.
#[test]
fn profile_six_preserves_unicode_compiler_literals() {
    let source = format!(
        "{HEADER}solve is fn (text : String) -> String\n  text\n    = \"é\" then tag\"e\u{301}月🙂\"tag\n    otherwise text\n"
    );
    for old in [
        check::Revision::One,
        check::Revision::Two,
        check::Revision::Three,
        check::Revision::Four,
        check::Revision::Five,
    ] {
        assert!(check::for_revision(&source, old).is_err());
        check::for_revision(&source.replace('é', "a").replace("e\u{301}月🙂", "b"), old).unwrap();
    }
    for bad in [source.replace('月', "\0"), source.replace("text", "tèxt")] {
        assert!(check::for_revision(&bad, check::Revision::Six).is_err());
        assert!(check::for_revision(&bad, PROFILE).is_err());
    }
    let six = check::for_revision(&source, check::Revision::Six).unwrap();
    assert_eq!(
        emit::module(&six),
        emit::module(&check::for_revision(&source, PROFILE).unwrap())
    );
    let work = work();
    let compiler = work.0.join("compiler");
    let app = work.0.join("application");
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let bootstrap = emit::module(&check::for_revision(&source, PROFILE).unwrap());
    let native = translate(&compiler, &source);
    for module in [&bootstrap, &native] {
        publish(module, &app, COMPILER).unwrap();
        for (input, expected) in [("é", "e\u{301}月🙂"), ("e\u{301}", "e\u{301}")] {
            let result = run(&app, input.as_bytes());
            assert!(result.status.success());
            assert_eq!(result.stdout, expected.as_bytes());
        }
    }
}

// TOPAL-BOOT-PROFILE-005. The entry controls reporting, including
// when the same module is linked as an ordinary text transform.
#[test]
fn only_the_private_reporting_entry_writes_diagnostics() {
    let work = work();
    let compiler = work.0.join("compiler");
    let app = work.0.join("application");
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let source = include_str!("../tests/fixtures/reporter.t");
    let first = emit::module(&check::for_revision(source, PROFILE).unwrap());
    let native = translate(&compiler, source);
    for module in [&first, &native] {
        publish(module, &app, COMPILER).unwrap();
        let success = run(&app, b"success");
        assert!(success.status.success());
        assert_eq!(success.stdout, b"module");
        assert!(success.stderr.is_empty());
        let rejected = run(&app, "\u{feff}é\r\n".as_bytes());
        assert_eq!(rejected.status.code(), Some(65));
        assert!(rejected.stdout.is_empty());
        assert_eq!(rejected.stderr, "é\né\né\n".as_bytes());
        for bytes in [&b""[..], b"a\0", b"b\r", &[0xff]] {
            let silent = run(&app, bytes);
            assert_eq!(silent.status.code(), Some(65));
            assert!(silent.stdout.is_empty() && silent.stderr.is_empty());
        }
        let large = run(&app, &vec![b'a'; (2 << 20) / 3 + 1]);
        assert_eq!(large.status.code(), Some(71));
        assert!(large.stdout.is_empty() && large.stderr.is_empty());
        for revision in [
            check::Revision::One,
            check::Revision::Two,
            check::Revision::Three,
            check::Revision::Four,
        ] {
            publish(module, &app, Entry::Compiler(revision)).unwrap();
            let silent = run(&app, b"x");
            assert_eq!(silent.status.code(), Some(65));
            assert!(silent.stdout.is_empty() && silent.stderr.is_empty());
        }
        publish(module, &app, Entry::Transform).unwrap();
        let empty = run(&app, b"x");
        assert!(empty.status.success());
        assert!(empty.stdout.is_empty() && empty.stderr.is_empty());
    }
    let exact = source.replace("source concat source concat source", "source concat source");
    let other = source.replace(
        "compiler-diagnostic is fn (source : String)",
        "compiler-diagnostic is fn (source : String, extra : String)",
    );
    for (input, size) in [(&exact, 2 << 20), (&other, 0)] {
        let first = emit::module(&check::for_revision(input, PROFILE).unwrap());
        let native = translate(&compiler, input);
        for module in [first, native] {
            publish(&module, &app, COMPILER).unwrap();
            let result = run(&app, &vec![b'a'; 1 << 20]);
            assert_eq!(result.status.code(), Some(65));
            assert!(result.stdout.is_empty());
            assert_eq!(result.stderr.len(), size);
            assert!(result.stderr.iter().all(|&byte| byte == b'a'));
        }
    }
}

// TOPAL-BOOT-PROFILE-004 and 007. Compile one pure output producer using each
// generator and select the bound only when linking the entry. Include
// the exact last byte and the first rejected byte for each profile.
#[test]
fn module_bound_belongs_to_the_compiler_entry() {
    let work = work();
    let compiler = work.0.join("compiler");
    let app = work.0.join("application");
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let mib = 1 << 20;
    for (suffix, extra) in [("", 0), (" concat \"x\"", 1)] {
        let source = format!(
            "{HEADER}solve is fn (source : String) -> String\n  source concat source concat source concat source{suffix}\n"
        );
        let bootstrap = emit::module(&check::for_revision(&source, PROFILE).unwrap());
        let native = translate(&compiler, &source);
        for module in [&bootstrap, &native] {
            for (entry, limit) in [
                (Entry::Compiler(check::Revision::One), mib),
                (Entry::Compiler(check::Revision::Two), mib),
                (Entry::Compiler(check::Revision::Three), mib),
                (Entry::Compiler(check::Revision::Four), 2 * mib),
                (Entry::Compiler(check::Revision::Five), 2 * mib),
                (Entry::Compiler(check::Revision::Six), 2 * mib),
                (PREVIOUS_COMPILER, 4 * mib),
                (COMPILER, 4 * mib),
                (Entry::Transform, mib),
            ] {
                publish(module, &app, entry).unwrap();
                let result = run(&app, &vec![b'a'; limit / 4]);
                if extra == 0 {
                    assert!(result.status.success());
                    assert_eq!(result.stdout.len(), limit);
                    assert!(result.stdout.iter().all(|b| *b == b'a'));
                } else {
                    assert_eq!(result.status.code(), Some(71));
                    assert!(result.stdout.is_empty());
                }
            }
        }
    }
}

// TOPAL-BOOT-PROFILE-008. Both builders use the same source byte
// boundary before stripping the initial BOM or folding CRLF.
#[test]
fn source_bound_belongs_to_the_compiler_entry() {
    use check::Revision::{Eight, Seven};
    let work = work();
    let compiler = work.0.join("compiler");
    let app = work.0.join("application");
    let identity = format!("{HEADER}solve is fn (source : String) -> String\n  source\n");
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let bootstrap = emit::module(&check::for_revision(&identity, Seven).unwrap());
    let native = translate(&compiler, &identity);
    for (profile, limit) in [(Seven, 1 << 20), (Eight, 2 << 20)] {
        let bytes = "é".repeat(limit / 2);
        let too_many = format!("{bytes}x");
        assert_eq!(
            super::compiler_source(bytes.as_bytes(), profile).unwrap(),
            bytes
        );
        assert!(super::compiler_source(too_many.as_bytes(), profile).is_err());
        for module in [&bootstrap, &native] {
            publish(module, &app, Entry::Compiler(profile)).unwrap();
            let full = run(&app, bytes.as_bytes());
            assert!(full.status.success());
            assert_eq!(full.stdout, bytes.as_bytes());
            for input in [&too_many, &format!("\u{feff}{}", &bytes[2..])] {
                let rejected = run(&app, input.as_bytes());
                assert_eq!(rejected.status.code(), Some(65));
                assert!(rejected.stdout.is_empty() && rejected.stderr.is_empty());
            }
            reject_encoding(&app);
        }
    }
}

// Nine complete immutable lists consume at least 144 MiB for a
// 1 MiB ASCII source. At twice that length even revision 8 must
// reject the program without publishing a partial result.
#[test]
fn scratch_bound_belongs_to_the_compiler_entry() {
    let work = work();
    let compiler = work.0.join("compiler");
    let app = work.0.join("application");
    let source = include_str!("../tests/fixtures/retained-tails.t");
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let bootstrap = emit::module(&check::for_revision(source, check::Revision::Seven).unwrap());
    let native = translate(&compiler, source);
    let mut bytes = vec![b'a'; 2 << 20];
    bytes[(1 << 20) - 1] = b'z';
    for module in [&bootstrap, &native] {
        for entry in [PREVIOUS_COMPILER, Entry::Transform, COMPILER] {
            publish(module, &app, entry).unwrap();
            let result = run(&app, &bytes[..1 << 20]);
            if matches!(entry, Entry::Compiler(check::Revision::Eight)) {
                assert!(result.status.success());
                // Flatten a linked String above the old 128 MiB
                // boundary, after retaining 144 MiB of List tails.
                assert_eq!(result.stdout, b"z0123456789abcdef");
                let oversized = run(&app, &bytes);
                assert_eq!(oversized.status.code(), Some(71));
                assert!(oversized.stdout.is_empty() && oversized.stderr.is_empty());
            } else {
                assert_eq!(result.status.code(), Some(71));
                assert!(result.stdout.is_empty() && result.stderr.is_empty());
            }
        }
    }
}

// TOPAL-BOOT-PROFILE-008. The eight-byte length header must fit
// along with the contents even if the only observation is the size.
#[test]
fn joined_length_uses_the_linked_arena_limit() {
    let work = work();
    let compiler = work.0.join("compiler");
    let app = work.0.join("application");
    let source = include_str!("../tests/fixtures/join-bound.t");
    publish(&emit::module(&compiler_program()), &compiler, COMPILER).unwrap();
    let bootstrap = emit::module(&check::for_revision(source, check::Revision::Seven).unwrap());
    let native = translate(&compiler, source);
    let input = vec![b'a'; 2 << 20];
    for module in [&bootstrap, &native] {
        for (entry, maximum) in [
            (PREVIOUS_COMPILER, 1 << 20),
            (Entry::Transform, 1 << 20),
            (COMPILER, 2 << 20),
        ] {
            publish(module, &app, entry).unwrap();
            let within = run(&app, &input[..maximum - 1]);
            assert!(within.status.success(), "{}", within.status);
            assert_eq!(within.stdout, b"many");
            let beyond = run(&app, &input[..maximum]);
            assert_eq!(beyond.status.code(), Some(71));
            assert!(beyond.stdout.is_empty() && beyond.stderr.is_empty());
        }
    }
}

// Place invalid input after a valid prefix, including in an ignored
// comment. A correct decoder rejects the whole input before solve.
fn reject_encoding(compiler: &Path) {
    for bytes in [
        &b"\0"[..],
        b"\r",
        b"\ra",
        b"\x80",
        b"\xc0\x80",
        b"\xc2",
        b"\xc2x",
        b"\xe0\x80\x80",
        b"\xe2\x82",
        b"\xed\xa0\x80",
        b"\xed\xbf\xbf",
        b"\xf0\x80\x80\x80",
        b"\xf0\x90\x80",
        b"\xf4\x90\x80\x80",
        b"\xf5\x80\x80\x80",
        b"\xef\xb7\x90",
        b"\xef\xb7\xaf",
        b"\xef\xbf\xbe",
        b"\xf0\x9f\xbf\xbf",
        b"\xf4\x8f\xbf\xbe",
    ] {
        let mut input = format!("{HEADER}true\n# malformed ").into_bytes();
        input.extend_from_slice(bytes);
        let output = run(compiler, &input);
        assert_eq!(output.status.code(), Some(65), "{bytes:?}");
        assert!(output.stdout.is_empty());
    }
}

#[test]
fn nested_calls_preserve_the_original_string_and_fold_scope() {
    let work = work();
    let compiler = work.0.join("compiler");
    let source = include_str!("../tests/fixtures/fold.t");
    let module = emit::module(&check::for_revision(source, check::Revision::One).unwrap());
    publish(&module, &compiler, Entry::Compiler(check::Revision::One)).unwrap();
    for (input, expected) in [("", ":"), ("axb", "axb:a!b"), ("xx", "xx:!!")] {
        let output = run(&compiler, input.as_bytes());
        assert!(output.status.success());
        assert_eq!(output.stdout, expected.as_bytes());
    }
    let data = "ax".repeat(12_000);
    let output = run(&compiler, data.as_bytes());
    assert!(output.status.success());
    assert_eq!(
        output.stdout,
        format!("{data}:{}", data.replace('x', "!")).as_bytes()
    );
}

#[test]
fn verify_before_replacing_a_known_output() {
    let work = work();
    let destination = work.0.join("compiler");
    std::fs::write(&destination, "previous").unwrap();
    let error = publish("invalid module", &destination, COMPILER).unwrap_err();
    assert!(error.contains("llvm-as"), "{error}");
    assert_eq!(std::fs::read_to_string(destination).unwrap(), "previous");
}

#[test]
fn incomplete_self_build_keeps_previous_compiler() {
    let work = work();
    let output = work.0.join("compiler");
    std::fs::write(&output, "previous").unwrap();
    for (body, expected) in [("\"\"", "running stage 1"), ("source", "did not emit")] {
        let text = format!("{HEADER}solve is fn (source : String) -> String\n  {body}\n");
        let first = emit::module(&check::for_revision(&text, PROFILE).unwrap());
        let error = crate::tools::self_host(&first, &text, &output, COMPILER).unwrap_err();
        assert!(error.contains(expected), "{error}");
        assert_eq!(std::fs::read_to_string(&output).unwrap(), "previous");
        assert_eq!(std::fs::read_dir(&work.0).unwrap().count(), 1);
    }
}
