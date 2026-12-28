/* The smallest useful init for a Linux bring-up: print, show the kernel's view of the machine, then idle.
   Built with the kernel's own nolibc (tools/include/nolibc), so no C library is needed. Silicon Atlas, Volume 31. */
/* nolibc.h is included on the command line */
static void cat(const char *path) {
    char buf[512]; int fd = open(path, O_RDONLY, 0); if (fd < 0) return;
    for (;;) { ssize_t n = read(fd, buf, sizeof buf); if (n <= 0) break; write(1, buf, n); }
    close(fd);
}
int main(void) {
    mkdir("/proc", 0555); mount("proc", "/proc", "proc", 0, 0);
    printf("\nHello from user space on RV32 Linux (Silicon Atlas)\n\n");
    cat("/proc/cpuinfo");
    printf("\n"); cat("/proc/meminfo");
    printf("\ninit: done, powering off\n");
    reboot(LINUX_REBOOT_CMD_POWER_OFF);
    return 0;
}
