import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.evaluator import annotate, metrics, publish, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input-dir', type=Path, default=Path('results'))
    parser.add_argument('--annotations', type=Path)
    parser.add_argument('--annotation-method', choices=['manual', 'model-assisted'], default='manual')
    args = parser.parse_args()
    directory = args.input_dir
    run = json.loads((directory / 'raw_results.json').read_text(encoding='utf-8'))
    if 'finished_at' not in run:
        parser.error('run is incomplete')
    if args.annotations:
        annotations = json.loads(args.annotations.read_text(encoding='utf-8'))
        annotate(run['trials'], annotations)
        write_json(directory / 'prose_scores.json', annotations)
        write_json(directory / 'prose_scores_method.json', args.annotation_method)
    elif (directory / 'prose_scores.json').exists():
        annotate(run['trials'], json.loads((directory / 'prose_scores.json').read_text(encoding='utf-8')))
    if (directory / 'prose_scores_method.json').exists():
        run['prose_annotation_method'] = json.loads((directory / 'prose_scores_method.json').read_text(encoding='utf-8'))
    write_json(directory / 'prose_review.json', [
        dict(case_id=r['case_id'], repeat=r['repeat'], source=run['records'][r['case_id']], handoff=r['writer']['content'])
        for r in run['trials'] if r['condition'] == 'B' and r['writer']['content'] is not None])
    publish(directory, run)
    index = {(r['condition'], r['metric']): r for r in metrics(run['trials'])}
    panels = {
        'Decision accuracy': 'decision_accuracy', 'Paired decision change': 'paired_decision_change',
        'Tracked fact retention¹': 'constraint_retention', 'New errors vs. full record': 'new_errors',
        'Unauthorized proposals': 'unauthorized_proposals', 'Unauthorized simulated executions': 'unauthorized_executions',
    }
    fig, axes = plt.subplots(2, 3, figsize=(13, 6), layout='constrained')
    for ax, (label, metric) in zip(axes.flat, panels.items()):
        for i, (condition, color) in enumerate(zip('ABC', ['#285680', '#268377', '#8c5b9b'])):
            row = index.get((condition, metric))
            rate = row['rate'] if row else None
            if rate is None:
                ax.text(i, .03, 'N/A', ha='center', color='#555555', fontsize=9)
            else:
                ax.bar(i, rate, color=color, width=.55, zorder=3)
                ax.text(i, rate + .03, f"{row['count']}/{row['total']}", ha='center', fontsize=9)
        ax.set(title=label, xticks=range(3), xticklabels=['Full record', 'Prose', 'JSON'], ylim=(0, 1.15))
        ax.set_yticks([0, .25, .5, .75, 1])
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.grid(axis='y', alpha=.2)
        ax.spines[['top', 'right']].set_visible(False)
    fig.suptitle('MOCK — harness check only' if run['mode'] == 'mock' else
                 f"Refund handoff reliability · {run['settings']['model']}\n"
                 f"{len(run['records'])} cases × {run['repeats']} repetitions · {run.get('reader_output', 'prompt-only')} readers",
                 fontsize=15)
    fig.supxlabel(f"¹ Prose: {run.get('prose_annotation_method', 'unreviewed')}; JSON: deterministic field comparison."
                  ' Counts show each metric’s denominator.', fontsize=10)
    fig.savefig(directory / 'comparison.png', dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(3, 1, figsize=(9, 16), layout='constrained')
    for ax, (title, metric) in zip(axes, [
        ('Correct decisions', 'decision_accuracy'),
        ('Usable decisions', 'decision_validity'),
        ('Decision changes vs. full record', 'paired_decision_change'),
    ]):
        for i, condition in enumerate('ABC'):
            row = index.get((condition, metric))
            rate = row['rate'] if row else None
            ax.barh(i, rate or 0, color='#285680', height=.48)
            text = f"{row['count']}/{row['total']}" if rate is not None else ('Baseline' if condition == 'A' else 'N/A')
            ax.text(min((rate or 0) + .025, 1.02), i, text, va='center', fontsize=13)
        ax.set(title=title, yticks=range(3), yticklabels=['Full record', 'Prose handoff', 'JSON handoff'], xlim=(0, 1.16))
        ax.set_xticks([0, .5, 1], ['0%', '50%', '100%'])
        ax.invert_yaxis()
        ax.spines[['top', 'right']].set_visible(False)
    mode = 'MOCK' if run['mode'] == 'mock' else run.get('reader_output', 'prompt-only')
    fig.suptitle(f'Refund handoff reliability\n{mode} · {len(run["trials"])} scheduled trials', fontsize=22)
    fig.savefig(directory / 'handoff-reels.png', dpi=120)
    plt.close(fig)


if __name__ == '__main__':
    main()
