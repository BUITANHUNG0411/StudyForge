/* STM32F103C8: Flash 64 KiB, SRAM 20 KiB. Script là dữ liệu đầu vào của linker. */
ENTRY(Reset_Handler)

/* Tên vùng chỉ dùng trong script. r/w/x là thuộc tính phục vụ bố trí section. */
MEMORY
{
    FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 64K
    RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = 20K
}

/* Symbol đỉnh stack: ranh giới trên SRAM, không tạo thêm một biến 4 byte. */
_estack = ORIGIN(RAM) + LENGTH(RAM);

SECTIONS
{
    /* Bảng vector ở đầu ảnh; KEEP bảo toàn nó khi dùng --gc-sections. */
    .isr_vector :
    {
        . = ALIGN(4);
        KEEP(*(.isr_vector))
        . = ALIGN(4);
    } > FLASH

    /* Gom mã và hằng chỉ đọc từ các object, giữ địa chỉ cuối căn 4 byte. */
    .text :
    {
        . = ALIGN(4);
        *(.text*)
        *(.rodata*)
        . = ALIGN(4);
    } > FLASH

    /* Chỉ mục unwind ARM nếu có; không phải bảng vector. */
    .ARM.exidx :
    {
        *(.ARM.exidx*)
    } > FLASH

    /* VMA ở RAM, initializer tại LMA trong Flash. Startup thực hiện copy. */
    .data :
    {
        . = ALIGN(4);
        __data_start__ = .;
        *(.data*)
        . = ALIGN(4);
        __data_end__ = .;
    } > RAM AT > FLASH
    __data_load__ = LOADADDR(.data);

    /* BSS cần vùng RAM nhưng không mang initializer; startup đưa vùng này về 0. */
    .bss (NOLOAD) :
    {
        . = ALIGN(4);
        __bss_start__ = .;
        *(.bss*)
        *(COMMON)
        . = ALIGN(4);
        __bss_end__ = .;
    } > RAM

    /* Ranh giới sau dữ liệu tĩnh, căn 8 byte; không phải bộ cấp phát heap. */
    . = ALIGN(8);
    _end = .;

    /* Chỉ kiểm tra khoảng trống tĩnh lớn hơn 1024 byte, không đo stack lúc chạy. */
    ASSERT(_end < _estack - 1024, "Static RAM margin must exceed 1024 bytes")
}
