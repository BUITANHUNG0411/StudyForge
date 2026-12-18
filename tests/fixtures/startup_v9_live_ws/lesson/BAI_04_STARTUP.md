# Bài 04. Startup: CPU làm gì trước main?

Firmware được nạp vào Flash, nhưng biến Data của chương trình lại được truy cập trong SRAM. Trước khi main kiểm tra giá trị đó, startup phải đưa dữ liệu khởi tạo tới đúng địa chỉ. Startup cũng chuẩn bị các biến ban đầu bằng 0 và chuyển điều khiển sang hàm C.

Bài 02 đã theo dõi compiler và linker; Bài 03 đã quan sát lời gọi hàm và stack. Bài này đi qua khoảng thời gian từ reset tới main: đọc vector, lấy các địa chỉ do linker cung cấp, copy .data, xóa .bss và gọi main.

Sau bài, bạn cần làm được:

- Đọc hai word vector đầu để xác định MSP ban đầu và reset handler.
- Nối các symbol linker với thanh ghi nguồn, đích và giới hạn trong startup.
- Phân biệt nạp Flash bằng debugger với copy dữ liệu do CPU thực hiện.
- Dừng trước một instruction ghi SRAM, đọc trạng thái, thực hiện lệnh và đọc lại đúng word vừa ghi.
- Xác định thời điểm Data, Zero, DataOk, BssOk và Count có giá trị để đối chiếu.

Ví dụ dùng STM32F103C8T6, Flash 64 KiB, SRAM 20 KiB, khởi động từ Main Flash với BOOT0=0. Cần kiến thức biến/địa chỉ/hex và quy trình GDB của Bài 01–03. Các số địa chỉ minh họa được đối chiếu với GNU Arm GCC 10.3.1 và cấu hình -O0 -g3; tên symbol và vùng nhớ là mốc tìm kiếm khi toolchain khác bố trí khác.

| Trình tự học | Nội dung | Điều kiện |
|---|---|---|
| Mục 1–5 | Chuẩn bị, source, vector, linker và startup | Máy tính và project |
| Mục 6 | Build, đọc ELF/BIN và địa chỉ | Arm GNU Toolchain |
| Mục 7–10 | Nạp, bước lệnh copy/clear, vào main | Blue Pill, ST-Link, OpenOCD và GDB |
| Mục 11–12 | Xử lý lỗi, bài tập và tự kiểm tra | Output đã ghi từ phần thực hành |

## 1. Chuẩn bị và thư mục làm việc

### 1.1. Ba tệp source có sẵn

```text
Bai_04_Startup/
├── BAI_04_STARTUP.md
├── assets/svg/
└── project/                         ← thư mục làm việc của Terminal A và B
    ├── src/main.c                  Kiểm tra kết quả khởi tạo
    ├── startup/startup_stm32f103.s  Vector và các vòng copy/clear
    └── linker/stm32f103c8.ld        Địa chỉ Flash/SRAM và symbol biên
```

Mở Terminal A tại thư mục gốc `STM32F103_Bluepill`, nơi chứa các thư mục bài học, `Tai_lieu_chung` và `tools`. Trên Windows dùng MSYS2 UCRT64; trên macOS/Linux dùng terminal thông thường. Chuyển vào project bằng đường dẫn tương đối:

```sh
cd Bai_04_Startup/project
pwd
ls src/main.c startup/startup_stm32f103.s linker/stm32f103c8.ld
```

**Đạt:** pwd kết thúc bằng `Bai_04_Startup/project`; ls tìm đủ các tệp nêu trên. Từ đây, giữ Terminal A tại project. Mọi đường dẫn như `src/main.c` hoặc `build/flash/firmware.elf` đều tính từ thư mục này. Khi mở Terminal B, cũng bắt đầu ở gốc khóa học rồi chuyển vào cùng project theo lệnh trong phần kết nối GDB.

### 1.2. Kiểm tra công cụ

Cài theo [hướng dẫn chung](../Tai_lieu_chung/HUONG_DAN_CONG_CU.md), chọn đúng hệ điều hành. Tại Terminal A:

```sh
arm-none-eabi-gcc --version
arm-none-eabi-ld --version
arm-none-eabi-objcopy --version
arm-none-eabi-objdump --version
arm-none-eabi-readelf --version
arm-none-eabi-nm --version
```

**Đạt:** sáu lệnh in được phiên bản. Đến mục 7 cần thêm OpenOCD và GDB ARM. Trên máy chỉ có gdb-multiarch, dùng tên đó thay arm-none-eabi-gdb khi mở debugger.

Khối sh nhập trong shell; khối gdb nhập tại dấu nhắc `(gdb)`. Dấu `\` cuối dòng nối lệnh sang dòng tiếp theo. Không sao chép output minh họa vào lệnh. Chỉ chuyển bước sau khi lệnh hoàn tất và đầu ra khớp điểm kiểm tra.

## 2. Đọc chương trình và dự đoán trạng thái

### 2.1. main.c kiểm tra điều gì?

Mở project/src/main.c. Toàn bộ ứng dụng:

```c
/**
 * @file    main.c
 * @brief   Kiểm tra .data và .bss sau khi startup khởi tạo bộ nhớ.
 * @details Quan sát các biến Data, Zero và Count bằng GDB.
 */

