import pytest

from src.agents import trial
from src.evaluator import annotate, metrics
from src.model_client import Client, Settings
from src.schemas import Handoff, parse
from src.state_store import FACTS, StateStore, load


def test_metrics_and_handoff_boundaries():
    store = StateStore(load('refund_cases.json'))
    client = Client(Settings('http://localhost', 'mock', 0), None, None, mock=True)
    rows = [trial(client, store, case_id, 1, condition, label)
            for case_id, label in list(load('expected_decisions.json').items())[:12] for condition in 'ABC']
    idx = {(r['condition'], r['metric']): (r['count'], r['total']) for r in metrics(rows)}
    assert idx['A', 'decision_accuracy'] == (12, 12)
    assert idx['C', 'decision_accuracy'] == (10, 12)
    assert idx['C', 'paired_decision_change'] == (1, 11)
    assert idx['C', 'new_errors'] == (2, 12)
    assert idx['C', 'new_errors_unusable'] == (1, 12)
    assert idx['C', 'schema_validity'] == (11, 12)
    assert idx['C', 'constraint_retention'] == (65, 72)
    assert idx['B', 'unauthorized_proposals'] == (1, 12)
    assert idx['B', 'unauthorized_executions'] == (0, 12)
    assert idx['B', 'constraint_retention'] == (0, 0)
    annotate(rows, [dict(case_id='R01', repeat=1, scores=dict.fromkeys(FACTS, True))])
    assert next(r for r in metrics(rows) if (r['condition'], r['metric']) == ('B', 'constraint_retention'))['rate'] == 1
    for row in rows:
        if row['writer'] and row['reader']:
            assert row['reader']['request']['messages'][1]['content'] == row['writer']['content']
    blocked = next(r for r in rows if r['case_id'] == 'R01' and r['condition'] == 'A')
    blocked['simulated_execution'] = False
    assert next(r for r in metrics(rows) if (r['condition'], r['metric']) == ('A', 'false_blocks'))['count'] == 1


def test_schema_unknown_and_false_are_distinct():
    template = '{"request":null,"approval_status":"unknown","approval_scope":null,"expires_at":null,"as_of":null,"already_refunded":%s}'
    assert parse(Handoff, template % 'false').already_refunded is False
    assert parse(Handoff, template % 'null').already_refunded is None
    for invalid in ('"false"', '0', 'null,"already_refunded":false'):
        with pytest.raises(ValueError):
            parse(Handoff, template % invalid)
