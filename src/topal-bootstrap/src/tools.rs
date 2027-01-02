//! Native publication boundary. All intermediate files live beside the
//! requested output in a fresh private directory. Only rename after linking.
use std::fs::{self, DirBuilder};
use std::os::unix::fs::{DirBuilderExt, MetadataExt};
use std::path::{Path, PathBuf};
use std::process::Command;

fn run(command: &mut Command) -> Result<String, String> {
    let result = command.output().map_err(|e| format!("{command:?}: {e}"))?;
    if !result.status.success() {
        return Err(format!(
            "{command:?}: {}: {}",
            result.status,
            String::from_utf8_lossy(&result.stderr)
        ));
    }
    String::from_utf8(result.stdout).map_err(|e| e.to_string())
}

pub fn llvm() -> Result<PathBuf, String> {
    let lib = run(Command::new("rustc").args(["--print", "target-libdir"]))?;
    let bin = Path::new(lib.trim())
        .parent()
        .ok_or("missing Rust toolchain directory")?
        .join("bin");
    let mut version = None;
    for tool in ["llvm-as", "opt", "llc", "rust-lld"] {
        let mut command = Command::new(bin.join(tool));
        let marker = if tool == "rust-lld" {
            command.args(["-flavor", "gnu"]);
            "LLD "
        } else {
            "LLVM version "
        };
        let report = run(command.arg("--version"))?;
        let number = report
            .lines()
            .find_map(|line| line.trim().strip_prefix(marker))
            .and_then(|tail| tail.split_whitespace().next())
            .ok_or_else(|| format!("{tool} did not report its LLVM version"))?
            .split('-')
            .next()
            .unwrap();
        if !number.starts_with("22.") || version.as_deref().is_some_and(|v| v != number) {
            return Err(format!(
                "expected matching LLVM 22 tools, found {tool} {number}"
            ));
        }
        version = Some(number.to_owned());
    }
    Ok(bin)
}

pub struct Work(pub PathBuf, fs::File);

impl Work {
    pub fn reserve(parent: &Path) -> Result<Self, String> {
        for i in 1_u32.. {
            let path = parent.join(format!(".topal-bootstrap-{i}"));
            match DirBuilder::new().mode(0o700).create(&path) {
                Ok(()) => {
                    let handle = fs::File::open(&path).map_err(|e| e.to_string())?;
                    return Ok(Self(path, handle));
                }
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {}
                Err(e) => return Err(format!("cannot reserve work directory: {e}")),
            }
        }
        Err("no available work directory".into())
    }
}

impl Drop for Work {
    fn drop(&mut self) {
        let (Ok(original), Ok(current)) = (self.1.metadata(), fs::symlink_metadata(&self.0)) else {
            return;
        };
        if current.is_dir() && original.dev() == current.dev() && original.ino() == current.ino() {
            for name in [
                "compiler.ll",
                "compiler.bc",
                "verified.bc",
                "compiler.o",
                "compiler.t",
                "entry.s",
                "entry.o",
                "compiler",
                "application",
            ] {
                let _ = fs::remove_file(self.0.join(name));
            }
            let _ = fs::remove_dir(&self.0);
        }
    }
}

#[derive(Clone, Copy)]
pub enum Entry {
    Compiler(crate::check::Revision),
    #[cfg(test)]
    Closed,
    #[cfg(test)]
    Transform,
}

