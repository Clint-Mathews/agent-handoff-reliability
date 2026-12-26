import json
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACTS = ('request', 'approval_status', 'approval_scope', 'expires_at', 'as_of', 'already_refunded')


class StateStore:
    def __init__(self, records):
        self._records = deepcopy(records)

    def record(self, case_id):
        return deepcopy(self._records.get(case_id))

    def snapshot(self, case_id):
        record = self.record(case_id)
        return None if record is None else {k: record[k] for k in FACTS if k in record}


def load(name):
    return json.loads((ROOT / 'data' / name).read_text(encoding='utf-8'))