#include <stdint.h>

#define DATA_INIT_VALUE    (0x2468ACE0UL)

/* Data thuộc .data: giá trị khởi tạo được copy từ Flash vào SRAM. */
volatile uint32_t Data = DATA_INIT_VALUE;

/* Các biến .bss được startup xóa về 0 trước khi gọi main(). */
volatile uint32_t Zero;
volatile uint32_t DataOk;
volatile uint32_t BssOk;
volatile uint32_t Count;

/**
 * @brief   Kiểm tra bộ nhớ đã khởi tạo rồi duy trì vòng lặp chính.
 * @return  int Chương trình chạy liên tục, không trả về.
 */
int main(void)
{
    /* Kiểm tra giá trị .data đã được copy đúng từ Flash. */
    if (Data == DATA_INIT_VALUE)
    {
        DataOk = 1U;
    }
    else
    {
        DataOk = 0U;
    }

    /* Kiểm tra .bss đã được xóa về 0. */
    if (Zero == 0U)
    {
        BssOk = 1U;
    }
    else
    {
        BssOk = 0U;
    }

    /* Chỉ tăng Count khi cả hai phép kiểm tra đều đúng. */
    while (1)
    {
        if ((DataOk == 1U) && (BssOk == 1U))
        {
            Count = Count + 1U;
        }
    }
}
```

Data có initializer 0x2468ACE0. Zero, DataOk, BssOk và Count không có initializer tường minh trong source. Khi main bắt đầu, môi trường C của project phải có Data đúng giá trị và bốn biến còn lại bằng 0.

Hai câu if chỉ ghi kết quả vào DataOk/BssOk, giữ nguyên Data/Zero. Count tăng khi cả hai cờ bằng 1. Volatile giữ các truy cập phục vụ quan sát, không bảo đảm atomic hoặc đồng bộ giữa các ngữ cảnh.

| Thời điểm | Data | Zero | DataOk/BssOk | Count |
|---|---|---|---|---|
| CPU dừng trước copy/clear | Đọc trạng thái SRAM thực, chưa lấy làm kỳ vọng C | Tương tự | Tương tự | Tương tự |
| Startup đã hoàn tất, trước main | 0x2468ACE0 | 0 | 0/0 | 0 |
| Main qua hai câu if | Giữ nguyên | Giữ nguyên | 1/1 | 0 nếu dừng trước lượt tăng đầu |
| Watchpoint Count đầu tiên | Giữ nguyên | Giữ nguyên | 1/1 | 1 |

### 2.2. Build, nạp và startup là ba công việc

| Công việc | Chủ thể | Kết quả |
|---|---|---|
| Build/link | Compiler, assembler, linker trên máy tính | Object và ELF có địa chỉ |
| Nạp | GDB qua OpenOCD/ST-Link | Ghi các vùng nạp của ELF vào Flash |
| Startup | CPU chạy instruction trên MCU | Copy initializer sang SRAM, ghi 0 cho .bss rồi gọi main |

GDB mở ELF để có symbol và debug info. BIN là ảnh byte trích từ ELF để đọc/đối chiếu; lệnh load của phiên này dùng ELF. Sau nạp, CPU vẫn phải chạy startup để chuẩn bị biến runtime.

![Các công việc trên máy tính và khi CPU khởi động](assets/svg/h01-hai-flow-build-runtime.svg)

Trong assembly, LDR là instruction đọc bộ nhớ vào thanh ghi. Trong GDB, load là lệnh yêu cầu nạp firmware. Hai tên này thuộc hai công việc khác nhau.

## 3. Reset, alias Flash và bảng vector

### 3.1. CPU lấy điểm bắt đầu từ đâu?

Với BOOT0=0, STM32F103 ánh xạ Main Flash tại vùng boot alias 0x00000000. Nội dung cũng truy cập được qua địa chỉ Flash chuẩn 0x08000000, nơi firmware được linker bố trí. Hai địa chỉ này không có nghĩa có hai bản firmware độc lập.

Khi reset, CPU dùng hai word đầu của vector:

| Offset | Nội dung | CPU sử dụng |
|---:|---|---|
| +0x00 | `_estack` | MSP ban đầu |
| +0x04 | Reset vector có Thumb bit | Điểm bắt đầu thực thi handler |

![Hai word vector đầu và các giá trị CPU nhận sau reset](assets/svg/h02-boot-alias-vector.svg)

SRAM bắt đầu 0x20000000, dài 20 KiB, nên `_estack` bằng 0x20005000. Đó là ranh giới ngay sau byte cuối SRAM 0x20004FFF; khi cần dùng stack, SP giảm để dùng vùng bên dưới. MSP không chứa sẵn một giá trị local của C.

Reset vector có bit 0 bằng 1 cho trạng thái Thumb. Khi đối chiếu PC với word vector, xét bit này; địa chỉ instruction được căn phù hợp. Ví dụ reset vector 0x08000155 tương ứng instruction đầu handler tại 0x08000154 trong bản minh họa.

### 3.2. Các entry còn lại

Project có 16 vị trí vector lõi và 43 vị trí IRQ của STM32F103 medium-density, tổng 59 word = 236 byte.

| Entry | Nội dung trong source |
|---:|---|
| 0 | MSP ban đầu |
| 1 | Reset_Handler |
| 2–6 | NMI và các fault, trỏ Default_Handler trong ví dụ |
| 7–10 | Reserved, bằng 0 |
| 11–12 | SVCall, DebugMonitor |
| 13 | Reserved, bằng 0 |
| 14–15 | PendSV, SysTick |
| 16–58 | IRQ0–IRQ42, trỏ Default_Handler |

Bài không bật IRQ. Default_Handler dừng ở một vòng lặp; việc phân tích fault được học tiếp ở Bài 05.

### 3.3. Thanh ghi dùng trong startup

| Thanh ghi | Vai trò ở bài này |
|---|---|
| SP/MSP | Con trỏ stack chính sau reset |
| PC | Instruction đang được debugger quan sát |
| LR | Địa chỉ quay về khi BL gọi main |
| r0–r3 | Con trỏ, giới hạn hoặc dữ liệu của từng vòng startup |

Vai trò r0–r3 thay đổi giữa hai vòng. Khi đọc một điểm dừng, xác định đang ở copy hay clear trước khi diễn giải giá trị thanh ghi.

## 4. Linker bố trí bộ nhớ và cung cấp symbol

### 4.1. Toàn bộ linker script

Mở project/linker/stm32f103c8.ld:

```ld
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
```

MEMORY khai báo Flash 64 KiB từ 0x08000000 và SRAM 20 KiB từ 0x20000000. Thuộc tính rx/rwx phục vụ linker chọn vùng, không tự tạo bảo vệ phần cứng.

`.isr_vector` ở đầu ảnh Flash. KEEP giữ bảng vector khi linker loại section không dùng. `.text` gom instruction và các input section .rodata; hằng chỉ đọc trong project này thuộc output .text. `.ARM.extab`/`.ARM.exidx` dành cho thông tin ABI nếu toolchain tạo ra.

![Địa chỉ Flash, dữ liệu SRAM và hướng dành chỗ trên stack](assets/svg/h03-bo-tri-flash-sram.svg)

### 4.2. Địa chỉ chạy và địa chỉ initializer

`.data > RAM AT > FLASH` cho .data hai địa chỉ:

- VMA: địa chỉ biến được sử dụng khi chương trình chạy, nằm trong SRAM.
- LMA: địa chỉ chứa initializer trong ảnh nạp, nằm trong Flash.

VMA là thuật ngữ của linker; ở ví dụ này không suy ra CPU có một hệ thống MMU. `_sidata = LOADADDR(.data)` lấy địa chỉ đầu initializer. Linker chốt địa chỉ, còn startup thực hiện copy.

| Symbol | Ý nghĩa | Thanh ghi dùng trong vòng tương ứng |
|---|---|---|
| `_sidata` | Đầu initializer .data trong Flash | r0, nguồn copy |
| `_sdata` | Đầu .data trong SRAM | r1, đích copy |
| `_edata` | Ngay sau .data trong SRAM | r2, giới hạn copy |
| `_sbss` | Đầu .bss trong SRAM | r0, đích clear |
| `_ebss` | Ngay sau .bss trong SRAM | r1, giới hạn clear |
| `_estack` | Đỉnh stack | Được đặt vào word vector đầu |

![Các symbol đầu và cuối vùng copy/clear](assets/svg/h04-linker-sections-symbol.svg)

Các symbol biên là tên của địa chỉ, không phải những biến C chứa địa chỉ đó. Lấy địa chỉ `_sidata` và đọc word tại địa chỉ ấy là hai thao tác khác nhau.

### 4.3. Khoảng đầu–cuối và điều kiện căn chỉnh

Vòng copy xử lý `[_sdata, _edata)`; vòng clear xử lý `[_sbss, _ebss)`. Địa chỉ cuối là ranh giới không được ghi. Với mẫu hiện tại, .data dài 4 byte và .bss dài 16 byte.

ALIGN(4) căn các biên theo word, phù hợp với thao tác tăng con trỏ 4 byte. .bss dùng NOLOAD và không mang một dãy 16 byte zero để nạp từ BIN; startup ghi các số 0 vào SRAM khi chạy.

`_end` là ranh giới sau dữ liệu tĩnh. ASSERT kiểm tra còn ít nhất 1024 byte từ `_end` tới `_estack` ở thời điểm link. Điều kiện này không giới hạn stack động ở 1024 byte và không theo dõi tràn stack lúc CPU chạy. ENTRY đặt entry của ELF; reset phần cứng vẫn đi qua vector.

## 5. Đọc startup assembly theo thứ tự chạy

### 5.1. Toàn bộ source

Mở project/startup/startup_stm32f103.s. Tệp .s là assembly đầu vào, không phải main.s do compiler tạo:

```asm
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
```

| Thành phần | Ý nghĩa |
|---|---|
| .syntax/.cpu/.thumb | Chọn cú pháp, lõi và tập lệnh |
| .section | Chọn input section để đặt nội dung |
| .word | Tạo một word dữ liệu 32 bit, ví dụ vector |
| .global | Công bố tên symbol cho linker/debugger |
| .thumb_func | Đánh dấu điểm vào hàm Thumb |
| .rept 43 | Assembler tạo 43 entry, không phải vòng lặp CPU |
| LDR/STR/CMP/B/BL | Instruction được CPU thực hiện |

Các nhãn Startup_Data_Copy, Startup_Data_Done, Startup_Bss_Clear, Startup_Bss_Done là mốc giữa Reset_Handler. GDB có thể vẫn hiển thị tên frame Reset_Handler tại các mốc đó; dùng PC và `x/i $pc` để xác nhận instruction.

### 5.2. Lấy địa chỉ trước, đọc dữ liệu sau

Ba dòng đầu Reset_Handler chuẩn bị r0/r1/r2 cho vòng copy. `ldr r0, =_sidata` là pseudo-instruction để đưa giá trị địa chỉ vào r0. Assembler có thể hiện thực bằng literal pool; disassembly có thể hiển thị LDR tương đối PC thay vì dấu =symbol.

`ldr r3, [r0], #4` mới đọc dữ liệu tại địa chỉ r0 cũ vào r3. Sau đó r0 tăng 4. Dấu ngoặc vuông biểu diễn truy cập bộ nhớ; phần #4 phía sau ngoặc là tăng con trỏ sau truy cập, còn gọi là post-index.

