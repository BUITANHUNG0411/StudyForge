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
