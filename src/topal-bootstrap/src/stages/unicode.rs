//! TOPAL-COMPILER-UNICODE-FOLD-001. Compare closed values with
//! independent answers and with the pinned Topal source library.
//! The library is an oracle in this bootstrap test only.
use super::{HEADER, check_closed, run};
use std::path::Path;

#[test]
fn check_first_stage() {
    let work = super::work();
    let compiler = work.0.join("compiler");
    let module = super::emit::module(&super::compiler_program());
    super::publish(&module, &compiler, super::COMPILER).unwrap();
    check(&compiler, &work.0.join("application"));
}

// TOPAL-COMPILER-STRING-CHARACTERS-{FOREACH,GENERATOR,COLLECT,
// CLOSE,PARAMETER,RESULT}-001. Unit alone cannot prove traversal.
fn traversal(compiler: &Path, application: &Path) {
    let each = include_str!("../../../../examples/language/string-character-foreach.t");
    let named = include_str!("../../../../examples/language/string-named-character-generator.t");
    let parameter =
        include_str!("../../../../examples/language/string-character-generator-parameter.t");
    let factory = include_str!("../../../../examples/language/string-character-generator-result.t");
    let close = include_str!("../../../../examples/language/string-character-generator-close.t");
    let collect = include_str!("../../../../examples/language/string-character-traversal.t");
    let text = "a\u{301}👩‍🔬🇸🇪";
    for source in [each, named, parameter, factory, close] {
        let ir = super::translate(compiler, source);
        let steps = if source == close { 0 } else { 3 };
        assert_eq!(ir.matches(" = freeze ptr @cluster.").count(), steps);
        assert_eq!(ir.matches("@initial = ").count(), 1);
        assert_eq!(ir.matches("%source = freeze ptr @initial").count(), 1);
        assert_eq!(ir.contains("%token = "), source != each);
        check_closed(compiler, application, source, "()\n");
    }
    let consumer = super::translate(compiler, parameter);
    let frame = consumer
        .split_once("define internal fastcc void @f.consume(i32 %owned)")
        .unwrap()
        .1
        .split_once("\n}")
        .unwrap()
        .0;
    assert_eq!(frame.matches(" = freeze ptr @cluster.").count(), 3);
    assert!(consumer.contains("call fastcc void @f.consume(i32 %token)"));
    let returned = super::translate(compiler, factory);
    assert!(returned.contains("define internal fastcc i32 @f.generate(ptr %source)"));
    assert!(returned.contains("%token = call fastcc i32 @f.generate(ptr %source)"));
    let closed = super::translate(compiler, close);
    assert!(closed.contains("define internal fastcc void @f.ignore(i32 %owned) {\nret void\n}"));
    for input in [
        "",
        text,
        "1a\u{301}\u{300}🇦🇧🇨🇩🇪A",
        "👨🏽‍💻🙂👩‍👩‍👧‍👦",
        "👩‍\u{301}👩",
        "🇦\u{301}🇧",
        "a\n\u{301}b",
        "\u{308}e\u{301}",
    ] {
        let program = each.replace(text, input);
        let ir = super::translate(compiler, &program);
        let descriptors: Vec<_> = ir.lines().filter(|s| s.starts_with("@cluster.")).collect();
        let steps: Vec<_> = ir
            .lines()
            .filter(|s| s.contains(" = freeze ptr @cluster."))
            .collect();
        assert_eq!(
            descriptors.len(),
            topal_source::character_count(input),
            "{input}"
        );
        assert_eq!(steps.len(), descriptors.len());
        for (i, cluster) in topal_source::characters(input).enumerate() {
            let stamp: String = i.to_string().chars().rev().collect();
            let bytes = cluster.replace('\n', "\\0A");
            assert!(descriptors[i].starts_with(&format!("@cluster.{stamp} = ")));
            assert!(descriptors[i].contains(&format!("c\"{bytes}\"")), "{input}");
            assert_eq!(
                steps[i],
                format!("%cluster.{stamp} = freeze ptr @cluster.{stamp}")
            );
        }
        check_closed(compiler, application, &program, "()\n");
    }
    for input in [text, "", "a\u{301}🇳🇴🌍👨‍🔬"] {
        let program = collect.replace(text, input);
        assert!(!super::translate(compiler, &program).contains("@cluster."));
        check_closed(compiler, application, &program, &format!("\"{input}\"\n"));
    }
    for bad in [
        each.replace(text, "한"),
        each.replace("String character", "String other"),
        each.replace("String character", "String character 1"),
        each.replace(&format!("\"{text}\""), "unbound"),
        named.replace("Character Unit Unit", "String Unit Unit"),
        named.split_once("generated foreach").unwrap().0.to_owned(),
        format!("{named}\ngenerated foreach {{ x }}\n  _ is String x"),
        parameter.replace("consume generated", "consume other"),
        parameter.replace("generated foreach", "missing foreach"),
        factory.replace("characters text", "characters \"changed\""),
        factory.replace("generate \"", "other \""),
        close.replace("  ()", "  generated"),
        format!("{close}\nignore generated"),
        collect.replace("collect String", "collect Int"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-CHARACTER-001 and TOPAL-COMPILER-CHARACTER-OBSERVATION-001
fn observations(compiler: &Path, application: &Path) {
    let indexed = include_str!("../../../../examples/language/string-character-at.t");
    check_closed(
        compiler,
        application,
        indexed,
        "(3, 3, Some \"a\u{301}\", Some \"👩‍🔬\", Some \"🇸🇪\", None, None, \"👩‍🔬\", \"missing\")\n",
    );
    let identity = include_str!("../../../../examples/language/character-classification.t");
    check_closed(
        compiler,
        application,
        identity,
        "(\"🙂\", \"a\u{301}\", true, true, true)\n",
    );
    let queries = "(character-count \"\", entry-count \"🇬🇧🇳\", \"\" character-at 0, \"x\" character-at 999999999999999999999999, \"abc\" character-at -1)";
    check_closed(
        compiler,
        application,
        &format!("{HEADER}{queries}"),
        "(0, 2, None, None, None)\n",
    );
    for bad in [
        identity.replace("🙂", ""),
        identity.replace("🙂", "🇬🇧🇳"),
        identity.replace("a\u{301}", "xy"),
        format!("{HEADER}n : Character is \"xy\"\nn"),
        format!("{HEADER}n : Character is \"\"\nn"),
        format!("{HEADER}character-count 7"),
        format!("{HEADER}1 character-at 0"),
        format!("{HEADER}\"text\" character-at true"),
        format!("{HEADER}size is fn (x : String) -> Int\n  entry-count x\n1"),
        format!("{HEADER}pick is fn (x : Int) -> Optional Character\n  \"text\" character-at x\n1"),
        format!("{HEADER}give is fn (x : String) -> Character\n  x\n1"),
        format!("{HEADER}String (42)"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-LIST-CHARACTER-CORE-001. Evidence survives the
// List node, private call and product boundaries.
fn lists(compiler: &Path, application: &Path) {
    let split = include_str!("../../../../examples/language/string-character-lists.t");
    check_closed(
        compiler,
        application,
        split,
        concat!(
            "(3, 7, Entry ( \"a\u{301}\", Entry ( \"👩‍🔬\", Entry ( \"a\u{301}\", Empty ) ) ), ",
            "Entry ( \"a\", Entry ( \"\u{301}\", Entry ( \"👩\", Entry ( \"\u{200d}\", ",
            "Entry ( \"🔬\", Entry ( \"a\", Entry ( \"\u{301}\", Empty ) ) ) ) ) ) ), Empty)\n"
        ),
    );
    for (body, expected) in [
        ("collect (characters \"🇩🇰\")", "Entry ( \"🇩🇰\", Empty )\n"),
        (
            "unicode-scalar-characters \"🇩🇰\"",
            "Entry ( \"🇩\", Entry ( \"🇰\", Empty ) )\n",
        ),
        ("unicode-scalar-characters \"\"", "Empty\n"),
        ("collect (characters \"\")", "Empty\n"),
    ] {
        check_closed(compiler, application, &format!("{HEADER}{body}"), expected);
    }
    let values = include_str!("../../../../examples/language/list-character-values.t");
    check_closed(
        compiler,
        application,
        values,
        "(\"A\u{30a}\", \"👩‍💻\", true, true, 2, true, \"K\", \"A\u{30a}\", \"R\", Entry ( \"A\u{30a}\", Entry ( \"👩‍💻\", Empty ) ))\n",
    );
    for bad in [
        values.replace("A\u{30a}", "AA"),
        split.replace("characters text)", "characters text extra)"),
        split.replace(
            "unicode-scalar-characters text",
            "unicode-scalar-characters 1",
        ),
        split.replace("collect (characters text)", "collect (characters unknown)"),
        values.replace("👩‍💻", ""),
        values.replace("List Character, fallback", "List String, fallback"),
        format!("{HEADER}bad is fn (x : String) -> List Character\n  Entry (x, Empty)\n1"),
    ] {
        let output = run(compiler, bad.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-SYN-LEX-001. Use the complete source token for lookup.
fn identifiers(compiler: &Path, application: &Path) {
    let example = include_str!("../../../../examples/language/unicode-identifiers.t");
    check_closed(compiler, application, example, "42\n");
    check_closed(compiler, application, &format!("{HEADER}é is 1\né"), "1\n");
    let source = format!(
        "{HEADER}foo is 9\nbar is 4\nfoo+bar is 7\nπ🙂 : Int is 3\n(foo + bar, foo+bar, π🙂)"
    );
    check_closed(compiler, application, &source, "(13, 7, 3)\n");
    let module = super::translate(compiler, &source);
    assert!(!module.contains("foo+bar") && !module.contains("π🙂"));
    for name in [
        "+",
        "v1🙂",
        "2🙂",
        "e\u{301}",
        "a\u{200d}",
        "a\u{fe0f}",
        "a\u{a0}b",
        "a\u{202e}b",
        "🙂/x",
        "🙂#",
    ] {
        let output = run(compiler, format!("{HEADER}{name} is 1\n{name}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{name:?}");
        assert!(output.stdout.is_empty());
    }
    for bad in [
        "🙂 is 1\n🙂 is 2\n🙂",
        "🙂 : Boolean is 1\n🙂",
        "π is 1\nΠ",
        "true is 1\ntrue",
    ] {
        let output = run(compiler, format!("{HEADER}{bad}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{bad}");
        assert!(output.stdout.is_empty());
    }
}

// TOPAL-COMPILER-RECORD-001, TOPAL-COMPILER-CHARACTER-OBSERVATION-001.
fn record_strings(compiler: &Path, application: &Path) {
    let source = include_str!("../../../../examples/language/strings-and-products.t");
    check_closed(
        compiler,
        application,
        source,
        concat!(
            "(text\"Topal strings preserve \"quotes\",\nnewlines, and {braces}.\"text, ",
            "\"Hello, Ada\", \"adjacent literals\", 10, 10, (true, false), \"\", true, ",
            "(name is \"Ada\", active is true), \"Ada\", ())\n"
        ),
    );
    let source = format!(
        "{HEADER}{}",
        r#"a is (word is "a")
b is (word is "́")
left is a word
right is b word
word is left concat right
(a, b, a, word, character-count word, entry-count word)"#
    );
    check_closed(
        compiler,
        application,
        &source,
        "((word is \"a\"), (word is \"\u{301}\"), (word is \"a\"), \"a\u{301}\", 1, 1)\n",
    );
    for invalid in [
        "(row, , true)",
        "(row, unknown)",
        "(row, row unknown)",
        "(row, row x and 1)",
    ] {
        let input = format!("{HEADER}row is (x is true)\n{invalid}");
        let output = run(compiler, input.as_bytes());
        assert_eq!(output.status.code(), Some(65), "{input}");
        assert!(output.stdout.is_empty());
    }
}

pub(super) fn check(compiler: &Path, application: &Path) {
    record_strings(compiler, application);
    identifiers(compiler, application);
    lists(compiler, application);
    observations(compiler, application);
    traversal(compiler, application);
    for (source, expected) in [
        (
            include_str!("../../../../examples/language/string-uppercase.t"),
            "\"STRASSE ΣΣ\"\n",
        ),
        (
            include_str!("../../../../examples/language/string-lowercase.t"),
            "\"i\u{307}ς\"\n",
        ),
        (
            include_str!("../../../../examples/language/string-case-fold.t"),
            "\"strasse σσ\"\n",
        ),
        (
            include_str!("../../../../examples/language/string-normalization.t"),
            "(\"e\u{301}\", \"é\", true, true)\n",
        ),
        (
            include_str!("../../../../examples/language/string-normalization-nfd.t"),
            "(\"é\", \"e\u{301}\", true)\n",
        ),
        (
            include_str!("../../../../examples/language/string-canonical-equality.t"),
            "(false, true, false)\n",
        ),
    ] {
        check_closed(compiler, application, source, expected);
    }
    let latin = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÀàÁáÂâÃãÄäÅåÆæÇçÈèÉéÊêËëÌìÍíÎîÏïÐðÑñÒòÓóÔôÕõÖöØøÙùÚúÛûÜüÝýÞþŸÿ";
    let greek = "ΑαΒβΓγΔδΕεΖζΗηΘθΙιΚκΛλΜμΝνΞξΟοΠπΡρΣσΤτΥυΦφΧχΨψΩω";
    let context = "ßẞİıςΣ ΣΣΣ AΣ'Σ.Α AΣ\u{301}A AΣ\u{307} AΣ^B AΣ:B AΣ!B # //";
    for input in [latin, greek, context, "", "///", "upper", "aΣ", "Σ", "ΣΣ"] {
        let source = format!(
            "{HEADER}input is \"{input}\"\n(upper input, lower input, case-fold input, input)"
        );
        let expected = format!(
            "(\"{}\", \"{}\", \"{}\", \"{input}\")\n",
            topal_source::uppercase(input),
            topal_source::lowercase(input),
            topal_source::case_fold(input)
        );
        check_closed(compiler, application, &source, &expected);
    }
    let composed = "ÀÁÂÃÄÅÇÈÉÊËÌÍÎÏÑÒÓÔÕÖÙÚÛÜÝàáâãäåçèéêëìíîïñòóôõöùúûüýÿŸİ";
    let decomposed = topal_source::normalize_nfd(composed);
    for input in ["", "///", composed, &decomposed, "C\u{327}afé"] {
        let source = format!(
            "{HEADER}input is \"{input}\"\n(input normalize NFC, input normalize NFD, input canonically-equals \"{}\")",
            topal_source::normalize_nfc(input)
        );
        let expected = format!(
            "(\"{}\", \"{}\", true)\n",
            topal_source::normalize_nfc(input),
            topal_source::normalize_nfd(input)
        );
        check_closed(compiler, application, &source, &expected);
    }
    for body in [
        "upper 1",
        "lower true",
        "case-fold",
        "1 normalize NFC",
        "\"\" normalize NFKC",
        "\"\" normalize",
        "1 canonically-equals \"\"",
        "\"text\" canonically-equals 1",
        "f is fn (x : String) -> String\n  lower x\n1",
        "f is fn (x : String) -> String\n  x normalize NFC\n1",
        "f is fn (x : String) -> Boolean\n  \"\" canonically-equals x\n1",
        "upper \"ﬃ\"",
        "\"가\" normalize NFD",
        "\"a\u{301}\u{301}\" normalize NFC",
    ] {
        let result = run(compiler, format!("{HEADER}{body}").as_bytes());
        assert_eq!(result.status.code(), Some(65), "{body}");
        assert!(result.stdout.is_empty(), "{body}");
    }
}
