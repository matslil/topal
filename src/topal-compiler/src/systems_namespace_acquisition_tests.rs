//! TOPAL-SYSTEMS-STATIC-PROCESS-PATH-{COPY,METADATA}-001.
//! Interpret the compiler's ordered comparisons on numbers only.
use super::*;

#[derive(Clone, Copy)]
struct Request {
    base: i32,
    flags: u32,
    null: bool,
    result: i32,
}

impl Request {
    fn first(self, branches: &[Branch], fallback: &'static str) -> &'static str {
        for &Branch(input, relation, value, target) in branches {
            let left = match input {
                Flags(mask) => u64::from(self.flags & mask.cast_unsigned()),
                Name => u64::from(!self.null),
                Copied => i64::from(self.result).cast_unsigned(),
                Base | BaseWord => u64::from(self.base.cast_unsigned()),
            };
            let right = match input {
                BaseWord => u64::from(value.cast_unsigned()),
                _ => i64::from(value).cast_unsigned(),
            };
            let taken = match relation {
                Equal => left == right,
                Different => left != right,
                Above => left > right,
                AtLeast => left >= right,
            };
            if taken {
                return target;
            }
        }
        fallback
    }

    fn finish(self, target: &'static str) -> &'static str {
        match target {
            "namespace-copy-failed" => self.first(FAILURES, "fatal"),
            other => other,
        }
    }

    fn stat(self) -> &'static str {
        let start = self.first(BEFORE_COPY, "namespace-stat-copy");
        let target = match start {
            "namespace-stat-copy" => self.first(AFTER_COPY, "namespace-stat-empty"),
            other => other,
        };
        match target {
            "namespace-stat-empty" => match self.first(EMPTY, "fd-stat") {
                "namespace-stat-empty-cwd" => self.first(NEGATIVE, "cwd"),
                other => other,
            },
            "namespace-stat-flags" => self.finish(self.first(PATH, "namespace-walk")),
            other => other,
        }
    }
}

const ROOT: Request = Request {
    base: -100,
    flags: 0,
    null: false,
    result: 0,
};

#[test]
fn ordinary_consumers_reject_failures_before_using_the_length() {
    for result in 0..4096 {
        let request = Request { result, ..ROOT };
        assert_eq!(request.first(&[CHECK_COPY], "continue"), "continue");
    }
    for (result, expected) in [
        (-14, "namespace-efault"),
        (-36, "namespace-enametoolong"),
        (4096, "fatal"),
        (-1, "fatal"),
    ] {
        let request = Request { result, ..ROOT };
        assert_eq!(
            request.finish(request.first(&[CHECK_COPY], "continue")),
            expected
        );
    }
}

#[test]
fn stat_preserves_acquisition_errors_unless_the_flags_reject() {
    for (result, expected) in [
        (0, "namespace-enoent"),
        (-14, "namespace-efault"),
        (-36, "namespace-enametoolong"),
        (1, "namespace-walk"),
        (4095, "namespace-walk"),
    ] {
        let request = Request { result, ..ROOT };
        assert_eq!(request.stat(), expected);
        for bit in 0..32 {
            let flags = 1u32 << bit;
            if flags & 0x7900 == 0 {
                assert_eq!(Request { flags, ..request }.stat(), "namespace-einval");
            }
        }
    }
}

#[test]
fn only_admitted_empty_names_reach_the_descriptor_shortcut() {
    for base in [0, 15, 16, i32::MAX] {
        let request = Request {
            base,
            flags: 0x1001,
            ..ROOT
        };
        assert_eq!(request.stat(), "fd-stat");
        assert_eq!(
            Request {
                null: true,
                result: -14,
                ..request
            }
            .stat(),
            "fd-stat"
        );
        for result in [-14, -36, 1, 4095] {
            assert_eq!(Request { result, ..request }.stat(), "namespace-einval");
        }
        let allowed = Request {
            flags: 0x7900,
            ..request
        };
        assert_eq!(
            Request {
                result: -14,
                ..allowed
            }
            .stat(),
            "namespace-efault"
        );
        assert_eq!(
            Request {
                result: -36,
                ..allowed
            }
            .stat(),
            "namespace-enametoolong"
        );
        assert_eq!(
            Request {
                result: 1,
                ..allowed
            }
            .stat(),
            "namespace-walk"
        );
    }
    assert_eq!(
        Request {
            null: true,
            result: -14,
            ..ROOT
        }
        .stat(),
        "namespace-efault"
    );
}

#[test]
fn negative_base_checks_flags_before_selecting_the_working_directory() {
    for base in [i32::MIN, -101, -100, -99, -1] {
        for null in [true, false] {
            let request = Request {
                base,
                flags: 0x1000,
                null,
                result: if null { -14 } else { 0 },
            };
            let expected = if base == -100 {
                "cwd"
            } else {
                "namespace-ebadf"
            };
            assert_eq!(request.stat(), expected);
            assert_eq!(
                Request {
                    flags: 0x1001,
                    ..request
                }
                .stat(),
                "namespace-einval"
            );
        }
    }
}
