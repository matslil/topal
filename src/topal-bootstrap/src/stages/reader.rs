//! TOPAL-BOOT-001, TOPAL-SYN-LEX-001, TOPAL-SYN-INDENT-001 and
//! TOPAL-SYN-STRING-001. Compare the entire compiler input before
//! parsing, independently of the fixed point and emitted program.
use super::{COMPILER, HEADER, SOURCE, check_closed, publish, run, translate};
use std::path::Path;
use topal_source::SourceText;
use topal_syntax::{TokenKind as K, lex, parse};

// TOPAL-COMPILER-DIAGNOSTIC-CONTROL-001 and TOPAL-SYN-DIAG-001.
// Check the actual emitted module, including unused declarations.
pub(super) fn check_controls(compiler: &Path, application: &Path) {
    let example = include_str!("../../../../examples/language/diagnostic-controls.t");
    let plain = format!("{HEADER}value is 41\nunchanged is value\nvalue + 1");
    assert!(
        translate(compiler, example) == translate(compiler, &plain),
        "control changed IR"
    );
    check_closed(compiler, application, example, "42\n");
    for path in [
        "task state-machine",
        "task declaration-order",
        "design-pattern ap-03-algebraic-state",
        "design-pattern ap-04-typestate-protocol",
    ] {
        let nested = format!(
            "{HEADER}lang push-disable-warning unverified-law
lang disable-diagnostic (lang best-practice {path})
# Comments and blank lines consume no target.

identity is fn (n : Int) -> Int
  lang push-disable-diagnostic (lang best-practice {path})
  lang disable-warning unused
  result is n
  lang pop-disable-diagnostic (lang best-practice {path})
  result
lang pop-disable-warning unverified-law
identity 42"
        );
        let direct = format!(
            "{HEADER}identity is fn (n : Int) -> Int\n  result is n\n  result\nidentity 42"
        );
        assert!(
            translate(compiler, &nested) == translate(compiler, &direct),
            "{path}"
        );
    }
    for body in [
        "lang disable-diagnostic (lang best-practice task missing)\ntrue",
        "lang disable-diagnostic (foreign best-practice task state-machine)\ntrue",
        "lang disable-diagnostic (lang)\ntrue",
        "lang disable-warning first extra\ntrue",
        "lang disable-warning unused\nanswer : Boolean is 42\nanswer",
        "lang push-disable-warning unused\nf is fn (n : Int) -> Int\n  missing\nlang pop-disable-warning unused\n42",
    ] {
        let output = run(compiler, format!("{HEADER}{body}").as_bytes());
        assert_eq!(output.status.code(), Some(65), "{body}");
        assert!(output.stdout.is_empty());
    }
    check_control_failures(compiler);
}

fn check_control_failures(compiler: &Path) {
    for body in [
        "lang pop-disable-warning unused",
        "lang push-disable-warning unused\n()",
        "lang disable-warning unused\n# still pending",
        "lang push-disable-warning unused\nlang pop-disable-warning other",
        "lang push-disable-diagnostic (lang best-practice task state-machine)\n()\nlang pop-disable-diagnostic (lang best-practice task declaration-order)",
        "lang push-disable-warning unused\nf is fn (n : Int) -> Int\n  lang pop-disable-warning unused\n  n\nlang pop-disable-warning unused\n42",
        "f is fn (n : Int) -> Int\n  lang push-disable-warning unused\n  n\n42",
        "f is fn (n : Int) -> Int\n  n\n  lang disable-warning unused\n42",
        "f is fn (b : Boolean) -> ErrorCode\n  b\n    true then lang arithmetic division-by-zero\n    false then lang arithmetic indeterminate\nlang pop-disable-warning unused",
        "lang push-disable-diagnostic (  lang best-practice task declaration-order  )\n# no pop\n()",
        "text is \"lang pop-disable-warning\"\r\n# lang ignored\r\n_ is lang version\r\nlang pop-disable-warning unused",
    ] {
        let input = format!("{HEADER}{body}");
        let source = SourceText::new(&input).unwrap();
        let parsed = parse(&source, &lex(&source));
        let error = parsed
            .diagnostics
            .first()
            .expect("control must be rejected");
        assert!(error.code.starts_with("E-DIAGNOSTIC-CONTROL-"), "{body}");
        let start = source.position(error.span.start);
        let expected = format!(
            "error[{}]: {}\n --> <stdin>:{}:{}\n",
            error.code, error.message, start.line, start.column
        );
        let result = run(compiler, input.as_bytes());
        assert_eq!(result.status.code(), Some(65), "{body}");
        assert!(result.stdout.is_empty());
        assert_eq!(result.stderr, expected.as_bytes(), "{body}");
    }
}