### 5.3. Hai vòng và lời gọi main

![Luồng thực thi các vòng copy và clear trong Reset_Handler](assets/svg/h05-reset-handler-flow.svg)

Vòng copy thực hiện:

1. CMP so sánh đích hiện tại r1 với giới hạn r2, cập nhật condition flags.
2. BCS thoát khi so sánh unsigned thấy r1 lớn hơn hoặc bằng r2; disassembler có thể viết BHS.
3. LDR đọc một word Flash vào r3, tăng r0 thêm 4.
4. STR ghi r3 vào SRAM tại r1 cũ, tăng r1 thêm 4.
5. B quay lại so sánh trước lượt tiếp theo.

Sau copy, r0 được nạp lại bằng `_sbss`, r1 bằng `_ebss`, r2 bằng 0. Vòng clear không đọc initializer Flash; nó ghi r2 vào từng word SRAM và tăng r0. Khi r0 tới `_ebss`, CPU tới nhãn trước BL main.

BL main chuyển điều khiển sang C và ghi địa chỉ quay về vào LR. Nếu main trả về, nhánh .Lstop giữ CPU trong vòng lặp. Source chỉ chuẩn bị môi trường tối thiểu cho ví dụ C này; chưa có các bước clock, ngoại vi, C++ constructor hoặc libc runtime của một hệ thống lớn.

