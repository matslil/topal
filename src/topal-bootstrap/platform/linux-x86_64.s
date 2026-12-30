# TOPAL-BOOT-NATIVE-001. Caller of the Topal solve(String) -> String entry.
# Linux x86-64, stdin and stdout only. No path or command interpretation.
.section .bss
.balign 8
input:
    .skip 8 + 1048576 + 1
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
    movl $1048577, %edx
    subq %r13, %rdx
    syscall
    cmpq $-4, %rax
    je .read
    testq %rax, %rax
    js .io
    jz .ready
    addq %rax, %r13
    cmpq $1048576, %r13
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
.write:
    movl $1, %eax
    movl $1, %edi
    syscall
    cmpq $-4, %rax
    je .write
    testq %rax, %rax
    jle .io
    addq %rax, %rsi
    subq %rax, %rdx
    jnz .write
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
