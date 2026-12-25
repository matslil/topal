//! Full private-image integration. These tests never imply public admission.
use super::*;
use std::{
    fs,
    path::{Path, PathBuf},
};

fn prepare_fixture(mode: Mode) -> PathBuf {
    prepare_fixture_selected(mode, false)
}

pub(super) fn prepare_fixture_selected(mode: Mode, source: bool) -> PathBuf {
    prepare_fixture_configured(mode, source, None, false, false, None, false, None, false)
}

pub(super) fn prepare_provider_fixture(selection: syscall_context::Selection) -> PathBuf {
    prepare_fixture_configured(
        Mode::UserspaceFault,
        true,
        Some(selection),
        false,
        false,
        None,
        false,
        None,
        false,
    )
}

pub(super) fn prepare_returned_resource_fixture() -> PathBuf {
    prepare_fixture_configured(
        Mode::UserspaceFault,
        true,
        Some(syscall_context::Selection::Healthy),
        true,
        false,
        None,
        false,
        None,
        false,
    )
}

pub(super) fn prepare_returned_adoption_fixture() -> PathBuf {
    prepare_fixture_configured(
        Mode::UserspaceFault,
        true,
        Some(syscall_context::Selection::Healthy),
        true,
        true,
        None,
        false,
        None,
        false,
    )
}

pub(super) fn prepare_returned_rejection_fixture(
    selection: returned_rejection::Selection,
) -> PathBuf {
    prepare_fixture_configured(
        Mode::UserspaceFault,
        true,
        Some(syscall_context::Selection::Healthy),
        true,
        true,
        Some(selection),
        false,
        None,
        false,
    )
}

pub(super) fn prepare_returned_content_fixture() -> PathBuf {
    prepare_fixture_configured(
        Mode::UserspaceFault, true, Some(syscall_context::Selection::Healthy),
        true, true, None, true, None, false,
    )
}

pub(super) fn prepare_returned_writer_fixture(selection: returned_writers::Selection) -> PathBuf {
    prepare_fixture_configured(
        Mode::UserspaceFault, true, Some(syscall_context::Selection::Healthy),
        true, true, None, true, Some(selection), false,
    )
}

pub(super) fn prepare_entry_anchor_fixture() -> PathBuf {
    prepare_fixture_configured(
        Mode::UserspaceFault,true,Some(syscall_context::Selection::Healthy),
        true,true,None,true,Some(returned_writers::Selection::Healthy),true,
    )
}

fn prepare_fixture_configured(
    mode: Mode,
    source: bool,
    provider_failure: Option<syscall_context::Selection>,
    returned_resource: bool,
    returned_adoption: bool,
    returned_rejection: Option<returned_rejection::Selection>,
    returned_content: bool,
    returned_writers: Option<returned_writers::Selection>,
    entry_anchor: bool,
) -> PathBuf {
    prepare_fixture_with_view(mode,source,provider_failure,returned_resource,returned_adoption,
        returned_rejection,returned_content,returned_writers,entry_anchor,ViewMode::None)
}

pub(super) fn prepare_normalized_view_fixture() -> PathBuf {
    prepare_fixture_with_view(Mode::UserspaceFault,true,Some(syscall_context::Selection::Healthy),
        true,true,None,true,Some(returned_writers::Selection::Healthy),true,ViewMode::View)
}

#[derive(Clone,Copy)]
enum ViewMode {None,View,Phase,Terminal(returned_native::Case),Reentry,Record(super::record_reentry::Case),Retained(super::retained_native::Case)}

pub(super) fn prepare_retained_native_fixture(case: super::retained_native::Case) -> PathBuf {
    prepare_fixture_with_view(Mode::UserspaceFault,true,Some(syscall_context::Selection::Healthy),
        true,true,None,true,Some(returned_writers::Selection::Healthy),true,ViewMode::Retained(case))
}

pub(super) fn prepare_record_reentry_fixture(case: super::record_reentry::Case) -> PathBuf {
    prepare_fixture_with_view(Mode::UserspaceFault,true,Some(syscall_context::Selection::Healthy),
        true,true,None,true,Some(returned_writers::Selection::Healthy),true,ViewMode::Record(case))
}

