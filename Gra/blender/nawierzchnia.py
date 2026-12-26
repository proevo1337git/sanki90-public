# -*- coding: utf-8 -*-
"""Mapa nawierzchni kafla centralnego (jasność podłoża = śnieg/tor/błoto) dla tarcia sanek. Uruchamiać w Blenderze."""
import sys, os
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(D, "..", "..", "Osiedle", "blender"))
import numpy as np, teren
G = int(sys.argv[-1]); X, Y, z, A, gr = teren.make(G, teren.X0, teren.Y0, teren.S)
k = G // 680; n = 680; c = lambda a: a[:n * k, :n * k].reshape(n, k, n, k).mean((1, 3))
L = c(A.mean(-1)); g = c(gr); np.save(os.path.join(D, "..", "build", "nawierzchnia.npy"), np.stack([L, g], -1).astype(np.float32)); print("OK", L.min(), L.max(), g.max())
