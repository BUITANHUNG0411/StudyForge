# Bài 02. Từ mã C đến ELF và BIN

Một chương trình có thể gọi hàm và đọc biến được định nghĩa ở tệp khác. Compiler xử lý từng tệp C riêng, còn linker mới nối các tham chiếu và bố trí địa chỉ cuối cùng. Header cho compiler biết giao diện; header không thay thế phần mã và dữ liệu của module.

Bạn sẽ tự nhập từng lệnh để tạo chuỗi `.c → .i → .s → .o → .elf → .bin`. Sau mỗi bước, dừng lại đọc đầu ra trước khi chuyển sang bước tiếp theo. Chính các object tạo từ assembly trong chuỗi này được đưa vào linker.

Ví dụ gồm `main.c`, `Memory.c`, `Memory.h` và phần startup đã chuẩn bị sẵn. Sau bài, bạn cần giải thích được:

- Nội dung header và macro xuất hiện thế nào sau preprocess.
- Một phép so sánh/gán trong C trở thành lệnh và dữ liệu gì trong assembly.
- Vì sao object đã có mã máy nhưng vẫn cần symbol và relocation.
- Linker lấy định nghĩa của hàm/biến ở đâu và đặt chúng vào bộ nhớ như thế nào.
- ELF/BIN khác nhau ra sao; startup còn phải làm gì trước `main`.

Cần biết biến, hàm, `if/else`, `while`, `&&`, số hex và địa chỉ. Phần cốt lõi ở mục 1–8 thực hiện trên máy tính, không cần board. Mục 9 tổng hợp và tự kiểm tra; mục 10–11 xử lý lỗi và bài tập. Phần mở rộng A–B nạp chương trình vào Flash của Blue Pill STM32F103C8T6 và quan sát bằng ST-Link đã kiểm tra ở Bài 01. Có thể học phần build và phần board ở hai buổi riêng.

## 1. Chuẩn bị Terminal và thư mục

### 1.1. Chọn đúng thư mục làm việc

Tệp giáo trình nằm cạnh `project/`; Terminal phải đứng **bên trong project**, nơi có hai thư mục src và platform. Các tệp ở src/platform được cung cấp sẵn, bạn không cần tạo lại từ các trích đoạn trong bài.

```text
Bai_02_C_To_ELF/
├── BAI_02_C_TO_ELF.md
└── project/                         ← thư mục làm việc của Terminal A
    ├── src/
    │   ├── main.c
    │   ├── Memory.c
    │   └── Memory.h
    └── platform/
        ├── startup_stm32f103.S
        └── stm32f103c8.ld
```

Mở Terminal, dùng `cd` để chuyển đến project. Ví dụ trên macOS/Linux nếu khóa học nằm trong thư mục HALAAcademy của người dùng:

```sh
cd "$HOME/HALAAcademy/01_Courses/STM32F103_Bluepill/Bai_02_C_To_ELF/project"
pwd
```

Trên Windows, mở **MSYS2 UCRT64**. Ví dụ nếu khóa học nằm tại `C:\HALAAcademy`:

```sh
cd "/c/HALAAcademy/01_Courses/STM32F103_Bluepill/Bai_02_C_To_ELF/project"
pwd
```

Hai đường dẫn trên là ví dụ vị trí lưu khóa học. Nếu lưu ở nơi khác, sửa phần đường dẫn trong lệnh cd. Dấu ngoặc kép giữ tên thư mục có khoảng trắng thành một đối số. `$HOME` là thư mục người dùng trên shell macOS/Linux; `/c/` là cách MSYS2 biểu diễn ổ C. Cả hai ví dụ phải đưa tới project, không phải thư mục chứa giáo trình.

Xác nhận nội dung trước khi build:

```sh
ls src/main.c src/Memory.c src/Memory.h
ls platform/startup_stm32f103.S platform/stm32f103c8.ld
```

**Đạt:** pwd kết thúc bằng `Bai_02_C_To_ELF/project`, ls tìm đủ năm tệp. Nếu thiếu tệp, sửa thư mục làm việc trước; không đổi tên source chỉ để làm hết lỗi đường dẫn.

### 1.2. Công cụ cần có

Cài Arm GNU Toolchain theo [hướng dẫn chung](../Tai_lieu_chung/HUONG_DAN_CONG_CU.md). Bộ compiler sinh mã cho MCU; nhóm binutils cung cấp linker và công cụ đọc object. Bài này nhập lệnh trực tiếp, không cần GNU Make. Kiểm tra trong Terminal A:

```sh
arm-none-eabi-gcc --version
arm-none-eabi-ld --version
arm-none-eabi-objdump --version
arm-none-eabi-readelf --version
arm-none-eabi-nm --version
arm-none-eabi-objcopy --version
```

**Đạt:** cả sáu lệnh in được thông tin phiên bản. Nếu một lệnh không được tìm thấy, kiểm tra bộ cài và PATH trước khi tiếp tục. OpenOCD/GDB chỉ cần cho phần mở rộng A, không phải điều kiện để hoàn thành phần build trên máy tính.

### 1.3. Hiểu đường dẫn trong lệnh

Đường dẫn tương đối được tính từ thư mục hiện tại, không tự tính từ nơi tệp giáo trình đang mở. Khi Terminal đứng ở project:

| Đường dẫn gõ trong lệnh | Vị trí thực tế tính từ thư mục bài học |
|---|---|
| `src/Memory.c` | `project/src/Memory.c` |
| `platform/stm32f103c8.ld` | `project/platform/stm32f103c8.ld` |
| `build/flash/Memory.i` | `project/build/flash/Memory.i` |

Các lệnh build không tự chuyển thư mục. Giữ Terminal A ở project suốt phần cốt lõi. Đường dẫn của include là quy tắc khác: `#include "Memory.h"` trước hết tìm cạnh tệp C đang được xử lý, tức src trong ví dụ này. `<stdint.h>` đến từ thư mục header của toolchain. Vì Memory.h nằm cạnh hai tệp C nên chưa cần cờ `-I`. Khi chuyển header sang thư mục include riêng, phải bổ sung đường tìm header ở bước preprocess của các tệp C sử dụng nó.

### 1.4. Tệp có sẵn và tệp được tạo

Tạo nơi chứa đầu ra:

```sh
mkdir -p build/flash
```

mkdir tạo thư mục; -p tạo cả thư mục cha nếu cần và chấp nhận thư mục đã có. `-o` trong lệnh compiler chỉ đặt tên đầu ra, không tự tạo thư mục cha.

Sau khi hoàn thành mục 3–8, thư mục đầu ra sẽ có:

```text
project/build/flash/
├── main.i                 Văn bản sau tiền xử lý main.c
├── Memory.i               Văn bản sau tiền xử lý Memory.c
├── main.s                 Assembly từ main.i
├── Memory.s               Assembly từ Memory.i
├── main.o                 Object từ main.s
├── Memory.o               Object từ Memory.s
├── startup.o              Object từ startup_stm32f103.S
├── firmware.elf           Kết quả liên kết, có địa chỉ/symbol/debug
├── firmware.map           Báo cáo cách linker bố trí nội dung
└── firmware.bin           Byte ảnh nạp trích từ ELF
```

`.i`, `.s`, `.map` đọc được bằng trình soạn thảo. `.o`, `.elf`, `.bin` là dạng nhị phân; dùng các công cụ trong bài thay vì coi ký tự khó đọc trong editor là lỗi tệp. `.ld` là văn bản có sẵn quy định cách liên kết, còn `.map` là báo cáo do linker tạo.

### 1.5. Cách thực hiện một bước

Một khối lệnh xuống dòng bằng `\` vẫn là lệnh liên tục; dấu `\` phải ở cuối dòng, không thêm comment hoặc ký tự sau nó. Không chép dấu nhắc shell hoặc output minh họa vào lệnh. Compiler thường không in thông báo khi thành công.

Ở mỗi bước, kiểm tra theo thứ tự: không có thông báo lỗi → đúng tệp đầu ra → đọc được nội dung cần tìm. Nếu một lệnh lỗi, dừng ở đó. Tệp từ lần build trước có thể vẫn còn nên chỉ thấy tên tệp tồn tại chưa đủ chứng minh lệnh vừa chạy thành công. Các bước tiếp theo ghi rõ đầu vào, đầu ra và điều kiện đạt.

![Chuỗi build thủ công của hai tệp C](assets/svg/h01-chuoi-bien-dich.svg)

## 2. Đọc source trước khi build

Trước khi đọc source, cần phân biệt các tên sẽ gặp:

| Tên | Hiểu trong bài này |
|---|---|
| Compiler | Chuyển biểu thức/cấu trúc C thành assembly cho CPU đích |
| Assembler | Chuyển assembly thành object có mã máy |
| Linker | Kết hợp object, giải quyết tham chiếu và bố trí địa chỉ |
| Object | Một đầu ra nhị phân chưa có đầy đủ bố trí địa chỉ cuối cùng |
| Symbol | Tên mà công cụ dùng để biểu diễn hàm, dữ liệu hoặc giá trị địa chỉ |
| Section | Nhóm mã/dữ liệu có cùng vai trò trong object/ELF; chưa đồng nghĩa một chip nhớ riêng |
| Driver gcc | Chương trình điều phối công cụ; các cờ -E/-S/-c chọn điểm dừng khác nhau |

### 2.1. Vai trò từng tệp

| Tệp | Nội dung |
|---|---|
| [src/main.c](project/src/main.c) | Định nghĩa `Count`, gọi `CheckMemory` rồi đọc hai cờ kết quả |
| [src/Memory.h](project/src/Memory.h) | Macro, kiểu dữ liệu, khai báo hàm và biến dùng chung |
| [src/Memory.c](project/src/Memory.c) | Định nghĩa hai biến đầu vào, hai cờ và hàm kiểm tra |
| [platform/startup_stm32f103.S](project/platform/startup_stm32f103.S) | Vector, copy `.data`, xóa `.bss`, gọi `main` |
| [platform/stm32f103c8.ld](project/platform/stm32f103c8.ld) | Bố trí ảnh Flash và dữ liệu SRAM |

Mở ba tệp trong `src/`. Cần đọc theo thứ tự **giao diện → phần định nghĩa → nơi sử dụng**.

### 2.2. Memory.h: khai báo điều gì?

Mở `project/src/Memory.h`. Nội dung đầy đủ của tệp:

```c
/**
 * @file    Memory.h
 * @brief   Giao diện dùng chung giữa main.c và Memory.c.
 * @details Header khai báo tên và kiểu để compiler kiểm tra từng tệp C.
 *          Phần định nghĩa dữ liệu và hàm nằm trong Memory.c.
 */

