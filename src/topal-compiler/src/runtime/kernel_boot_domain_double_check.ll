; A fixed view of an already qualified complete static owner, never ownership.
define internal i1 @{{PREFIX}}.df.check() nounwind noinline noredzone noimplicitfloat {
  %base = add i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),73728
  br label %loop
loop:
  %i = phi i64 [0,%0],[%next,%loop]
  %prior = phi i1 [true,%0],[%valid,%loop]
  %vector = lshr i64 %i,1
  %delta = shl i64 %vector,5
  %target = add i64 ptrtoint (ptr @topal_x86_boot_domain_vectors_v1 to i64),%delta
  %nmi = icmp eq i64 %vector,2
  %double = icmp eq i64 %vector,8
  %gp = icmp eq i64 %vector,13
  %normal_ist = select i1 %double,i64 3,i64 2
  %ist = select i1 %nmi,i64 1,i64 %normal_ist
  %ist_bits = shl i64 %ist,32
  %attributes = select i1 %gp,i64 14,i64 142
  %attribute_bits = shl i64 %attributes,40
  %low = and i64 %target,65535
  %mid = and i64 %target,4294901760
  %mid_bits = shl i64 %mid,32
  %a = or i64 %low,%mid_bits
  %b = or i64 %ist_bits,%attribute_bits
  %c = or i64 %a,%b
  %lower = or i64 %c,1048576
  %upper = lshr i64 %target,32
  %odd_bit = and i64 %i,1
  %odd = icmp ne i64 %odd_bit,0
  %gate_word = select i1 %odd,i64 %upper,i64 %lower
  %operand_base = shl i64 %base,16
  %operand_lower = or i64 %operand_base,4095
  %operand_upper = lshr i64 %base,48
  %first = icmp eq i64 %i,512
  %second = icmp eq i64 %i,513
  %tail = select i1 %second,i64 %operand_upper,i64 0
  %operand = select i1 %first,i64 %operand_lower,i64 %tail
  %gate = icmp ult i64 %i,512
  %expected = select i1 %gate,i64 %gate_word,i64 %operand
  %offset = shl i64 %i,3
  %address = add i64 %base,%offset
  %actual = call i64 @{{PREFIX}}.read(i64 %address)
  %same = icmp eq i64 %actual,%expected
  %valid = and i1 %prior,%same
  %next = add i64 %i,1
  %done = icmp eq i64 %next,1024
  br i1 %done,label %end,label %loop
end:
  ret i1 %valid
}
