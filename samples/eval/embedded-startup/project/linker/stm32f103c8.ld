/*
 * @file    stm32f103c8.ld
 * @brief   Linker script DUY NHẤT: khởi động từ Flash, dữ liệu ở SRAM.
 * @details STM32F103C8T6 danh định: Flash 64 KiB, SRAM 20 KiB.
 *          LMA (.data): Flash; VMA (.data): SRAM; .bss: NOLOAD trong SRAM.
 */

ENTRY(Reset_Handler)

MEMORY
{
    FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 64K
    RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = 20K
}

/* SP được Cortex-M3 lấy từ vector word 0; stack phát triển xuống dưới. */
_estack = ORIGIN(RAM) + LENGTH(RAM);
_Min_Stack_Size = 1024;

SECTIONS
{
    /* Vector phải nằm đầu ảnh Flash và không được gc-sections loại bỏ. */
    .isr_vector :
    {
        . = ALIGN(4);
        KEEP(*(.isr_vector))
        . = ALIGN(4);
    } > FLASH

    /* Instruction và hằng read-only vẫn ở Flash trong suốt lúc chạy. */
    .text :
    {
        . = ALIGN(4);
        *(.text*)
        *(.rodata*)
        . = ALIGN(4);
    } > FLASH

    /* Các section ABI của ARM: thường rỗng ở ví dụ freestanding này. */
    .ARM.extab : { *(.ARM.extab*) } > FLASH
    .ARM.exidx : { *(.ARM.exidx*) } > FLASH

    /* Địa chỉ CHẠY ở RAM, dữ liệu khởi tạo được LƯU trong Flash. */
    .data :
    {
        . = ALIGN(4);
        _sdata = .;
        *(.data*)
        . = ALIGN(4);
        _edata = .;
    } > RAM AT > FLASH
    _sidata = LOADADDR(.data);

    /* Không chiếm payload trong BIN; startup ghi 0 lên SRAM. */
    .bss (NOLOAD) :
    {
        . = ALIGN(4);
        _sbss = .;
        *(.bss*)
        *(COMMON)
        . = ALIGN(4);
        _ebss = .;
    } > RAM

    . = ALIGN(8);
    _end = .;

    /* Đây là kiểm tra tĩnh, không thay thế guard stack khi chạy thật. */
    ASSERT((_end + _Min_Stack_Size) <= _estack, "Khong du SRAM cho du lieu va stack")
}