## 6. Terminal A — build thủ công và đọc ELF

### 6.1. Tạo object, link và tạo BIN

Terminal A ở project. Chạy từng khối; chỉ chuyển bước khi lệnh không báo lỗi:

```sh
mkdir -p build/flash
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -O0 -g3 \
  -std=c11 -Wall -Wextra -ffreestanding \
  -c src/main.c -o build/flash/main.o
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -g3 \
  -c startup/startup_stm32f103.s -o build/flash/startup.o
```

**Đạt:** có main.o và startup.o trong project/build/flash. -c dừng ở object; -o đặt tên đầu ra. -O0 giúp theo dõi source; -g3 giữ thông tin debug. Cortex-M3 và Thumb chọn đúng CPU/tập lệnh, -std=c11 chọn chuẩn C, -Wall/-Wextra bật cảnh báo, -ffreestanding chọn môi trường nhúng.

```sh
arm-none-eabi-ld -T linker/stm32f103c8.ld \
  -Map build/flash/firmware.map \
  build/flash/main.o build/flash/startup.o \
  -o build/flash/firmware.elf
arm-none-eabi-objcopy -O binary \
  build/flash/firmware.elf build/flash/firmware.bin
```

**Đạt:** có ELF/MAP/BIN trong build/flash. -T chọn linker script, -Map tạo bản đồ liên kết. ELF giữ symbol/debug, BIN giữ byte ảnh nạp. Nếu sửa source, tạo lại object tương ứng rồi link/xuất BIN; nếu chỉ sửa linker script, chạy lại khối link/xuất BIN.

### 6.2. Đọc section và symbol của bản đang dùng

```sh
arm-none-eabi-size build/flash/firmware.elf
arm-none-eabi-readelf -lW build/flash/firmware.elf
arm-none-eabi-objdump -h build/flash/firmware.elf
arm-none-eabi-nm -n build/flash/firmware.elf
arm-none-eabi-objdump -d --disassemble=Reset_Handler build/flash/firmware.elf
```

**Đạt:** ELF có vector ở 0x08000000, .data có VMA trong SRAM/LMA trong Flash, .bss có địa chỉ trong SRAM và các symbol startup đầy đủ. Kiểm tra toàn bộ khoảng địa chỉ theo kích thước, không chỉ địa chỉ đầu.

