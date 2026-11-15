//! Inactive backing only. A compilation proposal is not executable image or
//! protected-context authority. TOPAL-SYSTEMS-KERNEL-IMAGE-PREPARE-001.
use crate::{CompileError, systems_user_extent::Owner};

pub(crate) const PREPARE: &str = "topal_x86_image_backing_prepare_v1";
pub(crate) const DISCARD: &str = "topal_x86_image_backing_discard_v1";
pub(crate) const RELEASED: &str = "topal_x86_image_backing_released_v1";
pub(crate) const TABLE_PREPARE: &str = "topal_x86_image_tables_prepare_v1";
pub(crate) const TABLE_DISCARD: &str = "topal_x86_image_tables_discard_v1";
pub(crate) const TABLE_RELEASED: &str = "topal_x86_image_tables_released_v1";
pub(crate) const TABLE_RETAIN: &str = "topal_x86_image_tables_retain_v1";
pub(crate) const RETAINED_DISCARD: &str = "topal_x86_retained_tables_discard_v1";
pub(crate) const RETAINED_RELEASED: &str = "topal_x86_retained_tables_released_v1";

#[derive(Clone, Debug)]
pub(crate) struct Plan {
    pages: u64,
    tables: bool,
    retained: bool,
    startup_storage: bool,
    participant_backing: bool,
    #[cfg(test)]
    entry_experiment: Option<crate::systems_boot_image::participant_entry::Mode>,
    #[cfg(test)]
    participant_continuation: bool,
    #[cfg(test)]
    domain_failure: Option<crate::systems_boot_image::domain_failure::Mode>,
    #[cfg(test)]
    source_participants: bool,
    #[cfg(test)]
    provider_failure: Option<crate::systems_boot_image::domain_failure::syscall_context::Selection>,
    #[cfg(test)]
    returned_resource: bool,
    #[cfg(test)]
    returned_adoption: bool,
    #[cfg(test)]
    returned_content: bool,
    #[cfg(test)]
    entry_anchor: bool,
    #[cfg(test)]
    normalized_view: bool,
    #[cfg(test)]
    phase_selection: bool,
    #[cfg(test)]
    returned_native: Option<crate::systems_boot_image::domain_failure::returned_native::Case>,
    #[cfg(test)]
    terminal_reentry: bool,
    #[cfg(test)]
    record_reentry: Option<crate::systems_boot_image::domain_failure::record_reentry::Case>,
    #[cfg(test)]
    retained_native: Option<crate::systems_boot_image::domain_failure::retained_native::Case>,
    #[cfg(test)]
    returned_writers:
        Option<crate::systems_boot_image::domain_failure::returned_writers::Selection>,
    #[cfg(test)]
    returned_rejection:
        Option<crate::systems_boot_image::domain_failure::returned_rejection::Selection>,
    #[cfg(test)]
    participant_mutable: Vec<(u64, u64)>,
    #[cfg(test)]
    table_plan: Option<crate::systems_kernel_image_layout::InactiveTablePlan>,
}

