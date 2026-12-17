"""让 `import humanizer` 在 pytest 下可用，无需 pip install。"""
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]  # .../wechat-pipeline
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))