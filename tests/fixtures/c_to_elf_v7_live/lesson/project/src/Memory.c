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

