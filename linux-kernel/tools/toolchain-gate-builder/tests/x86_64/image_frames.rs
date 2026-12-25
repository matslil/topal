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

// TK-DEC-655. The inactive model takes the entire staging owner.
// No operation on this state can submit a further word offer.
pub(super) struct Inactive {
    owner: Owner,
    pages: BTreeMap<u64, Leaf>,
}

enum Leaf {
    Pinned,
    Image {
        slot: usize,
        write: bool,
        execute: bool,
    },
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
    pub fn apply(&mut self, offer: &[u8]) -> usize {
        let word = |bytes: &[u8]| u64::from_le_bytes(bytes.try_into().unwrap());
        let (header, triples) = offer.split_at(64);
        let fields: Vec<_> = header.chunks_exact(8).map(word).collect();
        let slot = usize::try_from(fields[3]).unwrap();
        let page = &mut self.pages[slot];
        let key = [
            fields[0], fields[1], fields[2], fields[3], fields[4], fields[5], PROVIDER, page.grant,
        ];
        if fields[7] == fields[4] {
            assert_eq!(slot, self.retained.len());
            self.retained.push(key);
            // Propose the binding once, even for a page with two pieces.
            // The synthetic provider knows the segment roles by address.
            let base = fields[5];
            let (write, execute) = match base {
                12288 => (0, 0),
                20480 | 28672 => (0, 1),
                53248 | 57344 | 61440 => (1, 0),
                _ => panic!("unexpected application page"),
            };
            self.proposals.push([
                PROVIDER,
                page.grant,
                base,
                base + WIDTH as u64,
                1,
                write,
                execute,
            ]);
        } else {
            assert_eq!(self.retained[slot], key);
        }
        assert_eq!(fields[6], WIDTH as u64 - 1);
        assert_eq!(triples.len(), WIDTH * 3);
        let prior = page.read();
        for (i, triple) in triples.chunks_exact(24).enumerate() {
            assert_eq!(word(&triple[..8]), (i * 8) as u64);
            assert_eq!(&triple[8..16], &prior[i * 8..i * 8 + 8]);
        }
        for (i, byte) in triples.chunks_exact(24).flat_map(|t| &t[16..]).enumerate() {
            page.mapping.store_byte(i as u64, *byte).unwrap();
        }
        slot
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

    pub fn prepare(self) -> Inactive {
        assert_eq!(self.retained.len(), 6);
        assert_eq!(self.proposals.len(), 6);
        let mut pages = BTreeMap::from([(32768, Leaf::Pinned)]);
        for (slot, key) in self.retained.iter().enumerate() {
            let base = key[5];
            assert_eq!(key[..4], [31, 8, 11, slot as u64]);
            assert_eq!(key[6..], [PROVIDER, self.pages[slot].grant]);
            assert_eq!(base % WIDTH as u64, 0);
            assert!((4096..65536).contains(&base));
            assert_ne!(base, 45056, "stack guard");
            assert_ne!(base, 49152, "unoccupied stack capacity");
            // These are the synthetic application roles. The model's
            // private mappings stay non-executable for their lifetime.
            let leaf = Leaf::Image {
                slot,
                write: slot >= 3,
                execute: matches!(slot, 1 | 2),
            };
            assert!(pages.insert(base, leaf).is_none());
        }
        Inactive { owner: self, pages }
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
    pub fn readback(&self, observed: &[Observation]) -> Report {
        assert_eq!(observed.len(), 6);
        let mut spans = Vec::new();
        let mut next = 4096;
        for (&base, leaf) in &self.pages {
            assert!(base >= next);
            if base > next {
                spans.push([0, 0, next, base, 0, 0, 0]);
            }
            next = base + WIDTH as u64;
            spans.push(match *leaf {
                Leaf::Pinned => [83, 201, base, next, 1, 0, 1],
                Leaf::Image {
                    slot,
                    write,
                    execute,
                } => {
                    let page = self.owner.observe(slot);
                    assert_eq!(page, observed[slot]);
                    assert_eq!(page.retained[5], base);
                    [
                        page.instance,
                        page.grant,
                        base,
                        next,
                        1,
                        write.into(),
                        execute.into(),
                    ]
                }
            });
        }
        if next < 65536 {
            spans.push([0, 0, next, 65536, 0, 0, 0]);
        }
        let key = self.owner.retained[0];
        Report {
            header: [key[0], key[1], key[2], key[6], 91, 1],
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