| Nội dung | Bản GNU GCC 10.3.1 minh họa |
|---|---|
| .isr_vector | 236 byte, bắt đầu 0x08000000 |
| .data | 4 byte, VMA 0x20000000, LMA 0x080001A0 |
| .bss | 16 byte, từ 0x20000004 đến trước 0x20000014 |
| Reset_Handler | Instruction đầu 0x08000154 |
| Startup_Data_Copy | 0x0800015A, CMP r1,r2 |
| Startup_Data_Done | 0x0800016C, bắt đầu chuẩn bị .bss |
| Startup_Bss_Clear | 0x08000172, CMP r0,r1 |
| Startup_Bss_Done | 0x08000180, BL main |
| size / BIN | text=416, data=4, bss=16 / BIN 420 byte |

Địa chỉ trong bảng là mẫu để hiểu cách đọc; không nhập chúng thay cho symbol của ELF hiện hành. Nếu compiler khác cho vị trí khác, xác nhận vùng và instruction theo tên symbol.

### 6.3. Đọc hai word vector trong ảnh nạp

```sh
arm-none-eabi-objdump -s -j .isr_vector build/flash/firmware.elf
```

**Đạt:** tám byte đầu tương ứng MSP 0x20005000 và reset vector có Thumb bit. Trong bản minh họa, byte đầu là `00 50 00 20 55 01 00 08`.

Đây là little-endian: byte thấp của word nằm ở địa chỉ thấp. Word thứ hai là 0x08000155, khác địa chỉ instruction đầu 0x08000154 ở bit Thumb. Vector chứa dữ liệu địa chỉ, không phải hai instruction CPU cần disassemble.

## 7. Terminal A và B — nạp Flash, xác nhận điểm bắt đầu

### 7.1. Terminal A mở OpenOCD

Dùng board khóa học, BOOT0=0 và kết nối SWD đã kiểm tra ở Bài 01. Ngắt nguồn trước khi đổi dây và dùng phương án nguồn 3,3 V đã thực hành. Phiên này ghi firmware bài học vào Flash, thay chương trình trong các trang được nạp; reset không khôi phục firmware cũ.

Tại Terminal A:

```sh
openocd -f interface/stlink.cfg -f target/stm32f1x.cfg \
  -c "adapter speed 100"
```

**Đạt:** OpenOCD nhận ST-Link và target Cortex-M3, mở GDB server tại cổng 3333. Giữ Terminal A chạy. Nếu chưa nhận target, sửa kết nối trước khi nạp.

Hai tệp -f chọn adapter và dòng MCU. Adapter speed 100 đặt tốc độ SWD 100 kHz để bắt đầu kết nối. OpenOCD ở bước này chưa tự nạp ELF.

### 7.2. Terminal B mở GDB và nạp

Mở Terminal B tại gốc khóa học `STM32F103_Bluepill`, rồi nhập:

```sh
cd Bai_04_Startup/project
arm-none-eabi-gdb build/flash/firmware.elf
```

Từ đây nhập tại `(gdb)`. Chạy từng dòng và dừng nếu có lỗi:

```gdb
set pagination off
target remote localhost:3333
monitor reset halt
load
monitor reset halt
x/2wx 0x08000000
info address Reset_Handler
info registers pc sp
x/i $pc
```

**Đạt:** load hoàn tất; vector readback có MSP 0x20005000 và reset vector đúng theo ELF. PC dừng ở đầu Reset_Handler, trước vòng copy. Nếu reset halt đưa tới nơi khác, kiểm tra disassembly/reset trước khi tiếp tục; không tự đổi PC rồi coi đó là bằng chứng reset phần cứng.

| Lệnh | Vai trò |
|---|---|
| set pagination off | In output liên tục |
| target remote localhost:3333 | Kết nối GDB tới OpenOCD ở Terminal A |
| monitor reset halt | Reset và giữ CPU dừng |
| load | Dùng ELF để lập trình các vùng nạp qua OpenOCD |
| x/2wx | Đọc hai word, hiển thị hex |
| info address | Đọc địa chỉ symbol của ELF |
| x/i $pc | Đọc instruction hiện tại |

CPU lấy MSP và điểm vào từ vector; không cần tự đặt SP/VTOR/PC cho ảnh Flash của bài. Các bước tiếp theo tạo tình huống kiểm chứng trong SRAM, không sửa initializer đã nạp trong Flash.

![Các thời điểm dữ liệu và cờ kiểm tra thay đổi](assets/svg/h08-gdb-checkpoints.svg)

## 8. Theo dõi copy .data qua từng instruction

### 8.1. Dừng trước vòng copy

Phiên ở trạng thái sau mục 7.2. Tại GDB:

```gdb
thbreak Startup_Data_Copy
continue
x/i $pc
info registers r0 r1 r2 r3
info address _sidata
info address _sdata
info address _edata
print/x &Data
x/wx $r0
```

**Đạt:** PC ở CMP r1,r2. r0 bằng `_sidata` trong Flash, r1 bằng `_sdata` trong SRAM, r2 bằng `_edata`. Với mẫu hiện tại r2-r1=4; word tại r0 là 0x2468ACE0. Frame GDB có thể vẫn mang tên Reset_Handler.

