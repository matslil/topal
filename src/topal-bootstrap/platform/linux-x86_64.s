# TOPAL-BOOT-NATIVE-001. Caller of the Topal solve(String) -> String entry.
# Linux x86-64, standard streams only. No path or command interpretation.
# TOPAL-BOOT-PROFILE-004 and 007. Both emitters check this private byte limit
# before flattening the result. TOPAL-BOOT-PROFILE-008 also selects
# source and scratch capacity here, independently of the program.
.ifndef SOURCE_BYTES
    .set SOURCE_BYTES, 1048576
.endif
.ifndef ARENA_BYTES
    .set ARENA_BYTES, 134217728
.endif
.section .rodata
.balign 8
.global topal_arena_limit
.hidden topal_arena_limit
.type topal_arena_limit,@object
topal_arena_limit:
    .quad ARENA_BYTES
.size topal_arena_limit, .-topal_arena_limit
.global topal_output_limit
.hidden topal_output_limit
.type topal_output_limit,@object
topal_output_limit:
.ifdef MODULE_BYTES
    .quad MODULE_BYTES
.else
    .quad 1048576
.endif
.size topal_output_limit, .-topal_output_limit
# TOPAL-BOOT-PROFILE-005. Only a compiler entry linked for this
# revision can request a diagnostic on rejection.
.global topal_diagnostics_enabled
.hidden topal_diagnostics_enabled
.type topal_diagnostics_enabled,@object
topal_diagnostics_enabled:
.ifdef DIAGNOSTICS
    .byte 1
.else
    .byte 0
.endif
.size topal_diagnostics_enabled, .-topal_diagnostics_enabled
.section .bss
.balign 8
.global arena
.hidden arena
.type arena,@object
arena:
    .skip ARENA_BYTES
.size arena, .-arena
input:
    .skip 8 + SOURCE_BYTES + 1
.text
.global _start
.type _start,@function
_start:
.ifdef TEXT_INPUT
    leaq input+8(%rip), %r12
    xorl %r13d, %r13d
.read:
    xorl %eax, %eax
    xorl %edi, %edi
    leaq (%r12,%r13), %rsi
    movl $(SOURCE_BYTES+1), %edx
    subq %r13, %rdx
    syscall
    cmpq $-4, %rax
    je .read
    testq %rax, %rax
    js .io
    jz .ready
    addq %rax, %r13
    cmpq $SOURCE_BYTES, %r13
    ja .reject
.ifndef UTF8_INPUT
    xorl %ecx, %ecx
.validate:
    cmpb $0, (%rsi,%rcx)
    js .reject
.ifndef RAW_RESULT
    je .reject
    cmpb $13, (%rsi,%rcx)
    je .reject
.endif
    incq %rcx
    cmpq %rax, %rcx
    jb .validate
.endif
    jmp .read
.ready:
.ifdef UTF8_INPUT
    # TOPAL-SYN-SOURCE-001. A read may split a scalar or CRLF.
    # Validate the buffered bytes before exposing a Topal String.
    # r12 = start, r13 = end, rsi = reader, rdi = writer <= reader.
    cld
    movq %r12, %rsi
    movq %r12, %rdi
    addq %r12, %r13
.scalar:
    cmpq %r13, %rsi
    je .decoded
    movq %rsi, %r8
    movzbl (%rsi), %eax
    incq %rsi
    testl %eax, %eax
    jz .reject
    cmpl $13, %eax
    je .cr
    cmpl $128, %eax
    jb .ascii
    cmpl $0xc2, %eax
    jb .reject
    cmpl $0xe0, %eax
    jb .two
    cmpl $0xf0, %eax
    jb .three
    cmpl $0xf4, %eax
    ja .reject
    andl $7, %eax
    movl $3, %ecx
    movl $0x10000, %edx
    jmp .continuation
.three:
    andl $15, %eax
    movl $2, %ecx
    movl $0x800, %edx
    jmp .continuation
.two:
    andl $31, %eax
    movl $1, %ecx
    movl $0x80, %edx
.continuation:
    cmpq %r13, %rsi
    je .reject
    movzbl (%rsi), %r9d
    incq %rsi
    subl $128, %r9d
    cmpl $63, %r9d
    ja .reject
    shll $6, %eax
    orl %r9d, %eax
    decl %ecx
    jnz .continuation
    # Reject overlong sequences, out-of-range values, surrogate
    # code points, FDD0..FDEF and the last two values in every plane.
    cmpl %edx, %eax
    jb .reject
    cmpl $0x10ffff, %eax
    ja .reject
    leal -0xd800(%rax), %edx
    cmpl $0x800, %edx
    jb .reject
    leal -0xfdd0(%rax), %edx
    cmpl $32, %edx
    jb .reject
    cmpw $0xfffe, %ax
    jae .reject
    cmpq %r12, %r8
    jne .preserve
    cmpl $0xfeff, %eax
    je .scalar
.preserve:
    movq %rsi, %rcx
    subq %r8, %rcx
    movq %r8, %rsi
    rep movsb
    jmp .scalar
.cr:
    cmpq %r13, %rsi
    je .reject
    cmpb $10, (%rsi)
    jne .reject
    # Leave the LF for the next iteration.
    jmp .scalar
.ascii:
    stosb
    jmp .scalar
.decoded:
    subq %r12, %rdi
    movq %rdi, %r13
.endif
    movq %r13, input(%rip)
.endif
    leaq input(%rip), %rdi
    call solve
    leaq 8(%rax), %rsi
    movq (%rax), %rdx
    testq %rdx, %rdx
.ifdef RAW_RESULT
    jz .success
.else
    jz .reject
.endif
    movl $1, %edi
    xorl %r8d, %r8d
    jmp .write
# TOPAL-TYPE-RESULT-PROJECT-001. A failed projection at the
# application root returns the supplied Error on stdout with status 1.
.global topal_projection
.hidden topal_projection
.type topal_projection,@function
topal_projection:
    movq (%rdi), %rdx
    leaq 8(%rdi), %rsi
    movl $1, %edi
    movl $1, %r8d
    jmp .write
.size topal_projection, .-topal_projection
# TOPAL-COMPILER-ANONYMOUS-REPEATED-PATTERN-001. The compiler
# supplies a constant length-prefixed diagnostic. This entry never
# returns to the failed match or runs the anonymous body.
.global pattern_error
.type pattern_error,@function
.global topal_diagnostic
.hidden topal_diagnostic
.type topal_diagnostic,@function
topal_diagnostic:
pattern_error:
    movq (%rdi), %rdx
    leaq 8(%rdi), %rsi
    movl $2, %edi
    movl $65, %r8d
.size pattern_error, .-pattern_error
.size topal_diagnostic, .-topal_diagnostic
.write:
    movl $1, %eax
    syscall
    cmpq $-4, %rax
    je .write
    testq %rax, %rax
    jle .io
    addq %rax, %rsi
    subq %rax, %rdx
    jnz .write
    movl %r8d, %edi
    jmp .exit
.success:
    xorl %edi, %edi
    jmp .exit
.reject:
    movl $65, %edi
    jmp .exit
.io:
    movl $74, %edi
    jmp .exit
.global corrupt
corrupt:
    movl $70, %edi
    jmp .exit
.global exhausted
exhausted:
    movl $71, %edi
.exit:
    movl $60, %eax
    syscall
    ud2
.size _start, .-_start
.section .note.GNU-stack,"",@progbits
