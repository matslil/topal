//! TK-DEC-368. The named source bridge and the observation provider
//! must agree on private operation codes. These are independent of
//! source enum order and of the application's original selector word.

#[derive(Clone, Copy)]
pub(crate) struct Observation {
    name: &'static str,
    pub(crate) code: u16,
    pub(crate) service: &'static str,
}

impl Observation {
    pub(crate) const fn choice(self) -> (&'static str, u64) {
        (self.name, self.code as u64)
    }
}

pub(crate) const PROCESS_ID: Observation = Observation {
    name: "ProcessId",
    code: 39,
    service: "process-observations-self",
};
pub(crate) const THREAD_ID: Observation = Observation {
    name: "ThreadId",
    code: 186,
    service: "process-observations-self",
};
pub(crate) const PARENT_ID: Observation = Observation {
    name: "ParentId",
    code: 110,
    service: "process-observations-parent",
};
pub(crate) const KERNEL_IDENTITY: Observation = Observation {
    name: "KernelIdentity",
    code: 63,
    service: "process-observations-uname",
};

// Preserve the existing provider order independently of table order.
pub(crate) const ROUTES: [Observation; 4] = [PROCESS_ID, THREAD_ID, PARENT_ID, KERNEL_IDENTITY];

#[cfg(test)]
mod tests {
    use super::*;
    use crate::systems_numeric_library::NumericPolicy;

    // TOPAL-SYSTEMS-LINUX-DISPATCH-LIBRARY-001. Exercise the exact
    // table/handler inputs without generating an image or starting a guest.
    #[test]
    fn observation_routes_keep_the_frozen_operation_codes() {
        let expected = [
            ("ProcessId", 39, "process-observations-self"),
            ("ThreadId", 186, "process-observations-self"),
            ("ParentId", 110, "process-observations-parent"),
            ("KernelIdentity", 63, "process-observations-uname"),
        ];
        assert_eq!(ROUTES.map(|r| (r.name, r.code, r.service)), expected);
        for policy in [
            NumericPolicy::LinuxDispatch,
            NumericPolicy::LinuxDispatchV2,
            NumericPolicy::LinuxDispatchV3,
            NumericPolicy::LinuxDispatchV4,
            NumericPolicy::LinuxDispatchV5,
            NumericPolicy::LinuxDispatchV6,
        ] {
            for (name, code, _) in expected {
                let code = u64::from(code);
                let matches: Vec<_> = policy
                    .dispatch_choices()
                    .iter()
                    .copied()
                    .filter(|&(label, operation)| label == name || operation == code)
                    .collect();
                assert_eq!(matches, [(name, code)], "{policy:?} {name}");
            }
        }
    }
}