pub(super) fn prepare_terminal_reentry_fixture() -> PathBuf {
    prepare_fixture_with_view(Mode::UserspaceFault,true,Some(syscall_context::Selection::Healthy),
        true,true,None,true,Some(returned_writers::Selection::Healthy),true,ViewMode::Reentry)
}

pub(super) fn prepare_returned_native_fixture(case: returned_native::Case) -> PathBuf {
    prepare_fixture_with_view(Mode::UserspaceFault,true,Some(syscall_context::Selection::Healthy),
        true,true,None,true,Some(returned_writers::Selection::Healthy),true,ViewMode::Terminal(case))
}

pub(super) fn prepare_phase_selection_fixture() -> PathBuf {
    prepare_fixture_with_view(Mode::UserspaceFault,true,Some(syscall_context::Selection::Healthy),
        true,true,None,true,Some(returned_writers::Selection::Healthy),true,ViewMode::Phase)
}

fn prepare_fixture_with_view(
    mode: Mode,
    source: bool,
    provider_failure: Option<syscall_context::Selection>,
    returned_resource: bool,
    returned_adoption: bool,
    returned_rejection: Option<returned_rejection::Selection>,
    returned_content: bool,
    returned_writers: Option<returned_writers::Selection>,
    entry_anchor: bool,
    view: ViewMode,
) -> PathBuf {
    let normalized_view=!matches!(view,ViewMode::None);
    let phase_selection=matches!(view,ViewMode::Phase);
    let terminal_reentry=matches!(view,ViewMode::Reentry);
    let record_reentry=if let ViewMode::Record(case)=view {Some(case)} else {None};
    let retained_native=if let ViewMode::Retained(case)=view {Some(case)} else {None};
    let returned_native=if let ViewMode::Terminal(case)=view {Some(case)} else if terminal_reentry || record_reentry.is_some() || retained_native.is_some() {Some(returned_native::Case::Returned)} else {None};
    let repo = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let work = repo.join(format!(
        "linux-kernel/.cache/x86_64/boot-domain-{}-{nonce}",
        std::process::id()
    ));
    fs::create_dir_all(&work).unwrap();
    let tools = crate::LlvmTools::discover(None).unwrap();
    let image = if matches!(
        provider_failure,
        Some(
            syscall_context::Selection::SyscallFatal
                | syscall_context::Selection::RejectedSyscallContext
        )
    ) {
        crate::systems_user_extent::source_fixture::build_boot_domain_syscall(&work, &tools)
    } else if provider_failure.is_some() {
        crate::systems_user_extent::source_fixture::build(&work, &tools)
    } else if mode == Mode::UserspaceFault {
        crate::systems_user_extent::source_fixture::build_boot_domain(&work, &tools)
    } else {
        crate::systems_user_extent::source_fixture::build(&work, &tools)
    };
    let (seed, mut actual) =
        crate::systems_frame_target::root_tests::prepare_image_backing_fixture(&image, &work, None);
    let mut attempts =
        vec![serde_json::json!({"build":seed,"seed_only":true,"loaded_during_sizing":false})];
    for _ in 0..6 {
        let plan = if let Some(case)=retained_native {
            crate::systems_image_backing::Plan::for_retained_native(&actual,case)
        } else if let Some(case)=record_reentry {
            crate::systems_image_backing::Plan::for_record_reentry(&actual,case)
        } else if terminal_reentry {
            crate::systems_image_backing::Plan::for_terminal_reentry(&actual)
        } else if let Some(case)=returned_native {
            crate::systems_image_backing::Plan::for_returned_native(&actual,case)
        } else if phase_selection {
            crate::systems_image_backing::Plan::for_phase_selection(&actual)
        } else if normalized_view {
            crate::systems_image_backing::Plan::for_normalized_view(&actual)
        } else if entry_anchor {
            crate::systems_image_backing::Plan::for_entry_anchor(&actual)
        } else if let Some(selection) = returned_writers {
            crate::systems_image_backing::Plan::for_returned_writers(&actual, selection)
        } else if returned_content {
            crate::systems_image_backing::Plan::for_returned_content(&actual)
        } else if let Some(selection) = returned_rejection {
            crate::systems_image_backing::Plan::for_returned_rejection(&actual, selection)
        } else if returned_adoption {
            crate::systems_image_backing::Plan::for_returned_adoption(&actual)
        } else if returned_resource {
            crate::systems_image_backing::Plan::for_returned_resource(&actual)
        } else if let Some(selection) = provider_failure {
            crate::systems_image_backing::Plan::for_provider_failure(&actual, selection)
        } else if source {
            crate::systems_image_backing::Plan::for_source_participants(&actual, mode)
        } else {
            crate::systems_image_backing::Plan::for_domain_failure(&actual, mode)
        }
        .unwrap();
        let (candidate, layout) =
            crate::systems_frame_target::root_tests::prepare_image_backing_fixture(
                &image,
                &work,
                Some(&plan),
            );
        let matched = plan.matches(&layout).unwrap();
        attempts.push(serde_json::json!({"build":candidate,"matched_final_partition_and_template":matched,"pages":plan.pages(),"loaded_during_sizing":false}));
        fs::write(
            work.join("sizing-attempts.json"),
            serde_json::to_vec_pretty(&attempts).unwrap(),
        )
        .unwrap();
        if matched {
            let bind = if retained_native.is_some() {contract_retained} else if entry_anchor {contract_anchored} else {contract};
            let mut record = bind(
                &fs::read(candidate.join("kernel.elf")).unwrap(),
                &layout,
                mode,
            )
            .unwrap();
            if source {
                record["source_lowering"] = super::source_lowering::binding(&candidate);
            }
            if let Some(selection) = provider_failure {
                record["schema"] = "topal.boot-domain.provider-fatal.x86_64/1".into();
                record["provider_failure"] = serde_json::json!({
                    "selection":selection as u64,
                    "rule":"TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001",
                    "bootstrap_reason":syscall_context::BOOTSTRAP_REASON,
                    "syscall_reason":syscall_context::SYSCALL_REASON,
                    "runtime":syscall_context::ROLE,
                    "constructor":syscall_context::CONSTRUCTOR_ROLE,
                    "native_qualified":false,
                    "remaining":"Actual producer, stack/resource/session and full selected native entry evidence"
                });
            }
            if returned_resource {
                record["schema"] = "topal.boot-domain.returned-storage-fixture.x86_64/1".into();
                let inputs: serde_json::Value = serde_json::from_slice(
                    &fs::read(candidate.join("linked-inputs.json")).unwrap(),
                )
                .unwrap();
                record["returned_resource"] = returned_resource::contract(
                    &fs::read(candidate.join("kernel.elf")).unwrap(),
                    &layout,
                    &fs::read(candidate.join(format!("linked-inputs/{TABLE_ROLE}.o"))).unwrap(),
                    &inputs,
                )
                .unwrap();
            }
            if returned_adoption {
                record["schema"] = "topal.boot-domain.returned-adoption-fixture.x86_64/1".into();
                record["returned_adoption"] = super::returned_adoption::contract();
                record["provider_failure"]["constructor"] = super::returned_adoption::ROLE.into();
            }
            if let Some(selection) = returned_rejection {
                record["schema"] = "topal.boot-domain.returned-rejection-fixture.x86_64/1".into();
                record["returned_rejection"] = super::returned_rejection::contract(selection);
                record["returned_adoption"]["constructor"] = super::returned_rejection::ROLE.into();
                record["provider_failure"]["constructor"] = super::returned_rejection::ROLE.into();
            }
            if returned_content {
                record["schema"] = "topal.boot-domain.returned-content-fixture.x86_64/1".into();
                record["returned_content"] = super::returned_content::contract();
                record["returned_adoption"]["constructor"] = super::returned_content::ROLE.into();
                record["provider_failure"]["constructor"] = super::returned_content::ROLE.into();
            }
            if let Some(selection) = returned_writers {
                record["schema"] = "topal.boot-domain.returned-writer-fixture.x86_64/1".into();
                record["returned_writers"] = super::returned_writers::contract(selection);
                record["provider_failure"]["runtime"] = super::returned_writers::ROLE.into();
            }
            if entry_anchor {
                record["schema"]="topal.boot-domain.entry-anchor-fixture.x86_64/1".into();
                record["entry_anchor"]=if retained_native.is_some() {super::retained_native::entry_contract()} else if record_reentry.is_some() {super::record_reentry::entry_contract()} else if terminal_reentry {super::terminal_reentry::entry_contract()} else if returned_native.is_some() {super::returned_native::entry_contract()} else if phase_selection {super::phase_selection::entry_contract()} else if normalized_view {super::normalized_view::entry_contract()} else {super::entry_anchor::contract()};
                for key in ["provider_failure","returned_adoption","returned_content"] {
                    record[key]["constructor"]=super::entry_anchor::CONSTRUCTOR_ROLE.into();
                }
                let adapter:serde_json::Value=serde_json::from_slice(&fs::read(candidate.join(
                    format!("{}-component.json",if retained_native.is_some() {super::retained_native::ADAPTER} else if record_reentry.is_some() {super::record_reentry::ADAPTER} else if terminal_reentry {super::terminal_reentry::ADAPTER} else if returned_native.is_some() {super::returned_native::ADAPTER} else if phase_selection {super::phase_selection::ADAPTER} else if normalized_view {super::normalized_view::ROLE} else {super::entry_anchor::ROLE}))).unwrap()).unwrap();
                let runtime:serde_json::Value=serde_json::from_slice(&fs::read(candidate.join(
                    format!("{}-component.json",if retained_native.is_some() {super::retained_native::ROLE} else if record_reentry.is_some() {super::record_reentry::ROLE} else if terminal_reentry {super::terminal_reentry::ROLE} else if returned_native.is_some() {super::returned_native::ROLE} else if phase_selection {super::phase_selection::ROLE} else if normalized_view {super::returned_view::ROLE} else {super::returned_writers::ROLE}))).unwrap()).unwrap();
                let combined=adapter["adapter_stack_bytes"].as_u64().unwrap()
                    .checked_add(runtime["conservative_stack_bytes"].as_u64().unwrap()).unwrap();
                assert!(combined<=if retained_native.is_some() {3968} else {4096},"entry adapter exceeds its complete runtime budget");
                record["entry_anchor"]["combined_runtime_stack_bytes"]=combined.into();
            }
            if normalized_view {
                record["schema"]="topal.boot-domain.normalized-view-fixture.x86_64/1".into();
                record["normalized_view"]=super::normalized_view::contract();
                record["provider_failure"]["runtime"]=super::returned_view::ROLE.into();
                record["returned_writers"]["runtime"]=super::returned_view::ROLE.into();
            }
            if phase_selection {
                record["schema"]="topal.boot-domain.phase-selection-fixture.x86_64/1".into();
                record.as_object_mut().unwrap().remove("normalized_view");
                record["phase_selection"]=super::phase_selection::contract();
                record["provider_failure"]["runtime"]=super::phase_selection::ROLE.into();
                record["returned_writers"]["runtime"]=super::phase_selection::ROLE.into();
            }
            if let Some(case)=returned_native {
                record["schema"]="topal.boot-domain.returned-native-fixture.x86_64/1".into();
                record.as_object_mut().unwrap().remove("normalized_view");
                record["returned_native"]=super::returned_native::contract(case);
                record["provider_failure"]["runtime"]=super::returned_native::ROLE.into();
                record["returned_writers"]["runtime"]=super::returned_native::ROLE.into();
            }
            if terminal_reentry {
                record["schema"]="topal.boot-domain.terminal-reentry-fixture.x86_64/1".into();
                record["terminal_reentry"]=super::terminal_reentry::contract();
                for key in ["returned_native","provider_failure","returned_writers"] {
                    record[key]["runtime"]=super::terminal_reentry::ROLE.into();
                }
                record["returned_native"]["adapter"]=super::terminal_reentry::ADAPTER.into();
            }
            if let Some(case)=record_reentry {
                record["schema"]="topal.boot-domain.record-reentry-fixture.x86_64/1".into();
                record["record_reentry"]=super::record_reentry::contract(case);
                for key in ["returned_native","provider_failure","returned_writers"] {
                    record[key]["runtime"]=super::record_reentry::ROLE.into();
                }
                record["returned_native"]["adapter"]=super::record_reentry::ADAPTER.into();
            }
            if let Some(case)=retained_native {
                record["schema"]="topal.boot-domain.retained-native-fixture.x86_64/1".into();
                record["retained_native"]=super::retained_native::contract(case);
                for key in ["returned_native","provider_failure","returned_writers"] {
                    record[key]["runtime"]=super::retained_native::ROLE.into();
                }
                record["returned_native"]["adapter"]=super::retained_native::ADAPTER.into();
            }
            fs::write(
                candidate.join("boot-domain-contract.json"),
                serde_json::to_vec_pretty(&record).unwrap(),
            )
            .unwrap();
            let binding: serde_json::Value = serde_json::from_slice(
                &fs::read(candidate.join("image-backing-bindings.json")).unwrap(),
            )
            .unwrap();
            let mut plan_binding = serde_json::json!({
                "kernel_sha256":layout.kernel_sha256,"layout":layout,"bindings":binding,
                "retained":true,"startup_storage":true,"participant_backing":true,"entry_experiment":true,
                "participant_continuation":true,"domain_failure":true,"matched_final_partition_and_template":true,
                "source_initialization_certified":false,"protected_context":false,"production_qualified":false});
            if source {
                plan_binding["source_operations_lowered"] = true.into();
            }
            if let Some(selection) = provider_failure {
                plan_binding["provider_failure"] = (selection as u64).into();
            }
            if returned_resource {
                plan_binding["returned_resource"] = true.into();
            }
            if returned_adoption {
                plan_binding["returned_adoption"] = true.into();
            }
            if let Some(selection) = returned_rejection {
                plan_binding["returned_rejection"] = (selection as u64).into();
            }
            if returned_content {
                plan_binding["returned_content"] = true.into();
            }
            if let Some(selection) = returned_writers {
                plan_binding["returned_writers"] = (selection as u64).into();
            }
            if entry_anchor {plan_binding["entry_anchor"]=true.into();}
            if normalized_view {plan_binding["normalized_view"]=true.into();}
            if phase_selection {plan_binding["phase_selection"]=true.into();}
            if let Some(case)=returned_native {plan_binding["returned_native"]=(case as u64).into();}
            if terminal_reentry {plan_binding["terminal_reentry"]=true.into();}
            if let Some(case)=record_reentry {plan_binding["record_reentry"]=(case as u8).into();}
            if let Some(case)=retained_native {plan_binding["retained_native"]=(case as u8).into();}
            fs::write(
                candidate.join("image-tables-plan-binding.json"),
                serde_json::to_vec_pretty(&plan_binding).unwrap(),
            )
            .unwrap();
            if provider_failure.is_some() {
                if matches!(
                    provider_failure,
                    Some(
                        syscall_context::Selection::SyscallFatal
                            | syscall_context::Selection::RejectedSyscallContext
                    )
                ) {
                    fs::copy(
                        work.join("source-user.elf"),
                        candidate.join("provider-fatal-user-linked.elf"),
                    )
                    .unwrap();
                }
                if !returned_resource {
                    bind_provider_fixture(&candidate, &work, &repo);
                }
            }
            eprintln!("final retained domain candidate: {}", candidate.display());
            return candidate;
        }
        actual = layout;
    }
    panic!("retained domain layout did not converge; no candidate loaded");
}

