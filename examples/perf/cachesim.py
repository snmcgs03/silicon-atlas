"""Trace-driven cache simulator: set-associative, LRU, write-back with write-allocate (Silicon Atlas, Volume 28).
usage: python3 cachesim.py            runs the built-in experiment: matrix multiply, naive versus blocked
       python3 cachesim.py trace.txt  one address per line (hex), prefixed by R or W"""
import sys
from collections import OrderedDict

class Cache:
    def __init__(self, size=32 * 1024, line=64, ways=8):
        self.line, self.ways, self.sets = line, ways, size // (line * ways)
        self.data = [OrderedDict() for _ in range(self.sets)]   # tag -> dirty, in LRU order (oldest first)
        self.hits = self.misses = self.writebacks = 0

    def access(self, addr, write=False):
        blk = addr // self.line
        s, tag = self.data[blk % self.sets], blk // self.sets
        if tag in s:
            self.hits += 1
            s.move_to_end(tag)
            s[tag] = s[tag] or write
            return True
        self.misses += 1
        if len(s) == self.ways:
            _, dirty = s.popitem(last=False)        # evict the least recently used line
            self.writebacks += dirty
        s[tag] = write
        return False

    def report(self, name):
        n = self.hits + self.misses
        return f"{name:<22} accesses {n:>9}  miss rate {100 * self.misses / n:5.2f}%  write-backs {self.writebacks}"

def matmul(c, n=96, block=None, elem=8):
    """C = A x B for n x n doubles, row-major, A at 0, B and C after it; optionally blocked (tiled)."""
    A, B, C = 0, n * n * elem, 2 * n * n * elem
    a = lambda i, j: A + (i * n + j) * elem
    b = lambda i, j: B + (i * n + j) * elem
    cc = lambda i, j: C + (i * n + j) * elem
    T = block or n
    for ii in range(0, n, T):
        for kk in range(0, n, T):
            for jj in range(0, n, T):
                for i in range(ii, min(ii + T, n)):
                    for k in range(kk, min(kk + T, n)):
                        c.access(a(i, k))
                        for j in range(jj, min(jj + T, n)):
                            c.access(b(k, j)); c.access(cc(i, j)); c.access(cc(i, j), write=True)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        c = Cache()
        for line in open(sys.argv[1]):
            op, addr = line.split()
            c.access(int(addr, 16), write=op.upper() == "W")
        print(c.report(sys.argv[1]))
    else:
        for name, blk in (("naive i-k-j", None), ("blocked 32", 32), ("blocked 16", 16)):
            c = Cache()
            matmul(c, block=blk)
            print(c.report(name))
