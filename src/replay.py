from copy import deepcopy

from src.agents import score_reader
from src.model_client import OPENROUTER


def frozen_inputs(source):
    if source['mode'] != 'live' or not source.get('finished_at'):
        raise ValueError('replay requires a completed original live run')
    settings = source['settings']
    if settings['endpoint'] != OPENROUTER or not settings['provider']:
        raise ValueError('replay requires a pinned OpenRouter provider')
    seen = set()
    for row in source['trials']:
        identity = (row['case_id'], row['repeat'], row['condition'])
        if identity in seen:
            raise ValueError(f'duplicate trial: {identity}')
        seen.add(identity)
        trace = row['reader']
        request = deepcopy(trace['request']) if trace else None
        if request is not None:
            routing = request['provider']
            if (routing.get('allow_fallbacks') is not False or routing.get('require_parameters') is not True
                    or routing.get('only') != [settings['provider']] or 'response_format' in request
                    or any(request[k] != settings[k] for k in ('model', 'temperature'))):
                raise ValueError(f'not an original pinned prompt-only input: {identity}')
        yield row, request


def replay_reader(client, row, request, mode, store, label):
    result = {k: row[k] for k in ('case_id', 'repeat', 'condition', 'expected', 'retention', 'schema_valid')}
    result.update(reader_output=mode, writer=None, reader=None, action=None, target=None,
                  simulated_execution=False, reference_authorized=False, gate_reason='no_execution_proposal')
    if request is None:
        result['skip_reason'] = 'original_reader_input_unavailable'
        return result
    return score_reader(result, client.send(request, reader_output=mode), store, row['case_id'], label)
