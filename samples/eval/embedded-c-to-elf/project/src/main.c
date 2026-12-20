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
