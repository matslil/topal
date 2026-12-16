@topal_x86_participant_root_v1 = external global [2048 x i64]
@topal_x86_image_boot_observation_v1 = external global [128 x i64]
@topal_x86_boot_domain_vectors_v1 = external constant [8192 x i8]

define internal i64 @d.local(ptr %base,i64 %index) nounwind noinline noredzone noimplicitfloat {
  %at = getelementptr i64,ptr %base,i64 %index
  %value = load volatile i64,ptr %at,align 8
  ret i64 %value
}
define internal void @d.local_put(ptr %base,i64 %index,i64 %value) nounwind noinline noredzone noimplicitfloat {
  %at = getelementptr i64,ptr %base,i64 %index
  store volatile i64 %value,ptr %at,align 8
  ret void
}
define internal i64 @d.efer() nounwind noinline noredzone noimplicitfloat {
  %value = call {i32,i32} asm sideeffect "rdmsr","={ax},={dx},{cx},~{dirflag},~{fpsr},~{flags}"(i32 -1073741696)
  %lo = extractvalue {i32,i32} %value,0
  %hi = extractvalue {i32,i32} %value,1
  %low = zext i32 %lo to i64
  %high = zext i32 %hi to i64
  %shifted = shl i64 %high,32
  %wide = or i64 %low,%shifted
  ret i64 %wide
}
define internal void @d.capture(ptr %out) nounwind noinline noredzone noimplicitfloat {
  %descriptors = alloca [32 x i8],align 16
  %idt = getelementptr i8,ptr %descriptors,i64 16
  store i128 0,ptr %descriptors,align 16
  store i128 0,ptr %idt,align 16
{{CAPTURE_CONTROLS}}
  %efer = call i64 @d.efer()
  call void @d.local_put(ptr %out,i64 3,i64 %efer)
  call void asm sideeffect "sgdt ($0)","r,~{memory},~{dirflag},~{fpsr},~{flags}"(ptr %descriptors)
  call void asm sideeffect "sidt ($0)","r,~{memory},~{dirflag},~{fpsr},~{flags}"(ptr %idt)
  %gbp = getelementptr i8,ptr %descriptors,i64 2
  %ibp = getelementptr i8,ptr %idt,i64 2
  %gb = load volatile i64,ptr %gbp,align 1
  %ib = load volatile i64,ptr %ibp,align 1
  %gl = load volatile i16,ptr %descriptors,align 1
  %il = load volatile i16,ptr %idt,align 1
  %gl64 = zext i16 %gl to i64
  %il64 = zext i16 %il to i64
  %tr = call i16 asm sideeffect "str $0","={ax},~{dirflag},~{fpsr},~{flags}"()
  %tr64 = zext i16 %tr to i64
  %cs = call i16 asm sideeffect "movw %cs,$0","={ax},~{dirflag},~{fpsr},~{flags}"()
  %ss = call i16 asm sideeffect "movw %ss,$0","={ax},~{dirflag},~{fpsr},~{flags}"()
  %cs64 = zext i16 %cs to i64
  %ss64 = zext i16 %ss to i64
  %flags = call i64 asm sideeffect "pushfq; popq $0","={ax},~{memory},~{dirflag},~{fpsr},~{flags}"()
  call void @d.local_put(ptr %out,i64 4,i64 %gb)
  call void @d.local_put(ptr %out,i64 5,i64 %ib)
  call void @d.local_put(ptr %out,i64 6,i64 %tr64)
  call void @d.local_put(ptr %out,i64 7,i64 %gl64)
  call void @d.local_put(ptr %out,i64 8,i64 %il64)
  call void @d.local_put(ptr %out,i64 9,i64 %cs64)
  call void @d.local_put(ptr %out,i64 10,i64 %ss64)
  call void @d.local_put(ptr %out,i64 11,i64 %flags)
  ret void
}
define internal i1 @d.context_bindings(i64 %slot) nounwind noinline noredzone noimplicitfloat {
  %control = call i64 @d.load(i64 0)
  %epoch = call i64 @d.load(i64 2)
  %members = call i64 @d.load(i64 3)
  %inventory = call i64 @d.load(i64 13)
  %entry = call i64 @d.load(i64 14)
  %slots = call i64 @d.load(i64 15)
  %boot = call i64 @d.load(i64 16)
  %vectors = call i64 @d.load(i64 19)
  %live = icmp eq i64 %control,1
  %poisoned = icmp eq i64 %control,257
  %terminal = icmp eq i64 %control,259
  %failed = or i1 %poisoned,%terminal
  %known_phase = or i1 %live,%failed
  %fresh = icmp eq i64 %epoch,1
  %complete = icmp eq i64 %members,2
  %same_inventory = icmp eq i64 %inventory,ptrtoint (ptr @topal_x86_boot_processors_v1 to i64)
  %same_entry = icmp eq i64 %entry,ptrtoint (ptr @topal_x86_entry_experiment_v1 to i64)
  %same_slots = icmp eq i64 %slots,ptrtoint (ptr @topal_x86_participant_slots_v1 to i64)
  %same_boot = icmp eq i64 %boot,ptrtoint (ptr @topal_x86_image_boot_observation_v1 to i64)
  %same_vectors = icmp eq i64 %vectors,ptrtoint (ptr @topal_x86_boot_domain_vectors_v1 to i64)
  %offset = mul i64 %slot,36864
  %own = add i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),%offset
  %epoch_at = add i64 %own,8312
  %local_epoch = call i64 @d.read(i64 %epoch_at)
  %same_epoch = icmp eq i64 %local_epoch,%epoch
  %entry_epoch = load atomic i64,ptr getelementptr ([128 x i64],ptr @topal_x86_entry_experiment_v1,i64 0,i64 3) acquire,align 8
  %entry_members = load atomic i64,ptr getelementptr ([128 x i64],ptr @topal_x86_entry_experiment_v1,i64 0,i64 2) acquire,align 8
  %same_entry_epoch = icmp eq i64 %entry_epoch,%epoch
  %same_entry_members = icmp eq i64 %entry_members,%members
  %a = and i1 %known_phase,true
  %b = and i1 %fresh,%complete
  %c = and i1 %same_inventory,%same_entry
  %d = and i1 %same_slots,%same_boot
  %e = and i1 %same_vectors,%same_epoch
  %ab = and i1 %a,%b
  %cd = and i1 %c,%d
  %abcd = and i1 %ab,%cd
  %prior = and i1 %same_entry_epoch,%same_entry_members
  %local = and i1 %abcd,%e
  %all = and i1 %local,%prior
  ret i1 %all
}
define internal i1 @d.context(i64 %slot,i64 %frame,ptr %out) nounwind noinline noredzone noimplicitfloat {
  call void @d.capture(ptr %out)
  %bindings = call i1 @d.context_bindings(i64 %slot)
  %delta = mul i64 %slot,36864
  %base = add i64 ptrtoint (ptr @topal_x86_participant_slots_v1 to i64),%delta
  %ex = add i64 %base,12288
  %idt = add i64 %ex,8192
  %bsp = icmp eq i64 %slot,0
  %wanted_tr = select i1 %bsp,i64 48,i64 32
  %g = call i64 @d.local(ptr %out,i64 4)
  %i = call i64 @d.local(ptr %out,i64 5)
  %t = call i64 @d.local(ptr %out,i64 6)
  %gl = call i64 @d.local(ptr %out,i64 7)
  %il = call i64 @d.local(ptr %out,i64 8)
  %cs = call i64 @d.local(ptr %out,i64 9)
  %ss = call i64 @d.local(ptr %out,i64 10)
  %flags = call i64 @d.local(ptr %out,i64 11)
  %g_ok = icmp eq i64 %g,%ex
  %i_ok = icmp eq i64 %i,%idt
  %t_ok = icmp eq i64 %t,%wanted_tr
  %gl_ok = icmp eq i64 %gl,63
  %il_ok = icmp eq i64 %il,4095
  %cs_ok = icmp eq i64 %cs,16
  %ss_ok = icmp eq i64 %ss,0
  %critical = and i64 %flags,1792
  %flags_ok = icmp eq i64 %critical,0
  %a = and i1 %g_ok,%i_ok
  %b = and i1 %t_ok,%gl_ok
  %c = and i1 %il_ok,%cs_ok
  %d = and i1 %ss_ok,%flags_ok
  %ab = and i1 %a,%b
  %cd = and i1 %c,%d
  %abcd = and i1 %ab,%cd
  %route = and i1 %abcd,%bindings
  br i1 %route,label %interpret,label %bad
interpret:
  %cr0 = call i64 @d.local(ptr %out,i64 0)
  %cr3 = call i64 @d.local(ptr %out,i64 1)
  %cr4 = call i64 @d.local(ptr %out,i64 2)
  %efer = call i64 @d.local(ptr %out,i64 3)
  %saved_cs_at = add i64 %frame,24
  %saved_sp_at = add i64 %frame,40
  %saved_ss_at = add i64 %frame,48
  %saved_cs = call i64 @d.read(i64 %saved_cs_at)
  %saved_sp = call i64 @d.read(i64 %saved_sp_at)
  %saved_ss = call i64 @d.read(i64 %saved_ss_at)
  %kernel_cs = icmp eq i64 %saved_cs,16
  %kernel_ss = icmp eq i64 %saved_ss,24
  %kernel_frame = and i1 %kernel_cs,%kernel_ss
  %stack_top = add i64 %base,8192
  %stack_low = icmp ugt i64 %saved_sp,%base
  %stack_high = icmp ult i64 %saved_sp,%stack_top
  %stack_owned = and i1 %stack_low,%stack_high
  br i1 %bsp,label %bootstrap,label %secondary
secondary:
  %ap0 = icmp eq i64 %cr0,2147549201
  %ap3 = icmp eq i64 %cr3,ptrtoint (ptr @topal_x86_participant_root_v1 to i64)
  %ap4 = icmp eq i64 %cr4,32
  %ape = icmp eq i64 %efer,3328
  %ap_a = and i1 %ap0,%ap3
  %ap_b = and i1 %ap4,%ape
  %ap_c = and i1 %kernel_frame,%stack_owned
  %ap_ab = and i1 %ap_a,%ap_b
  %ap_ok = and i1 %ap_ab,%ap_c
  br i1 %ap_ok,label %ap_done,label %bad
ap_done:
  call void @d.local_put(ptr %out,i64 12,i64 2)
  ret i1 true
bootstrap:
  %boot0 = load volatile i64,ptr getelementptr ([128 x i64],ptr @topal_x86_image_boot_observation_v1,i64 0,i64 1),align 8
  %boot4 = load volatile i64,ptr getelementptr ([128 x i64],ptr @topal_x86_image_boot_observation_v1,i64 0,i64 3),align 8
  %boote = load volatile i64,ptr getelementptr ([128 x i64],ptr @topal_x86_image_boot_observation_v1,i64 0,i64 4),align 8
  %user_cs = icmp eq i64 %saved_cs,43
  %user_ss = icmp eq i64 %saved_ss,35
  %user_frame = and i1 %user_cs,%user_ss
  br i1 %user_frame,label %userspace,label %kernel
kernel:
  %boot_stack_low = icmp uge i64 %saved_sp,1085504
  %boot_stack_high = icmp ult i64 %saved_sp,1572864
  %boot_stack = and i1 %boot_stack_low,%boot_stack_high
  %known_stack = or i1 %stack_owned,%boot_stack
  %bsp0 = icmp eq i64 %cr0,%boot0
  %bsp3 = icmp eq i64 %cr3,1052672
  %bsp4 = icmp eq i64 %cr4,%boot4
  %bspe = icmp eq i64 %efer,%boote
  %bsp_a = and i1 %bsp0,%bsp3
  %bsp_b = and i1 %bsp4,%bspe
  %bsp_c = and i1 %kernel_frame,%known_stack
  %bsp_ab = and i1 %bsp_a,%bsp_b
  %bsp_ok = and i1 %bsp_ab,%bsp_c
  br i1 %bsp_ok,label %bsp_done,label %bad
bsp_done:
  call void @d.local_put(ptr %out,i64 12,i64 1)
  ret i1 true
userspace:
  %wanted0 = or i64 %boot0,65536
  %wanted4 = or i64 %boot4,1536
  %wantede = or i64 %boote,2049
  %user0 = icmp eq i64 %cr0,%wanted0
  %user4 = icmp eq i64 %cr4,%wanted4
  %usere = icmp eq i64 %efer,%wantede
  %user_a = and i1 %user0,%user4
  %user_controls = and i1 %user_a,%usere
  br i1 %user_controls,label %user_owners,label %bad
user_owners:
  %owned_user = call i1 @d.user_context(i64 %cr3,i64 %saved_sp)
  br i1 %owned_user,label %user_done,label %bad
user_done:
  call void @d.local_put(ptr %out,i64 12,i64 3)
  ret i1 true
bad:
  ret i1 false
}