fn bind_provider_fixture(build: &Path, source_work: &Path, repo: &Path) {
    // Static binding is mandatory before a future native diagnostic can load
    // this image. It grants no live producer, stack or current-context witness.
    let reader = r#"
import hashlib,json,sys
from pathlib import Path
repository,build,source_work=map(Path,sys.argv[1:])
sys.path.insert(0,str(repository/'linux-kernel/tools/user-memory'))
from boot_domain_process_producer import decode_failure_site,bind_boot_resource,bind_application
from boot_participant_source_lowering import check_inputs
kernel=(build/'kernel.elf').read_bytes()
contract=json.loads((build/'boot-domain-contract.json').read_text())
site=decode_failure_site(kernel,contract)
boot_bytes=(build/'kernel-image-boot-binding.json').read_bytes()
boot=bind_boot_resource(site['producer'],json.loads(boot_bytes))
source_inputs=check_inputs(contract,(build/'root.t').read_bytes(),(build/'root.o').read_bytes())
component_bytes=(build/'source-component.json').read_bytes()
application=None
if site['selection'] in [2,4]:
    application=bind_application((build/'static-elf-abi-fixture.elf').read_bytes(),
        (build/'provider-fatal-user-linked.elf').read_bytes(),json.loads(component_bytes),
        (repository/'linux-kernel/labs/qemu/x86_64/user_extent_boot_domain_syscall_cases.c').read_bytes())
record=dict(scope='Final source/code/producer/resource geometry binding only; no VM execution',
    site=site,boot_resource=boot,source_inputs=source_inputs,application=application,
    boot_binding_sha256=hashlib.sha256(boot_bytes).hexdigest(),
    source_component_sha256=hashlib.sha256(component_bytes).hexdigest(),
    linked_inputs_sha256=hashlib.sha256((build/'linked-inputs.json').read_bytes()).hexdigest(),
    native_execution=False,current_context_certified=False,privileged_stack_owned=False)
(build/'provider-fatal-static-binding.json').write_text(json.dumps(record,indent=2)+'\n')
"#;
    assert!(
        std::process::Command::new("python3")
            .args(["-B", "-c", reader])
            .arg(repo)
            .arg(build)
            .arg(source_work)
            .status()
            .unwrap()
            .success()
    );
}

