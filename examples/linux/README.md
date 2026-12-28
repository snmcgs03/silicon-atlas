# Linux on the Silicon Atlas SoC: the Volume 31 examples

| File | What it is |
|---|---|
| `build_and_boot.sh` | builds OpenSBI 1.5.1 and Linux 6.12 for RV32 with a one-file initramfs, boots them on QEMU's virt machine, then builds the two drivers below as modules |
| `init.c` | the initramfs's `/init`, built with the kernel's nolibc: prints, reads `/proc`, powers off |
| `boot-qemu.log` | selected lines of the boot log from the run recorded in Volume 31 |
| `atlas-gpio.c` | GPIO driver for `atlas,gpio` (gpiolib, rising-edge interrupt chip) |
| `atlas-wdt.c` | watchdog driver for `atlas,wdt` (watchdog core, two-stage watchdog) |
| `Kbuild` | builds both as out-of-tree modules |

Run on Ubuntu 24.04 or WSL:

```
sudo apt install -y gcc-riscv64-linux-gnu qemu-system-misc device-tree-compiler flex bison bc libssl-dev libelf-dev git curl make
bash examples/linux/build_and_boot.sh
```

The drivers compile without warnings (W=1) against that kernel. They have not yet run on the SoC itself.
