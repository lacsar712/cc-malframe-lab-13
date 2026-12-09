# -*- coding: utf-8 -*-
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# 测试默认隔离数据目录，避免污染本地 /data
os.environ.setdefault("MALFRAME_DATA", str(Path(__file__).resolve().parent / ".test_data"))
