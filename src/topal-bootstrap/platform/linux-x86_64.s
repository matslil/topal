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
    jmp .read
.ready:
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
.global exhausted
exhausted:
    movl $71, %edi
.exit:
    movl $60, %eax
    syscall
    ud2
.size _start, .-_start
.section .note.GNU-stack,"",@progbits
