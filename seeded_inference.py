"""Run trusted Seed-VC inference with repeatable random initialization."""
import random
import runpy
import sys
from pathlib import Path

import numpy as np
import torch

seed = int(sys.argv[1])
sys.argv = sys.argv[2:]
random.seed(seed)
np.random.seed(seed)
torch.manual_seed(seed)
torch.cuda.manual_seed_all(seed)
sys.path.insert(0, str(Path.cwd()))
runpy.run_path("inference.py", run_name="__main__")
