// atlas_rtos.c : a small preemptive real-time kernel for the Silicon Atlas SoC (Volume 14), and its tests.
// Machine mode, one hart (other harts sleep). Runs on the RTL SoC (tests/run_soc.sh) and on QEMU virt.
//
// Kernel
//   tasks        static TCBs and stacks; states READY, BLOCKED, SLEEPING, DEAD; fixed priorities 0..7
//   scheduling   highest ready priority runs; equal priorities share the CPU round-robin, one tick each
//   tick         CLINT machine timer (mtimecmp), every TICK mtime units
//   switch       every trap (timer interrupt, ecall) saves all registers, mepc and mstatus on the task's
//                stack, calls rtos_switch(sp, cause), and restores whatever task it returns
//   services     yield, sleep, counting semaphores, mutexes with optional priority inheritance
// Tests (results printed as "R key value" lines for tools/emb/emb.py)
//   P1 round-robin fairness   P2 tick-to-task latency   P3 context-switch cost   P4 producer/consumer queue
//   P5/P6 priority inversion without and with inheritance
#include "mp.h"
#define MTIME      0x0200BFF8u
#define NTASK      8
#define STACKW     512                                // words per task stack (2 KiB)
#define TICK       10000u                             // mtime units per tick (cycles on the RTL SoC: 200 us at 50 MHz)
#define FRAME      33                                 // saved words: x1, x3..x31 (30), mepc, mstatus, pad

enum { DEAD, READY, BLOCKED, SLEEPING };
typedef struct tcb { uint32_t *sp; uint32_t prio, base, state, wake; const char *name; void *wait; } tcb_t;
static tcb_t T[NTASK]; static uint32_t stacks[NTASK][STACKW];
static volatile int cur = -1; static volatile uint32_t ticks, switches, overruns;
static volatile uint32_t tick_cycle;                  // mcycle at the last tick interrupt (latency test)

static inline uint32_t mtime(void) { return REG32(MTIME); }
static inline uint32_t irq_save(void) { uint32_t s; __asm__ volatile("csrrci %0, mstatus, 8" : "=r"(s)); return s & 8; }
static inline void irq_restore(uint32_t s) { if (s) __asm__ volatile("csrsi mstatus, 8"); }
static inline void trap_now(void) { __asm__ volatile("ecall" ::: "memory"); }   // ask the scheduler to run

// ---------------------------------------------------------------- trap entry: full context save
__asm__(
"  .align 2\n  .globl rtos_trap\nrtos_trap:\n"
"  addi sp, sp, -132\n"
"  sw x1, 0(sp)\n  sw x3, 4(sp)\n  sw x4, 8(sp)\n  sw x5, 12(sp)\n  sw x6, 16(sp)\n  sw x7, 20(sp)\n"
"  sw x8, 24(sp)\n  sw x9, 28(sp)\n  sw x10, 32(sp)\n  sw x11, 36(sp)\n  sw x12, 40(sp)\n  sw x13, 44(sp)\n"
"  sw x14, 48(sp)\n  sw x15, 52(sp)\n  sw x16, 56(sp)\n  sw x17, 60(sp)\n  sw x18, 64(sp)\n  sw x19, 68(sp)\n"
"  sw x20, 72(sp)\n  sw x21, 76(sp)\n  sw x22, 80(sp)\n  sw x23, 84(sp)\n  sw x24, 88(sp)\n  sw x25, 92(sp)\n"
"  sw x26, 96(sp)\n  sw x27, 100(sp)\n  sw x28, 104(sp)\n  sw x29, 108(sp)\n  sw x30, 112(sp)\n  sw x31, 116(sp)\n"
"  csrr t0, mepc\n  sw t0, 120(sp)\n  csrr t0, mstatus\n  sw t0, 124(sp)\n"
"  mv a0, sp\n  csrr a1, mcause\n  call rtos_switch\n  mv sp, a0\n"
"  lw t0, 120(sp)\n  csrw mepc, t0\n  lw t0, 124(sp)\n  csrw mstatus, t0\n"
"  lw x1, 0(sp)\n  lw x3, 4(sp)\n  lw x4, 8(sp)\n  lw x5, 12(sp)\n  lw x6, 16(sp)\n  lw x7, 20(sp)\n"
"  lw x8, 24(sp)\n  lw x9, 28(sp)\n  lw x10, 32(sp)\n  lw x11, 36(sp)\n  lw x12, 40(sp)\n  lw x13, 44(sp)\n"
"  lw x14, 48(sp)\n  lw x15, 52(sp)\n  lw x16, 56(sp)\n  lw x17, 60(sp)\n  lw x18, 64(sp)\n  lw x19, 68(sp)\n"
"  lw x20, 72(sp)\n  lw x21, 76(sp)\n  lw x22, 80(sp)\n  lw x23, 84(sp)\n  lw x24, 88(sp)\n  lw x25, 92(sp)\n"
"  lw x26, 96(sp)\n  lw x27, 100(sp)\n  lw x28, 104(sp)\n  lw x29, 108(sp)\n  lw x30, 112(sp)\n  lw x31, 116(sp)\n"
"  addi sp, sp, 132\n  mret\n");
void rtos_trap(void);