/// TOPAL-BOOT-001. Only the explicit self-build executes the supplied
/// compiler. Feed every stage the exact snapshot checked by stage zero.
/// Keep all intermediate compilers private until both comparisons pass.
pub fn self_host(first: &str, source: &str, output: &Path, entry: Entry) -> Result<(), String> {
    let work = Work::reserve(output.parent().ok_or("expected output filename")?)?;
    let compiler = work.0.join("compiler");
    let input = work.0.join("compiler.t");
    fs::write(&input, source).map_err(|e| format!("cannot store compiler source: {e}"))?;

    let rebuild = |module: &str, stage: u8| -> Result<String, String> {
        publish(module, &compiler, entry).map_err(|e| format!("building stage {stage}: {e}"))?;
        let file = fs::File::open(&input).map_err(|e| e.to_string())?;
        let ir = run(Command::new(&compiler).stdin(file))
            .map_err(|e| format!("running stage {stage}: {e}"))?;
        if !ir.starts_with(crate::emit::TARGET) {
            return Err(format!(
                "stage {stage} did not emit a compiler module for the target"
            ));
        }
        Ok(ir)
    };
    let second = rebuild(first, 1)?;
    let third = rebuild(&second, 2)?;
    if second != third {
        return Err("stage 2 and stage 3 modules differ".into());
    }
    let binary = || fs::read(&compiler).map_err(|e| format!("cannot read compiler: {e}"));
    let expected = binary()?;
    publish(&third, &compiler, entry).map_err(|e| format!("building stage 3: {e}"))?;
    if expected != binary()? {
        return Err("stage 2 and stage 3 binaries differ".into());
    }
    fs::rename(&compiler, output).map_err(|e| format!("cannot publish compiler: {e}"))
}

pub fn publish(module: &str, output: &Path, entry: Entry) -> Result<(), String> {
    let tools = llvm()?;
    let work = Work::reserve(output.parent().ok_or("expected output filename")?)?;
    let dir = &work.0;
    fs::write(dir.join("compiler.ll"), module).map_err(|e| e.to_string())?;
    fs::write(
        dir.join("entry.s"),
        include_str!("../platform/linux-x86_64.s"),
    )
    .map_err(|e| e.to_string())?;
    run(Command::new(tools.join("llvm-as")).current_dir(dir).args([
        "compiler.ll",
        "-o",
        "compiler.bc",
    ]))?;
    run(Command::new(tools.join("opt")).current_dir(dir).args([
        "-passes=verify",
        "compiler.bc",
        "-o",
        "verified.bc",
    ]))?;
    run(Command::new(tools.join("llc")).current_dir(dir).args([
        "-O0",
        "-filetype=obj",
        "-mtriple=x86_64-unknown-linux-gnu",
        "-mcpu=x86-64",
        "-relocation-model=pic",
        "--frame-pointer=all",
        "verified.bc",
        "-o",
        "compiler.o",
    ]))?;
    let mut assemble = Command::new("as");
    match entry {
        Entry::Compiler(revision) => {
            assemble.args(["--defsym", "TEXT_INPUT=1"]);
            if revision.utf8() {
                assemble.args(["--defsym", "UTF8_INPUT=1"]);
            }
            if revision == crate::check::Revision::Eight {
                assemble.args([
                    "--defsym",
                    &format!("SOURCE_BYTES={}", revision.source_bytes()),
                    "--defsym",
                    "ARENA_BYTES=268435456",
                ]);
            }
            if matches!(
                revision,
                crate::check::Revision::Seven | crate::check::Revision::Eight
            ) {
                assemble.args(["--defsym", "MODULE_BYTES=4194304"]);
            } else if revision == crate::check::Revision::Four || revision.diagnostics() {
                assemble.args(["--defsym", "MODULE_BYTES=2097152"]);
            }
            if revision.diagnostics() {
                assemble.args(["--defsym", "DIAGNOSTICS=1"]);
            }
        }
        #[cfg(test)]
        Entry::Transform => {
            assemble.args(["--defsym", "TEXT_INPUT=1", "--defsym", "RAW_RESULT=1"]);
        }
        #[cfg(test)]
        Entry::Closed => {}
    }
    run(assemble
        .current_dir(dir)
        .args(["--64", "entry.s", "-o", "entry.o"]))?;
    run(Command::new(tools.join("rust-lld")).current_dir(dir).args([
        "-flavor",
        "gnu",
        "-static",
        "--no-dynamic-linker",
        "-pie",
        "-e",
        "_start",
        "entry.o",
        "compiler.o",
        "-o",
        "compiler",
    ]))?;
    fs::rename(dir.join("compiler"), output).map_err(|e| format!("cannot publish compiler: {e}"))
}
