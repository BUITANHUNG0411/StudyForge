# Startup snapshots

main.c is a file. GCC is a tool. Reset_Handler is a process. Flash and SRAM are memory regions. r0 is a register. CPU is a device. GPIO17 is a signal. .data is a section. Data is a symbol.

GCC reads main.c and produces firmware.elf. Reset_Handler reads Flash, writes SRAM and invokes main. Flash contains .data. .data maps to SRAM. Flash copies to SRAM. CPU configures GPIO17. GPIO17 flows to LED.

SRAM contains Data. Data starts as 0xDEADBEEF, then becomes 0x2468ACE0. r0 starts at _sidata, then becomes _sidata + 4. The first word becomes 0; the other words remain unchanged.

```sh
gcc -c main.c
```

```asm
ldr r3, [r0], #4
str r3, [r1], #4
```
