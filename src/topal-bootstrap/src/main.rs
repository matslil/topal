//! Build a native compiler from a single private-profile Topal source.
mod check;
mod emit;
mod runtime;
#[cfg(test)]
mod stages;
mod tools;

use std::env;
use std::fs;
use std::io::Read;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::process::ExitCode;

const PROFILE: &str = "bootstrap-compiler/8";

fn compiler_source(file: impl Read, revision: check::Revision) -> Result<String, String> {
    let limit = revision.source_bytes();
    let mut text = String::new();
    file.take((limit + 1) as u64)
        .read_to_string(&mut text)
        .map_err(|e| format!("cannot read compiler source: {e}"))?;
    if text.len() > limit {
        return Err(format!("compiler source exceeds {} MiB", limit >> 20));
    }
    Ok(text)
}

fn build() -> Result<(), String> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    let (self_host, profile, source, output) = match &args[..] {
        [profile, source, output] => (false, profile, source, output),
        [flag, profile, source, output] if flag == "--self-host" => (true, profile, source, output),
        _ => {
            return Err(format!(
                "usage: topal-bootstrap [--self-host] {PROFILE} COMPILER.t OUTPUT"
            ));
        }
    };
    let revision = match profile.to_str() {
        Some("bootstrap-compiler/1") => check::Revision::One,
        Some("bootstrap-compiler/2") => check::Revision::Two,
        Some("bootstrap-compiler/3") => check::Revision::Three,
        Some("bootstrap-compiler/4") => check::Revision::Four,
        Some("bootstrap-compiler/5") => check::Revision::Five,
        Some("bootstrap-compiler/6") => check::Revision::Six,
        Some("bootstrap-compiler/7") => check::Revision::Seven,
        Some(PROFILE) => check::Revision::Eight,
        _ => return Err(format!("unsupported compiler profile, expected {PROFILE}")),
    };
    let file = fs::File::open(source).map_err(|e| format!("cannot open compiler source: {e}"))?;
    let input = file.metadata().map_err(|e| e.to_string())?;
    if let Ok(existing) = fs::metadata(output)
        && (input.dev(), input.ino()) == (existing.dev(), existing.ino())
    {
        return Err("output would replace compiler source".into());
    }
    let text = compiler_source(file, revision)?;
    let program = check::for_revision(&text, revision)?;
    let module = emit::module(&program);
    let entry = tools::Entry::Compiler(revision);
    if self_host {
        tools::self_host(&module, &text, Path::new(output), entry)
    } else {
        tools::publish(&module, Path::new(output), entry)
    }
}

fn main() -> ExitCode {
    match build() {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("topal-bootstrap: {message}");
            ExitCode::FAILURE
        }
    }
}
