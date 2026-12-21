# Ôn tập – Bài 04. Startup: CPU làm gì trước main?

## Bức tranh tổng thể

Firmware nằm trong Flash, nhưng biến của chương trình chạy trong SRAM. Từ lúc reset tới lúc vào `main`, CPU tự chạy đoạn **startup**: lấy MSP và điểm bắt đầu từ bảng vector, **copy `.data`** (giá trị khởi tạo) từ Flash sang SRAM, **xóa `.bss`** về 0, rồi `BL main`. Linker chỉ **chốt địa chỉ** (các symbol biên), còn startup mới **thực hiện** việc copy và xóa.

Ví dụ: STM32F103C8T6, Flash 64 KiB tại `0x08000000`, SRAM 20 KiB tại `0x20000000`, BOOT0=0.

## Quá trình chính (từ reset tới main)

1. **Reset:** CPU đọc word 0 của vector làm MSP (`_estack` = `0x20005000`) và word 1 làm điểm vào `Reset_Handler` (bit 0 = 1 là Thumb, ví dụ `0x08000155` → lệnh đầu ở `0x08000154`).
2. **Copy `.data`:** r0 = `_sidata` (nguồn, Flash), r1 = `_sdata` (đích, SRAM), r2 = `_edata` (giới hạn). Mỗi lượt: `CMP` → `BCS` thoát khi r1 ≥ r2 → `LDR` đọc một word, r0 += 4 → `STR` ghi vào SRAM, r1 += 4 → `B` quay lại.
3. **Xóa `.bss`:** r0 = `_sbss`, r1 = `_ebss`, r2 = 0. Mỗi lượt ghi 0 vào một word và r0 += 4, tới khi r0 chạm `_ebss`.
4. **Gọi main:** `BL main` (địa chỉ quay về vào LR). Nếu `main` trả về, CPU kẹt ở `.Lstop`.

## Ý cốt lõi

**Build, nạp và startup là ba việc khác nhau**

- Build/link chạy trên máy tính, tạo ELF có địa chỉ.
- Nạp: GDB qua OpenOCD/ST-Link ghi ELF vào Flash.
- Startup: CPU chạy trên MCU. Nạp xong, biến runtime vẫn chưa sẵn sàng cho tới khi startup chạy.
- `LDR` (lệnh assembly đọc bộ nhớ) khác `load` (lệnh GDB nạp firmware).

**Bảng vector**

- 59 word = 236 byte (16 vector lõi + 43 IRQ), nằm đầu Flash; `KEEP` giữ nó không bị linker loại bỏ.
- Vector chứa **dữ liệu địa chỉ**, không phải lệnh. `.word _estack` không phải lệnh gán SP.

**Linker: VMA và LMA**

- `.data > RAM AT > FLASH`: chạy ở SRAM (VMA), giá trị khởi tạo lưu ở Flash (LMA). `_sidata = LOADADDR(.data)`.
- `.bss (NOLOAD)`: không chiếm byte nào trong BIN; startup ghi 0 lúc chạy.
- Symbol biên là **tên của địa chỉ**, không phải biến C chứa địa chỉ.
- Khoảng xử lý là `[đầu, cuối)`: địa chỉ cuối không được ghi.
- `ASSERT` chỉ kiểm tra lúc link rằng còn ≥ 1024 byte cho stack; không chống tràn stack lúc chạy.

**Đọc lệnh startup**

- `ldr r0, =_sidata` đưa **địa chỉ** vào r0; `ldr r3, [r0], #4` mới **đọc dữ liệu** tại r0 rồi tăng r0 (post-index).
- Vòng copy dùng hai con trỏ và đọc Flash; vòng clear dùng một con trỏ và giá trị 0. Cả hai kiểm tra giới hạn **trước** mỗi lần ghi.

**Cách chứng minh bằng GDB**