#ifndef MEMORY_H
#define MEMORY_H

#include <stdint.h> /* uint32_t: số nguyên không dấu 32 bit. */

/* Giá trị khởi tạo; bước tiền xử lý thay tên macro bằng nội dung này. */
#define INIT_VALUE (0x1234A55AU)

/* extern khai báo biến đã được định nghĩa ở Memory.c, không tạo bản sao. */
extern volatile uint32_t MemorySections_Init;
extern volatile uint32_t MemorySections_Bss;

/* Sau CheckMemory: 1 là phép so sánh đúng, 0 là sai. */
extern volatile uint32_t DataOk;
extern volatile uint32_t BssOk;

/**
 * @brief   Kiểm tra riêng biến đại diện cho .data và .bss.
 * @pre     Startup đã chuẩn bị dữ liệu trước khi gọi main.
 * @return  void Kết quả ghi vào DataOk/BssOk; đầu vào không bị sửa.
 */
void CheckMemory(void);

#endif /* MEMORY_H */
```

| Dòng/cú pháp | Ý nghĩa |
|---|---|
| `<stdint.h>` | Cung cấp các kiểu có độ rộng xác định; `uint32_t` là số nguyên không dấu 32 bit |
| `#define INIT_VALUE ...` | Đặt tên cho nội dung được thay thế ở bước preprocess; macro không tự tạo vùng lưu trữ |
| `extern ...` | Khai báo tên/kiểu của biến được định nghĩa ở nơi khác; các dòng này không tạo thêm bốn bản sao |
| `void CheckMemory(void);` | Prototype cho compiler biết hàm không nhận tham số và không trả giá trị; chưa có thân hàm |
| Include guard | Cặp `#ifndef MEMORY_H`/`#define MEMORY_H`/`#endif` ngăn nội dung header bị đưa vào lặp trong cùng một translation unit |

`volatile` yêu cầu compiler thực hiện các truy cập tới đối tượng theo quy tắc volatile của nó. Trong bài này, các biến dùng để quan sát bằng debugger. Từ khóa không tạo khóa đồng bộ hoặc làm nhiều thao tác trở thành nguyên tử. Chữ `U` của hằng số biểu thị kiểu không dấu.

### 2.3. Memory.c: định nghĩa dữ liệu và hàm

Mở `project/src/Memory.c`. Nội dung đầy đủ:

```c
/**
 * @file    Memory.c
 * @brief   Định nghĩa dữ liệu và kiểm tra hai giá trị sau startup.
 * @details Hàm giữ nguyên hai biến đầu vào, ghi kết quả vào DataOk/BssOk.
 *          Các biến được định nghĩa tại đây để main.c dùng qua Memory.h.
 */

#include "Memory.h" /* Giao diện của module và giá trị khởi tạo kỳ vọng. */

/*
 * Biến có initializer khác 0, thuộc .data trong project này.
 * Linker bố trí địa chỉ chạy và địa chỉ lưu initializer; startup copy dữ liệu.
 * Hàm kiểm tra giữ nguyên biến để có thể phát hiện giá trị khởi tạo bị sai.
 */
volatile uint32_t MemorySections_Init = INIT_VALUE;

/*
 * Biến không có initializer tường minh, thuộc .bss trong project này.
 * Startup phải đưa biến về 0 trước khi gọi main.
 * Không gán lại 0 trong hàm kiểm tra vì sẽ che lỗi chuẩn bị bộ nhớ.
 */
volatile uint32_t MemorySections_Bss;

/*
 * Kết quả so sánh MemorySections_Init với giá trị kỳ vọng: 1 đúng, 0 sai.
 * Trước khi hàm kiểm tra chạy, giá trị 0 chỉ là trạng thái khởi tạo của .bss.
 */
volatile uint32_t DataOk;

/* Kết quả so sánh MemorySections_Bss với 0; chỉ diễn giải sau khi hàm kiểm tra hoàn tất. */
volatile uint32_t BssOk;

/**
 * @brief   Đọc hai biến đầu vào và cập nhật kết quả của từng phép so sánh.
 * @pre     Startup đã chuẩn bị .data và .bss trước khi gọi main.
 * @return  void Hai biến kết quả được ghi lại trong mỗi lần gọi.
 */
void CheckMemory(void)
{
    /* Bước 1: Kiểm tra biến đại diện cho .data. */
    if (MemorySections_Init == INIT_VALUE)
    {
        DataOk = 1U;
    }
    else
    {
        DataOk = 0U;
    }

    /* Bước 2: Kiểm tra biến đại diện cho .bss, độc lập với kết quả bước 1. */
    if (MemorySections_Bss == 0U)
    {
        BssOk = 1U;
    }
    else
    {
        BssOk = 0U;
    }
}

```

Phần sau dấu = trong định nghĩa MemorySections_Init là initializer, tức giá trị khởi tạo được khai báo cho biến. Định nghĩa này tạo vùng lưu trữ; trong project, biến có initializer khác 0 thuộc .data. Ba biến còn lại thuộc .bss và được startup đưa về 0. CheckMemory có hai phép so sánh độc lập, ghi kết quả vào DataOk/BssOk và giữ nguyên hai đầu vào. Sau khi hàm hoàn tất, 1 nghĩa là phép so sánh tương ứng đúng, 0 nghĩa là sai. Trước đó, hai cờ bằng 0 chỉ là trạng thái BSS, chưa phải kết quả kiểm tra.

### 2.4. main.c: sử dụng module

Nội dung đầy đủ của `project/src/main.c`:

```c
/**
 * @file    main.c
 * @brief   Gọi module Memory và đếm vòng lặp khi hai phép kiểm tra đều đúng.
 * @details main.c dùng hàm và biến được định nghĩa trong Memory.c.
 *          Linker nối các tham chiếu giữa hai object khi tạo ELF.
 */

#include "Memory.h" /* Prototype CheckMemory, các biến kết quả và uint32_t. */

/*
 * Đếm số lượt vòng lặp có cả hai kết quả đúng; không dùng để đo thời gian.
 * Biến thuộc .bss và được startup đưa về 0 trước main.
 * volatile giữ các truy cập của chương trình để có thể quan sát bằng GDB.
 * Sau 0xFFFFFFFF, phép cộng không dấu đưa Count về 0.
 */
volatile uint32_t Count;

/**
 * @brief   Gọi kiểm tra một lần, sau đó đọc hai cờ trong vòng lặp chính.
 * @return  int Chương trình chạy liên tục, không trả về.
 */
int main(void)
{
    /* Bước 1: Hàm ở Memory.c đọc đầu vào và ghi hai kết quả độc lập. */
    CheckMemory();

    /* Bước 2: Chỉ tăng Count khi cả hai phép so sánh đều đúng. */
    while (1)
    {
        if ((DataOk == 1U) && (BssOk == 1U))
        {
            Count = Count + 1U;
        }
    }
}
```

`main.c` biết giao diện nhờ header, nhưng thân hàm kiểm tra nằm trong `Memory.c`. Sau lời gọi, vòng lặp chỉ tăng Count khi cả hai cờ đúng. Vì `&&` đánh giá từ trái sang phải và có short-circuit, nếu DataOk khác 1 thì lần kiểm tra điều kiện đó không cần đọc BssOk.

Count là số lượt thỏa điều kiện, không phải thời gian. Sau `0xFFFFFFFF`, phép cộng không dấu đưa Count về 0. Phần startup là nền được cung cấp sẵn; phân tích đầy đủ stack và từng lệnh reset thuộc Bài 03–04.

## 3. Preprocess: xử lý header và macro

### 3.1. Tạo main.i và Memory.i

**Đầu vào có sẵn:** src/main.c, src/Memory.c và header chúng include. **Đầu ra mới:** project/build/flash/main.i và project/build/flash/Memory.i. Thực hiện trong Terminal A tại project:

```sh
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -std=c11 -ffreestanding \
  -E src/main.c -o build/flash/main.i
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -std=c11 -ffreestanding \
  -E src/Memory.c -o build/flash/Memory.i
```

Kiểm tra đúng vị trí vừa tạo:

```sh
ls -l build/flash/main.i build/flash/Memory.i
```

Lệnh ls phải liệt kê hai tệp; sau đó mở bằng editor như mục 3.2–3.4. Nếu compiler đã báo lỗi, dừng dù ls vẫn thấy đầu ra cũ.

| Thành phần | Nhiệm vụ |
|---|---|
| `arm-none-eabi-gcc` | Driver của bộ compiler cho ARM bare-metal |
| `-mcpu=cortex-m3 -mthumb` | Chọn lõi và tập lệnh; bước này cũng chọn các macro kiến trúc phù hợp |
| `-std=c11` | Chọn chuẩn ngôn ngữ C11 |
| `-ffreestanding` | Chọn môi trường chương trình nhúng, không giả định hệ điều hành/hosted runtime đầy đủ |
| `-E` | Dừng sau preprocess |
| `src/main.c` | Đầu vào của lệnh thứ nhất |
| `-o build/flash/main.i` | Tên tệp đầu ra |

Hai tệp C được preprocess riêng. Mỗi tệp nhận nội dung header nó include; kết quả là hai translation unit riêng: mỗi tệp C sau khi nhận nội dung header sẽ được compiler xử lý độc lập. Chưa có mã máy và chưa gán địa chỉ Flash/SRAM.

### 3.2. Mở main.i: header đã được đưa vào đâu?

Mở `build/flash/main.i` trong trình soạn thảo, bật số dòng và tìm `CheckMemory`. Có thể xem cả tệp đánh số bằng lệnh:

```sh
nl -ba build/flash/main.i
```

`nl -ba` đánh số tất cả các dòng để đọc; các số bên trái không thuộc nội dung tệp. Với GCC ARM 10.3.1, các vị trí minh họa là:

| Vị trí trong main.i của lần minh họa | Cần đọc |
|---|---|
| Phần đầu | Các dòng `# ...` ghi nguồn gốc nội dung |
| Quanh phần typedef | Định nghĩa `uint32_t` được đưa từ header toolchain vào |
| Dòng 88–100 | Các khai báo `extern` và prototype từ Memory.h |
| Dòng 109 | Định nghĩa Count thuộc chính main.c |
| Dòng 115–128 | Thân main, lời gọi hàm và vòng lặp |

Số dòng có thể khác theo compiler/header. Hãy tìm tên và nội dung thay vì mở một số dòng cố định rồi kết luận tệp sai.

Đoạn sau xuất hiện trước thân main:

```c
extern volatile uint32_t MemorySections_Init;
extern volatile uint32_t MemorySections_Bss;
extern volatile uint32_t DataOk;
extern volatile uint32_t BssOk;
void CheckMemory(void);
```

