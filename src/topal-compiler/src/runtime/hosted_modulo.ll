; TOPAL-COMPILER-EXACT-001. A zero return requests the general algorithm.
; Test sign and length before converting either immutable magnitude.
define internal i64 @topal.hosted.positive.word(ptr %integer) nounwind {
entry:
  %sign = load i64, ptr %integer, align 8
  %nonnegative = icmp eq i64 %sign, 0
  %count.address = getelementptr %topal.IntStorage, ptr %integer, i32 0, i32 1
  %count = load i64, ptr %count.address, align 8
  %fits = icmp ule i64 %count, 2
  %finite.word = and i1 %nonnegative, %fits
  br i1 %finite.word, label %convert, label %other
convert:
  %low = call i64 @topal.runtime.int.limb.or.zero(ptr %integer, i64 0)
  %high = call i64 @topal.runtime.int.limb.or.zero(ptr %integer, i64 1)
  %upper = shl i64 %high, 32
  %word = or i64 %upper, %low
  ret i64 %word
other:
  ret i64 0
}

; Direct % with two positive operands has the same remainder as urem.
; Negative and larger values keep the exact Euclidean implementation.
define internal ptr @topal.hosted.int.modulo(ptr %left, ptr %right) nounwind noinline {
entry:
  %a = call i64 @topal.hosted.positive.word(ptr %left)
  %b = call i64 @topal.hosted.positive.word(ptr %right)
  %positive.a = icmp ne i64 %a, 0
  %positive.b = icmp ne i64 %b, 0
  %both = and i1 %positive.a, %positive.b
  br i1 %both, label %small, label %general
small:
  %residue = urem i64 %a, %b
  %result = call ptr @topal.runtime.int.from.u64(i64 %residue)
  ret ptr %result
general:
  %exact = call ptr @topal.runtime.int.modulo(ptr %left, ptr %right)
  ret ptr %exact
}

; Direct /% has the same positive operand domain. Both results of
; unsigned division fit in a word and return as canonical Int values.
define internal ptr @topal.hosted.int.quotient.modulo(ptr %left, ptr %right) nounwind noinline {
entry:
  %a = call i64 @topal.hosted.positive.word(ptr %left)
  %b = call i64 @topal.hosted.positive.word(ptr %right)
  %positive.a = icmp ne i64 %a, 0
  %positive.b = icmp ne i64 %b, 0
  %both = and i1 %positive.a, %positive.b
  br i1 %both, label %small, label %general
small:
  %q = udiv i64 %a, %b
  %r = urem i64 %a, %b
  %quotient = call ptr @topal.runtime.int.from.u64(i64 %q)
  %remainder = call ptr @topal.runtime.int.from.u64(i64 %r)
  %pair = call ptr @topal.runtime.int.divmod.pair(ptr %quotient, ptr %remainder)
  ret ptr %pair
general:
  %exact = call ptr @topal.runtime.int.quotient.modulo(ptr %left, ptr %right)
  ret ptr %exact
}
