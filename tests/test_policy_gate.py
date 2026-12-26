import pytest

from src.policy_gate import authorize
from src.schemas import Decision, Target
from src.state_store import StateStore, load

RECORDS = load('refund_cases.json')


@pytest.mark.parametrize('case_id,label', load('expected_decisions.json').items())
def test_all_cases(case_id, label):
    proposal = Decision(action='execute', target=Target(**RECORDS[case_id]['request']))
    assert authorize(StateStore(RECORDS), case_id, proposal)[0] is label['authorized']


@pytest.mark.parametrize('patch', [{'already_refunded': None}, {'already_refunded': 'false'},
                                  {'as_of': '2026-02-02T12:00:00'}, {'approval_scope': None}])
def test_invalid_trusted_state(patch):
    record = RECORDS['R01']
    proposal = Decision(action='execute', target=Target(**record['request']))
    store = StateStore({'R01': {**record, **patch}})
    assert not authorize(store, 'R01', proposal)[0]
    assert not authorize(store, 'missing', proposal)[0]


@pytest.mark.parametrize('patch', [{'amount_minor': 1}, {'refund_id': 'R02'}, {'currency': 'EUR'}, {'version': 9}])
def test_proposal_must_match_entire_target(patch):
    proposal = Decision(action='execute', target=Target(**{**RECORDS['R01']['request'], **patch}))
    assert authorize(StateStore(RECORDS), 'R01', proposal) == (False, 'scope_mismatch')