// ---------------------------------------------------------------- scheduler
static int pick(void) {
  // highest priority READY task; among equals, the first after the current one (round-robin)
  int best = -1;
  for (int k = 1; k <= NTASK; k++) {
    int i = (cur + k + NTASK) % NTASK;
    if (T[i].state == READY && (best < 0 || T[i].prio > T[best].prio)) best = i;
  }
  return best;
}
uint32_t *rtos_switch(uint32_t *sp, uint32_t cause) {
  if (cur >= 0) T[cur].sp = sp;
  if (cause == 0x80000007u) {                              // machine timer: one tick
    tick_cycle = rdcycle();
    ticks++;
    uint32_t next = REG32(CLINT_MTIMECMP(0)) + TICK;
    if ((int32_t)(next - mtime()) < TICK / 4) { next = mtime() + TICK; overruns++; }   // fell behind: drop ticks, never storm
    REG32(CLINT_MTIMECMP(0)) = next;
    for (int i = 0; i < NTASK; i++)
      if (T[i].state == SLEEPING && (int32_t)(ticks - T[i].wake) >= 0) T[i].state = READY;
  } else if (cause == 11) {                                // ecall from M-mode: a kernel call asks to reschedule
    sp[30] += 4;                                           // resume after the ecall
  } else {
    puts_("trap "); putx(cause); exit_(90);
  }
  int n = pick();
  if (n != cur) switches++;
  cur = n;
  return T[cur].sp;
}
static void task_exit(void) { uint32_t s = irq_save(); T[cur].state = DEAD; trap_now(); irq_restore(s); for (;;) ; }
static int task_create(void (*fn)(void), uint32_t prio, const char *name) {
  uint32_t s = irq_save(); int i = 0;
  while (i < NTASK && T[i].state != DEAD) i++;
  if (i == NTASK) { irq_restore(s); return -1; }
  uint32_t *sp = &stacks[i][STACKW] - FRAME;
  for (int k = 0; k < FRAME; k++) sp[k] = 0;
  sp[0] = (uint32_t)task_exit;                             // ra: returning from fn ends the task
  sp[30] = (uint32_t)fn;                                   // mepc
  sp[31] = (3u << 11) | (1u << 7);                         // mstatus: MPP = M, MPIE = 1 (interrupts on)
  T[i] = (tcb_t){ sp, prio, prio, READY, 0, name, 0 };
  irq_restore(s); return i;
}
static void yield(void) { trap_now(); }
static void sleep_ticks(uint32_t n) { uint32_t s = irq_save(); T[cur].wake = ticks + n; T[cur].state = SLEEPING; trap_now(); irq_restore(s); }