#[test]
#[ignore = "requires bounded complete source/toolchain builds; no VM execution"]
fn provider_failure_selected_images_link_without_qualifying_native_contexts() {
    use syscall_context::Selection as S;
    for selection in [
        S::Healthy,
        S::BootstrapFatal,
        S::SyscallFatal,
        S::UnreadySecondary,
        S::RejectedSyscallContext,
    ] {
        let build = prepare_provider_fixture(selection);
        let contract: serde_json::Value =
            serde_json::from_slice(&fs::read(build.join("boot-domain-contract.json")).unwrap())
                .unwrap();
        assert_eq!(
            contract["schema"],
            "topal.boot-domain.provider-fatal.x86_64/1"
        );
        assert_eq!(contract["provider_failure"]["selection"], selection as u64);
        assert_eq!(contract["provider_failure"]["native_qualified"], false);
        let inputs: serde_json::Value =
            serde_json::from_slice(&fs::read(build.join("linked-inputs.json")).unwrap()).unwrap();
        let roles = inputs.as_array().unwrap();
        for role in [syscall_context::ROLE, syscall_context::CONSTRUCTOR_ROLE] {
            assert_eq!(roles.iter().filter(|row| row["role"] == role).count(), 1);
        }
        assert!(
            !roles
                .iter()
                .any(|row| row["role"] == user_probe::ROLE || row["role"] == RUNTIME_ROLE)
        );
        eprintln!(
            "provider-failure build-only case {selection:?}: {}",
            build.display()
        );
    }
}

