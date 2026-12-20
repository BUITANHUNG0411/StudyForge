/*
 * @file    startup_stm32f103.s
 * @brief   Startup tối giản cho STM32F103C8T6, ARM Cortex-M3.
 * @details
 *   1. CPU đọc MSP và PC từ vector table sau reset.
 *   2. Copy .data từ Flash (LMA) sang SRAM (VMA).
 *   3. Xóa .bss trong SRAM.
 *   4. Gọi main(); nếu main trả về thì dừng tại đây.
 *
 *   Không cấu hình PLL/clock, không khởi tạo C++ hoặc libc runtime.
 *   Đây là bài thực hành startup tối giản, không phải startup production.
 */

.syntax unified
.cpu cortex-m3
.thumb

/* 16 vector lõi + 43 IRQ ngoại vi của STM32F103 medium-density. */
.section .isr_vector, "a", %progbits
.balign 4
.global __isr_vector
.type __isr_vector, %object
__isr_vector:
    .word _estack                 /* 0: MSP ban đầu (do linker cung cấp). */
    .word Reset_Handler           /* 1: PC sau reset; Thumb bit phải là 1. */
    .word Default_Handler         /* 2: NMI */
    .word Default_Handler         /* 3: HardFault */
    .word Default_Handler         /* 4: MemManage */
    .word Default_Handler         /* 5: BusFault */
    .word Default_Handler         /* 6: UsageFault */
    .word 0                       /* 7-10: Reserved */
    .word 0
    .word 0
    .word 0
    .word Default_Handler         /* 11: SVCall */
    .word Default_Handler         /* 12: DebugMonitor */
    .word 0                       /* 13: Reserved */
    .word Default_Handler         /* 14: PendSV */
    .word Default_Handler         /* 15: SysTick */
    .rept 43                      /* IRQ0..IRQ42: handler mặc định. */
    .word Default_Handler
    .endr
.size __isr_vector, . - __isr_vector

/* Phần code được linker đặt vào .text trong Flash. */
.section .text.Reset_Handler, "ax", %progbits
.balign 2
.global Reset_Handler
.type Reset_Handler, %function
.thumb_func
Reset_Handler:
    /* r0: LMA của .data trong Flash; r1-r2: vùng .data trong SRAM. */
    ldr r0, =_sidata
    ldr r1, =_sdata
    ldr r2, =_edata

.global Startup_Data_Copy
Startup_Data_Copy:
    cmp r1, r2
    bcs Startup_Data_Done
    ldr r3, [r0], #4              /* Đọc 32 bit từ Flash, tăng r0. */
    str r3, [r1], #4              /* Ghi 32 bit vào SRAM, tăng r1. */
    b Startup_Data_Copy

.global Startup_Data_Done
Startup_Data_Done:
    /* r0-r1: đầu và cuối .bss; tất cả word trong đoạn này được xóa. */
    ldr r0, =_sbss
    ldr r1, =_ebss
    movs r2, #0

.global Startup_Bss_Clear
Startup_Bss_Clear:
    cmp r0, r1
    bcs Startup_Bss_Done
    str r2, [r0], #4
    b Startup_Bss_Clear

.global Startup_Bss_Done
Startup_Bss_Done:
    bl main

/* Nếu main() trả về, không chạy sang địa chỉ không xác định. */
.Lstop:
    b .Lstop

.ltorg
.size Reset_Handler, . - Reset_Handler

/* Không bật IRQ trong bài này: mọi vector ngoại vi đều về handler mặc định. */
.section .text.Default_Handler, "ax", %progbits
.balign 2
.global Default_Handler
.type Default_Handler, %function
.thumb_func
Default_Handler:
    b Default_Handler
.size Default_Handler, . - Default_Handler
