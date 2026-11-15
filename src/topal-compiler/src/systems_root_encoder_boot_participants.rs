// TOPAL-SYSTEMS-BOOT-PARTICIPANT-SOURCE-LOWERING-001.
// The explicit qualification selection cannot open the public provider gate.
#[cfg(test)]
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
enum ParticipantSourceState {
    #[default]
    Unobserved,
    Window,
    PendingRetention,
    Retained,
    Closed,
}

impl RootEncoder {
    fn initialize_source_boot_participants(&mut self) -> Result<(), CompileError> {
        #[cfg(test)]
        if self.source_participant_selection() {
            if self.participant_source_state != ParticipantSourceState::Window
                || !self.frame_allocator_created
                || self.physical_frame_count.is_some()
                || self.kernel_mapping_live
                || self.frame_policy.is_none()
            {
                return Err(Self::participant_source_error());
            }
            self.enter_participant_continuation()?;
            // This is a checked native return requirement, never a predicted
            // CPU count or ownership token constructed from observed numbers.
            self.participant_source_state = ParticipantSourceState::PendingRetention;
            return Ok(());
        }
        Err(Self::participant_source_error())
    }

    fn retain_source_boot_participants(&mut self) -> Result<(), CompileError> {
        #[cfg(test)]
        if self.source_participant_selection()
            && self.participant_source_state == ParticipantSourceState::PendingRetention
            && self.participant_continuation_entered
            && self.image_tables_retained
            && !self.image_backing_live
            && self.translation == RootTranslationState::BootstrapActive
        {
            self.participant_bridge_call(1)?;
            self.participant_source_state = ParticipantSourceState::Retained;
            if self.image_backing_plan.as_ref().and_then(|p| p.provider_failure())
                == Some(crate::systems_boot_image::domain_failure::syscall_context::Selection::BootstrapFatal)
            {
                self.qualified_bootstrap_abort(
                    crate::systems_boot_image::domain_failure::syscall_context::BOOTSTRAP_REASON,
                )?;
            }
            return Ok(());
        }
        Err(Self::participant_source_error())
    }

    fn participant_source_error() -> CompileError {
        CompileError::Tool("E-SYSTEMS-BOOT-PARTICIPANTS: qualified source selection and exact initial entry/lifetime ordering required; public native publication remains unavailable".into())
    }

    #[cfg(test)]
    fn source_participant_selection(&self) -> bool {
        self.image_backing_plan.as_ref().is_some_and(|p| {
            p.has_source_participants() && p.has_domain_failure() && p.is_participant_continuation()
        })
    }

    #[cfg(test)]
    fn qualified_bootstrap_failure_phase(&self) -> bool {
        self.source_participant_selection()
            && self
                .image_backing_plan
                .as_ref()
                .and_then(|p| p.provider_failure())
                .is_some()
            && self.participant_source_state == ParticipantSourceState::Retained
            && self.translation == RootTranslationState::BootstrapActive
            && self.participant_continuation_entered
            && self.image_tables_retained
            && !self.image_backing_live
    }

    #[cfg(test)]
    fn qualified_bootstrap_abort(&mut self, reason: u32) -> Result<(), CompileError> {
        if reason == 0 || !self.qualified_bootstrap_failure_phase() {
            return Err(Self::participant_source_error());
        }
        // The ordinary root's retained stack has normal call alignment here.
        // A CALL, rather than jumping into a C ABI function, supplies its return
        // word. The separately checked abort route never returns.
        self.bytes.push(0xbf);
        self.bytes.extend_from_slice(&reason.to_le_bytes());
        self.bytes.push(0xe8);
        self.frame_relocations.push((
            self.bytes.len() as u64,
            crate::systems_boot_image::domain_failure::ABORT,
            0,
            true,
        ));
        self.bytes.extend_from_slice(&[0; 4]);
        self.bytes.extend_from_slice(&[0x0f, 0x0b]);
        Ok(())
    }

    #[cfg(test)]
    fn check_participant_source_operation(
        &mut self,
        operation: &CompilerSystemsOperation,
    ) -> Result<(), CompileError> {
        if !self.source_participant_selection() {
            return Ok(());
        }
        use CompilerSystemsOperation as O;
        use ParticipantSourceState as S;
        if self.participant_source_state == S::PendingRetention
            && !matches!(operation, O::RetainBootParticipantsForKernelLifetime)
        {
            return Err(Self::participant_source_error());
        }
        if self.participant_source_state == S::Window
            && !matches!(operation, O::InitializeBootParticipants { .. })
        {
            self.participant_source_state = S::Closed;
        }
        if let O::ConsoleWrite { text } = operation
            && text == "TOPAL_KERNEL_IMAGE_TABLES_RETAINED"
        {
            if self.participant_source_state != S::Unobserved
                || !self.image_tables_retained
                || self.image_backing_live
            {
                return Err(Self::participant_source_error());
            }
            self.participant_source_state = S::Window;
        }
        Ok(())
    }

    #[cfg(test)]
    fn finish_participant_source(&self) -> Result<(), CompileError> {
        if self.source_participant_selection()
            && self.participant_source_state != ParticipantSourceState::Retained
        {
            return Err(Self::participant_source_error());
        }
        Ok(())
    }
}