Đây là nội dung từ Memory.h. Trong main.i có lời gọi `CheckMemory();` nhưng chưa có thân hàm CheckMemory: `#include` không tự tìm và ghép `Memory.c` vào main.c.

### 3.3. Đọc dấu mốc nguồn và typedef

Ví dụ một số dòng trong `.i`:

```text
# 1 "src/main.c"
# 1 "src/Memory.h" 1
...
# 12 "src/Memory.h" 2
...
# 9 "src/main.c" 2
```

Số sau `#` là số dòng trong **tệp nguồn được chỉ ra**, không phải số dòng của `.i`. Cờ 1 báo bắt đầu tệp mới, cờ 2 báo trở về tệp gọi include. Các cờ 3/4 có thể xuất hiện với header hệ thống và ngữ cảnh tương thích C++. Chúng phục vụ compiler theo dõi nguồn gốc dòng; không phải câu lệnh C chạy trên MCU.

Trong bộ compiler minh họa, có dòng:

```c
typedef long unsigned int uint32_t;
```

Dòng này tạo tên kiểu, không tạo biến. Với ABI của toolchain ARM này, `unsigned long` rộng 32 bit. Không dùng kích thước `long` của máy Mac/PC để suy ra kích thước kiểu đích. Đó là một lý do cần đọc output của đúng compiler ARM.

### 3.4. Mở Memory.i: macro đã được thay thế thế nào?

```sh
nl -ba build/flash/Memory.i
```

Tìm `MemorySections_Init`. Ngoài khai báo `extern` từ header, còn có định nghĩa:

```c
volatile uint32_t MemorySections_Init = (0x1234A55AU);
```

So với source, tên `INIT_VALUE` đã được thay bằng nội dung macro. Trong thân CheckMemory, điều kiện cũng trở thành:

```c
if (MemorySections_Init == (0x1234A55AU))
```

Comment thông thường và các dòng chỉ thị `#include`/`#define` đã được xử lý, nên không còn giữ nguyên như source. Nhiều dòng trống còn lại là bình thường. Không dùng `-P` ở quy trình này vì muốn giữ thông tin nguồn phục vụ debug.

**Điểm cần tự kiểm tra:** chỉ ra được trong main.i một khai báo từ Memory.h, và trong Memory.i một định nghĩa cùng biểu thức đã thay macro. Sau đó mới chuyển sang `.s`.

## 4. Compile: chuyển C thành assembly

### 4.1. Tạo hai tệp assembly từ chính .i

**Đầu vào:** hai .i đã đọc ở mục 3. **Đầu ra mới:** project/build/flash/main.s và project/build/flash/Memory.s. Trong Terminal A tại project:

```sh
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -std=c11 -O0 -g \
  -ffreestanding -fno-common -ffunction-sections -fdata-sections \
  -Wall -Wextra -Werror -S -x cpp-output \
  build/flash/main.i -o build/flash/main.s
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -std=c11 -O0 -g \
  -ffreestanding -fno-common -ffunction-sections -fdata-sections \
  -Wall -Wextra -Werror -S -x cpp-output \
  build/flash/Memory.i -o build/flash/Memory.s
```

```sh
ls -l build/flash/main.s build/flash/Memory.s
```

Hai tệp phải được tạo không có cảnh báo/lỗi. Cách đọc và điều kiện đạt ở mục 4.2–4.5; chỉ kiểm tra tên tệp chưa đủ.

| Cờ mới | Ý nghĩa |
|---|---|
| `-O0` | Chưa bật các mức tối ưu; thuận tiện đối chiếu cấu trúc if/else ở lần đầu |
| `-g` | Tạo thông tin debug để đối chiếu dòng C và dùng GDB |
| `-fno-common` | Giữ định nghĩa biến toàn cục theo cách dùng BSS của bài; chi tiết COMMON ở phụ lục C |
| `-ffunction-sections -fdata-sections` | Tách section theo hàm/biến để theo dõi trong object và MAP |
| `-Wall -Wextra -Werror` | Bật các nhóm cảnh báo và coi cảnh báo là lỗi |
| `-S` | Dừng ở assembly |
| `-x cpp-output` | Xác định đầu vào đã qua tiền xử lý |

Đầu vào là hai `.i` vừa đọc, không quay lại build trực tiếp `.c`. Các lệnh này không tạo object hoặc ELF. Nếu sửa `.c`/`.h`, phải làm lại bước tạo `.i` rồi mới tạo `.s`.

### 4.2. Mở Memory.s: biến có initializer

```sh
nl -ba build/flash/Memory.s
```

Tìm nhãn `MemorySections_Init:`. Với GCC minh họa, đoạn tương ứng nằm quanh dòng 17–23:

```asm
.global MemorySections_Init
.section .data.MemorySections_Init,"aw"
.align 2
.type MemorySections_Init, %object
.size MemorySections_Init, 4
MemorySections_Init:
.word 305440090
```

| Dòng | Diễn giải |
|---|---|
| `.global ...` | Xuất symbol để các object khác có thể tham chiếu |
| `.section .data...` | Chuyển nội dung tiếp theo vào input section này; `a` là allocated, `w` là writable |
| `.align 2` | Với assembler ARM của bài, căn theo 2 mũ 2, tức 4 byte |
| `.type ..., %object` | Symbol mô tả một đối tượng dữ liệu |
| `.size ..., 4` | Kích thước symbol là 4 byte |
| `MemorySections_Init:` | Nhãn đánh dấu vị trí của biến trong section |
| `.word 305440090` | Phát ra giá trị 32 bit; số thập phân này bằng `0x1234A55A` |

Các dòng bắt đầu bằng dấu chấm ở đây là chỉ thị cho assembler, không phải tất cả đều là instruction mà CPU chạy. `.word` ở section dữ liệu tạo nội dung initializer, không phải thao tác gán do CPU thực hiện lúc main chạy.

### 4.3. Biến BSS khác ở đâu?

Ngay sau đó, tìm:

```asm
.global MemorySections_Bss
.section .bss.MemorySections_Bss,"aw",%nobits
.align 2
.type MemorySections_Bss, %object
.size MemorySections_Bss, 4
MemorySections_Bss:
.space 4
```

`%nobits` cho biết section không mang byte nội dung tương ứng trong tệp object. `.space 4` ở section BSS này dành kích thước 4 byte, không có nghĩa BIN phải chứa bốn byte 0 cho biến. Startup phải đưa vùng runtime về 0.

Đọc thêm các nhãn DataOk/BssOk: mỗi biến dành 4 byte trong input section BSS riêng. Count nằm trong `main.s` vì được định nghĩa trong main.c.

### 4.4. Theo một phép so sánh từ C sang assembly

Trước khi đọc đoạn mã, dùng các quy ước tối thiểu sau:

| Cách viết | Cách hiểu |
|---|---|
| r2, r3 | Thanh ghi giữ giá trị làm việc của CPU |
| [r3] | Nội dung bộ nhớ tại địa chỉ đang giữ trong r3 |
| #1 | Giá trị tức thời 1, không phải địa chỉ của một biến |
| .L2: | Nhãn đánh dấu vị trí; lệnh nhảy có thể chọn vị trí đó |
| Literal pool | Vùng hằng/địa chỉ mà lệnh tải vào thanh ghi |
| Directive | Hướng dẫn assembler tổ chức object, ví dụ .section/.word |
| Instruction | Biểu diễn thao tác CPU, ví dụ ldr/cmp/str |

Tìm `CheckMemory:` và đoạn liên quan phép so sánh thứ nhất. Đây là trích đoạn thực tế đã lược các chỉ thị debug xen giữa:

```asm
ldr r3, .L7
ldr r3, [r3]
ldr r2, .L7+4
cmp r3, r2
bne .L2
ldr r3, .L7+8
movs r2, #1
str r2, [r3]
b .L3
.L2:
ldr r3, .L7+8
movs r2, #0
str r2, [r3]
.L3:
```

Ở cuối hàm có vùng hằng mà đoạn trên tham chiếu:

```asm
.L7:
.word MemorySections_Init
.word 305440090
.word DataOk
.word MemorySections_Bss
.word BssOk
```

`r2`, `r3` là thanh ghi làm việc của CPU. `.L2`, `.L3`, `.L7` là nhãn cục bộ do compiler tạo; tên và số có thể khác ở compiler khác.

Đọc theo đường dữ liệu:

1. `ldr r3, .L7` lấy địa chỉ biến từ vùng hằng; `ldr r3, [r3]` đọc giá trị tại địa chỉ đó. Hai thao tác khác nhau: lấy địa chỉ rồi đọc nội dung.
2. `ldr r2, .L7+4` lấy giá trị kỳ vọng ở word tiếp theo; mỗi word ở đây dài 4 byte.
3. `cmp` so sánh; `bne .L2` đi tới nhánh sai khi hai giá trị khác nhau.
4. Nhánh đúng lấy địa chỉ DataOk, đưa 1 vào r2 rồi `str` ghi vào biến.
5. `b .L3` bỏ qua nhánh else. Tại `.L2`, mã ghi 0 vào cùng biến.

Đó là cách thực hiện `if/else` trong ví dụ này. Chưa cần học toàn bộ tập lệnh ARM; cần nhận ra phép đọc, so sánh, rẽ nhánh và ghi tương ứng với C. Compiler có thể sinh `nop` để tổ chức mã dù source ứng dụng không chứa inline assembly.

### 4.5. Mở main.s: lời gọi và điều kiện &&

```sh
nl -ba build/flash/main.s
```

Tìm `main:` rồi tìm `bl CheckMemory`. `bl` là lệnh gọi hàm có lưu địa chỉ quay về. Ở giai đoạn này assembler/linker còn phải xử lý vị trí đích.

Trong vòng lặp, xác định các lệnh đọc DataOk, so sánh với 1, sau đó mới đọc BssOk nếu cần. Cuối đường điều kiện đúng có chuỗi đọc Count → cộng 1 → ghi Count. Hai cờ được định nghĩa ở tệp khác nhưng main.s vẫn có tham chiếu bằng tên.

Các dòng .cpu/.arch/.thumb chọn kiến trúc/chế độ; .file/.loc nối mã với source. Các chỉ thị ABI, CFI và debug được phân nhóm ở phụ lục C để tra sau. Các lệnh chuẩn bị/khôi phục stack như push/pop được học kỹ ở Bài 03.

**Điểm cần tự kiểm tra:** tìm được một biến `.data`, một biến `.bss`, lệnh gọi CheckMemory và đường ghi DataOk bằng 1 hoặc 0.

## 5. Assemble: tạo object từ assembly

### 5.1. Tạo đúng các object sẽ dùng để liên kết

