use std::env;
use std::fs;
use std::io::{self, BufRead, IsTerminal, Read, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;

use topal_interpreter::{EvaluationRequest, Interpreter};
use topal_language::interpreter::Session;
use topal_language::modules::declares_string_solver;
use topal_language::tracing::{JsonLines, TraceSink};
use topal_language::{LanguageVersion, UNICODE_VERSION};

mod test_runner;

enum Mode {
    Script,
    Interactive,
    Test,
}

struct Arguments {
    mode: Mode,
    source: Option<String>,
    language_version: Option<LanguageVersion>,
    library_root: PathBuf,
    input: Option<PathBuf>,
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("{message}");
            ExitCode::from(1)
        }
    }
}

fn run() -> Result<(), String> {
    let mut raw_arguments = env::args().skip(1).peekable();
    if raw_arguments
        .peek()
        .is_some_and(|argument| argument == "test")
    {
        raw_arguments.next();
        return test_runner::run(raw_arguments);
    }
    let arguments = parse_arguments(raw_arguments)?;
    if arguments.input.is_some() && matches!(arguments.mode, Mode::Interactive) {
        return Err("--input is available only in script and test modes".into());
    }
    match arguments.mode {
        Mode::Interactive => interactive(arguments.source.as_deref(), arguments.language_version),
        Mode::Script | Mode::Test => {
            if arguments.language_version.is_some() {
                return Err("--language-version supplies interactive context only; source files declare their own version".into());
            }
            let source_name = arguments.source.as_deref().unwrap_or("<stdin>");
            if arguments.input.is_some() && arguments.source.is_none() {
                return Err("--input requires a Topal source file".into());
            }
            let mut interpreter = Interpreter::new();
            if matches!(arguments.mode, Mode::Test) {
                let stderr = io::stderr();
                let mut trace = JsonLines::new(stderr.lock());
                evaluate_input(
                    &mut interpreter,
                    arguments.source.as_deref(),
                    source_name,
                    &arguments.library_root,
                    arguments.input.as_deref(),
                    &mut trace,
                )
            } else {
                evaluate_input(
                    &mut interpreter,
                    arguments.source.as_deref(),
                    source_name,
                    &arguments.library_root,
                    arguments.input.as_deref(),
                    &mut io::sink(),
                )
            }
        }
    }
}

fn parse_arguments(arguments: impl Iterator<Item = String>) -> Result<Arguments, String> {
    let mut mode = Mode::Script;
    let mut source = None;
    let mut language_version = None;
    let mut library_root =
        env::var_os("TOPAL_LIBRARY_ROOT").map_or_else(|| PathBuf::from("library"), PathBuf::from);
    let mut input = None;
    let mut arguments = arguments.peekable();
    while let Some(argument) = arguments.next() {
        match argument.as_str() {
            "--interactive" if matches!(mode, Mode::Script) => mode = Mode::Interactive,
            "--test" if matches!(mode, Mode::Script) => mode = Mode::Test,
            "--interactive" | "--test" => {
                return Err("--interactive and --test are mutually exclusive".into());
            }
            "--language-version" => {
                let value = arguments
                    .next()
                    .ok_or("--language-version requires a version such as v0.1")?;
                language_version = Some(
                    value
                        .parse::<LanguageVersion>()
                        .map_err(|error| format!("invalid language version `{value}`: {error}"))?,
                );
            }
            "--library-root" => {
                library_root = PathBuf::from(
                    arguments
                        .next()
                        .ok_or("--library-root requires a directory")?,
                );
            }
            "--input" => {
                input = Some(PathBuf::from(
                    arguments.next().ok_or("--input requires a data file")?,
                ));
            }
            "--help" => {
                println!(
                    "Usage: topal [--library-root DIR] [--input DATA] [--interactive [--language-version VERSION] | --test] [APPLICATION [INPUT]]\n       topal test [OPTIONS] [PATH...]\n\nWith no APPLICATION, source is read from standard input. APPLICATION INPUT is the ordinary application form: it evaluates APPLICATION, then calls its `solve` function with the complete UTF-8 INPUT file and prints only the result. --input DATA remains an explicit equivalent. `topal test` discovers and runs Topal test programs separately from Rust implementation tests. Source files declare their language and library dependencies."
                );
                std::process::exit(0);
            }
            "--version" => {
                println!(
                    "topal {} (highest language {}; Unicode {}.{}.{})",
                    env!("CARGO_PKG_VERSION"),
                    Session::highest_supported_language_version(),
                    UNICODE_VERSION.0,
                    UNICODE_VERSION.1,
                    UNICODE_VERSION.2
                );
                std::process::exit(0);
            }
            option if option.starts_with('-') => return Err(format!("unknown option: {option}")),
            path if source.is_none() => source = Some(path.to_owned()),
            path if input.is_none() => input = Some(PathBuf::from(path)),
            path => return Err(format!("unexpected application argument: {path}")),
        }
    }
    Ok(Arguments {
        mode,
        source,
        language_version,
        library_root,
        input,
    })
}

fn read_source(path: Option<&str>) -> Result<String, String> {
    if let Some(path) = path {
        fs::read_to_string(path).map_err(|error| format!("cannot read {path}: {error}"))
    } else {
        let mut source = String::new();
        io::stdin()
            .read_to_string(&mut source)
            .map_err(|error| format!("cannot read standard input: {error}"))?;
        Ok(source)
    }
}