// TOPAL-SYN-STRING-001, TOPAL-BOOT-PROFILE-005. Use the shared
// source position, not a byte offset or a count of display cells.
pub(super) fn check_diagnostics(compiler: &Path) {
    check_feature_diagnostics(compiler);
    for input in [
        "use language (version is v0.1)\n\"open",
        "\u{feff}use language (version is v0.1)\r\n# \"comment\r\n(\"月🦊e\u{301}\", tag\"open\r\n\"ta",
        "#!/usr/bin/env topal\nuse language (version is v0.1)\nf is fn () -> String\n  q\"open\n\"wrong",
        "use language (version is v0.1)\n\n\n\n\n\n\n\n\n\n\nlabel is \"open",
    ] {
        let source = SourceText::new(input).unwrap();
        let report = lex(&source);
        assert_eq!(report.diagnostics.len(), 1);
        let diagnostic = &report.diagnostics[0];
        assert_eq!(diagnostic.code, "E-UNTERMINATED-STRING");
        let start = source.position(diagnostic.span.start);
        let expected = format!(
            "error[{}]: {}\n --> <stdin>:{}:{}\n",
            diagnostic.code, diagnostic.message, start.line, start.column
        );
        let result = run(compiler, input.as_bytes());
        assert_eq!(result.status.code(), Some(65));
        assert!(result.stdout.is_empty());
        assert_eq!(result.stderr, expected.as_bytes(), "{input}");
    }
}

// TOPAL-COMPILER-LINT-VARIANT-001. Match the first unsupported
// feature or the operation token itself, including after CRLF.
fn check_feature_diagnostics(compiler: &Path) {
    let missing =
        "error[E-LINT-VARIANT]: the `lang lint` namespace requires the `lint` language feature";
    let unsupported = "error[E-COMPILER-UNSUPPORTED]: the native compiler increment does not support the `debug` language feature";
    for (input, message, marker) in [
        ("use language (version is v0.1)\nlang lint", missing, "lint"),
        (
            "\u{feff}use language (version is v0.1, features is ())\r\n# lang lint\r\n(\"月 lang lint\", lang   lint)",
            missing,
            "lint)",
        ),
        (
            "use language (version is v0.1, features is (\n  lint, debug, systems))\nlang lint",
            unsupported,
            "debug",
        ),
        (
            "use language (features is (debug, lint), version is v0.1)\ntrue",
            unsupported,
            "debug",
        ),
    ] {
        let source = SourceText::new(input).unwrap();
        let start = source.position(source.as_str().find(marker).unwrap());
        let expected = format!("{message}\n --> <stdin>:{}:{}\n", start.line, start.column);
        let result = run(compiler, input.as_bytes());
        assert_eq!(result.status.code(), Some(65));
        assert!(result.stdout.is_empty());
        assert_eq!(result.stderr, expected.as_bytes(), "{input}");
    }
    for body in [
        "# lang lint\nunknown",
        "\"lang lint\" missing",
        "lang linted",
    ] {
        let result = run(compiler, format!("{HEADER}{body}").as_bytes());
        assert_eq!(result.status.code(), Some(65));
        assert!(result.stdout.is_empty() && result.stderr.is_empty());
    }
}

// Compile the actual reader declarations with a test-only result
// function. Frame by byte length so even multiline tokens, quotes
// and strings that look like layout markers compare unambiguously.
const RESULT: &str = r#"
frame is fn (prefix : String, token : String) -> String
  size is (unicode-scalar-characters token) fold "" { digits, ch } advance-width (digits, "" concat ch)
  prefix concat (decimal size) concat ":" concat token

solve is fn (source : String) -> String
  words is lex-source source
  words fold "" { out, word } out frame word
"#;

