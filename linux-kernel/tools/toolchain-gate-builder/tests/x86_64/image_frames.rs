//! TK-DEC-652. One semantic model allocator for the six staging pages.
//! Its frame numbers are visible only to assertions about this fixture.

use super::WIDTH;
use std::collections::BTreeMap;
use topal_semantics::{
    BootMemoryClass, BootMemoryDescription, BootMemoryProvenance, FrameAllocatorContext,
    FrameAllocatorResult, KernelMapping, KernelMappingRequest, MemoryDescribedContext,
    NormalizedBootMemoryRange, PhysicalFrameError, PhysicalFrameRequest,
};

const PROVIDER: u64 = 73;
const REQUEST: PhysicalFrameRequest = PhysicalFrameRequest {
    frame_count: 1,
    alignment_frames: 1,
};

struct Page {
    grant: u64,
    mapping: KernelMapping,
}

impl Page {
    fn read(&self) -> Vec<u8> {
        (0..WIDTH as u64)
            .map(|offset| self.mapping.load_byte(offset).unwrap())
            .collect()
    }

    fn clear(&mut self) {
        for offset in 0..WIDTH as u64 {
            self.mapping.store_byte(offset, 0).unwrap();
        }
        assert_eq!(self.read(), vec![0; WIDTH]);
    }
}

pub(super) struct Owner {
    allocator: FrameAllocatorContext,
    pages: Vec<Page>,
    retained: Vec<[u64; 8]>,
    proposals: Vec<[u64; 7]>,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct Observation {
    pub retained: [u64; 8],
    pub instance: u64,
    pub grant: u64,
    pub target: [u64; 7],
    pub data: Vec<u8>,
}

// TK-DEC-660. The checked request carries facts, never frame handles.
pub(super) struct Construction {
    pub owner: [u64; 5],
    pub domain: [u64; 3],
    pub guards: Vec<[u64; 2]>,
    pub pinned: Vec<[u64; 7]>,
    pub targets: Vec<[u64; 7]>,
}

// TK-DEC-655. The inactive model takes the entire staging owner.
// No operation on this state can submit a further word offer.
pub(super) struct Inactive {
    owner: Owner,
    construction: u64,
    domain: [u64; 3],
    pages: BTreeMap<u64, Leaf>,
}

enum Backing {
    Pinned { provider: u64, grant: u64 },
    Image { slot: usize },
}

struct Leaf {
    backing: Backing,
    read: bool,
    write: bool,
    execute: bool,
}

#[derive(Clone)]
pub(super) struct Report {
    pub header: [u64; 6],
    pub spans: Vec<[u64; 7]>,
}

fn allocator(available: u64) -> FrameAllocatorContext {
    // Alternate usable pages and reservations in a synthetic description.
    let ranges = (0..available * 2)
        .map(|i| {
            let class = if i % 2 == 0 {
                BootMemoryClass::Allocatable
            } else {
                BootMemoryClass::Reserved
            };
            NormalizedBootMemoryRange {
                start: (i + 1) * WIDTH as u64,
                end: (i + 2) * WIDTH as u64,
                class,
                provenance: vec![BootMemoryProvenance {
                    class,
                    source_kind: "synthetic".into(),
                    provider: "paired-input".into(),
                }],
            }
        })
        .collect();
    let context = MemoryDescribedContext {
        handoff_identity: "paired".into(),
        memory: BootMemoryDescription {
            page_size: WIDTH as u64,
            ranges,
        },
    };
    let FrameAllocatorResult::Ready(allocator) = context.create_frame_allocator("paired/allocator")
    else {
        panic!("invalid synthetic memory description");
    };
    allocator
}

impl Owner {
    pub fn reserve(available: u64) -> Result<Self, PhysicalFrameError> {
        let mut owner = Self {
            allocator: allocator(available),
            pages: Vec::new(),
            retained: Vec::new(),
            proposals: Vec::new(),
        };
        // The provider chooses opaque grants independently of the
        // allocator's frame numbers and the loader's consecutive slots.
        for (index, grant) in [401, 17, 211, 32, 803, 71].into_iter().enumerate() {
            let extent = match owner.allocator.allocate(REQUEST) {
                Ok(extent) => extent,
                Err(error) => {
                    owner.retire();
                    return Err(error);
                }
            };
            assert_eq!(extent.model_start_frame(), 1 + 2 * index as u64);
            let request = KernelMappingRequest::initial_read_write();
            let mapping = owner
                .allocator
                .map_kernel_frames(extent, request, PROVIDER.to_string())
                .unwrap();
            assert_eq!(mapping.request(), request);
            assert_eq!(mapping.byte_count(), WIDTH as u64);
            let mut page = Page { grant, mapping };
            page.clear();
            owner.pages.push(page);
        }
        assert_eq!(
            owner.allocator.allocate(REQUEST),
            Err(PhysicalFrameError::Exhausted)
        );
        Ok(owner)
    }

