"""A small, replaceable status snapshot for the future workflow worker."""
import json


def pending(run_id):
    return {
        'run_id': run_id, 'stage': 'awaiting_workflow',
        'agents': {name: {'state': 'pending', 'tools': []}
                   for name in ('stress', 'anomaly', 'policy', 'cam')},
        'metrics': {key: None for key in ('tokens', 'latency_s', 'cost_usd', 'llm_calls', 'tool_calls')},
        'ragas': {key: None for key in ('faithfulness', 'answer_relevancy', 'context_precision', 'context_recall')},
        'trace_url': None,
    }


def snapshot(root):
    return json.loads((root / 'dashboard.json').read_text(encoding='utf-8'))
