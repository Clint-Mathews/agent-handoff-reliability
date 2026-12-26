import argparse
import hashlib
import json
import os
import random
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.evaluator import write_json
from src.model_client import READER_MODES, Client, Settings, now
from src.replay import frozen_inputs, replay_reader
from src.state_store import ROOT, StateStore


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=Path('results/raw_results.json'))
    parser.add_argument('--output-dir', type=Path, default=Path('results/replay-v1'))
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--preflight-only', action='store_true')
    args = parser.parse_args()
    load_dotenv(ROOT / '.env', override=False, interpolate=False)
    key = os.getenv('OPENROUTER_API_KEY')
    if not key:
        parser.error('set OPENROUTER_API_KEY')
    raw = args.source.read_bytes()
    source = json.loads(raw)
    inputs = list(frozen_inputs(source))
    if not inputs:
        parser.error('no scheduled source trials')
    args.output_dir.mkdir(parents=True, exist_ok=False)
    path = args.output_dir / 'raw_results.json'
    run = dict(mode='live-replay', started_at=now(), settings=source['settings'], seed=args.seed,
               source=str(args.source), source_sha256=hashlib.sha256(raw).hexdigest(),
               inputs_sha256=hashlib.sha256(json.dumps([req for _, req in inputs], sort_keys=True).encode()).hexdigest(),
               scheduled_pairs=len(inputs), preflight_only=args.preflight_only, trials=[])
    store = StateStore(source['records'])
    rng = random.Random(args.seed)
    with httpx.Client() as http:
        client = Client(Settings(**source['settings']), key, http)
        run['preflight'] = trace = client.preflight()
        write_json(path, run)
        if trace['error'] or trace.get('validation_error'):
            parser.exit(1, f'Preflight failed; inspect {path}.\n')
        print('Strict-schema preflight passed.', flush=True)
        if not args.preflight_only:
            print(f'Replaying {len(inputs)} pairs with saved inputs.', flush=True)
            for row, request in inputs:
                order = list(READER_MODES)
                rng.shuffle(order)
                for mode in order:
                    run['trials'].append(replay_reader(client, row, request, mode, store,
                                                       source['labels'][row['case_id']]))
                    write_json(path, run)
    run['finished_at'] = now()
    write_json(path, run)
    if not args.preflight_only:
        from src.replay_report import publish
        publish(args.output_dir, run)
    print(path)


if __name__ == '__main__':
    main()