    // Use the offer independently of the array observation. Check the
    // whole previous page before modifying a single byte of its mapping.
    pub fn apply(&mut self, offer: &[u8], rights: [bool; 3]) -> Option<usize> {
        let word = |bytes: &[u8]| u64::from_le_bytes(bytes.try_into().unwrap());
        let (header, triples) = offer.split_at(64);
        let fields: Vec<_> = header.chunks_exact(8).map(word).collect();
        let slot = usize::try_from(fields[3]).unwrap();
        let page = &mut self.pages[slot];
        let [read, write, execute] = rights;
        // This synthetic provider supports R, RW and RX. Never add
        // read access to an unsupported request or change staging rights.
        if !read || (write && execute) {
            return None;
        }
        let base = fields[5];
        let target = [
            PROVIDER,
            page.grant,
            base,
            base.checked_add(WIDTH as u64)?,
            read.into(),
            write.into(),
            execute.into(),
        ];
        let key = [
            fields[0], fields[1], fields[2], fields[3], fields[4], fields[5], PROVIDER, page.grant,
        ];
        let first = fields[7] == fields[4];
        if first {
            assert_eq!(slot, self.retained.len());
        } else {
            assert_eq!(self.retained[slot], key);
            if self.proposals[slot] != target {
                return None;
            }
        }
        assert_eq!(fields[6], WIDTH as u64 - 1);
        assert_eq!(triples.len(), WIDTH * 3);
        let prior = page.read();
        for (i, triple) in triples.chunks_exact(24).enumerate() {
            assert_eq!(word(&triple[..8]), (i * 8) as u64);
            assert_eq!(&triple[8..16], &prior[i * 8..i * 8 + 8]);
        }
        if first {
            self.retained.push(key);
            self.proposals.push(target);
        }
        for (i, byte) in triples.chunks_exact(24).flat_map(|t| &t[16..]).enumerate() {
            page.mapping.store_byte(i as u64, *byte).unwrap();
        }
        Some(slot)
    }

    pub fn observe(&self, slot: usize) -> Observation {
        let page = &self.pages[slot];
        Observation {
            retained: self.retained[slot],
            instance: page.mapping.provider_identity().parse().unwrap(),
            grant: page.grant,
            target: self.proposals[slot],
            data: page.read(),
        }
    }

    pub fn prepare(self, request: Construction) -> Inactive {
        assert_eq!(self.retained.len(), 6);
        assert_eq!(request.targets.len(), self.retained.len());
        assert_eq!(request.targets, self.proposals);
        // Independently check this fixture's reservation and system holdings.
        assert_eq!(request.owner, [31, 8, 11, PROVIDER, 91]);
        assert_eq!(request.domain, [WIDTH as u64, 4096, 65536]);
        assert_eq!(request.guards, [[45056, 49152]]);
        assert_eq!(request.pinned, [[83, 201, 32768, 36864, 1, 0, 1]]);
        let [width, minimum, ceiling] = request.domain;
        let mut pages = BTreeMap::new();
        let mut grants = std::collections::BTreeSet::new();
        for (slot, &[provider, grant, base, stop, read, write, execute]) in
            request.targets.iter().chain(&request.pinned).enumerate()
        {
            assert!(grants.insert((provider, grant)));
            assert!(minimum <= base && base < stop && stop <= ceiling);
            assert_eq!(base % width, 0);
            assert_eq!(stop - base, width);
            for &[low, high] in &request.guards {
                assert!(stop <= low || high <= base);
            }
            assert_ne!(base, 49152, "unoccupied stack capacity");
            let backing = if slot < request.targets.len() {
                let key = self.retained[slot];
                assert_eq!(key[..3], request.owner[..3]);
                assert_eq!(key[3], slot as u64);
                assert_eq!(key[5..], [base, provider, grant]);
                assert_eq!(grant, self.pages[slot].grant);
                assert_eq!(provider, PROVIDER);
                Backing::Image { slot }
            } else {
                Backing::Pinned { provider, grant }
            };
            // These are proposed rights in a model. The actual private
            // mappings remain non-executable throughout the test.
            assert!(read <= 1 && write <= 1 && execute <= 1 && write + execute <= 1);
            let leaf = Leaf {
                backing,
                read: read == 1,
                write: write == 1,
                execute: execute == 1,
            };
            assert!(pages.insert(base, leaf).is_none());
        }
        Inactive {
            owner: self,
            construction: request.owner[4],
            domain: request.domain,
            pages,
        }
    }

    pub fn retire(self) {
        let mut allocator = self.allocator;
        for (i, mut page) in self.pages.into_iter().enumerate() {
            page.clear();
            let extent = page.mapping.unmap(&mut allocator).unwrap();
            assert_eq!(extent.model_start_frame(), 1 + 2 * i as u64);
            allocator.release(extent).unwrap();
        }
        allocator.complete().unwrap();
    }
}

impl Inactive {
    pub fn readback(&self, observed: &[&Observation]) -> Report {
        assert_eq!(observed.len(), 6);
        let mut spans = Vec::new();
        let [width, mut next, ceiling] = self.domain;
        for (&base, leaf) in &self.pages {
            assert!(base >= next);
            if base > next {
                spans.push([0, 0, next, base, 0, 0, 0]);
            }
            next = base + width;
            let (provider, grant) = match leaf.backing {
                Backing::Pinned { provider, grant } => (provider, grant),
                Backing::Image { slot } => {
                    let page = self.owner.observe(slot);
                    assert_eq!(&page, observed[slot]);
                    assert_eq!(page.retained[5], base);
                    (page.instance, page.grant)
                }
            };
            spans.push([
                provider,
                grant,
                base,
                next,
                leaf.read.into(),
                leaf.write.into(),
                leaf.execute.into(),
            ]);
        }
        if next < ceiling {
            spans.push([0, 0, next, ceiling, 0, 0, 0]);
        }
        let key = self.owner.retained[0];
        Report {
            header: [key[0], key[1], key[2], key[6], self.construction, 1],
            spans,
        }
    }

    pub fn retire(self) {
        drop(self.pages);
        self.owner.retire();
    }
}

#[test]
fn incomplete_reservation_releases_all_pages() {
    for available in 1..6 {
        assert!(matches!(
            Owner::reserve(available),
            Err(PhysicalFrameError::Exhausted)
        ));
    }
}
