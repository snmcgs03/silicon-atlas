// soc.h : register map of the Silicon Atlas SoC peripherals (Volume 6), on top of the SMP runtime (sw/mp/mp.h).
// Every address is BASE + offset. Bases and interrupt numbers default to the reference SoC (rtl/soc/soc_top.sv);
// a generated SoC (tools/socgen) passes its own with -include build/socgen/NAME/sw/soc_map.h.
#pragma once
#include "mp.h"
#ifndef PLIC_BASE
#define PLIC_BASE 0x0C000000u
#endif
#ifndef GPIO_BASE
#define GPIO_BASE 0x10060000u
#endif
#ifndef DMA_BASE
#define DMA_BASE 0x10080000u
#endif
#ifndef SPI_BASE
#define SPI_BASE 0x10040000u
#endif
#ifndef WDT_BASE
#define WDT_BASE 0x10090000u
#endif
#ifndef FLASH_BASE
#define FLASH_BASE 0x20000000u
#endif
#ifndef PERIPH_BASE
#define PERIPH_BASE 0x100A0000u
#endif
#ifndef IRQ_GPIO
#define IRQ_GPIO 3
#endif
#ifndef IRQ_DMA
#define IRQ_DMA 4
#endif
#ifndef IRQ_WDT
#define IRQ_WDT 5
#endif
#ifndef IRQ_SPI
#define IRQ_SPI 6
#endif
#ifndef IRQ_TIMER
#define IRQ_TIMER 7
#endif
#ifndef IRQ_I2C
#define IRQ_I2C 8
#endif
#ifndef IRQ_RTC
#define IRQ_RTC 9
#endif
#ifndef IRQ_UART
#define IRQ_UART 10
#endif
// devices present (the reference SoC has all of them; a generated soc_map.h says which exist)
#ifndef HAS_GPIO
#define HAS_GPIO 1
#endif
#ifndef HAS_DMA
#define HAS_DMA 1
#endif
#ifndef HAS_SPI
#define HAS_SPI 1
#endif
#ifndef HAS_WDT
#define HAS_WDT 1
#endif
#ifndef HAS_PERIPH
#define HAS_PERIPH 1
#endif
#define PLIC_PRIO(id)      (PLIC_BASE + 4u * (id))
#define PLIC_PENDING       (PLIC_BASE + 0x1000u)
#define PLIC_ENABLE(ctx)   (PLIC_BASE + 0x2000u + 0x80u * (ctx))
#define PLIC_THRESHOLD(ctx)(PLIC_BASE + 0x200000u + 0x1000u * (ctx))
#define PLIC_CLAIM(ctx)    (PLIC_BASE + 0x200004u + 0x1000u * (ctx))
#define CTX_M(h)           (2u * (h))                     // context of hart h, machine mode
#define UART_RBR  (UART_BASE + 0u)
#define UART_IER  (UART_BASE + 1u)
#define DMA_SRC    (DMA_BASE + 0x00u)
#define DMA_DST    (DMA_BASE + 0x04u)
#define DMA_LEN    (DMA_BASE + 0x08u)
#define DMA_CTRL   (DMA_BASE + 0x0Cu)
#define DMA_STATUS (DMA_BASE + 0x10u)
#define GPIO_IN    (GPIO_BASE + 0x00u)
#define GPIO_OUT   (GPIO_BASE + 0x04u)
#define GPIO_OE    (GPIO_BASE + 0x08u)
#define GPIO_IE    (GPIO_BASE + 0x0Cu)
#define GPIO_IP    (GPIO_BASE + 0x10u)
#define FLASH      FLASH_BASE
#define REG8(a) (*(volatile uint8_t *)(a))
static inline void irq_on(uint32_t mie_bits) {
  __asm__ volatile("csrs mie, %0" :: "r"(mie_bits));
  __asm__ volatile("csrs mstatus, %0" :: "r"(1u << 3));
}
static inline void irq_off(void) { __asm__ volatile("csrc mstatus, %0" :: "r"(1u << 3)); }
#define MEIE (1u << 11)
// 16550 UART (byte registers)
#define UART_DLL  (UART_BASE + 0u)
#define UART_DLM  (UART_BASE + 1u)
#define UART_IIR  (UART_BASE + 2u)
#define UART_FCR  (UART_BASE + 2u)
#define UART_LCR  (UART_BASE + 3u)
#define UART_MCR  (UART_BASE + 4u)
#define UART_MSR  (UART_BASE + 6u)
#define UART_SCR  (UART_BASE + 7u)
// SPI NOR flash controller
#define SPI_CTRL   (SPI_BASE + 0x00u)
#define SPI_CS     (SPI_BASE + 0x04u)
#define SPI_TXRX   (SPI_BASE + 0x08u)
#define SPI_STATUS (SPI_BASE + 0x0Cu)
#define SPI_IE     (SPI_BASE + 0x10u)
#define SPI_IP     (SPI_BASE + 0x14u)
#define SPI_CTRL_XIP  (1u << 24)
#define SPI_CTRL_FAST (1u << 25)
#define SPI_CTRL_CPOL (1u << 16)
#define SPI_CTRL_QUAD (1u << 26)
// watchdog
#define WDT_CTRL   (WDT_BASE + 0x00u)
#define WDT_LOAD   (WDT_BASE + 0x04u)
#define WDT_COUNT  (WDT_BASE + 0x08u)
#define WDT_KICK   (WDT_BASE + 0x0Cu)
#define WDT_STATUS (WDT_BASE + 0x10u)
#define WDT_KEY    0x5A5A5A5Au
// SPI command mode: one byte out, one byte in (CS# is held by SPI_CS)
static inline uint8_t spi_xfer(uint8_t b) { REG32(SPI_TXRX) = b; return (uint8_t)REG32(SPI_TXRX); }

// peripheral subsystem (rtl/periph): register offsets come from the generated headers (sw/include/*_regs.h)
