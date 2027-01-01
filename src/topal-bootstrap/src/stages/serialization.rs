//! TOPAL-COMPILER-NATIVE-SERIALIZATION-001, TOPAL-SER-HEADER-001
//! through TOPAL-SER-CANON-001.
use super::{HEADER, check_closed, run, translate};
use std::path::Path;

pub(super) fn check(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/native-serialization.t");
    check_closed(
        compiler,
        application,
        source,
        "(answer is 42, accepted is true)\n",
    );
    let ir = translate(compiler, source);
    let canonical = concat!(
        r#"@expected.stream = private constant [76 x i8] c"TOPALSER\01\00\05topal"#,
        r"\00\01\00\00\00\00\03\01",
        r"\03Int\02\02\01\00\07Boolean\01\00",
        r"\06Record\07\13\02\06answer\00\08accepted\01",
        r#"\05\02\00\01\2A\01""#,
    );
    assert!(
        ir.contains(canonical),
        "{:?}",
        ir.lines().find(|line| line.starts_with("@expected."))
    );
    assert_eq!(ir.matches("call ptr @serialization.make(").count(), 1);
    assert_eq!(ir.matches("call void @serialization.verify(").count(), 1);
    assert!(
        ir.find("call ptr @serialization.make(").unwrap()
            < ir.find("call void @serialization.verify(").unwrap()
    );
    assert!(ir.contains("icmp eq i64 %size, %count"));
    assert!(ir.contains("icmp eq i8 %actual, %wanted"));
    assert!(ir.contains("br i1 %equal, label %advance, label %invalid"));
    check_closed(
        compiler,
        application,
        &format!("{HEADER}v0.1 (lang serialize) (answer is 42, accepted is true)"),
        "SerializationStream ( 76 bytes )\n",
    );
    let literal = "(answer is 42, accepted is true)";
    for (value, printed, bytes) in [
        ("()", "()\n", r"\04Unit\00\00\01\00"),
        ("false", "false\n", r"\07Boolean\01\00\02\00\00"),
        ("0", "0\n", r"\03\00\00\00"),
        ("-257", "-257\n", r"\05\00\01\02\01\01"),
        (
            "18446744073709551616",
            "18446744073709551616\n",
            r"\0C\00\00\09\01\00\00\00\00\00\00\00\00",
        ),
        (
            "(1, 2)",
            "(1, 2)\n",
            r"\0A(Int, Int)\06\03\02\00\00\07\01\00\01\01\00\01\02",
        ),
        (
            "(a is true, b is false)",
            "(a is true, b is false)\n",
            r"\06Record\07\07\02\01a\00\01b\00\03\01\01\00",
        ),
        ("\"abc\"", "\"abc\"\n", r"\06String\04\01\00\05\00\03abc"),
    ] {
        let case = source.replace(literal, value);
        check_closed(compiler, application, &case, printed);
        assert!(translate(compiler, &case).contains(bytes), "{value}");
    }
    let long = format!("\"{}\"", "x".repeat(128));
    let case = source.replace(literal, &long);
    assert!(translate(compiler, &case).contains(r"\06String\04\01\00\83\01\00\80\01xx"));
    check_closed(compiler, application, &case, &format!("{long}\n"));
    let twice = source
        .replace(
            "stream is serialize",
            "other is serialize 42\nstream is serialize",
        )
        .replace("deserialize stream", "deserialize other");
    check_closed(compiler, application, &twice, "42\n");
    assert_eq!(
        translate(compiler, &twice)
            .matches("call ptr @serialization.make(")
            .count(),
        2
    );
    for bad in [
        source.replace("lang version", "lang missing"),
        source.replace("lang deserialize stream", "lang deserialize unknown"),
        source.replace(literal, "(a is 42, a is true)"),
        source.replace(literal, "(true, (false, true))"),
        source.replace(literal, "(a is (b is true), c is false)"),
        source.replace(literal, "stream"),
        source.replace(literal, "{ value } value"),
        source.replace("lang deserialize stream", "lang deserialize stream true"),
        source.replace(
            "lang deserialize stream",
            "stream is serialize 2\nlang deserialize stream",
        ),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}