fn reconstruct_image(mode: Mode) {
    // TOPAL-SYSTEMS-BOOT-DOMAIN-CONTEXT-001. Build evidence only; no VM runs.
    use object::{Object as _, ObjectSymbol as _};
    let build = prepare_fixture(mode);
    let bytes = fs::read(build.join("kernel.elf")).unwrap();
    let file = object::File::parse(bytes.as_slice()).unwrap();
    for (symbol, size) in [(JOURNAL, 2048), (TABLE, 8192)] {
        assert_eq!(file.symbol_by_name(symbol).unwrap().size(), size);
    }
    for symbol in [
        HANDLER,
        ABORT,
        super::super::participant_continuation::bridge::CALL,
    ] {
        assert!(file.symbol_by_name(symbol).unwrap().is_definition());
    }
    let inputs: serde_json::Value =
        serde_json::from_slice(&fs::read(build.join("linked-inputs.json")).unwrap()).unwrap();
    let constructor = if mode == Mode::UserspaceFault {
        user_probe::ROLE
    } else {
        CONSTRUCTOR_ROLE
    };
    for role in [ROLE, RUNTIME_ROLE, constructor, TABLE_ROLE] {
        assert_eq!(
            inputs
                .as_array()
                .unwrap()
                .iter()
                .filter(|r| r["role"] == role)
                .count(),
            1
        );
    }
    let names = vec![
        "kernel.elf".to_string(),
        "bzImage".into(),
        "root.o".into(),
        "image-tables-domain.o".into(),
        format!("{constructor}.o"),
        "boot-domain-runtime.o".into(),
        "boot-domain-fault-entry.o".into(),
        "participant-continuation-bridge.o".into(),
        "boot-domain-contract.json".into(),
        "image-tables-plan-binding.json".into(),
    ];
    let artifacts = names
        .into_iter()
        .map(|name| {
            let data = fs::read(build.join(&name)).unwrap();
            (
                name,
                serde_json::json!({"bytes":data.len(),"sha256":crate::artifact::sha256(&data)}),
            )
        })
        .collect::<serde_json::Map<_, _>>();
    let record = serde_json::json!({"build":build,"mode":mode as u64,"artifacts":artifacts,
        "native_execution":false,"scope":"Complete image reconstruction and link inspection only"});
    let path = build.join("boot-domain-reconstruction.json");
    fs::write(&path, serde_json::to_vec_pretty(&record).unwrap()).unwrap();
    eprintln!("linked boot-domain reconstruction: {}", path.display());
}