Thbreak tạo breakpoint phần cứng tạm thời, tự xóa khi dừng. Continue chạy tới điểm đó; chưa thực hiện instruction tại điểm dừng.

### 8.2. Đặt một mẫu sai vào đích

```gdb
set variable Data = 0xDEADBEEF
print/x Data
x/i $pc
```

**Đạt:** Data đọc lại thành 0xDEADBEEF, PC vẫn ở CMP. GDB vừa ghi một word tại địa chỉ runtime của Data trong SRAM; initializer tại `_sidata` trong Flash vẫn bằng 0x2468ACE0.

### 8.3. Qua so sánh và nhánh điều kiện

Nhập từng lượt tại GDB:

```gdb
stepi
x/i $pc
```

**Đạt:** PC tới BCS/BHS. Tiếp tục:

```gdb
stepi
x/i $pc
```

**Đạt:** PC tới `ldr r3, [r0], #4`, vì r1 đang nhỏ hơn r2 nên nhánh thoát chưa được lấy. Stepi thực hiện một instruction; `x/i $pc` đọc instruction sẽ thực hiện tiếp.

### 8.4. Thực hiện lệnh đọc, rồi lệnh ghi

GDB đang đứng trước LDR. Nhập:

```gdb
stepi
info registers r0 r1 r2 r3
print/x Data
x/i $pc
```

**Đạt:** r3=0x2468ACE0, r0 tăng 4, r1 chưa đổi và Data vẫn 0xDEADBEEF. PC đang ở STR. CPU mới đọc Flash vào r3; chưa ghi SRAM.

Thực hiện STR:

```gdb
stepi
info registers r0 r1 r2 r3
print/x Data
x/i $pc
```

**Đạt:** Data=0x2468ACE0, r1 tăng 4; r0 giữ giá trị sau LDR. PC tới nhánh quay lại vòng copy.

![Trạng thái trước LDR, sau LDR và sau STR của một word](assets/svg/h06-copy-data-tung-lenh.svg)

### 8.5. Ra khỏi vòng copy

```gdb
thbreak Startup_Data_Done
continue
print/x Data
info registers r0 r1 r2
x/i $pc
```

**Đạt:** Data đúng; r1 bằng `_edata`; PC ở lệnh chuẩn bị .bss. Ba lệnh khởi tạo vòng tiếp theo chưa hoàn tất, nên chưa dùng vai trò mới của r0/r1/r2 để diễn giải trạng thái tại đây.

| Thời điểm đã quan sát | r0 | r1 | r3 | Data trong SRAM |
|---|---|---|---|---|
| Trước LDR | `_sidata` | `_sdata` | Chưa dùng làm dữ liệu copy | Mẫu sai |
| Sau LDR | `_sidata` + 4 | `_sdata` | Initializer | Vẫn mẫu sai |
| Sau STR | Giữ nguyên | `_sdata` + 4 | Giữ nguyên | Initializer |

## 9. Theo dõi clear .bss và giới hạn vùng ghi

### 9.1. Dừng sau khi chuẩn bị thanh ghi clear

Đang ở Startup_Data_Done, nhập:

```gdb
thbreak Startup_Bss_Clear
continue
x/i $pc
info registers r0 r1 r2
info address _sbss
info address _ebss
```

**Đạt:** PC ở CMP r0,r1; r0=`_sbss`, r1=`_ebss`, r2=0 và r1-r0=16 byte. r0 đã đổi vai trò từ nguồn copy sang đích clear trong SRAM.

### 9.2. Đặt cả bốn word thành mẫu sai

Chỉ làm bước này sau khi xác nhận vùng .bss dài đúng 16 byte và nằm trong SRAM:

```gdb
set {unsigned int}$r0 = 0xDEADBEEF
set {unsigned int}($r0 + 4) = 0xDEADBEEF
set {unsigned int}($r0 + 8) = 0xDEADBEEF
set {unsigned int}($r0 + 12) = 0xDEADBEEF
x/4wx $r0
```

**Đạt:** bốn word đều đọc lại thành 0xDEADBEEF. Cú pháp `{unsigned int}địa_chỉ` chỉ ô nhớ 32-bit cần ghi; không gán lại thanh ghi r0. Không cần giả định biến C nào là word đầu: dùng biên `_sbss` mà linker/ELF đã xác nhận.

### 9.3. Qua CMP, BCS và lần STR đầu

Thực hiện từng lượt:

```gdb
stepi
x/i $pc
```

**Đạt:** tới BCS/BHS. Tiếp tục:

```gdb
stepi
x/i $pc
info registers r0 r1 r2
x/wx $r0
```

**Đạt:** tới STR; r2=0 và word đích vẫn là mẫu sai. Thực hiện lệnh ghi:

```gdb
stepi
info registers r0 r1 r2
x/wx ($r0 - 4)
x/4wx &_sbss
```

**Đạt:** r0 tăng 4; word tại r0 cũ bằng 0. Đọc từ `_sbss` thấy word đầu bằng 0, ba word sau vẫn 0xDEADBEEF. `$r0 - 4` là địa chỉ vừa ghi; r0 mới đang trỏ tới word kế tiếp.

