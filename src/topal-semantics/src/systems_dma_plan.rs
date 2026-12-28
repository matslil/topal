//! TOPAL-SYSTEMS-DMA-SPLIT-READ-001. A checked storage plan carries no
//! live DMA identity, address or authority to access a device.
use crate::{DmaDirection, DmaVisibilityPolicy};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DmaOwner {
    pub device: u64,
    pub lifetime: u64,
    pub translation_domain: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DmaClaim {
    pub label: u64,
    pub slot: u64,
    pub byte_count: u64,
    pub alignment: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DmaPlacement {
    pub slot: u64,
    pub byte_count: u64,
    pub capacity: u64,
    pub alignment: u64,
}

/// These roles belong to the separate planning profile. They cannot be
/// substituted for the roles of the initial two-buffer provider.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SplitReadRole {
    DescriptorTable,
    AvailableRing,
    UsedRing,
    CommandHeader,
    CommandReply,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SplitReadRequest {
    pub owner: DmaOwner,
    pub role: SplitReadRole,
    pub direction: DmaDirection,
    pub visibility: DmaVisibilityPolicy,
    pub claim: DmaClaim,
    pub placement: DmaPlacement,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SplitReadError {
    Count,
    Owner,
    Role,
    Direction,
    Visibility,
    Claim,
    Placement,
}

/// The sole constructor compares the proposals with independent live
/// claims. Preserve the role associated with each slot in provider order.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SplitReadPlan([SplitReadRequest; 5]);

impl SplitReadPlan {
    /// Claims and requests are in transport order. Inventory order can
    /// differ after reuse. Neither ordering is inferred from label numbers.
    ///
    /// # Errors
    /// Rejects any incomplete, stale, inconsistent or overbroad proposal.
    pub fn check(
        owner: DmaOwner,
        claims: &[DmaClaim],
        inventory: &[DmaPlacement],
        requests: &[SplitReadRequest],
    ) -> Result<Self, SplitReadError> {
        use DmaDirection::{DeviceToMemory, MemoryToDevice};
        use SplitReadRole::{
            AvailableRing, CommandHeader, CommandReply, DescriptorTable, UsedRing,
        };

        let roles = [
            (DescriptorTable, MemoryToDevice),
            (AvailableRing, MemoryToDevice),
            (UsedRing, DeviceToMemory),
            (CommandHeader, MemoryToDevice),
            (CommandReply, DeviceToMemory),
        ];
        let count = roles.len();
        if claims.len() != count || inventory.len() != count || requests.len() != count {
            return Err(SplitReadError::Count);
        }
        if owner.device == 0 || owner.lifetime == 0 || owner.translation_domain == 0 {
            return Err(SplitReadError::Owner);
        }
        let mut ordered = [requests[0]; 5];
        for (index, (role, direction)) in roles.into_iter().enumerate() {
            let request = requests[index];
            if request.owner != owner {
                return Err(SplitReadError::Owner);
            }
            if request.role != role {
                return Err(SplitReadError::Role);
            }
            if request.direction != direction {
                return Err(SplitReadError::Direction);
            }
            if request.visibility != DmaVisibilityPolicy::ProviderManaged {
                return Err(SplitReadError::Visibility);
            }

            let claim = claims[index];
            if claim != request.claim
                || claim.label == 0
                || claim.slot == 0
                || claim.byte_count == 0
                || !claim.alignment.is_power_of_two()
                || claims[..index]
                    .iter()
                    .any(|old| old.label == claim.label || old.slot == claim.slot)
            {
                return Err(SplitReadError::Claim);
            }

            let slot = request.placement;
            if slot.slot != claim.slot
                || slot.byte_count != claim.byte_count
                || slot.capacity < claim.byte_count
                || !slot.alignment.is_power_of_two()
                || slot.alignment < claim.alignment
            {
                return Err(SplitReadError::Placement);
            }
            // Five distinct claims matching five slots prove a bijection.
            let position = inventory
                .iter()
                .position(|candidate| *candidate == slot)
                .ok_or(SplitReadError::Placement)?;
            ordered[position] = request;
        }
        Ok(Self(ordered))
    }

    #[must_use]
    pub const fn in_storage_order(&self) -> &[SplitReadRequest; 5] {
        &self.0
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const OWNER: DmaOwner = DmaOwner {
        device: 7,
        lifetime: 3,
        translation_domain: 9,
    };

    fn requests() -> [SplitReadRequest; 5] {
        use SplitReadRole::*;
        // Different label and slot orders, including reallocated controls.
        [
            (DescriptorTable, 36, 81, 4096, 16),
            (AvailableRing, 37, 37, 518, 2),
            (UsedRing, 38, 91, 2054, 4),
            (CommandHeader, 34, 63, 16, 8),
            (CommandReply, 35, 15, 513, 1),
        ]
        .map(
            |(role, label, slot, byte_count, alignment)| SplitReadRequest {
                owner: OWNER,
                role,
                direction: match role {
                    UsedRing | CommandReply => DmaDirection::DeviceToMemory,
                    _ => DmaDirection::MemoryToDevice,
                },
                visibility: DmaVisibilityPolicy::ProviderManaged,
                claim: DmaClaim {
                    label,
                    slot,
                    byte_count,
                    alignment,
                },
                placement: DmaPlacement {
                    slot,
                    byte_count,
                    capacity: 4096,
                    alignment: 16,
                },
            },
        )
    }

    fn check(requests: [SplitReadRequest; 5]) -> Result<SplitReadPlan, SplitReadError> {
        SplitReadPlan::check(
            OWNER,
            &requests.map(|r| r.claim),
            &requests.map(|r| r.placement),
            &requests,
        )
    }

    #[test]
    fn inventory_order_preserves_each_binding_and_private_tail() {
        let rows = requests();
        let claims = rows.map(|r| r.claim);
        let mut inventory = rows.map(|r| r.placement);
        inventory.reverse();
        let plan = SplitReadPlan::check(OWNER, &claims, &inventory, &rows).unwrap();
        let mut expected = rows;
        expected.reverse();
        assert_eq!(plan.in_storage_order(), &expected);
        assert_eq!(plan.in_storage_order()[0].claim.byte_count, 513);
        inventory[0] = inventory[1];
        assert_eq!(
            SplitReadPlan::check(OWNER, &claims, &inventory, &rows),
            Err(SplitReadError::Placement)
        );
    }

    #[test]
    fn each_role_requires_its_exact_direction_and_position() {
        let rows = requests();
        for i in 0..5 {
            for direction in [
                DmaDirection::MemoryToDevice,
                DmaDirection::DeviceToMemory,
                DmaDirection::Bidirectional,
            ] {
                let mut changed = rows;
                changed[i].direction = direction;
                if direction == rows[i].direction {
                    assert!(check(changed).is_ok());
                } else {
                    assert_eq!(check(changed), Err(SplitReadError::Direction));
                }
            }
            let mut changed = rows;
            changed.swap(i, (i + 1) % 5);
            assert_eq!(check(changed), Err(SplitReadError::Role));
        }
    }

    #[test]
    fn missing_or_stale_claims_and_changed_backing_are_rejected() {
        let rows = requests();
        let claims = rows.map(|r| r.claim);
        let slots = rows.map(|r| r.placement);
        let validate =
            |claims: &[DmaClaim], slots: &[DmaPlacement], proposed: &[SplitReadRequest]| {
                SplitReadPlan::check(OWNER, claims, slots, proposed)
            };
        assert_eq!(
            validate(&claims[..4], &slots, &rows),
            Err(SplitReadError::Count)
        );
        assert_eq!(
            validate(&claims, &slots[..4], &rows),
            Err(SplitReadError::Count)
        );
        assert_eq!(
            validate(&claims, &slots, &rows[..4]),
            Err(SplitReadError::Count)
        );
        let mut extra = rows.to_vec();
        extra.push(rows[4]);
        assert_eq!(
            validate(&claims, &slots, &extra),
            Err(SplitReadError::Count)
        );
        for i in 0..5 {
            let mut changed = rows;
            changed[i].owner.lifetime += 1;
            assert_eq!(check(changed), Err(SplitReadError::Owner));
            let mut fresh = claims;
            fresh[i].label += 10;
            assert_eq!(validate(&fresh, &slots, &rows), Err(SplitReadError::Claim));
            let mut larger = slots;
            larger[i].capacity += 1;
            assert_eq!(
                validate(&claims, &larger, &rows),
                Err(SplitReadError::Placement)
            );
        }
    }

    #[test]
    fn matching_values_still_require_valid_distinct_claims_and_storage() {
        for edit in [
            (|r: &mut SplitReadRequest| r.claim.label = 0) as fn(&mut SplitReadRequest),
            |r| r.claim.slot = 0,
            |r| r.claim.byte_count = 0,
            |r| r.claim.alignment = 3,
            |r| r.claim.slot = 81,
            |r| r.claim.label = 36,
        ] {
            let mut rows = requests();
            edit(&mut rows[2]);
            assert_eq!(check(rows), Err(SplitReadError::Claim));
        }
        for edit in [
            (|r: &mut DmaPlacement| r.slot = 15) as fn(&mut DmaPlacement),
            |r| r.byte_count += 1,
            |r| r.capacity = 2053,
            |r| r.alignment = 2,
            |r| r.alignment = 6,
        ] {
            let mut rows = requests();
            edit(&mut rows[2].placement);
            assert_eq!(check(rows), Err(SplitReadError::Placement));
        }
    }
}