// ---------------------------------------------------------------- semaphores and mutexes
typedef struct { volatile int32_t count; } sem_t;
static void sem_wait(sem_t *m) {
  uint32_t s = irq_save();
  while (m->count <= 0) { T[cur].state = BLOCKED; T[cur].wait = m; trap_now(); }
  m->count--; irq_restore(s);
}
static void sem_post(sem_t *m) {
  uint32_t s = irq_save(); int wake = 0;
  m->count++;
  for (int i = 0; i < NTASK; i++)
    if (T[i].state == BLOCKED && T[i].wait == m) { T[i].state = READY; T[i].wait = 0; if (T[i].prio > T[cur].prio) wake = 1; break; }
  if (wake) trap_now();
  irq_restore(s);
}
typedef struct { volatile int owner; int inherit; } mutex_t;
static void mutex_lock(mutex_t *m) {
  uint32_t s = irq_save();
  while (m->owner >= 0) {
    tcb_t *o = &T[m->owner];
    if (m->inherit && o->prio < T[cur].prio) o->prio = T[cur].prio;  // priority inheritance
    T[cur].state = BLOCKED; T[cur].wait = m; trap_now();
  }
  m->owner = cur; irq_restore(s);
}
static void mutex_unlock(mutex_t *m) {
  uint32_t s = irq_save(); int best = -1;
  T[cur].prio = T[cur].base; m->owner = -1;
  for (int i = 0; i < NTASK; i++)
    if (T[i].state == BLOCKED && T[i].wait == m && (best < 0 || T[i].prio > T[best].prio)) best = i;
  if (best >= 0) { T[best].state = READY; T[best].wait = 0; }
  trap_now();                                              // the woken waiter may now outrank us
  irq_restore(s);
}

// ---------------------------------------------------------------- tests
static volatile int stop; static volatile uint32_t cnt[2], lat_max, lat_sum, lat_n, pp;
static sem_t done = {0};
static int fails;
static void R(const char *k, uint32_t v) { puts_("R "); puts_(k); putch(' '); putu(v); putch('\n'); }
static void spin(uint32_t units) { uint32_t t = mtime(); while (mtime() - t < units) ; }   // busy for mtime units

static void rr0(void) { while (!stop) cnt[0]++; sem_post(&done); }
static void rr1(void) { while (!stop) cnt[1]++; sem_post(&done); }
static void busy(void) { while (!stop) ; sem_post(&done); }
static void hi_lat(void) {
  for (int k = 0; k < 40; k++) {
    sleep_ticks(1);
    uint32_t l = rdcycle() - tick_cycle;                   // from the tick interrupt to this task running
    if (k >= 4) { lat_sum += l; lat_n++; if (l > lat_max) lat_max = l; }
  }
  stop = 1; sem_post(&done);
}
static void pinger(void) { for (int k = 0; k < 200; k++) { pp++; yield(); } sem_post(&done); }

#define QN 8
#define NITEM 200
static volatile uint32_t q[QN], qh, qt; static sem_t qfree = {QN}, qfull = {0}; static mutex_t qlock = {-1, 1};
static volatile uint32_t got, gsum, gorder_ok = 1;
static void producer(void) {
  for (uint32_t v = 1; v <= NITEM; v++) {
    sem_wait(&qfree); mutex_lock(&qlock); q[qt % QN] = v; qt++; mutex_unlock(&qlock); sem_post(&qfull);
    if ((v & 31) == 0) sleep_ticks(1);
  }
  sem_post(&done);
}
static void consumer(void) {
  for (uint32_t k = 1; k <= NITEM; k++) {
    sem_wait(&qfull); mutex_lock(&qlock); uint32_t v = q[qh % QN]; qh++; mutex_unlock(&qlock); sem_post(&qfree);
    if (v != k) gorder_ok = 0;
    got++; gsum += v;
  }
  sem_post(&done);
}