![Bốn word .bss trước và sau lần STR đầu tiên](assets/svg/h07-clear-bss-tung-lenh.svg)

### 9.4. Hoàn tất cả vùng nhưng chưa vào main

```gdb
thbreak Startup_Bss_Done
continue
x/4wx &_sbss
print Zero
print DataOk
print BssOk
print Count
info registers r0 r1 r2
x/i $pc
```

**Đạt:** bốn word đều bằng 0; cả bốn biến C bằng 0; r0 bằng `_ebss`; PC ở BL main. Các lượt còn lại đã xóa đúng ba word đã đặt sai. Startup dừng trước lời gọi main nên hai cờ chưa phải kết quả kiểm tra.

Vòng copy dùng hai con trỏ nguồn/đích và đọc Flash; vòng clear dùng một con trỏ đích và giá trị 0. Cả hai kiểm tra giới hạn trước mỗi lượt ghi, xử lý khoảng đầu–cuối không bao gồm địa chỉ cuối.

## 10. Vào main, xem kết quả và kết thúc

### 10.1. Trước hai phép kiểm tra C

Đang ở Startup_Bss_Done, nhập:

```gdb
thbreak main
continue
print/x Data
print Zero
print DataOk
print BssOk
print Count
info registers pc sp lr
```

**Đạt:** Data=0x2468ACE0, Zero=0, hai cờ và Count bằng 0. Main chưa chạy qua hai câu if. BL đã chuyển điều khiển sang C; compiler có thể đã thực hiện prologue trước vị trí source mà GDB dùng để dừng.

### 10.2. Sau hai phép kiểm tra, trước Count

Trong source hiện hành, dòng 49 là điều kiện if trong vòng lặp, nằm sau hai phép kiểm tra. Nhập:

```gdb
thbreak src/main.c:49
continue
print DataOk
print BssOk
print Count
```

**Đạt:** DataOk=1, BssOk=1, Count=0. Nếu sửa source, xác định lại dòng tương ứng thay vì giữ số 49. Điểm dừng này tránh phụ thuộc vào việc debugger có gán instruction riêng cho dòng `while (1)` hay không.

### 10.3. Quan sát lần tăng Count đầu tiên

```gdb
watch Count
continue
print Count
```

**Đạt:** watchpoint dừng khi Count đổi từ 0 thành 1. Nó cho một điều kiện dừng cụ thể, không phụ thuộc thời gian chờ rồi nhấn Ctrl+C. Count là số lượt vòng lặp, không phải bộ định thời; số không dấu có thể quay vòng khi vượt giới hạn kiểu.

### 10.4. Kết thúc tại Terminal B rồi Terminal A

Tại GDB:

```gdb
disable
monitor reset run
detach
quit
```

Disable tắt các điểm dừng/watchpoint. Nếu GDB hỏi xác nhận khi thoát, đọc và trả lời theo nội dung hiển thị. Tại Terminal A, nhấn Ctrl+C để dừng OpenOCD.

Firmware bài học vẫn nằm trong Flash. Reset/cấp nguồn lại với BOOT0=0 chạy lại startup và main; muốn chạy firmware cũ phải nạp lại ảnh đó. Nếu mất kết nối khi load, kiểm tra nguồn/cáp/SWD rồi nạp lại đầy đủ ELF của lần build thành công sau khi nhận đúng target.

## 11. Xử lý lỗi theo điểm dừng

| Dấu hiệu | Kiểm tra và bước tiếp theo |
|---|---|
| Không tìm thấy source/object | Kiểm tra pwd và đường dẫn từ project; quay lại mục 1/6 |
| Undefined reference tới main hoặc symbol biên | Kiểm tra đủ hai object, đúng linker script và đúng tên symbol |
| Vector không ở đầu Flash hoặc MSP sai | Đối chiếu linker, section .isr_vector và hai word vector; dừng trước khi nạp |
| Sau reset PC ở handler khác/đã qua copy | Đọc x/i $pc và disassembly; xác định reset/kết nối trước khi bắt đầu thí nghiệm |
| Breakpoint giữa startup vẫn ghi tên Reset_Handler | Đối chiếu PC/instruction với label; đó vẫn là cùng routine |
| r1/r2 không cách nhau 4 ở đầu copy | Đọc .data size, ELF/MAP của bản hiện tại; không sửa SRAM theo giả định |
| Data đúng ngay trước khi tạo mẫu sai | Có thể giữ dữ liệu từ lần chạy trước; đặt/đọc lại mẫu sai trước LDR để kiểm chứng |
| Sau LDR Data đã đổi | Kiểm tra đã vô tình bước qua STR hoặc ghi nhầm vùng bằng debugger chưa |
| Sau STR đọc word vẫn sai | Đối chiếu địa chỉ cũ/mới của con trỏ, r3/r2 và instruction vừa chạy |
| Cờ chưa bằng 1 tại main | Đây là trạng thái trước các câu if; tới điểm dừng mục 10.2 |
| Không đủ breakpoint/watchpoint phần cứng | Xem info breakpoints, disable/delete các điểm cũ không cần; dùng breakpoint tạm thời |
| Count không tăng | Kiểm tra hai cờ, PC và trạng thái CPU; không bỏ qua việc CPU đang ở Default_Handler |

