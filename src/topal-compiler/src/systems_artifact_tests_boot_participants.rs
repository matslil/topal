#[path = "../../../linux-kernel/tools/user-memory/boot_participant_source.rs"]
mod boot_participant_source;

#[test]
fn boot_participant_emission_cannot_ignore_an_unqualified_operation() {
    // TOPAL-SYSTEMS-BOOT-PARTICIPANT-SOURCE-001, direct internal emitter boundary.
    for operation in [
        CompilerSystemsOperation::InitializeBootParticipants {
            entry: topal_language::compiler::CompilerBootParticipantEntry::InitialProviderSelected,
            failure_message: "failed".into(),
        },
        CompilerSystemsOperation::RetainBootParticipantsForKernelLifetime,
    ] {
        let mut encoder = RootEncoder::default();
        let error = encode_operations(&mut encoder, &[operation])
            .unwrap_err()
            .to_string();
        assert!(error.contains("E-SYSTEMS-BOOT-PARTICIPANTS"), "{error}");
        assert!(encoder.bytes.is_empty());
        assert!(encoder.relocations.is_empty());
    }
}

#[test]
fn boot_participant_trace_records_a_requirement_without_predicting_cpu_arrival() {
    let source = boot_participant_source::with_boot_participants(SOURCE);
    let program = analyze_systems_for_compiler(
        &source,
        &CompilerSystemsTargetSelection::initial_x86_64_qemu(),
    )
    .unwrap();
    let trace = semantic_trace(&program).unwrap();
    let arrival = trace
        .iter()
        .find(|row| row.starts_with("topal.systems.boot-participants.initialize/1:"))
        .unwrap();
    assert_eq!(
        arrival,
        "topal.systems.boot-participants.initialize/1:entry=topal.systems.entry.boot-participant/1:requires-native-arrival:no-predicted-participants"
    );
    let retain = trace
        .iter()
        .find(|row| row.starts_with("topal.systems.boot-participants.retain-kernel-lifetime/1:"))
        .unwrap();
    assert!(retain.ends_with(":whole-entry-owners:kernel-lifetime:no-reclamation:no-activation"));
}

fn participant_source_layout() -> crate::SystemsKernelImageLayout {
    use crate::{SystemsKernelImageLayout, SystemsKernelImageRole as R, SystemsKernelImageSpan};
    SystemsKernelImageLayout {
        schema: "topal.kernel-image-layout.x86_64/1".into(),
        kernel_sha256: "compile-only, never native qualification".into(),
        minimum_granule: 4096,
        large_granule: 2097152,
        address_limit: 1073741824,
        spans: vec![
            SystemsKernelImageSpan {
                start: 0x200000,
                end: 0x201000,
                role: R::Immutable,
            },
            SystemsKernelImageSpan {
                start: 0x201000,
                end: 0x400000,
                role: R::Mutable,
            },
        ],
        subdivided_regions: vec![],
        image_leaf_storage_bytes: 0,
    }
}

fn participant_source_plan() -> crate::systems_image_backing::Plan {
    crate::systems_image_backing::Plan::for_source_participants(
        &participant_source_layout(),
        crate::systems_boot_image::domain_failure::Mode::Healthy,
    )
    .unwrap()
}

#[test]
fn provider_failure_source_calls_require_prior_successful_native_retention() {
    // TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001: relocation/object evidence.
    use crate::systems_boot_image::domain_failure::{ABORT, syscall_context as c};
    let source = boot_participant_source::with_boot_participants(
        &crate::systems_frame_target::root_tests::root(),
    );
    let checked = crate::systems_frame_policy_binding::check(
        &source,
        &crate::systems_frame_target::root_tests::input(),
    )
    .unwrap();
    for selection in [c::Selection::Healthy, c::Selection::BootstrapFatal] {
        let plan = crate::systems_image_backing::Plan::for_provider_failure(
            &participant_source_layout(),
            selection,
        )
        .unwrap();
        assert!(crate::systems_provider::plan_frame_systems_provider(&checked).is_err());
        let (root, _, _) = generate_image_backing_root(&checked, &plan).unwrap();
        let file = object::File::parse(root.as_slice()).unwrap();
        let mut domain_calls = Vec::new();
        let mut aborts = Vec::new();
        for section in file.sections() {
            let bytes = section.data().unwrap();
            for (offset, relocation) in section.relocations() {
                let object::RelocationTarget::Symbol(index) = relocation.target() else {
                    continue;
                };
                let symbol = file.symbol_by_index(index).unwrap();
                let name = symbol.name().unwrap();
                let at = offset as usize;
                if name == crate::systems_boot_image::participant_continuation::bridge::CALL {
                    domain_calls.push((
                        at,
                        u32::from_le_bytes(bytes[at - 5..at - 1].try_into().unwrap()),
                    ));
                }
                if name == ABORT {
                    assert_eq!(bytes[at - 6], 0xbf);
                    assert_eq!(bytes[at - 1], 0xe8);
                    assert_eq!(&bytes[at + 4..at + 6], &[0x0f, 0x0b]);
                    assert_eq!(
                        u32::from_le_bytes(bytes[at - 5..at - 1].try_into().unwrap()),
                        c::BOOTSTRAP_REASON
                    );
                    aborts.push(at);
                }
            }
        }
        assert_eq!(
            domain_calls.iter().map(|row| row.1).collect::<Vec<_>>(),
            vec![0, 1]
        );
        assert!(!aborts.is_empty());
        // The consumer returns after its four displacement bytes, then the
        // existing result admission uses10bytes before any domain abort call.
        assert!(aborts.iter().all(|at| *at >= domain_calls[1].0 + 4 + 10));
    }
}