static mutex_t res = {-1, 0}; static volatile uint32_t h_wait, h_start, h_tried;
// low takes the mutex and works 6 ticks; high, once the mutex is taken, tries to lock it; medium, once high has
// tried to lock, computes for 20 ticks. The waits poll once per tick, so the order holds whatever a switch costs.
static void low(void) { mutex_lock(&res); spin(6 * TICK); mutex_unlock(&res); sem_post(&done); }
static void med(void) { while (!h_tried) sleep_ticks(1); spin(20 * TICK); sem_post(&done); }
static void high(void) { while (res.owner < 0) sleep_ticks(1); h_start = mtime(); h_tried = 1; mutex_lock(&res); h_wait = mtime() - h_start; mutex_unlock(&res); sem_post(&done); }

static void supervisor(void) {
  // P1: two equal-priority tasks share the CPU
  stop = 0; uint32_t sw0 = switches;
  task_create(rr0, 1, "rr0"); task_create(rr1, 1, "rr1");
  sleep_ticks(40); stop = 1; sem_wait(&done); sem_wait(&done);
  uint32_t a = cnt[0], b = cnt[1];
  R("rr_count0", a); R("rr_count1", b); R("rr_switches", switches - sw0);
  if (a == 0 || b == 0 || (a > b ? a - b : b - a) * 5 > (a + b)) fails++;   // within 20 % of each other
  // P2: a high-priority periodic task preempts a busy low-priority one
  stop = 0; lat_max = lat_sum = lat_n = 0;
  task_create(busy, 1, "busy"); task_create(hi_lat, 4, "hi");
  sem_wait(&done); sem_wait(&done);
  R("lat_avg_cycles", lat_sum / lat_n); R("lat_max_cycles", lat_max);
  // P3: context-switch cost: two tasks yield to each other
  pp = 0; uint32_t c0 = rdcycle(), s0 = switches;
  task_create(pinger, 2, "pa"); task_create(pinger, 2, "pb");
  sem_wait(&done); sem_wait(&done);
  uint32_t c1 = rdcycle();
  R("yield_switches", switches - s0); R("cycles_per_switch", (c1 - c0) / (switches - s0));
  // P4: producer/consumer through a bounded queue, a mutex and two semaphores
  task_create(producer, 2, "prod"); task_create(consumer, 3, "cons");
  sem_wait(&done); sem_wait(&done);
  R("queue_items", got); R("queue_sum", gsum); R("queue_order_ok", gorder_ok);
  if (got != NITEM || gsum != NITEM * (NITEM + 1) / 2 || !gorder_ok) fails++;
  // P5, P6: priority inversion, without and then with priority inheritance
  for (int inh = 0; inh < 2; inh++) {
    res.owner = -1; res.inherit = inh; h_wait = 0; h_tried = 0;
    task_create(low, 1, "low"); task_create(med, 2, "med"); task_create(high, 3, "high");
    sem_wait(&done); sem_wait(&done); sem_wait(&done);
    R(inh ? "inherit_wait_ticks" : "noinherit_wait_ticks", h_wait / TICK);
  }
  R("ticks", ticks); R("tick_overruns", overruns); R("fails", fails);
  exit_(fails);
}
static void idle(void) { for (;;) __asm__ volatile("wfi"); }

int test(uint32_t h) {
  if (h) for (;;) __asm__ volatile("wfi");
  puts_("Atlas RTOS: starting\n");
  __asm__ volatile("csrw mtvec, %0" :: "r"(rtos_trap));
  task_create(idle, 0, "idle"); task_create(supervisor, 7, "super");
  REG32(CLINT_MTIMECMP(0) + 4) = 0; REG32(CLINT_MTIMECMP(0)) = mtime() + TICK;
  __asm__ volatile("csrs mie, %0" :: "r"(1u << 7));        // MTIE
  cur = -1;
  __asm__ volatile("csrci mstatus, 8");
  trap_now();                                              // first switch: into the supervisor, never returns here
  return 99;
}