pub(super) fn compare(compiler: &Path, application: &Path) {
    let (reader, _) = SOURCE
        .split_once("\nkey-for is fn ")
        .expect("review the compiler's reader declaration boundary");
    let module = translate(compiler, &format!("{reader}{RESULT}"));
    publish(&module, application, COMPILER).unwrap();
    for (name, input) in [
        ("compiler", SOURCE),
        ("layout", include_str!("../../tests/fixtures/layout.t")),
        (
            "block",
            include_str!("../../../../examples/language/empty-block.t"),
        ),
        (
            "fold",
            "{\n  xs fold 0 {\n    sum,\n    item\n  } sum + item\n}",
        ),
        (
            "literals",
            include_str!("../../../../examples/language/string-construction.t"),
        ),
        (
            "normalized",
            "\u{feff}use language (version is v0.1)\r\n# 月\r\n(\"/text\", \"  \", \"🦊\r\né\", \"\")",
        ),
    ] {
        let output = run(application, input.as_bytes());
        assert!(
            output.status.success(),
            "{name} reader exited with {}",
            output.status
        );
        let mut bytes = std::str::from_utf8(&output.stdout).unwrap();
        for (index, expected) in reference(input).iter().enumerate() {
            let (digits, rest) = bytes.split_once(':').expect("missing token length");
            let (actual, tail) = rest.split_at(digits.parse().unwrap());
            assert!(
                actual == expected,
                "{name} token {index} differs ({} bytes, expected {})",
                actual.len(),
                expected.len()
            );
            bytes = tail;
        }
        assert!(
            bytes.is_empty(),
            "{name} has unexpected trailing reader tokens"
        );
    }
}

// Project the shared lexer's slices onto the reader's logical lines.
// Normalize the two indentation depths, drop trivia and group adjacent
// literal primaries before comparing their encoded contents.
fn reference(input: &str) -> Vec<String> {
    let source = SourceText::new(input).unwrap();
    let result = lex(&source);
    assert!(result.diagnostics.is_empty());
    let mut tokens = Vec::new();
    let mut line = false;
    let mut pairs = Vec::new();
    let mut indents = vec![0];
    let mut spaces = 0;
    let mut literal = None;
    for token in result.tokens {
        let raw = source.slice(token.span);
        match token.kind {
            K::Newline => {
                if pairs.is_empty() && line {
                    emit_literal(&mut tokens, &mut literal);
                    tokens.push("\n".into());
                    line = false;
                } else if pairs.last() == Some(&K::LeftBrace) {
                    emit_literal(&mut tokens, &mut literal);
                    if !matches!(tokens.last().map(String::as_str), Some("{" | "," | "/line")) {
                        tokens.push("/line".into());
                    }
                }
                spaces = 0;
            }
            K::Whitespace if !line => spaces += raw.len(),
            kind if kind.is_trivia() => {}
            _ => {
                if !line {
                    if indents.last().unwrap() < &spaces {
                        indents.push(spaces);
                    } else {
                        while indents.last().unwrap() > &spaces {
                            indents.pop();
                        }
                        assert_eq!(indents.last(), Some(&spaces), "invalid reference dedent");
                    }
                    if indents.len() > 1 {
                        tokens.push("  ".repeat(indents.len() - 1));
                    }
                    line = true;
                }
                if token.kind == K::String {
                    let width = raw.find('"').unwrap() + 1;
                    literal
                        .get_or_insert_with(String::new)
                        .push_str(&raw[width..raw.len() - width]);
                    continue;
                }
                emit_literal(&mut tokens, &mut literal);
                if matches!(token.kind, K::RightBrace | K::Comma)
                    && tokens.last().is_some_and(|s| s == "/line")
                {
                    tokens.pop();
                }
                match token.kind {
                    K::LeftParen | K::LeftBrace => pairs.push(token.kind),
                    K::RightParen => assert_eq!(pairs.pop(), Some(K::LeftParen)),
                    K::RightBrace => assert_eq!(pairs.pop(), Some(K::LeftBrace)),
                    _ => {}
                }
                tokens.push(raw.to_owned());
            }
        }
    }
    assert!(pairs.is_empty());
    if line {
        emit_literal(&mut tokens, &mut literal);
        tokens.push("\n".into());
    }
    tokens
}

fn emit_literal(tokens: &mut Vec<String>, literal: &mut Option<String>) {
    if let Some(text) = literal.take() {
        tokens.push("\"".into());
        if text.is_empty() {
            tokens.push("/empty-string".into());
            return;
        }
        let n = text.len();
        let data = text
            .replace('\\', "\\5C")
            .replace('"', "\\22")
            .replace('\n', "\\0A");
        tokens.push(format!(
            "private constant {{i64, [{n} x i8]}} {{i64 {n}, [{n} x i8] c\"{data}\"}}, align 8\n"
        ));
    }
}
