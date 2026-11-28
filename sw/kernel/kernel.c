/* kernel.c : a supervisor-mode kernel in one file (Volume 3, "A mini kernel").
 *
 * What it does, in order:
 *   1. builds Sv32 page tables: the kernel and the UART identity-mapped with 4 MiB
 *      megapages, the user program at virtual 0x0040_0000, a user stack below 0x8000_0000;
 *   2. turns on paging (satp) and starts a periodic timer through the SBI;
 *   3. drops to user mode and then serves the user program's system calls,
 *      timer interrupts and page faults (the user heap is allocated on demand).
 * It talks to the machine-mode firmware only through ECALL (the SBI), like Linux does.
 */
#include <stdint.h>

#define PTE_V 0x001
#define PTE_R 0x002
#define PTE_W 0x004
#define PTE_X 0x008
#define PTE_U 0x010
#define PTE_G 0x020
#define PTE_A 0x040
#define PTE_D 0x080
#define PAGE  4096u

#define USER_VA     0x00400000u      /* user code and data */
#define USER_STACK  0x7FFFF000u      /* one stack page; sp starts at its top */
#define HEAP_VA     0x00800000u      /* demand-paged heap */
#define HEAP_PAGES  16
#define TIMER_PERIOD 20000u          /* time units between timer interrupts */

struct frame { uint32_t x[32]; };    /* x[2] = interrupted sp; x[0] unused */

extern char __user_start[], __user_end[];
extern void enter_user(uint32_t pc, uint32_t sp);

static uint32_t root[1024]      __attribute__((aligned(PAGE)));   /* level 1: 1024 x 4 MiB */
static uint32_t user_pt[1024]   __attribute__((aligned(PAGE)));   /* level 0 for 0x0040_0000 */
static uint32_t heap_pt[1024]   __attribute__((aligned(PAGE)));   /* level 0 for 0x0080_0000 */
static uint32_t stack_pt[1024]  __attribute__((aligned(PAGE)));   /* level 0 for 0x7FC0_0000 */
static uint8_t  user_stack[PAGE]            __attribute__((aligned(PAGE)));
static uint8_t  heap_pool[HEAP_PAGES][PAGE] __attribute__((aligned(PAGE)));
static unsigned heap_used, ticks, faults;

/* ---------------- SBI: calls into machine mode ---------------- */
static long sbi(long ext, long fid, long a0, long a1) {
    register long r0 asm("a0") = a0, r1 asm("a1") = a1, r6 asm("a6") = fid, r7 asm("a7") = ext;
    asm volatile("ecall" : "+r"(r0), "+r"(r1) : "r"(r6), "r"(r7) : "memory");
    return r0;
}
static void kputc(char c)        { sbi(1, 0, c, 0); }
static void kputs(const char *s) { while (*s) kputc(*s++); }
static void kputu(unsigned v)    { char b[12]; int i = 11; b[i] = 0; do { b[--i] = '0' + v % 10; v /= 10; } while (v); kputs(b + i); }
static void kputx(uint32_t v)    { kputs("0x"); for (int i = 28; i >= 0; i -= 4) kputc("0123456789abcdef"[(v >> i) & 15]); }
static void shutdown(int fail)   { sbi(0x53525354, 0, 0, fail); for (;;) ; }
static uint32_t rdtime(void)     { uint32_t t; asm volatile("rdtime %0" : "=r"(t)); return t; }
static void set_timer(uint32_t t){ sbi(0x54494D45, 0, t, 0); }

static uint32_t pte(void *pa, uint32_t flags) { return (((uint32_t)pa >> 12) << 10) | flags; }

/* ---------------- system calls (Linux numbering for write and exit) ---------------- */
static uint32_t do_syscall(struct frame *f) {
    uint32_t n = f->x[17], a0 = f->x[10], a1 = f->x[11], a2 = f->x[12];
    if (n == 64) {                                    /* write(fd, buf, len) */
        asm volatile("csrs sstatus, %0" :: "r"(1u << 18));    /* SUM: S may read U pages */
        const char *p = (const char *)a1;
        for (uint32_t i = 0; i < a2; i++) kputc(p[i]);
        asm volatile("csrc sstatus, %0" :: "r"(1u << 18));
        (void)a0;
        return a2;
    }
    if (n == 93) {                                    /* exit(code) */
        kputs("[kernel] user exited with code "); kputu(a0);
        kputs("; page faults handled: "); kputu(faults);
        kputs(", timer interrupts: "); kputs(ticks >= 3 ? "3 or more" : "too few"); kputs("\n");
        shutdown(a0 != 0 || ticks < 3);
    }
    if (n == 1000) return ticks;                      /* private: number of timer ticks */
    return (uint32_t)-38;                             /* -ENOSYS */
}

