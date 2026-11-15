; Private address binding only. The selected provider's actual native ABI is
; decoded from its own component and caller, never inferred from this label.
declare void @topal_x86_systems_static_image_process_enter()
@topal_bootstrap_storage = external global [65536 x i8]

define internal void @p.r.phase.observe(i64 %stage) nounwind noinline noredzone noimplicitfloat {
  call void asm sideeffect "","r,~{memory},~{dirflag},~{fpsr},~{flags}"(i64 %stage)
  ret void
}

define internal void @p.r.phase.initialize() nounwind noinline noredzone noimplicitfloat {
{{PREREQUISITES}}
  %controller = ptrtoint ptr getelementptr ([65536 x i8],ptr @topal_bootstrap_storage,i64 0,i64 512) to i64
  %controller_end = add i64 %controller,416
  call void @p.r.view(i64 %controller,i64 416)
  call void @p.r.extent(i64 %controller,i64 %controller_end)
  call void @p.r.ram(i64 %boot,i64 %controller,i64 %controller_end)
  call void @p.r.view(i64 {{STACK_START}},i64 {{STACK_BYTES}})
  call void @p.r.ram(i64 %boot,i64 {{STACK_START}},i64 {{STACK_END}})
  br label %controller_zero
controller_zero:
  %ci = phi i64 [0,%0],[%next_ci,%controller_zero]
  %co = shl i64 %ci,3
  %ca = add i64 %controller,%co
  %cv = call i64 @p.read(i64 %ca)
  %cz = icmp eq i64 %cv,0
  call void @p.r.check(i1 %cz)
  %next_ci = add i64 %ci,1
  %controller_done = icmp eq i64 %next_ci,52
  br i1 %controller_done,label %header,label %controller_zero
header:
  call void @p.r.phase.observe(i64 1)
{{HEADER_CHECKS}}
  %claim_at = getelementptr [32 x i64],ptr @topal_x86_returned_phase_storage_v1,i64 0,i64 20
  %claim = cmpxchg ptr %claim_at,i64 0,i64 -1 acq_rel acquire,align 8
  %won = extractvalue {i64,i1} %claim,1
  call void @p.r.check(i1 %won)
{{CONTENT_WRITES}}
  store atomic i64 1,ptr %claim_at release,align 8
  %published = call i64 @p.r.word(i64 20)
  %published_ok = icmp eq i64 %published,1
  call void @p.r.check(i1 %published_ok)
  call void @p.r.phase.observe(i64 2)
  ret void
}
