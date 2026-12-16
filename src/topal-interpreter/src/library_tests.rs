//! TOPAL-SYN-LIBRARY-001, TOPAL-INTP-CONTEXT-001, TOPAL-INTP-ARCH-001.
use super::*;
use std::fs;
use std::sync::atomic::{AtomicUsize, Ordering};

const HEADER: &str = "use language (version is v0.1)\n";
const DEPENDENCY: &str = "use library parts (version is v0.1)\n";
const APPLICATION: &str = "use library math (version is v0.1)\nmath nested arithmetic answer 40";

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        let path = std::env::temp_dir().join(format!(
            "topal-library-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        let fixture = Self(path);
        fixture.write("parts/base.t", "pub add is fn (x : Int) -> Int\n  x + 1\n");
        fixture.write(
            "math/nested/arithmetic.t",
            &format!("{DEPENDENCY}pub answer is fn (x : Int) -> Int\n  twice x\ntwice is fn (x : Int) -> Int\n  parts base add (parts base add x)\n"),
        );
        // A nonselected file must never be evaluated.
        fixture.write("math/unrelated.t", "unavailable\n");
        fixture
    }

    fn write(&self, path: &str, body: &str) {
        let path = self.0.join(path);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(path, format!("{HEADER}{body}")).unwrap();
    }

    fn run(&self, interpreter: &mut Interpreter, body: &str) -> Result<Value, InterpreterError> {
        interpreter.evaluate(
            EvaluationRequest {
                source: &format!("{HEADER}{body}\n"),
                source_name: "input.t",
                library_root: Some(&self.0),
                application_input: None,
            },
            &mut Vec::new(),
        )
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[test]
fn explicit_dependencies_stay_in_their_declaring_files() {
    let fixture = Fixture::new();
    let mut interpreter = Interpreter::new();
    let actual = fixture.run(&mut interpreter, APPLICATION).unwrap();
    assert_eq!(actual.to_string(), "42");
    for name in ["math nested arithmetic answer 40", "parts base add 40"] {
        let error = fixture.run(&mut interpreter, name).unwrap_err();
        assert!(error.to_string().contains("E-UNBOUND-NAME"), "{error}");
    }
    let private = APPLICATION.replace("answer", "twice");
    let error = fixture.run(&mut interpreter, &private).unwrap_err();
    assert!(
        error.to_string().contains("E-NAMESPACE-MEMBER-NOT-FOUND"),
        "{error}"
    );
    assert_eq!(
        fixture
            .run(&mut interpreter, APPLICATION)
            .unwrap()
            .to_string(),
        "42"
    );
}

#[test]
fn missing_and_cyclic_dependencies_stop_before_the_caller() {
    let fixture = Fixture::new();
    let mut interpreter = Interpreter::new();
    fixture.write("parts/base.t", "use library missing (version is v0.1)\npub add is fn (x : Int) -> Int\n  missing number add x\n");
    let error = fixture.run(&mut interpreter, APPLICATION).unwrap_err();
    let message = error.to_string();
    assert!(
        message.contains("parts/base.t") && message.contains("missing"),
        "{error}"
    );
    fixture.write("parts/base.t", "use library math (version is v0.1)\npub add is fn (x : Int) -> Int\n  math nested arithmetic answer x\n");
    let error = fixture.run(&mut interpreter, APPLICATION).unwrap_err();
    assert!(error.to_string().contains("cyclic"), "{error}");
    fixture.write("parts/base.t", "pub add is fn (x : Int) -> Int\n  x + 2\n");
    assert_eq!(
        fixture
            .run(&mut interpreter, APPLICATION)
            .unwrap()
            .to_string(),
        "44"
    );
}

// TOPAL-TYPE-ENUM-001, TOPAL-DECISION-ENUM-001.
const CHOICE: &str = "pub Choice is Enum (Left, Right)
pub choose is fn (x : Int) -> Choice
  x > 0
    true then Left
    false then Right
pub read is fn (value : Choice) -> Int
  value
    Left then 1
    Right then 2
";

#[test]
fn decisions_use_the_published_results_declaration() {
    let fixture = Fixture::new();
    fixture.write("parts/select.t", CHOICE);
    for (x, fallback, expected) in [(1, "Right then 2", "1"), (0, "otherwise 2", "2")] {
        let body = format!(
            "{DEPENDENCY}check is fn (x : Int) -> Int\n  parts select choose x\n    Left then 1\n    {fallback}\ncheck {x}"
        );
        let mut interpreter = Interpreter::new();
        assert_eq!(
            fixture.run(&mut interpreter, &body).unwrap().to_string(),
            expected
        );
        let error = fixture.run(&mut interpreter, "Left").unwrap_err();
        assert!(error.to_string().contains("E-UNBOUND-NAME"), "{error}");
    }
    for (last, diagnostic) in [
        ("Unknown then 1\n    otherwise 2", "E-UNBOUND-NAME"),
        ("Left then 1", "E-INCOMPLETE-DECISION"),
    ] {
        let body = format!(
            "{DEPENDENCY}check is fn (x : Int) -> Int\n  parts select choose x\n    {last}\ncheck 1"
        );
        let error = fixture.run(&mut Interpreter::new(), &body).unwrap_err();
        assert!(error.to_string().contains(diagnostic), "{error}");
    }
}

// TOPAL-TYPE-UNION-001, TOPAL-DECISION-UNION-001, TOPAL-INTP-SUBSET-190.
#[test]
fn payload_free_matchers_follow_the_returned_union() {
    let fixture = Fixture::new();
    fixture.write(
        "parts/item.t",
        "pub Item is Union
  Unavailable
  Found : Int
pub lookup is fn (x : Int) -> Item
  x > 0
    true then Found x
    false then Unavailable
",
    );
    let decision = "read is fn (x : Int) -> Int
  parts item lookup x
    Unavailable then 0
    Found n then n + 1
(read 0, read 41)";
    for local in ["", "Local is Enum (Unavailable, Other)\n"] {
        let body = format!("{DEPENDENCY}{local}{decision}");
        let result = fixture.run(&mut Interpreter::new(), &body).unwrap();
        assert_eq!(result.to_string(), "(0, 42)");
    }
    // A caller binding cannot add a label. A payload constructor cannot
    // be used as a payload-free matcher. No constructor enters scope.
    for body in [
        format!(
            "{DEPENDENCY}Local is Enum (Other, Extra)\n{}",
            decision.replace("Unavailable", "Other")
        ),
        format!("{DEPENDENCY}{}", decision.replace("Unavailable", "Found")),
        format!("{DEPENDENCY}item is parts item lookup 0\nUnavailable"),
    ] {
        let error = fixture.run(&mut Interpreter::new(), &body).unwrap_err();
        assert!(error.to_string().contains("E-UNBOUND-NAME"), "{error}");
    }
}

#[test]
fn equal_labels_do_not_merge_module_declarations() {
    let fixture = Fixture::new();
    fixture.write("parts/one.t", CHOICE);
    fixture.write("parts/two.t", CHOICE);
    let read = "parts one read (parts one choose 1)";
    let mut interpreter = Interpreter::new();
    let value = fixture
        .run(&mut interpreter, &format!("{DEPENDENCY}{read}"))
        .unwrap();
    assert_eq!(value.to_string(), "1");
    let wrong = "parts one read (parts two choose 1)";
    let error = fixture
        .run(&mut interpreter, &format!("{DEPENDENCY}{wrong}"))
        .unwrap_err();
    assert!(
        error.to_string().contains("E-FUNCTION-ARGUMENT-TYPE"),
        "{error}"
    );
    let equality = "(parts one choose 1) = (parts two choose 1)";
    assert!(
        fixture
            .run(&mut interpreter, &format!("{DEPENDENCY}{equality}"))
            .is_err()
    );
}

#[test]
fn nested_functions_keep_only_the_selected_builtin() {
    let fixture = Fixture::new();
    fixture.write("std/module.t", "pub add is fn (x : Int) -> Int\n  x + 1\n");
    fixture.write("advent-of-code/module.t", "unavailable\n");
    fixture.write(
        "parts/base.t",
        "use library std (version is v0.1)\npub add is fn (x : Int) -> Int\n  std add x\n",
    );
    let mut interpreter = Interpreter::new();
    let value = fixture.run(&mut interpreter, APPLICATION).unwrap();
    assert_eq!(value.to_string(), "42");
    let error = fixture.run(&mut interpreter, "std add 0").unwrap_err();
    assert!(
        error.to_string().contains("E-UNDECLARED-LIBRARY"),
        "{error}"
    );
}

// TOPAL-NAMESPACE-OVERLOAD-001, TOPAL-FUNCTION-STATIC-UNARY-001.
#[test]
fn qualified_arguments_use_the_caller_once() {
    let fixture = Fixture::new();
    fixture.write("parts/base.t", "pub identity is fn (x : String) -> String\n  x\npub identity is fn (x : Int) -> Int\n  x\n");
    let mut interpreter = Interpreter::new();
    let mut trace = Vec::new();
    let source = format!(
        "{HEADER}{DEPENDENCY}once is fn (x : Int) -> Int\n  x + 1\nalias is parts base\ncheck is fn (x : Int) -> Int\n  alias identity (once x)\ncheck 41\n"
    );
    let result = interpreter
        .evaluate(
            EvaluationRequest {
                source: &source,
                source_name: "input.t",
                library_root: Some(&fixture.0),
                application_input: None,
            },
            &mut trace,
        )
        .unwrap();
    assert_eq!(result.to_string(), "42");
    for (event, detail) in [
        ("function.entry", "once"),
        ("function.entry", "identity"),
        ("library.dependency.selected", "parts@v0.1"),
    ] {
        assert_eq!(
            trace
                .iter()
                .filter(|line| line.contains(event)
                    && line.contains(&format!("\"detail\":\"{detail}\"")))
                .count(),
            1,
            "{detail}"
        );
    }
}

#[test]
fn explicit_returns_keep_the_subjects_alternatives() {
    let fixture = Fixture::new();
    fixture.write("parts/select.t", CHOICE);
    for last in ["Right then", "otherwise"] {
        let body = format!(
            "{DEPENDENCY}check is fn (x : Int) -> Int
  parts select choose x
    Left then {{ return 1 }}
    {last} {{ return 2 }}
  1000
(check 1, check 0)"
        );
        let mut trace = Vec::new();
        let result = Interpreter::new()
            .evaluate(
                EvaluationRequest {
                    source: &format!("{HEADER}{body}\n"),
                    source_name: "input.t",
                    library_root: Some(&fixture.0),
                    application_input: None,
                },
                &mut trace,
            )
            .unwrap();
        assert_eq!(result.to_string(), "(1, 2)");
        assert_eq!(
            trace
                .iter()
                .filter(|e| e.contains("function.return.explicit"))
                .count(),
            2
        );
    }
}

#[test]
fn a_shared_dependency_has_one_declaration_in_the_graph() {
    let fixture = Fixture::new();
    fixture.write("parts/select.t", CHOICE);
    fixture.write(
        "math/source.t",
        &format!("{DEPENDENCY}pub choose is parts select choose\n"),
    );
    let body = format!(
        "{DEPENDENCY}use library math (version is v0.1)\nparts select read (math source choose 0)"
    );
    let result = fixture.run(&mut Interpreter::new(), &body).unwrap();
    assert_eq!(result.to_string(), "2");
}
