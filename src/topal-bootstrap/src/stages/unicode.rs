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

pub(super) fn check(compiler: &Path, application: &Path) {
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