impl Plan {
    #[cfg(test)]
    pub(crate) fn from_layout(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        Ok(Self {
            pages: crate::systems_kernel_image_layout::preparation_pages(layout)?,
            tables: false,
            retained: false,
            startup_storage: false,
            participant_backing: false,
            entry_experiment: None,
            participant_continuation: false,
            domain_failure: None,
            source_participants: false,
            provider_failure: None,
            returned_resource: false,
            returned_adoption: false,
            returned_content: false,
            entry_anchor: false,
            normalized_view: false,
            phase_selection: false,
            returned_native: None,
            terminal_reentry: false,
            record_reentry: None,
            retained_native: None,
            returned_writers: None,
            returned_rejection: None,
            participant_mutable: Vec::new(),
            table_plan: None,
        })
    }
    #[cfg(test)]
    pub(crate) fn for_tables(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let table_plan = crate::systems_kernel_image_layout::InactiveTablePlan::new(layout)?;
        Ok(Self {
            pages: table_plan.pages(),
            tables: true,
            retained: false,
            startup_storage: false,
            participant_backing: false,
            entry_experiment: None,
            participant_continuation: false,
            domain_failure: None,
            source_participants: false,
            provider_failure: None,
            returned_resource: false,
            returned_adoption: false,
            returned_content: false,
            entry_anchor: false,
            normalized_view: false,
            phase_selection: false,
            returned_native: None,
            terminal_reentry: false,
            record_reentry: None,
            retained_native: None,
            returned_writers: None,
            returned_rejection: None,
            participant_mutable: Vec::new(),
            table_plan: Some(table_plan),
        })
    }
    pub(crate) fn is_tables(&self) -> bool {
        self.tables
    }
    pub(crate) fn is_retained(&self) -> bool {
        self.retained
    }
    pub(crate) fn has_startup_storage(&self) -> bool {
        self.startup_storage
    }
    pub(crate) fn has_participant_backing(&self) -> bool {
        self.participant_backing
    }
    #[cfg(test)]
    pub(crate) fn is_entry_experiment(&self) -> bool {
        self.entry_experiment.is_some()
    }
    #[cfg(test)]
    pub(crate) fn entry_experiment_mode(
        &self,
    ) -> Option<crate::systems_boot_image::participant_entry::Mode> {
        self.entry_experiment
    }
    #[cfg(test)]
    pub(crate) fn is_participant_continuation(&self) -> bool {
        self.participant_continuation
    }
    #[cfg(test)]
    pub(crate) fn has_domain_failure(&self) -> bool {
        self.domain_failure.is_some()
    }
    #[cfg(test)]
    pub(crate) fn has_source_participants(&self) -> bool {
        self.source_participants
    }
    #[cfg(test)]
    pub(crate) fn provider_failure(
        &self,
    ) -> Option<crate::systems_boot_image::domain_failure::syscall_context::Selection> {
        self.provider_failure
    }
    #[cfg(test)]
    pub(crate) fn for_provider_failure(
        layout: &crate::SystemsKernelImageLayout,
        selection: crate::systems_boot_image::domain_failure::syscall_context::Selection,
    ) -> Result<Self, CompileError> {
        // Use the existing root/USER publisher, with a separately selected
        // parked-peer constructor. The old USER-signal constructor is unchanged.
        let mut plan = Self::for_source_participants(
            layout,
            crate::systems_boot_image::domain_failure::Mode::UserspaceFault,
        )?;
        plan.provider_failure = Some(selection);
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn has_returned_resource(&self) -> bool {
        self.returned_resource
    }
    #[cfg(test)]
    pub(crate) fn has_returned_adoption(&self) -> bool {
        self.returned_adoption
    }
    #[cfg(test)]
    pub(crate) fn has_returned_content(&self) -> bool {
        self.returned_content
    }
    #[cfg(test)]
    pub(crate) fn has_entry_anchor(&self) -> bool {
        self.entry_anchor
    }
    #[cfg(test)]
    pub(crate) fn has_normalized_view(&self) -> bool {
        self.normalized_view
    }
    #[cfg(test)]
    pub(crate) fn has_phase_selection(&self) -> bool {
        self.phase_selection
    }
    #[cfg(test)]
    pub(crate) fn returned_native(
        &self,
    ) -> Option<crate::systems_boot_image::domain_failure::returned_native::Case> {
        self.returned_native
    }
    #[cfg(test)]
    pub(crate) fn terminal_reentry(&self) -> bool {
        self.terminal_reentry
    }
    #[cfg(test)]
    pub(crate) fn record_reentry(
        &self,
    ) -> Option<crate::systems_boot_image::domain_failure::record_reentry::Case> {
        self.record_reentry
    }
    #[cfg(test)]
    pub(crate) fn retained_native(
        &self,
    ) -> Option<crate::systems_boot_image::domain_failure::retained_native::Case> {
        self.retained_native
    }
    #[cfg(test)]
    pub(crate) fn for_retained_native(
        layout: &crate::SystemsKernelImageLayout,
        case: crate::systems_boot_image::domain_failure::retained_native::Case,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_returned_native(
            layout,
            crate::systems_boot_image::domain_failure::returned_native::Case::Returned,
        )?;
        plan.retained_native = Some(case);
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_record_reentry(
        layout: &crate::SystemsKernelImageLayout,
        case: crate::systems_boot_image::domain_failure::record_reentry::Case,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_returned_native(
            layout,
            crate::systems_boot_image::domain_failure::returned_native::Case::Returned,
        )?;
        plan.record_reentry = Some(case);
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_terminal_reentry(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_returned_native(
            layout,
            crate::systems_boot_image::domain_failure::returned_native::Case::Returned,
        )?;
        plan.terminal_reentry = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_returned_native(
        layout: &crate::SystemsKernelImageLayout,
        case: crate::systems_boot_image::domain_failure::returned_native::Case,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_normalized_view(layout)?;
        plan.returned_native = Some(case);
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_phase_selection(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_normalized_view(layout)?;
        plan.phase_selection = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_normalized_view(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_entry_anchor(layout)?;
        plan.normalized_view = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_entry_anchor(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_returned_writers(
            layout,
            crate::systems_boot_image::domain_failure::returned_writers::Selection::Healthy,
        )?;
        plan.entry_anchor = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn returned_writers(
        &self,
    ) -> Option<crate::systems_boot_image::domain_failure::returned_writers::Selection> {
        self.returned_writers
    }
    #[cfg(test)]
    pub(crate) fn for_returned_writers(
        layout: &crate::SystemsKernelImageLayout,
        selection: crate::systems_boot_image::domain_failure::returned_writers::Selection,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_returned_content(layout)?;
        plan.returned_writers = Some(selection);
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_returned_content(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_returned_adoption(layout)?;
        plan.returned_content = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn returned_rejection(
        &self,
    ) -> Option<crate::systems_boot_image::domain_failure::returned_rejection::Selection> {
        self.returned_rejection
    }
    #[cfg(test)]
    pub(crate) fn for_returned_rejection(
        layout: &crate::SystemsKernelImageLayout,
        selection: crate::systems_boot_image::domain_failure::returned_rejection::Selection,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_returned_adoption(layout)?;
        plan.returned_rejection = Some(selection);
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_returned_adoption(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_returned_resource(layout)?;
        plan.returned_adoption = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_returned_resource(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_provider_failure(
            layout,
            crate::systems_boot_image::domain_failure::syscall_context::Selection::Healthy,
        )?;
        plan.returned_resource = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_source_participants(
        layout: &crate::SystemsKernelImageLayout,
        mode: crate::systems_boot_image::domain_failure::Mode,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_domain_failure(layout, mode)?;
        plan.source_participants = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_domain_failure(
        layout: &crate::SystemsKernelImageLayout,
        mode: crate::systems_boot_image::domain_failure::Mode,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_participant_continuation(
            layout,
            crate::systems_boot_image::participant_entry::Mode::Normal,
        )?;
        plan.domain_failure = Some(mode);
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn domain_failure_mode(
        &self,
    ) -> Option<crate::systems_boot_image::domain_failure::Mode> {
        self.domain_failure
    }
    #[cfg(test)]
    pub(crate) fn for_participant_continuation(
        layout: &crate::SystemsKernelImageLayout,
        mode: crate::systems_boot_image::participant_entry::Mode,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_entry_experiment_mode(layout, mode)?;
        plan.participant_continuation = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_entry_experiment(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        Self::for_entry_experiment_mode(
            layout,
            crate::systems_boot_image::participant_entry::Mode::Normal,
        )
    }
    #[cfg(test)]
    pub(crate) fn for_entry_experiment_mode(
        layout: &crate::SystemsKernelImageLayout,
        mode: crate::systems_boot_image::participant_entry::Mode,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_participant_backing(layout)?;
        plan.entry_experiment = Some(mode);
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn participant_mutable(&self) -> &[(u64, u64)] {
        &self.participant_mutable
    }
    #[cfg(test)]
    pub(crate) fn for_participant_backing(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_startup_storage(layout)?;
        plan.participant_backing = true;
        plan.participant_mutable = layout
            .spans
            .iter()
            .filter(|s| s.role == crate::SystemsKernelImageRole::Mutable)
            .map(|s| (s.start, s.end))
            .collect();
        if plan.participant_mutable.is_empty() {
            return Err(CompileError::Tool(
                "participant backing requires actual mutable image spans".into(),
            ));
        }
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_startup_storage(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_retained_tables(layout)?;
        plan.startup_storage = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn for_retained_tables(
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<Self, CompileError> {
        let mut plan = Self::for_tables(layout)?;
        plan.retained = true;
        Ok(plan)
    }
    #[cfg(test)]
    pub(crate) fn table_plan(
        &self,
    ) -> Result<&crate::systems_kernel_image_layout::InactiveTablePlan, CompileError> {
        self.table_plan
            .as_ref()
            .filter(|_| self.tables)
            .ok_or_else(|| {
                CompileError::Tool("table preparation requires its exact image template".into())
            })
    }
    pub(crate) fn pages(&self) -> u64 {
        self.pages
    }
    #[cfg(test)]
    pub(crate) fn matches(
        &self,
        layout: &crate::SystemsKernelImageLayout,
    ) -> Result<bool, CompileError> {
        Ok(
            self.pages == crate::systems_kernel_image_layout::preparation_pages(layout)?
                && (!self.tables || self.table_plan()?.matches(layout)?),
        )
    }
}

#[derive(Clone, Debug, serde::Serialize)]
pub(crate) struct Bindings {
    pub root_object_sha256: String,
    pub token_bytes: u64,
    pub banks: [Owner; 2],
    #[serde(skip_serializing_if = "Option::is_none")]
    pub low_user_leaf: Option<Owner>,
}

impl Bindings {
    pub(crate) fn validate(&self, plan: &Plan) -> Result<(), CompileError> {
        use crate::systems_frame_ownership::Purpose as P;
        if self.token_bytes == 0
            || self.token_bytes % 24 != 0
            || self.root_object_sha256.len() != 64
            || self.banks[0].slot == self.banks[1].slot
        {
            return Err(CompileError::Tool(
                "incomplete image-backing root binding".into(),
            ));
        }
        for (owner, purpose) in self
            .banks
            .iter()
            .zip([P::PreparedImageBootstrap, P::PreparedImageProcess])
        {
            if owner.count != plan.pages
                || owner.alignment != 1
                || owner.pins != 1
                || owner.purpose != purpose
                || owner.slot >= self.token_bytes / 24
            {
                return Err(CompileError::Tool(
                    "image backing requires its exact whole allocation purpose".into(),
                ));
            }
        }
        if plan.is_tables() != self.low_user_leaf.is_some() {
            return Err(CompileError::Tool(
                "table preparation requires its separate low leaf owner".into(),
            ));
        }
        if let Some(owner) = self.low_user_leaf {
            if owner.count != 1
                || owner.alignment != 1
                || owner.pins != 1
                || owner.purpose != P::PreparedImageLowUserLeaf
                || owner.slot >= self.token_bytes / 24
                || self.banks.iter().any(|bank| bank.slot == owner.slot)
            {
                return Err(CompileError::Tool(
                    "invalid whole low USER leaf owner".into(),
                ));
            }
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "systems_image_backing_native.rs"]
mod native;

#[cfg(test)]
#[path = "systems_image_tables_native.rs"]
mod tables_native;

#[cfg(test)]
pub(crate) use native::{inspect_instructions_selected, llvm};

#[cfg(test)]
#[path = "systems_image_backing_inspection.rs"]
mod inspection;
#[cfg(test)]
pub(crate) use inspection::inspect;
#[cfg(test)]
pub(crate) use inspection::inspect_continuation;
#[cfg(test)]
pub(crate) use inspection::inspect_selected;

#[cfg(test)]
#[path = "../../../linux-kernel/tools/user-memory/image_backing_source.rs"]
mod source;
#[cfg(test)]
pub(crate) use source::{with_image_preparation, with_image_tables, with_retained_image_tables};

#[cfg(test)]
#[path = "../../../linux-kernel/tools/user-memory/boot_participant_source.rs"]
mod participant_source;
#[cfg(test)]
pub(crate) use participant_source::with_boot_participants;
#[cfg(test)]
#[path = "systems_image_backing_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "systems_image_tables_tests.rs"]
mod table_tests;

#[cfg(test)]
#[path = "systems_retained_tables_tests.rs"]
mod retained_tests;
