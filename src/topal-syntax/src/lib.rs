//! Lossless, recovery-friendly Topal tokenization shared by language tools.

use topal_source::{
    SourceText, Span, is_decimal_digit, is_identifier_character, is_identifier_start, is_nfc,
};

mod documentation;
mod parser;
pub use documentation::{DocumentedDeclaration, DocumentedParameter, extract_documentation};
pub use parser::{
    AnonymousPattern, CallableKind, DecisionMatcher, DecisionRule, DiagnosticControlKind,
    Expression, FunctionClauses, FunctionParameter, InterfaceFunction, ParsedSource, ProductField,
    Statement, UnionAlternative, parse,
};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TokenKind {
    Whitespace,
    Newline,
    Comment,
    Documentation,
    Hashbang,
    Identifier,
    Discard,
    Boolean,
    Integer,
    Rational,
    Infinity,
    Version,
    String,
    LeftParen,
    RightParen,
    LeftBrace,
    RightBrace,
    LeftBracket,
    RightBracket,
    Comma,
    Colon,
    Arrow,
    Equals,
    Bang,
    NotEquals,
    Less,
    Greater,
    LessEqual,
    Compare,
    Range,
    RangeOpen,
    RangeInclusive,
    RangeOpenInclusive,
    Ellipsis,
    GreaterEqual,
    Plus,
    Minus,
    Star,
    Slash,
    SlashPercent,
    Percent,
    Caret,
    At,
    Dot,
    Unknown,
}