/* ---------------- the trap handler ---------------- */
void strap(struct frame *f) {
    uint32_t cause, epc, tval;
    asm volatile("csrr %0, scause" : "=r"(cause));
    asm volatile("csrr %0, sepc"   : "=r"(epc));
    asm volatile("csrr %0, stval"  : "=r"(tval));
    if (cause == 0x80000005u) {                       /* supervisor timer interrupt */
        ticks++;
        set_timer(rdtime() + TIMER_PERIOD);           /* also clears STIP in the firmware */
        return;
    }
    if (cause == 8) {                                 /* ecall from U */
        f->x[10] = do_syscall(f);
        asm volatile("csrw sepc, %0" :: "r"(epc + 4));
        return;
    }
    if ((cause == 13 || cause == 15) && tval >= HEAP_VA && tval < HEAP_VA + HEAP_PAGES * PAGE
        && heap_used < HEAP_PAGES) {                  /* demand paging: map a fresh zeroed page */
        uint8_t *pg = heap_pool[heap_used++];
        for (unsigned i = 0; i < PAGE; i++) pg[i] = 0;
        heap_pt[(tval >> 12) & 1023] = pte(pg, PTE_V | PTE_R | PTE_W | PTE_U | PTE_A | PTE_D);
        asm volatile("sfence.vma %0, zero" :: "r"(tval) : "memory");   /* forget any old translation */
        faults++;
        return;                                       /* sepc unchanged: retry the access */
    }
    kputs("[kernel] fatal trap: scause="); kputx(cause); kputs(" sepc="); kputx(epc);
    kputs(" stval="); kputx(tval); kputs("\n");
    shutdown(1);
}

/* ---------------- boot ---------------- */
void kmain(void) {
    kputs("[kernel] hello from S mode\n");
    /* Kernel image and devices: identity-mapped megapages, not accessible from U. */
    root[0x80000000u >> 22] = pte((void *)0x80000000u, PTE_V | PTE_R | PTE_W | PTE_X | PTE_G | PTE_A | PTE_D);
    root[0x10000000u >> 22] = pte((void *)0x10000000u, PTE_V | PTE_R | PTE_W | PTE_G | PTE_A | PTE_D);
    /* User code+data: 4 KiB pages at USER_VA, readable, writable, executable by U. */
    root[USER_VA >> 22] = pte(user_pt, PTE_V);                       /* pointer to next level */
    uint32_t pages = ((uint32_t)(__user_end - __user_start) + PAGE - 1) / PAGE;
    for (uint32_t i = 0; i < pages; i++)
        user_pt[((USER_VA >> 12) & 1023) + i] = pte(__user_start + i * PAGE, PTE_V | PTE_R | PTE_W | PTE_X | PTE_U | PTE_A | PTE_D);
    root[USER_STACK >> 22] = pte(stack_pt, PTE_V);
    stack_pt[(USER_STACK >> 12) & 1023] = pte(user_stack, PTE_V | PTE_R | PTE_W | PTE_U | PTE_A | PTE_D);
    root[HEAP_VA >> 22] = pte(heap_pt, PTE_V);                       /* heap: all invalid for now */

    uint32_t satp = (1u << 31) | ((uint32_t)root >> 12);             /* MODE = Sv32, PPN of root */
    asm volatile("sfence.vma zero, zero; csrw satp, %0; sfence.vma zero, zero" :: "r"(satp) : "memory");
    kputs("[kernel] paging on, satp="); kputx(satp); kputs("\n");

    asm volatile("csrs sie, %0" :: "r"(1u << 5));                    /* STIE: timer interrupts */
    set_timer(rdtime() + TIMER_PERIOD);
    kputs("[kernel] entering user mode at "); kputx(USER_VA); kputs("\n");
    enter_user(USER_VA, USER_STACK + PAGE);
}