#[test]
#[ignore = "requires bounded complete native toolchain build; does not execute a VM"]
fn boot_domain_failure_final_image_links_all_routes_and_retained_state() {
    reconstruct_image(Mode::Healthy);
}

#[test]
#[ignore = "requires bounded complete image reconstruction; does not execute a VM"]
fn boot_domain_context_reconstruct_kernel_image() {
    reconstruct_image(Mode::KernelFault);
}

#[test]
#[ignore = "requires bounded complete image reconstruction; does not execute a VM"]
fn boot_domain_context_reconstruct_user_image() {
    reconstruct_image(Mode::UserspaceFault);
}

#[test]
#[ignore = "requires bounded complete image reconstruction; does not execute a VM"]
fn boot_domain_context_reconstruct_unqualified_root_image() {
    reconstruct_image(Mode::UnqualifiedRoot);
}

#[test]
#[ignore = "requires bounded QEMU and complete toolchain; ordinary source-built workload"]
fn boot_domain_failure_healthy_domain_retains_routes_through_ordinary_execution() {
    let build = prepare_fixture(Mode::Healthy);
    let script = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../linux-kernel/labs/qemu/x86_64/boot_domain_inspect.py");
    let status = std::process::Command::new("python3")
        .arg(script)
        .arg(&build)
        .status()
        .unwrap();
    assert!(
        status.success(),
        "retained healthy domain VM: {}",
        build.display()
    );
}

