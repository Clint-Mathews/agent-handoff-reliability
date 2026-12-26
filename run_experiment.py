import argparse
import os
import random
from dataclasses import asdict
from pathlib import Path

import httpx
from dotenv import load_dotenv

from src.agents import trial
from src.evaluator import publish, write_json
from src.model_client import OPENROUTER, Client, Settings, now
from src.state_store import ROOT, StateStore, load


def main():
    load_dotenv(ROOT / '.env', override=False, interpolate=False)
    parser = argparse.ArgumentParser(description='Run a paired simulated refund benchmark.')
    parser.add_argument('--endpoint', default=os.getenv('MODEL_ENDPOINT', OPENROUTER))
    parser.add_argument('--model', default=os.getenv('MODEL_NAME', 'openai/gpt-4.1-mini'))
    parser.add_argument('--provider', default=os.getenv('OPENROUTER_PROVIDER'))
    parser.add_argument('--temperature', type=float, default=0)
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--mock', action='store_true')
    args = parser.parse_args()
    if args.repeats < 1 or not 0 <= args.temperature <= 2:
        parser.error('repeats must be positive and temperature must be between 0 and 2')
    url = httpx.URL(args.endpoint.rstrip('/'))
    if url.scheme not in ('http', 'https') or not url.host or url.userinfo or url.query or url.fragment:
        parser.error('endpoint must be an HTTP(S) API base URL without credentials, query or fragment')
    endpoint = str(url)
    key = None if args.mock else os.getenv('OPENROUTER_API_KEY' if endpoint == OPENROUTER else 'MODEL_API_KEY')
    if endpoint == OPENROUTER and not (args.mock or key):
        parser.error('set OPENROUTER_API_KEY in the project .env or shell for live runs, or use --mock')
    settings = Settings(endpoint, args.model, args.temperature,
                        (args.provider or 'openai') if endpoint == OPENROUTER and not args.mock else None)
    records, labels = load('refund_cases.json'), load('expected_decisions.json')
    if len(records) != 12 or records.keys() != labels.keys():
        raise ValueError('expected 12 records with matching labels')
    store = StateStore(records)
    directory = args.output_dir or Path('results/mock' if args.mock else 'results')
    directory.mkdir(parents=True, exist_ok=True)
    raw_path = directory / 'raw_results.json'
    if raw_path.exists():
        parser.error('output directory already contains a run; choose a new --output-dir')
    run = dict(mode='mock' if args.mock else 'live', started_at=now(), settings=asdict(settings),
               seed=args.seed, repeats=args.repeats, records=records, labels=labels, trials=[])
    rng = random.Random(args.seed)
    with httpx.Client() as http:
        client = Client(settings, key, http, args.mock)
        for repeat in range(1, args.repeats + 1):
            for case_id in sorted(records):
                order = list('ABC')
                rng.shuffle(order)
                for condition in order:
                    run['trials'].append(trial(client, store, case_id, repeat, condition, labels[case_id]))
                write_json(raw_path, run)
    run['finished_at'] = now()
    write_json(raw_path, run)
    publish(directory, run)
    count = sum(r['reader'] is not None for r in run['trials'])
    print(f"{run['mode'].upper()}: {len(run['trials'])} scheduled decision trials, {count} attempted readers. See {directory / 'report.md'}")
    if not args.mock and not any(r['action'] for r in run['trials']):
        parser.exit(1, 'No usable live decisions; inspect raw_results.json for errors.\n')


if __name__ == '__main__':
    main()
