//! TK-X64-DESCRIPTOR-SEEK-001. Only immutable members and directories
//! reach this decision, after admission of `SEEK_DATA` or `SEEK_HOLE`.
use super::{A, D, E, R12, Si};

const _: () = assert!(super::FILE_SIZE <= i64::MAX.cast_unsigned());

#[derive(Clone, Copy)]
enum Check {
    KindDiffers(i32),
    OffsetOutside,
    ModeEquals(i32),
}

use Check::{KindDiffers, ModeEquals, OffsetOutside};

// A holds the description kind on entry and the retained size after
// OffsetOutside. For DATA, the existing SET path publishes zero + offset.
// For HOLE, publish the size directly. No backing bytes are needed.
const BRANCHES: &[(Check, &str)] = &[
    (KindDiffers(3), "fd-einval"),
    (OffsetOutside, "fd-enxio"),
    (ModeEquals(3), "fd-seek-set"),
];
const HOLE: &str = "fd-seek-publish";

pub(super) fn emit(e: &mut E<'_>) {
    for &(check, target) in BRANCHES {
        match check {
            KindDiffers(kind) => {
                e.cmp(A, kind);
                e.0.jump_if(0x85, target);
            }
            OffsetOutside => {
                // A negative signed offset is above every admitted length.
                e.load(A, R12, 24);
                e.rr(0x39, Si, A);
                e.0.jump_if(0x83, target);
            }
            ModeEquals(mode) => {
                e.cmp(D, mode);
                e.0.jump_if(0x84, target);
            }
        }
    }
    e.0.jump(HOLE);
}

#[cfg(test)]
mod tests {
    use super::*;

    fn destination(kind: i32, mode: i32, offset: i64, size: u64) -> &'static str {
        for &(check, target) in BRANCHES {
            let taken = match check {
                KindDiffers(expected) => kind != expected,
                OffsetOutside => offset.cast_unsigned() >= size,
                ModeEquals(expected) => mode == expected,
            };
            if taken {
                return target;
            }
        }
        HOLE
    }

    #[test]
    fn directory_rejection_precedes_the_file_range_check() {
        for mode in [3, 4] {
            for offset in [i64::MIN, -1, 0, 3, 4, i64::MAX] {
                assert_eq!(destination(4, mode, offset, 4), "fd-einval");
            }
        }
    }

    #[test]
    fn only_a_byte_in_the_file_can_select_a_position() {
        for mode in [3, 4] {
            for offset in [i64::MIN, -1, 4, 5, i64::MAX] {
                assert_eq!(destination(3, mode, offset, 4), "fd-enxio");
            }
            assert_eq!(destination(3, mode, 0, 0), "fd-enxio");
            let maximum = i64::MAX.cast_unsigned();
            assert_eq!(destination(3, mode, i64::MIN, maximum), "fd-enxio");
            assert_eq!(destination(3, mode, i64::MAX, maximum), "fd-enxio");
        }
        for offset in [0, 1, 3] {
            assert_eq!(destination(3, 3, offset, 4), "fd-seek-set");
            assert_eq!(destination(3, 4, offset, 4), "fd-seek-publish");
        }
    }
}