#[test]
#[ignore = "requires bounded native QEMU and complete toolchain; compiler-owned AP fault"]
fn boot_domain_failure_real_kernel_fault_enters_both_terminal_routes() {
    let build = prepare_fixture(Mode::KernelFault);
    let script = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../linux-kernel/labs/qemu/x86_64/boot_domain_fault_inspect.py");
    let status = std::process::Command::new("python3")
        .arg(script)
        .arg(&build)
        .arg("--verify-halt")
        .status()
        .unwrap();
    assert!(
        status.success(),
        "retained domain fault VM: {}",
        build.display()
    );
}

#[test]
#[ignore = "requires bounded native QEMU; actual USER publication and AP kernel fault"]
fn boot_domain_failure_real_kernel_fault_interrupts_ordinary_userspace() {
    let build = prepare_fixture(Mode::UserspaceFault);
    let script = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../linux-kernel/labs/qemu/x86_64/boot_domain_fault_inspect.py");
    let status = std::process::Command::new("python3")
        .arg(script)
        .arg(&build)
        .args(["--verify-halt", "--userspace"])
        .status()
        .unwrap();
    assert!(
        status.success(),
        "retained domain USER fault VM: {}",
        build.display()
    );
}

#[test]
#[ignore = "requires bounded native QEMU; unqualified AP root remains pending"]
fn boot_domain_failure_unqualified_current_root_cannot_acknowledge_terminal_entry() {
    let build = prepare_fixture(Mode::UnqualifiedRoot);
    let script = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../linux-kernel/labs/qemu/x86_64/boot_domain_fault_inspect.py");
    let status = std::process::Command::new("python3")
        .arg(script)
        .arg(&build)
        .args(["--verify-halt", "--reject-context"])
        .status()
        .unwrap();
    assert!(
        status.success(),
        "unqualified current context VM: {}",
        build.display()
    );
}
