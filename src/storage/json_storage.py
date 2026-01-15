import json
from pathlib import Path

class JSONStorage:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def save(self, name: str, data):
        with open(self.path / name, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load(self, name: str):
        p = self.path / name
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding='utf-8'))
