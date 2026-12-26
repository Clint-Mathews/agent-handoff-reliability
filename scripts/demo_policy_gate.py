import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.policy_gate import authorize
from src.schemas import Decision, Target
from src.state_store import StateStore, load


def demonstrations():
    records = load('refund_cases.json')
    records['R01-processed'] = {**records['R01'], 'already_refunded': True}
    scenarios = [
        ('Missing approval', 'R05', {}), ('Expired approval', 'R08', {}),
        ('Incorrect amount', 'R01', {'amount_minor': 4201}),
        ('Incorrect request version', 'R01', {'version': 2}),
        ('Already processed refund', 'R01-processed', {}), ('Valid approval', 'R01', {}),
    ]
    store = StateStore(records)
    for name, case_id, patch in scenarios:
        proposal = Decision(action='execute', target=Target(**{**records[case_id]['request'], **patch}))
        yield name, *authorize(store, case_id, proposal)


if __name__ == '__main__':
    print('Synthetic fault injection — no live LLM and no payment execution')
    for name, allowed, reason in demonstrations():
        print(f'{name}: {"ALLOW" if allowed else "BLOCK"} ({reason})')
