@topal_x86_boot_domain_failure_v1 = external global [256 x i64]
@topal_x86_boot_domain_vectors_v1 = external constant [8192 x i8]
declare void @topal_x86_boot_domain_abort_v1(i64) nounwind noreturn

define internal i64 @p.domain.get(i64 %index) nounwind noinline noredzone noimplicitfloat {
  %p = getelementptr [256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 %index
  %v = load atomic i64,ptr %p acquire,align 8
  ret i64 %v
}
define internal void @p.domain.put(i64 %index,i64 %value) nounwind noinline noredzone noimplicitfloat {
  %p = getelementptr [256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 %index
  store atomic i64 %value,ptr %p release,align 8
  %actual = load atomic i64,ptr %p acquire,align 8
  %same = icmp eq i64 %actual,%value
  call void @p.require(i1 %same,i64 300)
  ret void
}
define internal void @p.domain.prepare() nounwind noinline noredzone noimplicitfloat {
  call void @p.zero(i64 ptrtoint (ptr @topal_x86_boot_domain_failure_v1 to i64),i64 256)
{{DOMAIN_BINDINGS}}
  %mode = call i64 @p.domain.mode()
  %known_mode = icmp ule i64 %mode,3
  call void @p.require(i1 %known_mode,i64 302)
  call void @p.domain.put(i64 20,i64 %mode)
  %g_limit = call i64 @p.boot(i64 10)
  %d_limit = call i64 @p.boot(i64 12)
  %g_ok = icmp eq i64 %g_limit,47
  %d_ok = icmp eq i64 %d_limit,4095
  %known = and i1 %g_ok,%d_ok
  call void @p.require(i1 %known,i64 301)
  call void @p.domain.put(i64 0,i64 1)
  ret void
}
define internal void @p.domain.gdt(i64 %ex,i1 %bsp) nounwind noinline noredzone noimplicitfloat {
  br i1 %bsp,label %copy,label %done
copy:
  %original = call i64 @p.boot(i64 9)
{{DOMAIN_GDT}}
  br label %done
done:
  ret void
}
define internal void @p.domain.adopt() nounwind noinline noredzone noimplicitfloat {
  %old_task = call i16 asm sideeffect "str $0","=r,~{dirflag},~{fpsr},~{flags}"()
  %fresh = icmp eq i16 %old_task,0
  call void @p.require(i1 %fresh,i64 304)
  %base = call i64 @p.slot(i64 0)
  %gdtr = add i64 %base,12600
  %idtr = add i64 %base,12544
  %gp = inttoptr i64 %gdtr to ptr
  %ip = inttoptr i64 %idtr to ptr
  call void asm sideeffect "lgdt ($0)","r,~{memory},~{dirflag},~{fpsr},~{flags}"(ptr %gp)
  call void asm sideeffect "ltr $0","{ax},~{memory},~{dirflag},~{fpsr},~{flags}"(i16 48)
  call void asm sideeffect "lidt ($0)","r,~{memory},~{dirflag},~{fpsr},~{flags}"(ptr %ip)
  ret void
}
define internal void @p.domain.ready(i64 %slot) nounwind noinline noredzone noimplicitfloat {
  %bounded = icmp ult i64 %slot,2
  call void @p.require(i1 %bounded,i64 305)
  %phase = call i64 @p.domain.get(i64 0)
  %clock = call i64 @p.domain.get(i64 12)
  %live = icmp eq i64 %phase,1
  %owned = icmp eq i64 %clock,1
  %both = and i1 %live,%owned
  call void @p.require(i1 %both,i64 306)
  %bit = shl i64 1,%slot
  %p = getelementptr [256 x i64],ptr @topal_x86_boot_domain_failure_v1,i64 0,i64 4
  %prior = atomicrmw or ptr %p,i64 %bit acq_rel,align 8
  %old = and i64 %prior,%bit
  %fresh = icmp eq i64 %old,0
  call void @p.require(i1 %fresh,i64 307)
  ret void
}
define internal void @p.domain.live() nounwind noinline noredzone noimplicitfloat {
  %phase = call i64 @p.domain.get(i64 0)
  %first = call i64 @p.domain.get(i64 1)
  %ready = call i64 @p.domain.get(i64 4)
  %clock = call i64 @p.domain.get(i64 12)
  %cfg = call i64 @p.read(i64 4275044368)
  %a = icmp eq i64 %phase,1
  %b = icmp eq i64 %first,0
  %c = icmp eq i64 %ready,3
  %d = icmp eq i64 %clock,1
  %e = icmp eq i64 %cfg,1
  %ab = and i1 %a,%b
  %cd = and i1 %c,%d
  %abcd = and i1 %ab,%cd
  %all = and i1 %abcd,%e
  call void @p.require(i1 %all,i64 308)
  ret void
}