**Đầu vào:** build/flash/main.s và Memory.s. **Đầu ra mới:** project/build/flash/main.o và Memory.o. Trong Terminal A tại project:

```sh
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -g -c -x assembler \
  build/flash/main.s -o build/flash/main.o
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -g -c -x assembler \
  build/flash/Memory.s -o build/flash/Memory.o
```

```sh
ls -l build/flash/main.o build/flash/Memory.o
```

Tiếp tục dùng readelf/nm ở mục 5.2 để xác nhận đây là object ARM, không mở như source văn bản.

`-c` dừng trước liên kết; `-x assembler` xác định đầu vào assembly. Đã có mã máy trong `.o`. Object là tệp ELF relocatable, không phải văn bản để đọc bằng trình soạn thảo và cũng chưa phải ELF thực thi đã bố trí địa chỉ.

### 5.2. Đọc header, section và symbol

```sh
arm-none-eabi-readelf -h build/flash/main.o
arm-none-eabi-objdump -h build/flash/Memory.o
arm-none-eabi-nm -n -S build/flash/main.o
arm-none-eabi-nm -n -S build/flash/Memory.o
```

`readelf -h` phải cho machine ARM, class ELF32 và type `REL`. Trong `nm` của main.o, ví dụ:

```text
         U BssOk
         U CheckMemory
         U DataOk
00000000 00000004 B Count
00000000 00000030 T main
```

| Ký hiệu/cột | Ý nghĩa |
|---|---|
| `U` | Object sử dụng symbol nhưng chưa có định nghĩa trong chính object này |
| `T` | Symbol thuộc phần mã |
| `D` | Dữ liệu có initializer |
| `B` | BSS |
| Số đầu | Giá trị/offset symbol ở giai đoạn hiện tại |
| Số tiếp theo khi dùng `-S` | Kích thước symbol; các số hiển thị ở dạng hex |

Trong Memory.o, phải tìm được `T CheckMemory`, `D MemorySections_Init` và `B DataOk/BssOk/MemorySections_Bss`. Nhiều symbol cùng có offset 0 vì đang ở các section riêng. Chúng chưa cùng chiếm địa chỉ runtime 0 và chưa chồng lên nhau.

Memory.h đã giúp compiler biết kiểu hàm/biến, nhưng không cung cấp định nghĩa cho linker. Không có bước tạo `Memory.h.o`; nội dung header đã được đưa vào hai `.i` ở bước preprocess.

Trong header có khai báo MemorySections_Init và MemorySections_Bss, nhưng main.c không trực tiếp dùng hai biến này nên main.o không nhất thiết có symbol U cho chúng. Khai báo một tên không tự tạo mã tham chiếu; các symbol U ở đây phản ánh những tên thực sự được mã main sử dụng.

### 5.3. Mã máy và relocation

```sh
arm-none-eabi-objdump -dr -j .text.main build/flash/main.o
arm-none-eabi-objdump -r -j .text.CheckMemory build/flash/Memory.o
```

-j giới hạn output vào section đang học để không lẫn relocation của debug. Ví dụ ở main.o:

```text
00000000 <main>:
   0: b580       push {r7, lr}
   2: af00       add  r7, sp, #0
   4: f7ff fffe  bl   0 <CheckMemory>
      4: R_ARM_THM_CALL CheckMemory
```

Offset 4 là vị trí cần xử lý trong .text.main. Dòng R_ARM_THM_CALL ghi kiểu relocation và tên đích. Địa chỉ 0 bên phải chưa phải địa chỉ chạy cuối cùng; ở mục 7.6 sẽ đối chiếu lại cùng lệnh gọi sau link.

**Đạt:** tìm được symbol U và đúng vị trí relocation cho lời gọi CheckMemory.

Trong output của Memory.o, tìm thêm R_ARM_ABS32 cạnh địa chỉ các biến ở literal pool. Đây là một dạng relocation khác cần linker xử lý.

Relocation ghi lại chỗ cần được điều chỉnh theo giá trị symbol khi liên kết. Ngay cả một tham chiếu tới symbol được định nghĩa trong cùng object vẫn có thể cần relocation vì địa chỉ section cuối cùng chưa biết. Không lấy đích tạm hiển thị là 0 trong disassembly object làm địa chỉ MCU đã được chốt.

Trong `objdump -dr`, cột trái là offset trong section; cột tiếp theo là mã máy; bên phải là cách diễn giải instruction và các dòng relocation. `.o` có thể xem mã lệnh nhưng chưa đủ để khởi chạy như firmware hoàn chỉnh.

## 6. Startup và linker script

### 6.1. Tạo object startup

**Đầu vào có sẵn:** platform/startup_stm32f103.S. **Đầu ra:** project/build/flash/startup.o. Trong Terminal A tại project:

```sh
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -g -c \
  platform/startup_stm32f103.S -o build/flash/startup.o
```

Đuôi `.S` viết hoa cho GCC biết assembly này đi qua tiền xử lý trước khi assemble. Không viết lại startup trong bài này. Cần xác định nhiệm vụ: cung cấp bảng vector, Reset_Handler, copy `.data`, xóa `.bss`, gọi main.

### 6.2. Đọc symbol mà startup cần

```sh
ls -l build/flash/startup.o
arm-none-eabi-nm -n build/flash/startup.o
arm-none-eabi-nm -u build/flash/startup.o
arm-none-eabi-objdump -dr -j .text.Reset_Handler build/flash/startup.o
```

Tìm `T Reset_Handler`, `U main`, `U _estack`, `U __data_load__` và các ranh giới data/BSS. `main` được cung cấp bởi main.o; các symbol bộ nhớ do linker script cung cấp. Nếu xem toàn bộ bảng bằng nm không có -u, nhiều handler có chữ W là weak symbol. Vai trò này được giải thích ở phụ lục C.

Lệnh nm -n hiển thị cả định nghĩa và tham chiếu; nm -u chỉ giữ các tên còn thiếu trong object. **Đạt:** thấy T Reset_Handler trong bảng đầy đủ và U main/các symbol bộ nhớ trong bảng undefined.

Đến đây có **ba object**: main.o, Memory.o, startup.o. Các tệp `.i`/`.s` không được đưa vào linker.

### 6.3. Đọc linker script trước khi liên kết

**Tệp có sẵn:** `project/platform/stm32f103c8.ld`. Đây là văn bản đầu vào của linker, không phải chương trình C và không phải đầu ra do compiler tự tạo. Đọc tệp bằng editor hoặc Terminal A:

```sh
nl -ba platform/stm32f103c8.ld
```

Nội dung đầy đủ dưới đây giống tệp được cung cấp. Chỉ đọc ở bước này; không gõ các dòng script trực tiếp vào shell.

```ld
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
```

#### 6.3.1. ENTRY và MEMORY

`ENTRY(Reset_Handler)` đặt entry point trong ELF. Khi MCU reset bình thường, CPU lấy MSP và địa chỉ reset từ bảng vector theo cấu hình boot; CPU không đọc header của tệp ELF trên máy tính. Đây là hai cơ chế khác nhau dù cùng dẫn tới Reset_Handler trong project.

`MEMORY` cho linker biết vùng được dùng. FLASH/RAM là tên vùng trong script, không phải biến hoặc thanh ghi. `ORIGIN` là địa chỉ đầu, `LENGTH` là số byte. Hậu tố K của linker ở đây bằng 1024:

| Vùng | Địa chỉ đầu | Số byte | Ranh giới kết thúc, không bao gồm | Byte cuối hợp lệ |
|---|---|---:|---|---|
| Flash | 0x08000000 | 64 × 1024 = 65536 = 0x10000 | 0x08010000 | 0x0800FFFF |
| SRAM | 0x20000000 | 20 × 1024 = 20480 = 0x5000 | 0x20005000 | 0x20004FFF |

`rx` gợi vùng cho section chỉ đọc/thực thi, `rwx` cho section đọc/ghi/thực thi, đặc biệt khi linker chọn vùng cho section chưa ánh xạ tường minh. Các thuộc tính này phục vụ bố trí, không phải lệnh cấu hình MPU hay quyền truy cập điện của chip. Cờ `-mcpu=cortex-m3` chọn cách sinh instruction; nó không tự khai báo dung lượng Flash/SRAM của Blue Pill. Các thông số bộ nhớ phải phù hợp MCU thực tế.

`_estack = ORIGIN(RAM) + LENGTH(RAM)` tạo symbol có giá trị 0x20005000. Giá trị này nằm ở ranh giới trên SRAM; lần cấp chỗ trên stack sẽ đi về địa chỉ thấp hơn. Dòng gán không tạo thêm một biến 4 byte ở địa chỉ đó.

#### 6.3.2. SECTIONS, dấu chấm và input/output section

`SECTIONS` quy định cách gom các nhóm mã/dữ liệu. Khối `.text : { ... }` tạo output section .text. Mẫu `*(.text*)` chọn các input section có tên bắt đầu bằng .text từ các object đầu vào, ví dụ .text.main và .text.CheckMemory. Dấu sao ngoài ngoặc chọn các tệp đầu vào; dấu sao trong tên section là mẫu tên.

Dấu `.` là location counter, tức vị trí linker đang bố trí trong không gian địa chỉ của section. Nó biểu diễn VMA, không phải vị trí byte trong tệp ELF. `. = ALIGN(4)` đưa vị trí tới bội số 4 kế tiếp nếu cần; có thể tạo phần đệm căn chỉnh.

| Khối | Quy tắc cần đọc |
|---|---|
| `.isr_vector` | Giữ bảng vector, căn 4 byte và đặt vào FLASH |
| `KEEP(*(.isr_vector))` | Giữ vector dù `--gc-sections` không thấy tham chiếu gọi hàm C thông thường tới nó |
| `.text` | Gom `.text*` và `.rodata*`, đặt vào FLASH; phần rodata có thể không có đóng góp ở ví dụ nhỏ này |
| `.ARM.exidx` | Gom chỉ mục unwind ARM nếu object có; vai trò phụ, không phải bảng vector |
| `> FLASH` | Chọn vùng bố trí output section theo MEMORY |

Tại thời điểm này linker vẫn chỉ đang lập ảnh; chưa có thao tác nào chạy trên board. Chi tiết unwind và các thuộc tính ABI nằm ở phụ lục C.

#### 6.3.3. Đọc từng dòng của .data

