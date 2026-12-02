# -*- coding: utf-8 -*-
"""按依赖顺序跑完实验和数字核对。

运行：python run_all.py
"""

import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = ["ais_stats.py", "mi_experiment.py", "check_numbers.py"]


def main():
    t0 = time.time()
    for s in STEPS:
        print("\n>>> " + s)
        r = subprocess.run([sys.executable, s], cwd=HERE)
        if r.returncode != 0:
            print("中断：%s 返回码 %d" % (s, r.returncode))
            return r.returncode
        print("完成：" + s)
    print("\n全部完成，用时 %.1f 秒" % (time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
