//! TOPAL-COMP-LLVM-001, TOPAL-COMPILER-O0-001, TOPAL-COMPILER-ARTIFACT-001.
//! Exercise publication with checked Topal input and no child processes.
use super::*;
use crate::{OptimizationRequest, TargetSelection, backend, frontend};

struct Workspace(PathBuf);

impl Drop for Workspace {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

fn check_publication(emit: Emit, level: OptimizationLevel, failure: Option<&str>) {
    let work = Workspace(temporary_directory(&env::temp_dir()).unwrap());
    let stage = temporary_directory(&work.0).unwrap();
    let output = work.0.join("requested");
    let sidecar = metadata_path(&output);
    let options = CompileOptions {
        source_name: "value.t".into(),
        output: output.clone(),
        emit,
        llvm_tools: None,
        library_root: work.0.clone(),
        target: TargetSelection::default(),
        optimization: OptimizationRequest {
            level,
            ..OptimizationRequest::default()
        },
        standard_library: None,
        initial_user_image: None,
        static_user_image: None,
    };
    let tools = LlvmTools {
        directory: work.0.join("tools"),
        version: "22.1.6".into(),
    };
    let plan = OptimizationPlan::resolve(&options.target, &options.optimization).unwrap();
    let program = frontend::check("use language (version is v0.1)\ntrue\n", &work.0, None).unwrap();
    let (llvm, inputs) = backend::lower(program, &options.source_name);
    let original = llvm.as_bytes().to_vec();
    if failure.is_some() {
        fs::write(&output, b"prior output").unwrap();
        fs::write(&sidecar, b"prior metadata").unwrap();
    }

    let mut calls = Vec::new();
    let invoke = |command: &mut Command| {
        let name = Path::new(command.get_program())
            .file_name()
            .unwrap()
            .to_str()
            .unwrap();
        calls.push(name.to_owned());
        let args: Vec<_> = command.get_args().collect();
        let destination = Path::new(args.last().unwrap());
        assert_eq!(args[args.len() - 2], "-o");
        match name {
            "llvm-as" => {
                assert_eq!(Path::new(args[0]), stage.join("module.ll"));
                assert_eq!(fs::read(args[0]).unwrap(), original);
                assert_eq!(destination, stage.join("module.bc"));
            }
            "opt" => {
                let bitcode = Path::new(args[args.len() - 3]);
                assert_eq!(bitcode, stage.join("module.bc"));
                assert_eq!(fs::read(bitcode).unwrap(), b"assembled");
                assert_eq!(args[0], "-switch-to-lookup=false");
                if level == OptimizationLevel::O0 {
                    assert_eq!(args[1], "-passes=verify");
                    assert_eq!(args.len(), 5);
                    assert_eq!(destination, stage.join("verified.bc"));
                } else {
                    assert!(args[1].to_str().unwrap().ends_with("default<O2>,verify"));
                    assert_eq!(args[2], "-S");
                    assert_eq!(destination, stage.join("module.optimized.ll"));
                }
            }
            _ => panic!("unexpected downstream tool {name}"),
        }
        if failure == Some(name) {
            return Err(CompileError::Tool(format!("{name} rejected input")));
        }
        let bytes: &[u8] = if name == "llvm-as" {
            b"assembled"
        } else {
            b"verified"
        };
        fs::write(destination, bytes).unwrap();
        Ok(())
    };
    let result = materialize_in(inputs, llvm, &options, &plan, &tools, &stage, invoke);
    if failure == Some("llvm-as") {
        assert_eq!(calls, ["llvm-as"]);
    } else {
        assert_eq!(calls, ["llvm-as", "opt"]);
    }
    if let Some(name) = failure {
        assert_eq!(
            result.unwrap_err().to_string(),
            format!("{name} rejected input")
        );
        assert_eq!(fs::read(output).unwrap(), b"prior output");
        assert_eq!(fs::read(sidecar).unwrap(), b"prior metadata");
        assert!(!stage.join("published-output").exists());
        assert!(!stage.join("published-metadata").exists());
    } else {
        let metadata = result.unwrap();
        let bytes = fs::read(output).unwrap();
        assert_eq!(
            bytes,
            if level == OptimizationLevel::O0 {
                original
            } else {
                b"verified".to_vec()
            }
        );
        assert_eq!(fs::read(sidecar).unwrap(), metadata.encode().unwrap());
        metadata.validate_slice("llvm-ir", &bytes).unwrap();
    }
}

#[test]
fn text_keeps_the_requested_representation_after_verification() {
    for level in [OptimizationLevel::O0, OptimizationLevel::O2] {
        check_publication(Emit::LlvmIr, level, None);
    }
}

#[test]
fn llvm_failure_preserves_both_prior_files_and_stops_codegen() {
    for tool in ["llvm-as", "opt"] {
        for emit in [Emit::LlvmIr, Emit::Object, Emit::Executable] {
            check_publication(emit, OptimizationLevel::O0, Some(tool));
        }
        check_publication(Emit::LlvmIr, OptimizationLevel::O2, Some(tool));
    }
}