fn interactive(
    source: Option<&str>,
    language_version: Option<LanguageVersion>,
) -> Result<(), String> {
    if source.is_some() {
        return Err("interactive mode does not accept a source file".into());
    }
    let stdin = io::stdin();
    let mut input = stdin.lock();
    let language_version =
        language_version.unwrap_or_else(Session::highest_supported_language_version);
    let mut session = Session::for_language_version(language_version)
        .map_err(|error| format!("unsupported language version `{language_version}`: {error}"))?;
    let terminal = io::stdin().is_terminal();
    let mut pending = String::new();
    loop {
        if terminal {
            print!("{}", if pending.is_empty() { "> " } else { "... " });
            io::stdout().flush().map_err(|error| error.to_string())?;
        }
        let mut line = String::new();
        if input
            .read_line(&mut line)
            .map_err(|error| error.to_string())?
            == 0
        {
            if !pending.is_empty() {
                match session.evaluate(&pending, &mut io::sink()) {
                    Ok(value) => println!("{value}"),
                    Err(error) => eprintln!("{}", error.render("<interactive>")),
                }
            }
            return Ok(());
        }
        if !pending.is_empty()
            && (line.trim().is_empty() || !line.chars().next().is_some_and(char::is_whitespace))
            && Session::awaits_dedent(&pending)
        {
            match session.evaluate(&pending, &mut io::sink()) {
                Ok(value) => println!("{value}"),
                Err(error) => eprintln!("{}", error.render("<interactive>")),
            }
            pending.clear();
        }
        if line.trim().is_empty() && pending.is_empty() {
            continue;
        }
        if pending.is_empty() && line.trim_start().starts_with('#') {
            continue;
        }
        pending.push_str(&line);
        if line.chars().next().is_some_and(char::is_whitespace) && Session::awaits_dedent(&pending)
        {
            continue;
        }
        match session.evaluate(&pending, &mut io::sink()) {
            Ok(value) => {
                println!("{value}");
                pending.clear();
            }
            Err(error)
                if matches!(
                    error.code.as_str(),
                    "E-UNTERMINATED-STRING"
                        | "E-EXPECTED-RPAREN"
                        | "E-EXPECTED-FUNCTION-BODY"
                        | "E-EMPTY-INTERFACE"
                        | "E-EXPECTED-INTERFACE-OPERATIONS"
                        | "E-EXPECTED-FOREACH-BODY"
                        | "E-UNSUPPORTED-GENERATOR-HEADER"
                        | "E-EXPECTED-INDENTED-GENERATOR-HEADER"
                        | "E-EXPECTED-GENERATOR-BODY"
                        | "E-EMPTY-UNION"
                        | "E-UNSUPPORTED-INCOMPLETE-DECISION"
                        | "E-INCOMPLETE-ERROR-CODE-DECISION"
                ) => {}
            Err(error) => {
                eprintln!("{}", error.render("<interactive>"));
                pending.clear();
            }
        }
    }
}

fn evaluate_and_print(
    interpreter: &mut Interpreter,
    source: &str,
    source_name: &str,
    library_root: Option<&Path>,
    input: Option<&str>,
    trace: &mut impl TraceSink,
) -> Result<(), String> {
    let value = interpreter
        .evaluate(
            EvaluationRequest {
                source,
                source_name,
                library_root,
                application_input: input,
            },
            trace,
        )
        .map_err(|error| error.to_string())?;
    println!("{value}");
    Ok(())
}

fn evaluate_input(
    interpreter: &mut Interpreter,
    path: Option<&str>,
    source_name: &str,
    library_root: &Path,
    input: Option<&Path>,
    trace: &mut impl TraceSink,
) -> Result<(), String> {
    if let Some(path) = path.filter(|path| Path::new(path).is_dir()) {
        return evaluate_directory(interpreter, Path::new(path), library_root, trace);
    }
    let source = read_source(path)?;
    if input.is_none() && path.is_some() && declares_string_solver(&source) {
        return Err(format!(
            "application `{source_name}` requires an input file\nusage: topal APPLICATION INPUT"
        ));
    }
    if let Some(input) = input {
        let input = fs::read_to_string(input)
            .map_err(|error| format!("cannot read {}: {error}", input.display()))?;
        evaluate_and_print(
            interpreter,
            &source,
            source_name,
            Some(library_root),
            Some(&input),
            trace,
        )
    } else {
        evaluate_and_print(
            interpreter,
            &source,
            source_name,
            Some(library_root),
            None,
            trace,
        )
    }
}

fn evaluate_directory(
    interpreter: &mut Interpreter,
    directory: &Path,
    library_root: &Path,
    trace: &mut impl TraceSink,
) -> Result<(), String> {
    interpreter
        .load_application(directory, Some(library_root), trace)
        .map_err(|error| error.to_string())?;
    let entry = directory.join("application.t");
    if !entry.is_file() {
        return Err(format!("{} has no application.t", directory.display()));
    }
    let source = fs::read_to_string(&entry)
        .map_err(|error| format!("cannot read {}: {error}", entry.display()))?;
    evaluate_and_print(
        interpreter,
        &source,
        &entry.display().to_string(),
        Some(library_root),
        None,
        trace,
    )
}