| Dòng/biểu thức | Tác dụng |
|---|---|
| `.data :` | Bắt đầu output section .data |
| `. = ALIGN(4);` | Căn vị trí đầu section theo 4 byte |
| `__data_start__ = .;` | Ghi giá trị địa chỉ đầu vùng chạy vào symbol |
| `*(.data*)` | Gom input section dữ liệu, gồm .data.MemorySections_Init từ Memory.o |
| ALIGN ở cuối | Căn ranh giới cuối; padding nếu có cũng nằm trong kích thước section |
| `__data_end__ = .;` | Ghi ranh giới kết thúc, không bao gồm trong vùng copy |
| `> RAM` | VMA của .data thuộc SRAM, là nơi chương trình đọc/ghi khi chạy |
| `AT > FLASH` | LMA thuộc Flash, là nơi giữ initializer trong ảnh nạp |
| `LOADADDR(.data)` | Trả về LMA đã được linker tính cho .data |
| `__data_load__ = ...` | Cung cấp địa chỉ nguồn copy cho startup |

Ba symbol start/end/load là các giá trị địa chỉ do linker đặt tên, không phải ba biến C bổ sung vào .data. Với bản build minh họa, .data chỉ có 4 byte của MemorySections_Init:

```text
__data_load__  = 0x080001B0   Nguồn initializer trong ảnh Flash
__data_start__ = 0x20000000   Đích copy trong SRAM
__data_end__   = 0x20000004   Dừng trước địa chỉ này
```

Initializer và biến runtime liên quan cùng một giá trị C nhưng nằm ở hai vị trí. Linker xác định hai vị trí; startup thực hiện copy khi CPU chạy.

#### 6.3.4. BSS, `_end` và khoảng trống cho stack

`.bss (NOLOAD)` tạo vùng chạy cho dữ liệu cần khởi tạo 0 nhưng không mang một initializer tương ứng để nạp. `*(.bss*)` gom bốn biến BSS của project; `__bss_start__`/`__bss_end__` cung cấp ranh giới cho startup. NOLOAD không có nghĩa vùng này không cần SRAM hoặc không được truy cập.

`*(COMMON)` hỗ trợ các object có symbol COMMON. Với cờ -fno-common của bài, các biến đang dùng đã ở BSS; bạn không cần tìm một khối COMMON có dữ liệu để coi build là đúng. Chi tiết ở phụ lục C.

Sau BSS, `. = ALIGN(8)` căn vị trí theo 8 byte và `_end = .` ghi ranh giới sau dữ liệu tĩnh. Đây không phải hàm cấp phát heap. Với dữ liệu minh họa: BSS kết thúc tại 0x20000014, `_end` tại 0x20000018.

`ASSERT(_end < _estack - 1024, ...)` yêu cầu khoảng trống tĩnh giữa `_end` và `_estack` lớn hơn 1024 byte. Nếu không đủ, linker báo lỗi. Nó không đo lượng stack thực dùng và không phát hiện mọi trường hợp tràn stack khi chương trình chạy.

**Đạt sau khi đọc script:** tự tính được ranh giới SRAM, chỉ được input section nào được gom vào .data, phân biệt VMA/LMA và giải thích đúng các symbol mà startup cần.

### 6.4. Nối các symbol linker với startup

Hai word đầu của bảng vector trong startup:

```asm
.word _estack
.word Reset_Handler
```

Assembler tạo relocation cho các tên này; linker điền giá trị cuối. `_estack` do script cung cấp, Reset_Handler do startup định nghĩa. Với Thumb, word reset vector mang bit thấp bằng 1 để thể hiện trạng thái Thumb; giá trị hiển thị ở entry/vector có thể khác địa chỉ instruction chẵn trong disassembly một đơn vị.

Các dòng sau trong Reset_Handler lấy địa chỉ cho bước copy:

```asm
ldr r0, =__data_load__
ldr r1, =__data_start__
ldr r2, =__data_end__
```

Đây là cách viết tải giá trị địa chỉ mà assembler xử lý. Các vòng lặp tiếp theo copy từng word, xóa BSS rồi `bl main`. Đọc trách nhiệm qua bảng thay vì phân tích cả bảng IRQ ở lượt đầu:

| Symbol | Nơi đặt giá trị | Startup sử dụng |
|---|---|---|
| `_estack` | Linker script | MSP đầu trong vector |
| `__data_load__` | Linker script | Địa chỉ đọc initializer |
| `__data_start__`/`__data_end__` | Linker script | Khoảng ghi .data, đầu bao gồm/cuối không bao gồm |
| `__bss_start__`/`__bss_end__` | Linker script | Khoảng cần ghi 0 |
| main | main.o | Điểm gọi sau khi chuẩn bị dữ liệu |

Luồng cần hiểu là **linker tính địa chỉ → ghi giá trị/relocation vào ảnh → công cụ nạp đưa ảnh lên MCU → CPU chạy startup → startup chuẩn bị SRAM → gọi main**. Trước bước nạp, các tệp build chỉ nằm trên máy tính.

## 7. Link: tạo ELF và MAP từ ba object

### 7.1. Nhập lệnh linker trực tiếp

**Đầu vào:** ba object trong build/flash và linker script đã đọc ở mục 6.3. **Đầu ra mới:** project/build/flash/firmware.elf và firmware.map. Trong Terminal A tại project:

```sh
arm-none-eabi-ld -T platform/stm32f103c8.ld \
  -Map build/flash/firmware.map --gc-sections --build-id=none \
  build/flash/main.o build/flash/Memory.o build/flash/startup.o \
  -o build/flash/firmware.elf
```

```sh
ls -l build/flash/firmware.elf build/flash/firmware.map
```

ELF là nhị phân; MAP là văn bản. Lệnh link thành công phải không báo thiếu symbol hoặc vượt vùng nhớ. Các bước 7.2–7.6 đọc kết quả và là điều kiện hoàn thành phần liên kết.

| Thành phần | Nhiệm vụ |
|---|---|
| `arm-none-eabi-ld` | Linker của bộ công cụ ARM |
| `-T ...ld` | Chọn linker script quy định vùng nhớ và bố trí section |
| `-Map ...map` | Ghi báo cáo bố trí liên kết |
| `--gc-sections` | Loại section không được giữ/tham chiếu |
| `--build-id=none` | Không thêm build-id vào ảnh nhỏ của bài |
| Ba `.o` | Cung cấp mã/dữ liệu cần kết hợp |
| `-o ...elf` | ELF đầu ra |

Linker được gọi trực tiếp và chỉ dùng các object nêu trên; không tự tìm một startup hoặc thư viện C cho project. Bảng vector được `KEEP` trong script. Chương trình phức tạp hơn có thể cần thêm thư viện/hàm hỗ trợ compiler; đó không phải nội dung đã được cung cấp ngầm bởi lệnh này.

![Ba object và linker script tạo ELF và MAP](assets/svg/h02-lien-ket-object.svg)

### 7.2. Xác nhận symbol đã được giải quyết

```sh
arm-none-eabi-readelf -h build/flash/firmware.elf
arm-none-eabi-nm -n -S build/flash/firmware.elf
arm-none-eabi-nm -u build/flash/firmware.elf
```

ELF đầu ra có type `EXEC` và entry point tương ứng Reset_Handler. Các symbol main, CheckMemory, DataOk/BssOk phải có địa chỉ theo bố trí cuối cùng. `nm -u` không in symbol còn thiếu trong firmware thành công này.

Luồng giải quyết tham chiếu:

| Nơi cần symbol | Symbol | Nơi cung cấp |
|---|---|---|
| startup.o | main | main.o |
| main.o | CheckMemory, DataOk, BssOk | Memory.o |
| startup.o | `_estack`, `__data_load__`, ranh giới data/BSS | Linker script |

Một phép thử mở rộng ở cuối bài sẽ cố tình bỏ Memory.o để xem linker báo thiếu symbol; việc include Memory.h vẫn không sửa được lỗi thiếu object.

### 7.3. Đọc section và hai loại địa chỉ

```sh
arm-none-eabi-objdump -h build/flash/firmware.elf
arm-none-eabi-readelf -SW build/flash/firmware.elf
arm-none-eabi-readelf -lW build/flash/firmware.elf
```

Với GCC/binutils ARM 10.3.1 của lần minh họa:

```text
Section       Size      VMA       LMA
.isr_vector   000000ec  08000000  08000000
.text         000000c4  080000ec  080000ec
.data         00000004  20000000  080001b0
.bss          00000010  20000004  ...
```

Đọc từng cột:

- Size: số byte của section, ở dạng hex; `0x10` là 16 byte.
- VMA: địa chỉ dùng khi chạy. MemorySections_Init nằm trong `.data`, truy cập tại `0x20000000`.
- LMA: địa chỉ chứa nội dung dùng để nạp/khởi tạo section. Bốn byte initializer của `.data` nằm tại Flash `0x080001B0` ở bản minh họa.
- File off trong output đầy đủ: vị trí trong tệp ELF trên đĩa, không phải địa chỉ MCU hoặc offset BIN.

Trong `readelf -SW`, `.bss` là `NOBITS`; không dùng LMA mà công cụ có thể hiển thị cho BSS để tìm initializer. Trong `readelf -lW`, segment LOAD có thể chứa nhiều section. Section phục vụ tổ chức/liên kết; segment mô tả vùng nạp, không dùng hai từ thay cho nhau.

![Ảnh Flash và dữ liệu runtime trong SRAM](assets/svg/h03-bo-tri-flash-ram.svg)

Linker chưa chạy vòng copy hoặc xóa BSS. Nó bố trí vùng nhớ và ghi symbol ranh giới. Khi CPU thực thi startup mới diễn ra copy `.data` và xóa `.bss` trước main.

### 7.4. Đọc MAP: section nào đến từ object nào?

**Tệp đầu ra:** `project/build/flash/firmware.map`, là văn bản do tùy chọn -Map tạo. Mở trong editor và tìm `.data.MemorySections_Init`. Trích đoạn dưới rút gọn số 0 đứng đầu địa chỉ và các dòng căn chỉnh để dễ đọc; các giá trị được giữ nguyên:

```text
.data           0x20000000  0x4  load address 0x080001b0
                0x20000000       __data_start__ = .
 *(.data*)
 .data.MemorySections_Init
                0x20000000  0x4  build/flash/Memory.o
                0x20000000       MemorySections_Init
                0x20000004       __data_end__ = .
                0x080001b0       __data_load__ = LOADADDR (.data)
```

| Dòng cần nhận ra | Cách đọc |
|---|---|
| `.data ... 0x4 load address ...` | Output section dài 4 byte; VMA 0x20000000, LMA 0x080001B0 |
| `*(.data*)` | Quy tắc được lấy từ linker script |
| `.data.MemorySections_Init` | Input section khớp quy tắc đó |
| `... build/flash/Memory.o` | Object đóng góp 4 byte vào output section |
| `MemorySections_Init` | Symbol biến nằm tại đầu vùng 4 byte ấy |
| Các symbol start/end/load | Cho thấy kết quả tính địa chỉ của các dòng trong script |