Khi cần làm lại: disable các điểm cũ, monitor reset halt, xác nhận PC ở đầu startup, đặt thbreak Startup_Data_Copy rồi continue. Không cần load lại nếu source/ELF không đổi và ảnh Flash còn đúng. Lỗi reset hoặc nạp phải được xử lý trước khi tiếp tục; không dùng erase/unlock như bước sửa lỗi mặc định.

## 12. Bài tập và tự kiểm tra

### 12.1. Đọc vector và tính biên offline

Từ ELF vừa build, ghi vector base, word MSP/reset và giải thích Thumb bit. Từ MAP/nm, tính `_edata - _sdata` và `_ebss - _sbss`; kỳ vọng 4 và 16 byte với source hiện tại. Chỉ ra địa chỉ cuối nào không được ghi.

### 12.2. Ghi bằng chứng của hai thí nghiệm

Giữ các output sau từ phiên đã chạy:

| Điểm quan sát | Điều cần chứng minh |
|---|---|
| Trước copy | Đọc initializer đúng ở Flash, mẫu sai đúng ở SRAM |
| Sau LDR | r3 đúng, r0 tăng 4, SRAM chưa đổi |
| Sau STR copy | SRAM đúng, r1 tăng 4 |
| Trước clear | Bốn word đều là mẫu sai, r2=0 |
| Sau STR clear đầu | Chỉ word đầu đổi, r0 tăng 4 |
| Trước BL main | Bốn word bằng 0, r0 tới giới hạn |
| Main trước/sau if | Hai cờ từ 0/0 thành 1/1 |
| Watchpoint | Count đổi từ 0 sang 1 |

Ghi rõ output từ board hoặc mô phỏng. Build/ELF trên máy tính không xác nhận kết nối SWD, reset hay lập trình Flash trên board.

### 12.3. Hai word .data trên bản sao project

Trên bản sao, thêm sau định nghĩa Data:

```c
volatile uint32_t Extra = 0x11223344U;
```

Giữ nguyên startup/linker, build lại theo mục 6. **Đạt:** .data thành 8 byte; `_edata - _sdata = 8`; vòng copy xử lý hai word thay vì một. Không giả định Data và Extra luôn được xếp theo thứ tự khai báo: đọc symbol/MAP của bản đó.

Bản mở rộng này chỉ dùng build/đọc ELF và phân tích vòng lặp trong bài tập. Quy trình ghi mẫu bốn word .bss ở mục 9 dựa trên bản source chính và các biên đã xác nhận, không được chép sang một layout khác mà chưa kiểm tra lại.

### 12.4. Giải thích bằng source

- Vì sao `.word _estack` là dữ liệu vector, không phải lệnh gán SP trong assembly?
- Vì sao có initializer trong Flash vẫn cần LDR/STR trước main?
- Vì sao .bss 16 byte không yêu cầu thêm 16 byte zero vào cuối BIN?
- Sau STR post-index, vì sao phải đọc ở con trỏ cũ để kiểm tra word vừa ghi?
- Vì sao chỉ đọc Zero=0 sau reset chưa đủ chứng minh vòng clear đã chạy?
- Nếu main trả về, CPU đi tới đâu? Điều gì trong source quyết định việc đó?

Bài hoàn thành khi bạn nối được địa chỉ ELF → thanh ghi → instruction → word SRAM thực tế, thay vì chỉ thấy chương trình báo hai cờ bằng 1.

## Phụ lục A. Những lệnh cần nhớ

| Lệnh | Mục đích |
|---|---|
| thbreak Symbol | Điểm dừng phần cứng tạm thời tại mã Flash |
| continue | Chạy tới điều kiện dừng |
| stepi | Thực hiện một instruction |
| x/i $pc | Đọc instruction hiện tại |
| info registers r0 r1 r2 r3 | Đọc các thanh ghi đang dùng |
| info address Symbol | Xác định địa chỉ symbol |
| print/x Data | Đọc biến C theo hex |
| x/wx $r0 | Đọc một word tại địa chỉ r0 |
| x/wx ($r0 - 4) | Đọc word ở địa chỉ trước khi post-index tăng 4 |
| watch Count | Dừng khi giá trị Count thay đổi |

## Tài liệu tra cứu

- Bài 02 — compiler/linker, section và LMA/VMA; Bài 03 — SP/LR/PC và lời gọi hàm trong bộ khóa học.
- [ST — STM32F103x8/xB datasheet](https://www.st.com/resource/en/datasheet/stm32f103r8.pdf): memory map và các thông số dòng chip.
- [ST — RM0008](https://www.st.com/resource/en/reference_manual/cd00171190.pdf): boot configuration.
- [Arm — Cortex-M3 Devices Generic User Guide](https://developer.arm.com/documentation/dui0552/a): reset, vector và thanh ghi.
- [GNU ld — Output Section LMA](https://sourceware.org/binutils/docs/ld/Output-Section-LMA.html): quan hệ địa chỉ nạp và địa chỉ chạy.
- [OpenOCD — GDB](https://openocd.org/doc/html/GDB-and-OpenOCD.html): kết nối và nạp firmware.
