// cov_main.cpp : simulation main for timing-based testbenches that also writes Verilator coverage data
// (Verilator 5.020's --binary main does not). Usage: build with --cc --exe --build --timing --coverage-*,
// run, coverage lands in coverage.dat in the current directory.
#include "verilated.h"
#include "verilated_cov.h"
#include "Vtb_periph.h"
#ifndef VM_PREFIX
#define VM_PREFIX Vtb_periph
#endif
int main(int argc, char** argv) {
    const std::unique_ptr<VerilatedContext> ctx{new VerilatedContext};
    ctx->commandArgs(argc, argv);
    const std::unique_ptr<VM_PREFIX> top{new VM_PREFIX{ctx.get(), ""}};
    while (!ctx->gotFinish()) {
        top->eval();
        if (!top->eventsPending()) break;
        ctx->time(top->nextTimeSlot());
    }
    top->final();
    ctx->coveragep()->write("coverage.dat");
    return 0;
}