Tìm tiếp `.bss.Count`: 4 byte này đến từ main.o. Ba input section BSS còn lại đến từ Memory.o. Tổng output BSS là 0x10, tức 16 byte. Đây là cách xác định tệp nào đang chiếm vùng dữ liệu, không chỉ nhìn tổng dung lượng.

Phần `Discarded input sections` ở đầu MAP liệt kê section bị loại. Các section kích thước 0 hoặc phần debug không phải bằng chứng có thêm dữ liệu chạy trong SRAM. Tập trung phần bố trí đầu ra đã tìm ở trên.

**Đạt:** chỉ được output section, input section, object đóng góp, symbol, kích thước và LMA/VMA cho cùng một biến.

### 7.5. Đọc program header: byte trong tệp và vùng khi chạy

Trong Terminal A:

```sh
arm-none-eabi-readelf -lW build/flash/firmware.elf
```

Ví dụ thực tế của bản Flash:

```text
Type  Offset   VirtAddr   PhysAddr   FileSiz MemSiz Flg Align
LOAD  0x010000 0x08000000 0x08000000 0x001b0 0x001b0 R E 0x10000
LOAD  0x020000 0x20000000 0x080001b0 0x00004 0x00014 RW  0x10000
```

| Cột | Ý nghĩa cần dùng |
|---|---|
| Type LOAD | Segment mô tả vùng cần bố trí/nạp |
| Offset | Vị trí bắt đầu dữ liệu segment trong tệp ELF, không phải offset BIN |
| VirtAddr | Địa chỉ dùng khi chạy |
| PhysAddr | Trong ELF bare-metal của project này, thể hiện địa chỉ nạp liên quan tới LMA |
| FileSiz | Số byte nội dung segment có trong tệp |
| MemSiz | Kích thước vùng segment cần khi chạy |
| Flg | Thuộc tính đọc/ghi/thực thi trong mô tả segment, không tự cấu hình MPU |
| Align | Yêu cầu căn chỉnh trong mô tả ELF; không đồng nghĩa section nào cũng chiếm 64 KiB |

Đọc segment thứ hai: 4 byte có nội dung khởi tạo tại LMA 0x080001B0, nhưng vùng chạy dài 0x14 = 20 byte tại SRAM 0x20000000. Chênh lệch 20 - 4 = 16 byte ứng với BSS trong segment này. Phần section-to-segment mapping phía dưới xác nhận segment đó chứa `.data .bss`.

ELF mô tả các vùng; cách công cụ nạp hiện thực chúng tùy môi trường. Trong hệ bare-metal của bài, startup đã được viết để copy data và xóa BSS. Không suy rằng việc có MemSiz lớn hơn FileSiz tự làm CPU xóa SRAM khi vừa tạo ELF trên máy tính.

**Đạt:** phân biệt được Offset trong tệp, VirtAddr lúc chạy, PhysAddr/LMA của project và phép tính chênh lệch FileSiz/MemSiz.

### 7.6. Đối chiếu mã cuối cùng và dung lượng

```sh
arm-none-eabi-objdump -d -S build/flash/firmware.elf
arm-none-eabi-size build/flash/firmware.elf
```

Tìm main và lời gọi CheckMemory. Trong object ở mục 5.3, lệnh còn cần relocation. Sau link, trích đoạn thực tế là:

```text
080000ec <main>:
 80000ec: b580       push {r7, lr}
 80000ee: af00       add  r7, sp, #0
 80000f0: f000 f814  bl   800011c <CheckMemory>
```

Địa chỉ main do linker đặt tại 0x080000EC, sau bảng vector dài 0xEC byte. CheckMemory ở 0x0800011C. Trước link, instruction gọi chưa chứa đích cuối; sau link, encoding và cách diễn giải đích đã được cập nhật. Địa chỉ/số instruction có thể đổi theo compiler, nên tìm bằng symbol trong output của bạn.

Bản minh họa có text/data/bss = 432/4/16; tổng là 452. Các cột size là nhóm thống kê của công cụ, không phải ba chip nhớ riêng và tổng không phải kích thước ELF trên đĩa hoặc số byte BIN. **Đạt:** đọc được đích gọi sau liên kết, biết 4 byte data và 16 byte BSS đến từ những biến nào.

## 8. Tạo và đọc BIN

### 8.1. Xuất ảnh binary

**Đầu vào:** ELF vừa liên kết. **Đầu ra mới:** project/build/flash/firmware.bin. Trong Terminal A tại project:

```sh
arm-none-eabi-objcopy -O binary build/flash/firmware.elf build/flash/firmware.bin
```

```sh
ls -l build/flash/firmware.bin
```

Mở bằng od ở mục 8.2. Không đọc BIN bằng editor rồi cố tìm tên biến; tên/symbol không nằm trong dạng ảnh thô này.

`objcopy` lấy nội dung các section cần nạp, bố trí theo LMA, rồi tạo ảnh byte thô. BIN không chứa bảng symbol/debug hoặc tự ghi lại địa chỉ nền để công cụ nạp biết dùng. GDB đọc ELF để gắn tên hàm/biến/dòng C với địa chỉ.

![ELF và BIN](assets/svg/h04-elf-va-bin.svg)

### 8.2. Tìm initializer bằng địa chỉ đã đọc

```sh
arm-none-eabi-objdump -s -j .data build/flash/firmware.elf
od -An -tx1 -v build/flash/firmware.bin
```

`objdump` chỉ nội dung `.data`; `od` hiển thị byte trong BIN theo thứ tự. `0x1234A55A` được lưu little-endian thành `5a a5 34 12`. Cột địa chỉ của `objdump -s` là VMA; vị trí nội dung trong BIN phải tính bằng LMA:

```text
offset initializer trong BIN = LMA(.data) - địa chỉ nền ảnh
```

Với số minh họa: `0x080001B0 - 0x08000000 = 0x1B0 = 432`. Sau khi xác nhận output của bạn có đúng offset này, có thể đọc bốn byte:

```sh
od -An -tx1 -j 432 -N 4 build/flash/firmware.bin
```

Nếu địa chỉ của build khác, thay 432 bằng offset đã tính. Không tìm thấy chuỗi byte rồi mặc định đó là biến, vì cùng giá trị có thể xuất hiện trong literal pool. Phải đối chiếu tên section, LMA và offset.

BIN của bản minh họa dài 436 byte: 432 byte vector/mã/phần chỉ đọc và 4 byte initializer. BSS vẫn cần 16 byte SRAM nhưng không thêm một dãy 16 byte 0 vào cuối BIN. Với project khác có khoảng trống hoặc layout khác, không suy kích thước BIN chỉ bằng phép cộng các cột size.

**Điểm cần tự kiểm tra:** từ MemorySections_Init trong source, chỉ ra dòng đã thay macro trong Memory.i, `.word` trong Memory.s, symbol trong Memory.o, VMA/LMA trong ELF và bốn byte trong BIN.

## 9. Tổng hợp trước khi sang phần mở rộng

### 9.1. Theo một biến từ source đến bộ nhớ

| Điểm quan sát | MemorySections_Init xuất hiện dưới dạng nào? |
|---|---|
| Memory.h | Khai báo extern cho compiler biết tên/kiểu; không tạo bản sao biến |
| Memory.c | Định nghĩa biến với initializer INIT_VALUE |
| Memory.i | Macro đã thay bằng (0x1234A55AU) |
| Memory.s | Nhãn trong .data.MemorySections_Init và .word 305440090 |
| Memory.o | Symbol D trong input section, có offset trước khi link |
| Linker script | Mẫu .data* gom input section; > RAM và AT > FLASH chọn hai vị trí |
| MAP/ELF | VMA 0x20000000, LMA 0x080001B0 và Size 4 ở bản minh họa |
| BIN | Byte 5a a5 34 12 tại offset 0x1B0 = 432 của bản đó |
| Sau nạp và chạy startup | Initializer được copy đến VMA SRAM |
| Khi CheckMemory chạy | CPU đọc biến runtime và ghi kết quả vào DataOk |

Các địa chỉ ở bảng chỉ thuộc bản GCC ARM 10.3.1 được dùng minh họa. Dùng output của bạn để điền lại bảng nếu số liệu khác. Hoàn thành mục 1–8 mới tạo các tệp trên máy tính; chưa có firmware nào tự chạy trên MCU chỉ vì linker đã ghi địa chỉ vào ELF.

### 9.2. Theo một lời gọi hàm qua linker

```text
main.c gọi CheckMemory()
→ Memory.h cho compiler biết prototype
→ main.o mang U CheckMemory và relocation ở lệnh gọi
→ Memory.o cung cấp T CheckMemory
→ linker đặt hàm vào địa chỉ của ELF và xử lý relocation
→ instruction cuối cùng có đích gọi đúng
```

Nếu thiếu Memory.o, header vẫn đủ cho bước compile nhưng linker không tìm thấy định nghĩa. Nếu chỉ khai báo một tên mà mã không sử dụng, không bắt buộc xuất hiện symbol U tương ứng trong object.

### 9.3. Sau khi sửa tệp, chạy lại những bước nào?

| Tệp/cấu hình thay đổi | Chuỗi cần thực hiện lại |
|---|---|
| main.c | main.i → main.s → main.o → liên kết đủ ba object → BIN |
| Memory.c | Memory.i → Memory.s → Memory.o → liên kết đủ ba object → BIN |
| Memory.h | Tạo lại cả hai .i/.s/.o vì cả hai C include header, rồi link và tạo BIN |
| startup_stm32f103.S | Tạo lại startup.o, link và tạo BIN |
| Linker script | Giữ object hiện hành, link lại ELF/MAP và tạo BIN |
| Đổi compiler hoặc cờ CPU/ngôn ngữ | Tạo lại toàn bộ chuỗi để các đầu vào nhất quán |

Các output cùng tên được ghi đè khi tạo lại thành công. Đừng nạp ELF mới nhưng giữ BIN từ một lần link cũ. Nếu bước hiện tại lỗi, sửa lỗi và tạo lại đầu ra trước khi đi tiếp.

### 9.4. Tự kiểm tra mức hiểu

Bạn hoàn thành phần cốt lõi khi tự thực hiện được các việc sau mà không cần địa chỉ chép sẵn:

