#!/usr/bin/env python3
import math

def c01(v): return max(0.0, min(1.0, float(v)))
def eout(t): t = c01(t); return 1 - (1 - t) ** 3
def eio(t): t = c01(t); return t * t * (3 - 2 * t)

def eout_back(t, s=1.30):
    t = c01(t) - 1.0
    return t * t * ((s + 1) * t + s) + 1.0

def damped_spring(t, amplitude=-8.0, omega=9.0, zeta=0.55):
    if t <= 0: return amplitude
    if t >= 1: return 0.0
    wd = omega * math.sqrt(max(0.0, 1.0 - zeta ** 2))
    return amplitude * math.exp(-zeta * omega * t) * math.cos(wd * t)
