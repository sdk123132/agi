import sys, time
sys.path.insert(0, '.')
sys.path.insert(0, 'src')
from scripts.l2real_transfer import DEFAULT_THETA, survival
from scripts.curiosity_exploration import HORIZON
import platform

t = time.time()
r = [survival(DEFAULT_THETA, 'same_density', 720000 + i) for i in range(40)]
dt = time.time() - t
print('platform', platform.machine(), 'numpy run ok')
print('40 episodes', round(dt, 2), 's ->', round(dt / 40, 4), 's/epoch; mean survival', sum(r) / 40)
print('projected core-seconds for 3.17M episodes:', round(dt / 40 * 3169200))