- Đến đúng project, tìm được source và chỉ ra nơi mỗi output được tạo.
- Nói được đầu vào, công cụ và đầu ra của từng giai đoạn.
- Giải thích header cung cấp khai báo và vì sao vẫn cần Memory.o.
- Đọc MEMORY, các khối section và symbol ranh giới trong .ld.
- Dùng nm/objdump/MAP để theo một lời gọi và một biến qua linker.
- Tính được offset initializer trong BIN từ LMA của lần build hiện tại.
- Phân biệt việc tạo ảnh trên máy với việc nạp và chạy startup trên MCU.

Nếu còn thiếu một điểm, quay lại đúng output đã nêu thay vì thực hiện thêm lệnh GDB để đoán nguyên nhân. Bài tập ở mục 11 kiểm tra các mối liên hệ này. Phần mở rộng A–B dành cho phiên board sau đó.

## 10. Xử lý lỗi

| Dấu hiệu | Kiểm tra và cách xử lý |
|---|---|
| Không tìm thấy compiler/linker | Kiểm tra đúng shell, `command -v` và PATH; dùng bộ arm-none-eabi |
| Không tìm thấy tệp đầu vào | Kiểm tra `pwd`, tên thư mục/tệp và phân biệt hoa/thường; hoàn tất bước tạo tệp trước đó |
| `undefined reference` tới hàm của ứng dụng | Đọc `nm` của ba object; xác nhận lệnh ld có main.o, Memory.o và startup.o |
| GDB báo không có symbol mới | Đang mở đúng ELF/profile/OPT không; chạy lại build và mở lại GDB |
| GDB báo tên `p` không tồn tại | Không lặp tiền tố lệnh; dùng `p/x tên_biến` |
| Không tìm thấy source khi debug | Chạy từ project chứa đúng source; build lại tại vị trí hiện tại nếu đã di chuyển thư mục |
| Không dừng đúng hàm | Dùng `thbreak` trên symbol của ELF hiện hành; kiểm tra kết nối và PC trước `continue` |
| `load` hoặc `verify_image` lỗi | Dừng, kiểm tra vùng nạp/đường dẫn/nguồn và kết nối; không chuyển sang ảnh Flash để thử ngẫu nhiên |
| Kết quả kiểm tra bằng 0 | Xem riêng hai đầu vào, xác nhận đã chạy startup; không gán lại giá trị đúng để che lỗi |
| Watchpoint không dùng được | Kiểm tra GDB báo giới hạn watchpoint; kết thúc và mở phiên mới với ít breakpoint hơn |
| Đổi toolchain/cờ mà kết quả như cũ | Chạy lại chuỗi lệnh từ .c/.h đến ELF/BIN, không dùng các tệp trung gian cũ |

## 11. Bài tập và tự kiểm tra

1. Trong main.i, tìm khai báo từ Memory.h; trong Memory.i, tìm định nghĩa có macro đã được thay thế. Vì sao cùng một header không tạo hai bản sao biến?
2. Ghi các symbol U trong main.o/startup.o và chỉ ra object hoặc linker script cung cấp định nghĩa. Memory.h có thay thế Memory.o được không?
3. Theo một phép gán DataOk từ C đến Memory.s, Memory.o và ELF; phân biệt chỉ thị assembler với instruction CPU.
4. Ghi VMA/LMA/Size của .data, Size của .bss và địa chỉ CheckMemory từ lần build hiện tại. Tính offset initializer trong BIN và đọc đúng bốn byte.
5. Giải thích vì sao các cờ bằng 0 ở đầu hàm chưa phải báo lỗi, và vì sao Count chỉ tăng sau hai kết quả đúng.
6. Dự đoán hai cờ và khả năng tăng Count khi chỉ Init sai, chỉ Bss sai và cả hai sai. Nếu thử trên board, bắt đầu mỗi lần từ phiên debug mới và dừng ở đầu CheckMemory trước khi thay đầu vào.
7. Trong Terminal A, cố tình liên kết thiếu Memory.o bằng lệnh dưới. Đây là phép thử **dự kiến lỗi**, dùng tên đầu ra riêng; không dùng đầu ra lỗi để nạp board:

```sh
arm-none-eabi-ld -T platform/stm32f103c8.ld \
  build/flash/main.o build/flash/startup.o -o build/flash/missing.elf
```

Linker phải báo undefined reference liên quan CheckMemory/DataOk/BssOk. Hai tệp C vẫn đã compile riêng thành công vì compiler biết khai báo từ header; lỗi xuất hiện khi thiếu object cung cấp định nghĩa. Khôi phục bằng lệnh liên kết đủ ba object ở mục 7.1.

| Câu | Ý chính để đối chiếu |
|---|---|
| 1 | Header cung cấp khai báo extern; vùng lưu trữ được định nghĩa trong Memory.c |
| 2 | main.o cần symbol từ Memory.o; startup.o cần main và symbol bố trí nhớ từ linker script |
| 3 | .section/.word/.size là chỉ thị; ldr/cmp/str là instruction hoặc dạng assembly tương ứng |
| 4 | Dùng địa chỉ build hiện tại; offset tính bằng LMA trừ nền ảnh; little-endian là 5a a5 34 12 |
| 5 | Cờ BSS được xóa trước khi so sánh; && yêu cầu cả hai bằng 1 |
| 6 | Cờ lần lượt 0/1, 1/0, 0/0; cả ba trường hợp Count không tăng |
| 7 | Header đủ để kiểm tra giao diện khi compile, không chứa định nghĩa thay thế object cho linker |

Ghi lệnh đã gõ, output chính, vị trí symbol/section và lời giải thích. Với phần board, ghi đúng trạng thái trước phép thử và giá trị thực tế. Không thay phần chưa chạy bằng số minh họa trong bài.

### 11.1. Tính vùng nhớ từ script

Từ ORIGIN/LENGTH, tự tính ranh giới kết thúc Flash/SRAM, byte cuối hợp lệ và `_estack`. Đối chiếu nm của ELF: `_estack` phải bằng ranh giới trên RAM. Kết quả vùng nhớ là dữ liệu do linker sử dụng, không phải phát hiện tự động từ board.

### 11.2. Thay VMA của .data trên bản sao offline

Phép thử này chỉ phân tích ELF trên máy tính; giữ nguyên script gốc và không dùng đầu ra thí nghiệm để nạp board.

Trong Terminal A tại project:

```sh
mkdir -p build/experiments
cp platform/stm32f103c8.ld build/experiments/data-shift.ld
```

Mở `project/build/experiments/data-shift.ld` trong editor. Tìm dòng `.data :`, đổi thành `.data 0x20000100 :` rồi lưu. Đây là cú pháp chỉ định VMA tường minh cho output section. Giữ nguyên AT > FLASH, ORIGIN/LENGTH và phần còn lại.

```sh
arm-none-eabi-ld -T build/experiments/data-shift.ld \
  -Map build/experiments/data-shift.map --gc-sections --build-id=none \
  build/flash/main.o build/flash/Memory.o build/flash/startup.o \
  -o build/experiments/data-shift.elf
arm-none-eabi-objdump -h build/experiments/data-shift.elf
arm-none-eabi-nm -n build/experiments/data-shift.elf
```

**Đạt:** .data và MemorySections_Init có VMA 0x20000100; `_estack` vẫn 0x20005000 vì MEMORY không đổi. Đọc LMA thực tế thay vì giả định nó dịch cùng VMA. Xác định BSS và các symbol end/start thay đổi thế nào. main.o/Memory.o không được compile lại nhưng địa chỉ của ảnh cuối vẫn thay đổi do script.

### 11.3. Giới hạn Flash quá nhỏ để xem linker báo lỗi

```sh
cp platform/stm32f103c8.ld build/experiments/flash-small.ld
```

Mở bản sao flash-small.ld. Chỉ đổi LENGTH của FLASH từ 64K thành 256, tức 256 byte; giữ RAM và các quy tắc khác. Đây là cấu hình cố ý không đủ chỗ cho ảnh.

```sh
arm-none-eabi-ld -T build/experiments/flash-small.ld \
  --gc-sections --build-id=none \
  build/flash/main.o build/flash/Memory.o build/flash/startup.o \
  -o build/experiments/flash-small.elf
```

**Đạt của phép thử âm tính:** linker báo section không vừa vùng FLASH hoặc vùng FLASH bị overflow. Đó là lỗi bố trí tại thời điểm link, không phải CPU đã chạy rồi lỗi. Không dùng output của lệnh lỗi. Khi kết thúc, script gốc vẫn giữ 64K và các tệp firmware chính không bị thay thế.

## Phần mở rộng A. Nạp Flash và quan sát bằng GDB

Dùng Blue Pill STM32F103C8T6, BOOT0 đặt ở 0 và ST-Link đã kiểm tra ở Bài 01. Nạp ảnh ở phần này sẽ ghi chương trình bài học vào Flash, thay firmware đang nằm trong các trang được nạp; reset không khôi phục firmware cũ. Ngắt nguồn trước khi kiểm tra dây, cấp 3,3 V theo phương án đã kiểm tra ở Bài 01.

### A.1. Terminal A — kiểm tra ELF đã tạo

Dùng chính ELF ở mục 7–8, không build một cấu hình bộ nhớ khác. Terminal A vẫn đứng trong project:

```sh
arm-none-eabi-readelf -lW build/flash/firmware.elf
arm-none-eabi-objdump -h build/flash/firmware.elf
```

**Đạt:** vector và mã có địa chỉ trong Flash từ 0x08000000; .data/.bss có địa chỉ chạy trong SRAM từ 0x20000000. Initializer của .data có LMA trong Flash. Các vùng nạp phải nằm trong Flash 64 KiB và các vùng chạy dữ liệu phải nằm trong SRAM 20 KiB, đúng script đã đọc ở mục 6.3.

Project chỉ dùng platform/stm32f103c8.ld. Script bố trí vector/mã/initializer trong Flash, biến runtime và stack trong SRAM. Sau reset, CPU lấy SP và địa chỉ Reset_Handler từ vector; startup copy .data và xóa .bss trước main.

### A.2. Terminal A — mở OpenOCD

Sau khi xác nhận nguồn và dây:

```sh
openocd -f interface/stlink.cfg -f target/stm32f1x.cfg \
  -c "adapter speed 100" \
  -c "bindto 127.0.0.1"
```

Giữ Terminal A mở. Cần thấy adapter được nhận, target được examine và GDB server lắng nghe ở cổng 3333. Nếu có lỗi, sửa kết nối trước khi sang bước tiếp theo.

`adapter speed 100` chọn tốc độ adapter 100 kHz nếu adapter hỗ trợ. `bindto` giới hạn server ở máy đang thực hành.

### A.3. Terminal B — mở GDB và nhận dạng target

Mở Terminal B tại cùng thư mục `project/`. Trên Windows cũng dùng MSYS2 UCRT64. Nhập lệnh shell:

```sh
arm-none-eabi-gdb -q -nx build/flash/firmware.elf
```

Nếu máy Linux chỉ có `gdb-multiarch`, thay tên chương trình ở lệnh mở. Từ đây, các lệnh sau nhập tại dấu nhắc `(gdb)`:

```gdb
set pagination off
target extended-remote 127.0.0.1:3333
monitor reset halt
x/wx 0xE000ED00
x/wx 0xE0042000
x/hx 0x1FFFF7E0
info files
```

Đối chiếu mã in trên MCU với board đã chuẩn bị. CPUID có PartNo Cortex-M3 `0xC23`; 12 bit thấp của IDCODE cho nhóm medium-density là `0x410`. Thanh ghi Flash size dùng đơn vị KiB, ví dụ `0x0040` là 64 KiB. Các thông tin này hỗ trợ đối chiếu, không đủ xác thực nguồn gốc chip hoặc thay thế datasheet về SRAM.

`info files` phải chỉ đúng `build/flash/firmware.elf` và các section của bản Flash. Nếu target hoặc vùng nhớ khác dự kiến, dừng trước `load`.

### A.4. Terminal B — nạp Flash và chạy qua startup

Nhập từng dòng; nếu có lỗi, không chạy tiếp dòng sau:

```gdb
load
monitor verify_image build/flash/firmware.bin 0x08000000 bin
monitor reset halt
thbreak CheckMemory
continue
p/x MemorySections_Init
p/x MemorySections_Bss
p/u DataOk
p/u BssOk
p/u Count
```

`load` dùng địa chỉ nạp của ELF và yêu cầu OpenOCD lập trình Flash. `verify_image` đọc và so sánh ảnh BIN ở địa chỉ nền 0x08000000, không ghi lại ảnh. Phải có thông báo xác minh thành công trước khi tiếp tục.

`monitor reset halt` reset và dừng CPU để bắt đầu lại từ chương trình vừa nạp. BOOT0=0 chọn khởi động từ Flash. Không cần tự đặt SP, VTOR hoặc PC cho ảnh Flash thông thường này.

`thbreak` tạo breakpoint phần cứng tạm thời. Khi continue dừng ở đầu CheckMemory, startup đã chạy nhưng hai phép so sánh chưa thực hiện. Kỳ vọng theo thứ tự: 0x1234A55A, 0, 0, 0, 0.

### A.5. Terminal B — xem kết quả và vòng lặp

```gdb
finish
p/u DataOk
p/u BssOk
p/u Count
watch Count
continue
p/u Count
```

`finish` chạy đến khi hàm hiện tại trả về. Hai kết quả phải bằng 1; biến đếm vẫn bằng 0 trước lần tăng đầu tiên ở bản `-O0` này. `watch` dừng khi giá trị biến đổi; lần ghi đầu tiên đưa biến đếm thành 1. Khi compiler khác bố trí dòng nguồn khác, dùng vị trí PC và disassembly để kiểm tra, không kết luận chỉ từ một dòng C được tô sáng. Ảnh bài học đã được nạp vào Flash; kết thúc phiên theo mục A.6.

![Trình tự startup, hàm kiểm tra và vòng lặp chính](assets/svg/h05-cac-moc-thuc-thi.svg)

| Thời điểm | MemorySections_Init | MemorySections_Bss | DataOk | BssOk | Count |
|---|---:|---:|---:|---:|---:|
| Đầu hàm kiểm tra sau startup | `0x1234A55A` | 0 | 0, chưa kiểm tra | 0, chưa kiểm tra | 0 |
| Hàm vừa trả về | Giữ nguyên | Giữ nguyên | 1 | 1 | 0 |
| Watchpoint đầu tiên ở vòng lặp | Giữ nguyên | Giữ nguyên | 1 | 1 | 1 |

### A.6. Terminal B rồi Terminal A — kết thúc

Tại `(gdb)`:

```gdb
disable breakpoints
monitor reset run
detach
quit
```

Nếu GDB hỏi xác nhận khi thoát, trả lời theo nội dung đang hiển thị. Nếu reset lỗi, không tiếp tục thử ghi; đóng debugger/server rồi ngắt nguồn board.

Trở lại Terminal A, nhấn Ctrl+C để dừng OpenOCD. Sau reset hoặc cấp nguồn lại với BOOT0=0, chương trình bài học chạy từ Flash và startup chuẩn bị lại dữ liệu SRAM. Muốn chạy firmware trước đó, phải nạp lại ảnh firmware đó.

## Phần mở rộng B. Phép thử khi giá trị không đúng

Phần này giúp phân biệt “hai biến đang có giá trị đúng” với “đã chứng minh startup khởi tạo chúng”. Thực hiện từng phép thử trong một phiên debug mới: hoàn tất mục A.1–A.4 và dừng tại đầu `CheckMemory`.

### B.1. Làm sai biến BSS sau startup

Tại `(gdb)` sau khi đã dừng đúng đầu hàm, nhập:

```gdb
set variable MemorySections_Bss = 1U
finish
p/u DataOk
p/u BssOk
p/u MemorySections_Bss
```

Kỳ vọng `1`, `0`, `1`. Hàm báo sai cho biến BSS và không tự đưa đầu vào về 0. Không reset hoặc chạy lại startup giữa lệnh sửa biến và `finish`, vì startup sẽ xóa BSS và mất điều kiện thử. Kết thúc theo mục A.6.

### B.2. Chứng minh bước chuẩn bị bộ nhớ

Sau khi đã nạp và verify ảnh ở mục A.4, nhập monitor reset halt để dừng trước startup. Tắt breakpoint/watchpoint cũ rồi sửa hai biến runtime trong SRAM. Nhập từng dòng:

```gdb
disable breakpoints
monitor reset halt
set variable MemorySections_Init = 0U
set variable MemorySections_Bss = 0xA5A5A5A5U
p/x MemorySections_Init
p/x MemorySections_Bss
thbreak CheckMemory
continue
p/x MemorySections_Init
p/x MemorySections_Bss
finish
p/u DataOk
p/u BssOk
```

Trước khi chạy, phải đọc lại được `0` và `0xA5A5A5A5`. Sau startup, hai biến phải thành `0x1234A55A` và `0`; sau kiểm tra, hai kết quả thành 1. Initializer vẫn nằm trong Flash; hai lệnh set variable chỉ sửa các biến runtime trong SRAM.

Phép thử này kiểm soát giá trị trước và sau startup. Chỉ đọc BSS bằng 0 sau một lần chạy không đủ chứng minh vòng xóa đã làm việc: SRAM có thể giữ giá trị từ lần trước. Kết thúc theo mục A.6. Việc sửa hoặc bỏ từng đoạn startup để gây lỗi được học trong Bài 04.

## Phụ lục C. Cờ và metadata để tra cứu sau

| Nội dung | Vai trò và giới hạn cần nhớ |
|---|---|
| -E / -S / -c / -o | Chọn điểm dừng và đường dẫn output; cần hiểu ngay khi thực hành |
| -T / -Map | Chọn script đầu vào và báo cáo linker đầu ra |
| -mcpu=cortex-m3 / -mthumb | Chọn lõi và tập lệnh, không tự khai báo dung lượng bộ nhớ |
| -std=c11 / -O0 / -g | Chọn C11, mức tối ưu và debug; -O0 không bảo đảm mỗi dòng C đúng một instruction |
| -ffreestanding | Môi trường nhúng; toolchain không mặc định một chương trình hosted đầy đủ |
| -Wall / -Wextra / -Werror | Bật cảnh báo và coi cảnh báo là lỗi; sửa nguyên nhân thay vì tắt để tiếp tục |
| -ffunction-sections / -fdata-sections | Tách input section để linker quản lý theo hàm/biến |
| -fno-common / COMMON | Định nghĩa toàn cục không có initializer tường minh như biến BSS của bài không đi qua COMMON; script giữ mẫu COMMON để tương thích object khác |
| --gc-sections / KEEP | Loại section không được giữ/tham chiếu; KEEP giữ những phần như vector |
| --build-id=none | Không thêm định danh build vào ảnh nhỏ này |
| .eabi_attribute | Thuộc tính ABI/kiến trúc để công cụ kiểm tra tương thích object; ABI là quy ước nhị phân về kiểu dữ liệu, lời gọi và bố trí |
| .fpu softvfp | Chỉ thị của bộ công cụ về chế độ số thực; Cortex-M3 của bài không có FPU phần cứng |
| .cfi_* / .debug_* | Thông tin giúp debugger đối chiếu source/khôi phục frame; không phải thân thuật toán CPU chạy |
| .ARM.exidx | Chỉ mục phục vụ unwind ARM nếu object có; có thể không có đóng góp trong ví dụ C nhỏ |
| W trong nm | Weak symbol có thể được định nghĩa thích hợp thay thế khi liên kết; dùng cho handler mặc định |

Với GNU CPP, cờ 1/2 của linemarker báo vào/trở về tệp. Cờ 3 báo header hệ thống với quy tắc cảnh báo liên quan; cờ 4 chỉ ngữ cảnh extern "C" ngầm cho tương thích C++. Chúng không thay thế các câu lệnh chạy trên MCU. Ở lượt đầu chỉ cần theo dõi tên tệp và số dòng mà marker chỉ ra.

## Tài liệu tra cứu

- [GCC: các giai đoạn và tùy chọn điều khiển build](https://gcc.gnu.org/onlinedocs/gcc/Overall-Options.html).
- [GCC: đầu ra của preprocessor](https://gcc.gnu.org/onlinedocs/cpp/Preprocessor-Output.html), ý nghĩa dấu mốc nguồn ở mục 3.3.
- [GNU assembler: chỉ thị cho ARM](https://sourceware.org/binutils/docs/as/ARM-Directives.html), dùng để tra các chỉ thị ở mục 4.
- [GCC: truy cập volatile](https://gcc.gnu.org/onlinedocs/gcc/Volatiles.html), dùng để tra giới hạn của từ khóa ở mục 2.2.
- [GNU ld: VMA và LMA của output section](https://sourceware.org/binutils/docs/ld/Output-Section-LMA.html).
- [GNU Binutils: objcopy](https://sourceware.org/binutils/docs/binutils/objcopy.html), mô tả ảnh binary thô ở mục 8.
- [GDB: chạy tiếp và bước qua hàm](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Continuing-and-Stepping.html).
- [ST RM0008](https://www.st.com/resource/en/reference_manual/cd00171190.pdf): bộ nhớ, nhận dạng thiết bị và debug của STM32F1.
- [ST PM0056](https://www.st.com/resource/en/programming_manual/cd00228163.pdf): vector, thanh ghi lõi và quá trình reset của Cortex-M3.