impl TokenKind {
    #[must_use]
    pub const fn is_trivia(self) -> bool {
        matches!(
            self,
            Self::Whitespace | Self::Newline | Self::Comment | Self::Documentation | Self::Hashbang
        )
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Token {
    pub kind: TokenKind,
    pub span: Span,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SyntaxDiagnostic {
    pub code: &'static str,
    pub span: Span,
    pub message: String,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct Lexed {
    pub tokens: Vec<Token>,
    pub diagnostics: Vec<SyntaxDiagnostic>,
}

#[must_use]
pub fn lex(source: &SourceText) -> Lexed {
    let text = source.as_str();
    let mut result = Lexed::default();
    let mut offset = 0;
    while offset < text.len() {
        let rest = &text[offset..];
        let (kind, length) = if offset == 0 && rest.starts_with("#!") {
            (TokenKind::Hashbang, rest.find('\n').unwrap_or(rest.len()))
        } else {
            let left_delimited = offset == 0
                || text[..offset]
                    .chars()
                    .next_back()
                    .is_some_and(is_token_boundary);
            next_token(rest, left_delimited)
        };
        let span = Span::new(offset, offset + length);
        result.tokens.push(Token { kind, span });
        if kind == TokenKind::Unknown {
            result.diagnostics.push(SyntaxDiagnostic {
                code: "E-UNKNOWN-TOKEN",
                span,
                message: "character does not begin a token in design-0".into(),
            });
        }
        if kind == TokenKind::String && !string_is_terminated(source.slice(span)) {
            result.diagnostics.push(SyntaxDiagnostic {
                code: "E-UNTERMINATED-STRING",
                span,
                message: "string literal has no matching closing delimiter".into(),
            });
        }
        if kind == TokenKind::Identifier && !is_nfc(source.slice(span)) {
            result.diagnostics.push(SyntaxDiagnostic {
                code: "E-NON-NFC-TOKEN",
                span,
                message: "source token is not Unicode Normalization Form C".into(),
            });
        }
        if kind == TokenKind::String
            && let Some(tag_span) = non_nfc_string_tag(source.slice(span), span.start)
        {
            result.diagnostics.push(SyntaxDiagnostic {
                code: "E-NON-NFC-TOKEN",
                span: tag_span,
                message: "string literal tag is not Unicode Normalization Form C".into(),
            });
        }
        offset += length;
    }
    result
}

fn next_token(rest: &str, left_delimited: bool) -> (TokenKind, usize) {
    let first = rest.chars().next().expect("nonempty source");
    match first {
        ' ' | '\t' => (
            TokenKind::Whitespace,
            take_while(rest, |c| matches!(c, ' ' | '\t')),
        ),
        '\n' => (TokenKind::Newline, 1),
        '#' if rest.starts_with("###") => (
            TokenKind::Documentation,
            rest.find('\n').unwrap_or(rest.len()),
        ),
        '#' if rest.starts_with("# ") => {
            (TokenKind::Comment, rest.find('\n').unwrap_or(rest.len()))
        }
        '#' => (TokenKind::Unknown, 1),
        '(' => (TokenKind::LeftParen, 1),
        ')' => (TokenKind::RightParen, 1),
        '{' => (TokenKind::LeftBrace, 1),
        '}' => (TokenKind::RightBrace, 1),
        '[' => (TokenKind::LeftBracket, 1),
        ']' => (TokenKind::RightBracket, 1),
        ',' => (TokenKind::Comma, 1),
        _ => {
            if let Some(length) = take_string(rest) {
                return (TokenKind::String, length);
            }
            next_nonstructural_token(rest, first, left_delimited)
        }
    }
}

fn next_nonstructural_token(rest: &str, first: char, left_delimited: bool) -> (TokenKind, usize) {
    match first {
        '+' | '-'
            if left_delimited
                && rest
                    .strip_prefix(if first == '+' {
                        "+Infinity"
                    } else {
                        "-Infinity"
                    })
                    .is_some_and(|remaining| {
                        remaining.chars().next().is_none_or(is_token_boundary)
                    }) =>
        {
            (TokenKind::Infinity, "+Infinity".len())
        }
        '-' if rest[1..].starts_with(|c: char| c.is_ascii_digit()) => {
            let (kind, length) = take_number(&rest[1..]);
            (kind, length + 1)
        }
        c if c.is_ascii_digit() => take_number(rest),
        'v' if rest[1..].starts_with(|character: char| character.is_ascii_digit()) => (
            TokenKind::Version,
            1 + take_while(&rest[1..], |character| {
                character.is_ascii_digit() || matches!(character, '.' | '-')
            }),
        ),
        'v' if rest[1..].starts_with(is_decimal_digit) => {
            (TokenKind::Unknown, take_identifier(rest))
        }
        c if is_decimal_digit(c) => (TokenKind::Unknown, take_identifier(rest)),
        _ if let Some(symbol) = left_delimited.then(|| standalone_symbol(rest)).flatten() => symbol,
        c if is_identifier_start(c) => {
            let length = take_identifier(rest);
            let kind = match &rest[..length] {
                "_" => TokenKind::Discard,
                "true" | "false" => TokenKind::Boolean,
                _ => TokenKind::Identifier,
            };
            (kind, length)
        }
        c => (TokenKind::Unknown, c.len_utf8()),
    }
}

fn take_identifier(text: &str) -> usize {
    take_while(text, is_identifier_character)
}

fn standalone_symbol(text: &str) -> Option<(TokenKind, usize)> {
    const SYMBOLS: &[(&str, TokenKind)] = &[
        ("<=>", TokenKind::Compare),
        ("...", TokenKind::Ellipsis),
        ("<..=", TokenKind::RangeOpenInclusive),
        ("<..", TokenKind::RangeOpen),
        ("..=", TokenKind::RangeInclusive),
        ("!=", TokenKind::NotEquals),
        ("..", TokenKind::Range),
        ("<=", TokenKind::LessEqual),
        (">=", TokenKind::GreaterEqual),
        ("->", TokenKind::Arrow),
        ("/%", TokenKind::SlashPercent),
        (":", TokenKind::Colon),
        ("=", TokenKind::Equals),
        ("!", TokenKind::Bang),
        ("<", TokenKind::Less),
        (">", TokenKind::Greater),
        ("+", TokenKind::Plus),
        ("-", TokenKind::Minus),
        ("*", TokenKind::Star),
        ("/", TokenKind::Slash),
        ("%", TokenKind::Percent),
        ("^", TokenKind::Caret),
        ("@", TokenKind::At),
        (".", TokenKind::Dot),
    ];

    SYMBOLS.iter().find_map(|(spelling, kind)| {
        text.strip_prefix(spelling)
            .is_some_and(|remaining| remaining.chars().next().is_none_or(is_token_boundary))
            .then_some((*kind, spelling.len()))
    })
}

fn is_token_boundary(character: char) -> bool {
    character.is_whitespace()
        || matches!(
            character,
            '"' | '#' | '(' | ')' | '{' | '}' | '[' | ']' | ','
        )
}

fn take_string(text: &str) -> Option<usize> {
    // TOPAL-SYN-STRING-001. A quote must immediately follow the
    // possible tag. Never search unrelated tokens for an opening.
    let opening = take_while(text, is_identifier_character);
    let (tag, rest) = text.split_at(opening);
    let after_opening = rest.strip_prefix('"')?;
    let closing = format!("\"{tag}");
    Some(
        after_opening
            .find(&closing)
            .map_or(text.len(), |offset| opening + 1 + offset + closing.len()),
    )
}

fn string_is_terminated(text: &str) -> bool {
    let Some(opening) = text.find('"') else {
        return false;
    };
    let tag = &text[..opening];
    text[opening + 1..].ends_with(&format!("\"{tag}"))
}

fn non_nfc_string_tag(text: &str, token_start: usize) -> Option<Span> {
    let opening = text.find('"')?;
    let tag = &text[..opening];
    (!tag.is_empty() && !is_nfc(tag)).then(|| Span::new(token_start, token_start + opening))
}

fn take_number(text: &str) -> (TokenKind, usize) {
    if text.starts_with("0b") || text.starts_with("0o") || text.starts_with("0x") {
        return (
            TokenKind::Integer,
            take_while(text, |character| {
                character.is_ascii_alphanumeric() || character == '_'
            }),
        );
    }
    let mut length = take_while(text, |character| {
        character.is_ascii_digit() || character == '_'
    });
    let mut rational = false;
    if text[length..].starts_with('.')
        && text[length + 1..]
            .chars()
            .next()
            .is_some_and(|character| character.is_ascii_digit())
    {
        rational = true;
        length += 1;
        length += take_while(&text[length..], |character| {
            character.is_ascii_digit() || character == '_'
        });
    }
    if text[length..].starts_with(['e', 'E']) {
        rational = true;
        length += 1;
        if text[length..].starts_with(['+', '-']) {
            length += 1;
        }
        length += take_while(&text[length..], |character| {
            character.is_ascii_digit() || character == '_'
        });
    }
    (
        if rational {
            TokenKind::Rational
        } else {
            TokenKind::Integer
        },
        length,
    )
}

fn take_while(text: &str, predicate: impl Fn(char) -> bool) -> usize {
    text.char_indices()
        .find_map(|(offset, character)| (!predicate(character)).then_some(offset))
        .unwrap_or(text.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn kinds(text: &str) -> Vec<TokenKind> {
        lex(&SourceText::new(text).unwrap())
            .tokens
            .into_iter()
            .map(|token| token.kind)
            .collect()
    }

    #[test]
    fn tokenizes_reserved_infinity_constants_without_splitting_their_signs() {
        assert_eq!(
            kinds("+Infinity -Infinity"),
            vec![
                TokenKind::Infinity,
                TokenKind::Whitespace,
                TokenKind::Infinity,
            ]
        );
        assert_eq!(
            kinds("+ Infinity"),
            vec![
                TokenKind::Plus,
                TokenKind::Whitespace,
                TokenKind::Identifier,
            ]
        );
        assert_eq!(
            kinds("1+Infinity"),
            vec![TokenKind::Integer, TokenKind::Identifier]
        );
    }

    #[test]
    fn preserves_trivia_and_symbolic_application() {
        assert_eq!(
            kinds("value + 2 # sum\n"),
            vec![
                TokenKind::Identifier,
                TokenKind::Whitespace,
                TokenKind::Plus,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Comment,
                TokenKind::Newline,
            ]
        );
        assert_eq!(
            kinds("#comment"),
            vec![TokenKind::Unknown, TokenKind::Identifier]
        );
    }

    #[test]
    fn tokenizes_fundamental_equality_as_a_callable_symbol() {
        assert_eq!(
            kinds("true = false"),
            vec![
                TokenKind::Boolean,
                TokenKind::Whitespace,
                TokenKind::Equals,
                TokenKind::Whitespace,
                TokenKind::Boolean,
            ]
        );
    }

    #[test]
    fn tokenizes_function_result_arrow_as_one_symbol() {
        assert_eq!(
            kinds("() -> Int"),
            vec![
                TokenKind::LeftParen,
                TokenKind::RightParen,
                TokenKind::Whitespace,
                TokenKind::Arrow,
                TokenKind::Whitespace,
                TokenKind::Identifier,
            ]
        );
    }

    #[test]
    fn tokenizes_parameter_classifier_colon() {
        assert_eq!(
            kinds("input : Int"),
            vec![
                TokenKind::Identifier,
                TokenKind::Whitespace,
                TokenKind::Colon,
                TokenKind::Whitespace,
                TokenKind::Identifier,
            ]
        );
    }

    #[test]
    fn selects_the_declared_inequality_symbol_as_one_token() {
        assert_eq!(
            kinds("1 != 2"),
            vec![
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::NotEquals,
                TokenKind::Whitespace,
                TokenKind::Integer,
            ]
        );
    }

    #[test]
    fn longest_matches_exact_ordering_symbols() {
        assert_eq!(
            kinds("1 < 2 <= 3 > 2 >= 1"),
            vec![
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Less,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::LessEqual,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Greater,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::GreaterEqual,
                TokenKind::Whitespace,
                TokenKind::Integer,
            ]
        );
    }

    #[test]
    fn distinguishes_signed_literal_from_prefix_minus() {
        assert_eq!(
            kinds("-42 - 42"),
            vec![
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Minus,
                TokenKind::Whitespace,
                TokenKind::Integer,
            ]
        );
    }

    #[test]
    fn reserves_complete_boolean_literal_spellings() {
        assert_eq!(
            kinds("true false true-value"),
            vec![
                TokenKind::Boolean,
                TokenKind::Whitespace,
                TokenKind::Boolean,
                TokenKind::Whitespace,
                TokenKind::Identifier,
            ]
        );
    }

    #[test]
    fn reserves_the_complete_discard_spelling() {
        let source = SourceText::new("_ _value").unwrap();
        let kinds = lex(&source)
            .tokens
            .into_iter()
            .filter(|token| !token.kind.is_trivia())
            .map(|token| token.kind)
            .collect::<Vec<_>>();
        assert_eq!(kinds, [TokenKind::Discard, TokenKind::Identifier]);
    }

    #[test]
    fn distinguishes_rational_literals_from_operators_and_based_digits() {
        assert_eq!(
            kinds("-1.25e+3 + 0xCAFE"),
            vec![
                TokenKind::Rational,
                TokenKind::Whitespace,
                TokenKind::Plus,
                TokenKind::Whitespace,
                TokenKind::Integer
            ]
        );
    }

    #[test]
    fn tokenizes_ordinary_tagged_and_multiline_strings_losslessly() {
        assert_eq!(kinds("\"plain\\n{value}\""), vec![TokenKind::String]);
        assert_eq!(
            kinds("text\"a \"quote\" and\nnewline\"text"),
            vec![TokenKind::String]
        );
    }

    #[test]
    fn string_tags_stop_at_the_first_non_tag_character() {
        // TOPAL-SYN-STRING-001, TOPAL-SYN-LEX-001. A digit may begin
        // a tag. Neither a preceding name nor punctuation may cross
        // intervening layout or a structural delimiter to join it.
        let input = "name (٧λ\"a \"b\"\nc\"٧λ)\n12 , ---\"x\"---";
        let source = SourceText::new(input).unwrap();
        let lexed = lex(&source);
        assert!(lexed.diagnostics.is_empty());
        let tokens: Vec<_> = lexed
            .tokens
            .iter()
            .filter(|t| !t.kind.is_trivia())
            .map(|t| (t.kind, source.slice(t.span)))
            .collect();
        assert_eq!(
            tokens,
            [
                (TokenKind::Identifier, "name"),
                (TokenKind::LeftParen, "("),
                (TokenKind::String, "٧λ\"a \"b\"\nc\"٧λ"),
                (TokenKind::RightParen, ")"),
                (TokenKind::Integer, "12"),
                (TokenKind::Comma, ","),
                (TokenKind::String, "---\"x\"---"),
            ]
        );
    }

    #[test]
    fn retains_unterminated_string_for_recovery() {
        let source = SourceText::new("tag\"unfinished").unwrap();
        let lexed = lex(&source);
        assert_eq!(lexed.tokens[0].kind, TokenKind::String);
        assert_eq!(lexed.diagnostics[0].code, "E-UNTERMINATED-STRING");
    }

    #[test]
    fn rejects_non_nfc_identifier_and_literal_tag_but_preserves_contents() {
        let source =
            SourceText::new("e\u{301} tag\u{301}\"e\u{301}\"tag\u{301} \"e\u{301}\"").unwrap();
        let lexed = lex(&source);
        assert_eq!(
            lexed
                .diagnostics
                .iter()
                .map(|diagnostic| diagnostic.code)
                .collect::<Vec<_>>(),
            vec!["E-NON-NFC-TOKEN", "E-NON-NFC-TOKEN"]
        );
    }

    #[test]
    fn accepts_printable_symbols_anywhere_in_identifiers() {
        let source = SourceText::new("empty? value?? _? left+right 🙂").unwrap();
        let lexed = lex(&source);
        assert_eq!(source.slice(lexed.tokens[0].span), "empty?");
        assert_eq!(lexed.tokens[0].kind, TokenKind::Identifier);
        assert_eq!(source.slice(lexed.tokens[2].span), "value??");
        assert_eq!(source.slice(lexed.tokens[4].span), "_?");
        assert_eq!(source.slice(lexed.tokens[6].span), "left+right");
        assert_eq!(source.slice(lexed.tokens[8].span), "🙂");
        assert!(lexed.diagnostics.is_empty());
    }

    #[test]
    fn rejects_identifiers_beginning_with_unicode_decimal_digits() {
        let source = SourceText::new("٧lives v٧.١").unwrap();
        let lexed = lex(&source);
        assert_eq!(lexed.tokens[0].kind, TokenKind::Unknown);
        assert_eq!(source.slice(lexed.tokens[0].span), "٧lives");
        assert_eq!(lexed.tokens[2].kind, TokenKind::Unknown);
        assert_eq!(source.slice(lexed.tokens[2].span), "v٧.١");
        assert_eq!(lexed.diagnostics.len(), 2);
    }

    #[test]
    fn recognizes_only_complete_delimited_operator_spellings() {
        assert_eq!(
            kinds("left + right left+right : field field:value ! bang!name ... path.name ."),
            vec![
                TokenKind::Identifier,
                TokenKind::Whitespace,
                TokenKind::Plus,
                TokenKind::Whitespace,
                TokenKind::Identifier,
                TokenKind::Whitespace,
                TokenKind::Identifier,
                TokenKind::Whitespace,
                TokenKind::Colon,
                TokenKind::Whitespace,
                TokenKind::Identifier,
                TokenKind::Whitespace,
                TokenKind::Identifier,
                TokenKind::Whitespace,
                TokenKind::Bang,
                TokenKind::Whitespace,
                TokenKind::Identifier,
                TokenKind::Whitespace,
                TokenKind::Ellipsis,
                TokenKind::Whitespace,
                TokenKind::Identifier,
                TokenKind::Whitespace,
                TokenKind::Dot,
            ]
        );

        let source = SourceText::new("1 + 2 1+ 2 1 +2 true+false").unwrap();
        let tokens = lex(&source)
            .tokens
            .into_iter()
            .filter(|token| !token.kind.is_trivia())
            .map(|token| (token.kind, source.slice(token.span)))
            .collect::<Vec<_>>();
        assert_eq!(
            tokens,
            vec![
                (TokenKind::Integer, "1"),
                (TokenKind::Plus, "+"),
                (TokenKind::Integer, "2"),
                (TokenKind::Integer, "1"),
                (TokenKind::Identifier, "+"),
                (TokenKind::Integer, "2"),
                (TokenKind::Integer, "1"),
                (TokenKind::Identifier, "+2"),
                (TokenKind::Identifier, "true+false"),
            ]
        );
    }

    #[test]
    fn tokenizes_percent_as_modulo_callable() {
        assert_eq!(
            kinds("17 % 5"),
            vec![
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Percent,
                TokenKind::Whitespace,
                TokenKind::Integer
            ]
        );
    }

    #[test]
    fn tokenizes_slash_percent_as_one_callable() {
        assert_eq!(
            kinds("17 /% 5"),
            vec![
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::SlashPercent,
                TokenKind::Whitespace,
                TokenKind::Integer,
            ]
        );
    }

    #[test]
    fn tokenizes_three_way_comparison_as_one_callable() {
        assert_eq!(
            kinds("1 <=> 2"),
            vec![
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Compare,
                TokenKind::Whitespace,
                TokenKind::Integer,
            ]
        );
    }

    #[test]
    fn tokenizes_each_range_bound_form_as_one_callable() {
        assert_eq!(
            kinds("0 .. 1 0 <.. 1 0 ..= 1 0 <..= 1"),
            vec![
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Range,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::RangeOpen,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::RangeInclusive,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::Whitespace,
                TokenKind::RangeOpenInclusive,
                TokenKind::Whitespace,
                TokenKind::Integer,
            ]
        );
    }

    #[test]
    fn tokenizes_exact_storage_size_suffixes() {
        assert_eq!(
            kinds("32[b] 4[B]"),
            vec![
                TokenKind::Integer,
                TokenKind::LeftBracket,
                TokenKind::Identifier,
                TokenKind::RightBracket,
                TokenKind::Whitespace,
                TokenKind::Integer,
                TokenKind::LeftBracket,
                TokenKind::Identifier,
                TokenKind::RightBracket,
            ]
        );
    }

    #[test]
    fn covers_every_source_byte() {
        let source = SourceText::new("#!/usr/bin/env topal\nα + \u{200b}").unwrap();
        let lexed = lex(&source);
        let reconstructed = lexed
            .tokens
            .iter()
            .map(|token| source.slice(token.span))
            .collect::<String>();
        assert_eq!(reconstructed, source.as_str());
        assert_eq!(lexed.diagnostics.len(), 1);
    }
}