#[test]
fn provider_failure_dispatch_refuses_unqualified_phase_without_shared_reads() {
    use crate::systems_boot_image::domain_failure::syscall_context as c;
    use ParticipantSourceState as S;
    use RootTranslationState as T;
    for (state, translation, entered, retained, live, selected) in [
        (S::Unobserved, T::BootstrapActive, true, true, false, true),
        (S::Window, T::BootstrapActive, true, true, false, true),
        (
            S::PendingRetention,
            T::BootstrapActive,
            true,
            true,
            false,
            true,
        ),
        (S::Closed, T::BootstrapActive, true, true, false, true),
        (S::Retained, T::ReplacementActive, true, true, false, true),
        (S::Retained, T::BootstrapActive, false, true, false, true),
        (S::Retained, T::BootstrapActive, true, false, false, true),
        (S::Retained, T::BootstrapActive, true, true, true, true),
        (S::Retained, T::BootstrapActive, true, true, false, false),
    ] {
        let mut encoder = RootEncoder {
            image_backing_plan: selected.then(|| {
                crate::systems_image_backing::Plan::for_provider_failure(
                    &participant_source_layout(),
                    c::Selection::Healthy,
                )
                .unwrap()
            }),
            participant_source_state: state,
            participant_continuation_entered: entered,
            image_tables_retained: retained,
            image_backing_live: live,
            translation,
            ..RootEncoder::default()
        };
        assert!(
            encoder
                .qualified_bootstrap_abort(c::BOOTSTRAP_REASON)
                .is_err()
        );
        assert!(encoder.bytes.is_empty() && encoder.frame_relocations.is_empty());
    }
}

#[test]
fn boot_participant_source_lowering_emits_two_real_calls_and_preserves_public_refusal() {
    // TOPAL-SYSTEMS-BOOT-PARTICIPANT-SOURCE-LOWERING-001. Object evidence only.
    let source = boot_participant_source::with_boot_participants(
        &crate::systems_frame_target::root_tests::root(),
    );
    let checked = crate::systems_frame_policy_binding::check(
        &source,
        &crate::systems_frame_target::root_tests::input(),
    )
    .unwrap();
    assert!(generate_root_object(&checked.program).is_err());
    assert!(generate_frame_user_extent_root(&checked).is_err());
    assert!(crate::systems_provider::plan_frame_systems_provider(&checked).is_err());
    let selected = participant_source_plan();
    let plan =
        crate::systems_provider::plan_source_participant_provider(&checked, &selected).unwrap();
    let participant_operations = plan
        .operations
        .iter()
        .filter(|op| {
            op.semantic_identity
                .starts_with("topal.systems.boot-participants.")
        })
        .collect::<Vec<_>>();
    assert_eq!(participant_operations.len(), 2);
    assert!(
        participant_operations
            .iter()
            .all(|op| op.lowering.requires_privileged_machine_state())
    );
    let (root, _, _) = generate_image_backing_root(&checked, &selected).unwrap();
    let file = object::File::parse(root.as_slice()).unwrap();
    let mut calls = Vec::new();
    for section in file.sections() {
        let bytes = section.data().unwrap();
        for (offset, relocation) in section.relocations() {
            if let object::RelocationTarget::Symbol(index) = relocation.target()
                && file.symbol_by_index(index).unwrap().name().ok()
                    == Some(crate::systems_boot_image::participant_continuation::bridge::CALL)
            {
                let at = offset as usize;
                assert_eq!(bytes[at - 6], 0xbf);
                assert_eq!(bytes[at - 1], 0xe8);
                calls.push(u32::from_le_bytes(
                    bytes[at - 5..at - 1].try_into().unwrap(),
                ));
            }
        }
    }
    assert_eq!(calls, vec![0, 1]);
}

#[test]
fn boot_participant_source_lowering_independently_rejects_invalid_native_ordering() {
    use CompilerSystemsOperation as O;
    use ParticipantSourceState as S;
    let init = O::InitializeBootParticipants {
        entry: topal_language::compiler::CompilerBootParticipantEntry::InitialProviderSelected,
        failure_message: "failed".into(),
    };
    let retain = O::RetainBootParticipantsForKernelLifetime;
    for (state, operation) in [
        (S::Unobserved, init.clone()),
        (S::Closed, init.clone()),
        (S::Retained, init),
        (S::Unobserved, retain.clone()),
        (S::Window, retain.clone()),
        (S::Retained, retain),
        (
            S::PendingRetention,
            O::ConsoleWrite {
                text: "interleaving".into(),
            },
        ),
        (S::PendingRetention, O::DebugBreak),
    ] {
        let mut encoder = RootEncoder {
            image_backing_plan: Some(participant_source_plan()),
            participant_source_state: state,
            ..RootEncoder::default()
        };
        assert!(encode_operations(&mut encoder, &[operation]).is_err());
        assert!(encoder.bytes.is_empty());
    }
    for state in [S::Unobserved, S::Window, S::Closed, S::PendingRetention] {
        let encoder = RootEncoder {
            image_backing_plan: Some(participant_source_plan()),
            participant_source_state: state,
            ..RootEncoder::default()
        };
        assert!(encoder.finish_participant_source().is_err());
    }
}

#[test]
fn boot_participant_source_lowering_refuses_selected_fixture_without_source_operations() {
    let source = crate::systems_image_backing::with_retained_image_tables(
        &crate::systems_frame_target::root_tests::root(),
    );
    let checked = crate::systems_frame_policy_binding::check(
        &source,
        &crate::systems_frame_target::root_tests::input(),
    )
    .unwrap();
    let error = generate_image_backing_root(&checked, &participant_source_plan()).unwrap_err();
    assert!(
        error.to_string().contains("E-SYSTEMS-BOOT-PARTICIPANTS"),
        "{error}"
    );
}
