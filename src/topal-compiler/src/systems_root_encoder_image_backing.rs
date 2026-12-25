impl RootEncoder {
    fn retain_kernel_image_tables(&mut self)->Result<(),CompileError>{
        if !self.image_backing_live || self.image_tables_retained
            || self.image_backing_plan.as_ref().is_none_or(|p|!p.is_retained()) {
            return Err(CompileError::Tool("retention requires exact bound table preparation".into()));
        }
        self.image_backing_call(crate::systems_image_backing::TABLE_RETAIN)?;
        self.image_backing_live=false;
        self.image_tables_retained=true;
        #[cfg(test)]
        if self.image_backing_plan.as_ref().is_some_and(|p|p.is_entry_experiment() && !p.is_participant_continuation()) {
            self.adopt_participant_entry_experiment()?;
        }
        Ok(())
    }

    #[cfg(test)]
    fn maybe_enter_participant_continuation(&mut self,text:&str)->Result<(),CompileError>{
        if text!="TOPAL_KERNEL_IMAGE_TABLES_RETAINED" || self.image_backing_plan.as_ref().is_none_or(|p|!p.is_participant_continuation()) { return Ok(()); }
        if self.source_participant_selection() { return Ok(()); }
        self.enter_participant_continuation()
    }

    #[cfg(test)]
    fn enter_participant_continuation(&mut self)->Result<(),CompileError>{
        if !self.image_tables_retained || self.image_backing_live || self.participant_continuation_entered
            || self.translation!=RootTranslationState::BootstrapActive {
            return Err(CompileError::Tool("private participant continuation requires its initial retained observation".into()));
        }
        self.frame_address(&[0x48,0x8d,0x05],"topal_x86_boot_startup_storage_v1",0);
        self.bytes.extend_from_slice(&[0x48,0x83,0x38,3]);self.jump_to_fatal_if(0x85)?;
        self.frame_address(&[0x48,0x8d,0x15],"topal_x86_participant_support_v1",0);
        self.bytes.extend_from_slice(&[0x48,0x83,0x3a,1]);self.jump_to_fatal_if(0x85)?;
        self.frame_address(&[0x48,0x8d,0x0d],"topal_x86_entry_experiment_v1",0);
        self.bytes.extend_from_slice(&[0x48,0x83,0x39,0]);self.jump_to_fatal_if(0x85)?;
        self.bytes.extend_from_slice(&[0x48,0xc7,0x00,5,0,0,0,0x48,0xc7,0x02,3,0,0,0,0x48,0xc7,0x01,1,0,0,0]);
        self.participant_bridge_call(0)?;
        self.participant_continuation_entered=true;
        Ok(())
    }

    #[cfg(test)]
    fn participant_bridge_call(&mut self, operation:u8)->Result<(),CompileError>{
        self.bytes.extend_from_slice(&[0xbf,operation,0,0,0,0xe8]);
        self.frame_relocations.push((self.bytes.len() as u64,"topal_x86_participant_continuation_call_v1",0,true));
        self.bytes.extend_from_slice(&[0;4]);
        self.bytes.extend_from_slice(&[0x48,0x83,0xf8,1]);self.jump_to_fatal_if(0x85)
    }

    #[cfg(test)]
    fn adopt_participant_entry_experiment(&mut self)->Result<(),CompileError>{
        // A private terminal driver, never public source initialization.
        self.frame_address(&[0x48,0x8d,0x05],"topal_x86_boot_startup_storage_v1",0);
        self.bytes.extend_from_slice(&[0x48,0x83,0x38,3]);
        self.jump_to_fatal_if(0x85)?;
        self.frame_address(&[0x48,0x8d,0x15],"topal_x86_participant_support_v1",0);
        self.bytes.extend_from_slice(&[0x48,0x83,0x3a,1]);
        self.jump_to_fatal_if(0x85)?;
        self.frame_address(&[0x48,0x8d,0x0d],"topal_x86_entry_experiment_v1",0);
        self.bytes.extend_from_slice(&[0x48,0x83,0x39,0]);
        self.jump_to_fatal_if(0x85)?;
        self.bytes.extend_from_slice(&[0x48,0xc7,0x00,5,0,0,0,0x48,0xc7,0x02,3,0,0,0,0x48,0xc7,0x01,1,0,0,0]);
        self.frame_address(&[0x48,0x8d,0x25],"topal_x86_participant_slots_v1",8192);
        self.bytes.extend_from_slice(&[0x6a,0,0x31,0xed,0xe9]);
        self.frame_relocations.push((self.bytes.len() as u64,"topal_x86_boot_participant_experiment_v1",0,true));
        self.bytes.extend_from_slice(&[0;4]);
        Ok(())
    }

    fn discard_retained_kernel_image_tables(&mut self)->Result<(),CompileError>{
        #[cfg(test)]
        self.finish_participant_source()?;
        if !self.image_tables_retained || self.image_backing_live
            || self.image_backing_plan.as_ref().is_none_or(|p|!p.is_retained())
            || self.physical_frame_count.is_some() || self.kernel_mapping_live
            || self.translation!=RootTranslationState::RemovedActive
            || self.frame_policy.as_ref().is_none_or(|frame| frame.current.is_some()
                || frame.payload.is_some() || frame.owners.keys().any(|key|
                    !["bootstrap-translation","prepared-image-bootstrap","prepared-image-process","prepared-image-low-leaf"].contains(key)))
        {
            return Err(CompileError::Tool("retained table retirement requires completed continuation owners".into()));
        }
        #[cfg(test)]
        if self.image_backing_plan.as_ref().is_some_and(|p|p.is_participant_continuation()) && !self.participant_continuation_entered {
            return Err(CompileError::Tool("private participant continuation was not entered at its observation".into()));
        }
        self.image_backing_call(crate::systems_image_backing::RETAINED_DISCARD)?;
        for owner in ["prepared-image-bootstrap","prepared-image-process","prepared-image-low-leaf"] {
            self.frame_return(owner)?;
            self.frame_release_source()?;
        }
        self.image_backing_call(crate::systems_image_backing::RETAINED_RELEASED)?;
        self.image_tables_retained=false;
        self.image_retention_completed=true;
        Ok(())
    }

    fn image_backing_call(&mut self, symbol: &'static str) -> Result<(), CompileError> {
        self.bytes.push(0xe8);
        self.frame_relocations.push((self.bytes.len() as u64, symbol, 0, true));
        self.bytes.extend_from_slice(&[0; 4]);
        self.bytes.extend_from_slice(&[0x48, 0x85, 0xc0]);
        self.jump_to_fatal_if(0x84)
    }

    fn reserve_kernel_image_backing(&mut self, tables: bool) -> Result<(), CompileError> {
        let plan = self.image_backing_plan.as_ref().ok_or_else(|| CompileError::Tool(
            "E-SYSTEMS-KERNEL-IMAGE: native preparation requires complete current-image sizing and source binding".into()))?;
        let pages = plan.pages();
        if plan.is_tables() != tables { return Err(CompileError::Tool("image preparation resource and native plan differ".into())); }
        if !self.frame_allocator_created || self.frame_policy.is_none() || self.image_backing_live || self.image_tables_retained
            || self.physical_frame_count.is_some() || self.kernel_mapping_live
            || self.translation != RootTranslationState::BootstrapActive
            || self.frame_policy.as_ref().unwrap().image_preparation.is_some()
        {
            return Err(CompileError::Tool("image preparation requires the unborrowed initial allocator".into()));
        }
        use crate::systems_frame_ownership::Purpose as P;
        self.frame_internal_allocate(pages, "prepared-image-bootstrap", P::PreparedImageBootstrap)?;
        self.frame_internal_allocate(pages, "prepared-image-process", P::PreparedImageProcess)?;
        if tables { self.frame_internal_allocate(1, "prepared-image-low-leaf", P::PreparedImageLowUserLeaf)?; }
        let frame = self.frame_policy.as_mut().unwrap();
        let banks = ["prepared-image-bootstrap", "prepared-image-process"].map(|name|
            frame.capture_owner(name).ok_or_else(|| CompileError::Tool("missing whole image-preparation owner".into())));
        let [bootstrap, process] = banks;
        frame.image_preparation = Some(crate::systems_image_backing::Bindings {
            root_object_sha256: String::new(), token_bytes: 0,
            banks: [bootstrap?, process?],
            low_user_leaf: if tables { Some(frame.capture_owner("prepared-image-low-leaf").ok_or_else(|| CompileError::Tool("missing low leaf owner".into()))?) } else { None },
        });
        self.image_backing_call(if tables { crate::systems_image_backing::TABLE_PREPARE } else { crate::systems_image_backing::PREPARE })?;
        self.image_backing_live = true;
        Ok(())
    }

    fn discard_kernel_image_backing(&mut self, tables: bool) -> Result<(), CompileError> {
        if !self.image_backing_live || self.image_backing_plan.as_ref().is_none_or(|plan| plan.is_tables() != tables) {
            return Err(CompileError::Tool("image-backing discard requires its live preparation".into()));
        }
        self.image_backing_call(if tables { crate::systems_image_backing::TABLE_DISCARD } else { crate::systems_image_backing::DISCARD })?;
        let mut owners = vec!["prepared-image-bootstrap", "prepared-image-process"];
        if tables { owners.push("prepared-image-low-leaf"); }
        for owner in owners {
            self.frame_return(owner)?;
            self.frame_release_source()?;
        }
        self.image_backing_call(if tables { crate::systems_image_backing::TABLE_RELEASED } else { crate::systems_image_backing::RELEASED })?;
        self.image_backing_live = false;
        Ok(())
    }
}
