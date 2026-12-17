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
