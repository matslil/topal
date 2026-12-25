// Private selected root callbacks. No source-visible phase witness.
impl RootEncoder {
    fn returned_writer_selection(&self) -> Option<crate::systems_boot_image::domain_failure::returned_writers::Selection> {
        self.image_backing_plan.as_ref().and_then(|p|p.returned_writers())
    }

    fn returned_label(&mut self,name: &'static str) -> Result<(),CompileError> {
        if self.returned_writer_labels.iter().any(|(n,_)|*n==name) {
            return Err(CompileError::Tool("E-SYSTEMS-RETURNED-WRITERS: duplicate selected call boundary".into()));
        }
        self.returned_writer_labels.push((name,self.bytes.len() as u64));
        Ok(())
    }

    fn returned_hook(&mut self,kind:u8) -> Result<(),CompileError> {
        use crate::systems_boot_image::domain_failure::returned_writers as w;
        if self.returned_writer_selection().is_none() || usize::from(kind)>=w::SITES.len() {
            return Err(CompileError::Tool("E-SYSTEMS-RETURNED-WRITERS: missing exact private selection".into()));
        }
        // Preserve the actual native result in RCX and return it from the hook.
        // RDX names caller SP before any alignment padding, never dereferenced
        // at its one-past-end retirement value. R15 is the affine root value.
        self.bytes.extend_from_slice(&[0x48,0x89,0xc1,0x48,0x89,0xe2,0x4c,0x89,0xfe,0xbf,kind,0,0,0]);
        let padding=kind==1 || kind==2;
        if padding {self.bytes.extend_from_slice(&[0x48,0x83,0xec,8]);}
        self.bytes.push(0xe8);
        self.frame_relocations.push((self.bytes.len() as u64,w::HOOK,0,true));
        self.bytes.extend_from_slice(&[0;4]);
        self.returned_label(w::SITES[usize::from(kind)])?;
        if padding {self.bytes.extend_from_slice(&[0x48,0x83,0xc4,8]);}
        Ok(())
    }

    fn expire_returned_before_operation(&mut self) -> Result<(),CompileError> {
        if self.returned_writer_selection().is_some() && self.returned_writer_phase==4 {
            self.returned_hook(4)?;
            self.returned_writer_phase=5;
        }
        Ok(())
    }

    fn finish_returned_writers(&self) -> Result<(),CompileError> {
        if self.returned_writer_selection().is_some() && self.returned_writer_phase!=5 {
            return Err(CompileError::Tool("E-SYSTEMS-RETURNED-WRITERS: invocation never closed".into()));
        }
        Ok(())
    }
}

#[cfg(test)]
mod returned_writer_encoder_tests {
    use super::*;
    use crate::systems_boot_image::domain_failure::returned_writers as w;

    fn encoder(selection: w::Selection) -> RootEncoder {
        let layout = crate::systems_boot_image::domain_failure::returned_resource::tests::test_layout();
        RootEncoder {image_backing_plan: Some(crate::systems_image_backing::Plan::for_returned_writers(
            &layout, selection).unwrap()), ..RootEncoder::default()}
    }

    #[test]
    fn returned_writers_callbacks_bind_exact_return_sites_and_account_for_live_arguments() {
        // TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-WRITERS-001: encoder/object evidence.
        for kind in 0..6 {
            let mut root = encoder(w::Selection::ExpiredRejection);
            root.returned_hook(kind).unwrap();
            let padded = kind == 1 || kind == 2;
            assert_eq!(root.bytes.len(), if padded {27} else {19});
            assert_eq!(&root.bytes[..9], &[0x48,0x89,0xc1,0x48,0x89,0xe2,0x4c,0x89,0xfe]);
            assert_eq!(&root.bytes[9..14], &[0xbf,kind,0,0,0]);
            let operand = if padded {19} else {15};
            assert_eq!(root.bytes[operand-1], 0xe8);
            assert_eq!(root.frame_relocations, vec![(operand as u64,w::HOOK,0,true)]);
            assert_eq!(root.returned_writer_labels, vec![(w::SITES[kind as usize], (operand+4) as u64)]);
            if padded {
                assert_eq!(&root.bytes[14..18], &[0x48,0x83,0xec,8]);
                assert_eq!(&root.bytes[23..], &[0x48,0x83,0xc4,8]);
            }
            assert!(root.returned_hook(kind).is_err());
        }
        let mut absent = RootEncoder::default();
        assert!(absent.returned_hook(0).is_err());
        assert!(absent.finish_returned_writers().is_ok());
        let mut selected = encoder(w::Selection::Healthy);
        selected.returned_writer_phase=4;
        assert!(selected.finish_returned_writers().is_err());
        selected.expire_returned_before_operation().unwrap();
        assert_eq!(selected.returned_writer_phase,5);
        assert_eq!(selected.returned_writer_labels[0].0,w::SITES[4]);
        assert!(selected.finish_returned_writers().is_ok());
        let bytes = selected.bytes.clone();
        selected.expire_returned_before_operation().unwrap();
        assert_eq!(selected.bytes,bytes);
    }
}
