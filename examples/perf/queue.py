"""A single server queue, simulated and compared with M/M/1 theory and Little's law (Silicon Atlas, Volume 28).
It is the model of one memory controller, one NoC link or one accelerator queue.
usage: python3 queue.py"""
import random

def simulate(lam, mu, n=200_000, seed=1):
    rng = random.Random(seed)
    t = free = 0.0
    total_time = 0.0
    for _ in range(n):
        t += rng.expovariate(lam)              # next arrival
        start = max(t, free)                   # wait until the server is free
        free = start + rng.expovariate(mu)     # service time
        total_time += free - t                 # time in system
    W = total_time / n
    return W, lam * W                          # Little's law: L = lambda x W

print(f"{'load':>5} {'W simulated':>12} {'W = 1/(mu-lam)':>15} {'L = lam*W':>10}")
mu = 1.0
for rho in (0.3, 0.5, 0.7, 0.8, 0.9, 0.95):
    lam = rho * mu
    W, L = simulate(lam, mu)
    print(f"{rho:5.2f} {W:12.2f} {1 / (mu - lam):15.2f} {L:10.2f}")