- Đặt **mẫu sai** `0xDEADBEEF` vào đích trước, rồi `stepi` từng lệnh để thấy đúng lệnh nào ghi đúng word nào.
- Sau `LDR`: r3 đã có `0x2468ACE0` nhưng SRAM chưa đổi. Sau `STR`: SRAM mới đổi.

## Bảng tra nhanh

**Symbol và thanh ghi**

| Symbol | Ý nghĩa | Thanh ghi |
|---|---|---|
| `_sidata` | Đầu initializer `.data` trong Flash | r0 (nguồn copy) |
| `_sdata` / `_edata` | Đầu / ngay sau `.data` trong SRAM | r1 (đích) / r2 (giới hạn) |
| `_sbss` / `_ebss` | Đầu / ngay sau `.bss` trong SRAM | r0 (đích) / r1 (giới hạn) |
| `_estack` | Đỉnh stack, word 0 của vector | MSP |

**Số liệu bản minh họa (GNU Arm GCC 10.3.1, -O0 -g3)**

| Mục | Giá trị |
|---|---|
| `.data` | 4 byte, VMA `0x20000000`, LMA `0x080001A0` |
| `.bss` | 16 byte, `0x20000004` tới trước `0x20000014` |
| 8 byte đầu vector | `00 50 00 20 55 01 00 08` (little-endian) |
| size / BIN | text=416, data=4, bss=16 / BIN 420 byte |

**Lệnh GDB cần nhớ**

| Lệnh | Mục đích |
|---|---|
| `thbreak Symbol` | Điểm dừng phần cứng tạm thời |
| `continue` / `stepi` | Chạy tới điểm dừng / chạy đúng một lệnh |
| `x/i $pc` | Xem lệnh sắp chạy |
| `info registers r0 r1 r2 r3` | Xem thanh ghi |
| `x/wx ($r0 - 4)` | Xem word vừa ghi (sau post-index) |
| `watch Count` | Dừng khi Count đổi |

## Lỗi hay gặp

- **Breakpoint giữa startup vẫn hiện tên `Reset_Handler`:** bình thường, các nhãn nằm trong cùng routine. Đối chiếu bằng PC và `x/i $pc`.
- **Data đã đúng trước khi thí nghiệm:** SRAM còn dữ liệu từ lần chạy trước. Phải đặt mẫu sai rồi đọc lại trước `LDR`.
- **Đọc `x/wx $r0` sau `STR` thấy chưa đổi:** r0 đã tăng 4. Word vừa ghi nằm ở `$r0 - 4`.
- **Cờ chưa bằng 1 khi vào main:** main chưa chạy qua hai câu `if`. Dừng ở `src/main.c:49` rồi đọc lại.
- **Count không tăng:** kiểm tra hai cờ và xem CPU có đang kẹt ở `Default_Handler` không.

## Tự kiểm tra

1. **Vì sao `.word _estack` không phải lệnh gán SP?**
   Vì nó là dữ liệu trong bảng vector; khi reset, CPU tự đọc word 0 làm MSP.
2. **Initializer đã nằm trong Flash, sao vẫn cần `LDR`/`STR` trước main?**
   Vì biến chạy ở SRAM (VMA); giá trị chỉ nằm ở Flash (LMA) cho tới khi CPU copy sang.
3. **Vì sao `.bss` 16 byte không làm BIN dài thêm 16 byte?**
   Vì `.bss` là `NOLOAD`; startup ghi 0 vào SRAM lúc chạy.
4. **Sau `STR` post-index, word vừa ghi nằm ở đâu?**
   Ở con trỏ cũ, tức `$r0 - 4` (vòng clear) hoặc r1 − 4 (vòng copy).
5. **Vì sao đọc `Zero = 0` sau reset chưa chứng minh được vòng clear đã chạy?**
   Vì SRAM có thể sẵn bằng 0; phải ghi mẫu sai trước rồi thấy nó trở về 0.
6. **Nếu main trả về, CPU đi đâu?**
   Tới `.Lstop`, một vòng lặp `b .Lstop` giữ CPU đứng yên.
