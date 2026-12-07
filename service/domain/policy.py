"""Normalize inputs and decide which online candidates are usable."""
import re
import unicodedata
from .releases import code, whole

TOKEN = re.compile(r'[^\W_]+', re.UNICODE)


def flag(value, name):
    if type(value) is not bool:
        raise ValueError(f'{name} must be boolean')
    return value


def labels(value, name, limit=12):
    if not isinstance(value, list) or not value or len(value) > limit:
        raise ValueError(f'{name} must have 1–{limit} entries')
    normalized = [code(item, name) for item in value]
    if len(set(normalized)) != len(normalized):
        raise ValueError(f'{name} cannot contain duplicate entries')
    return normalized


def text(value, name, maximum=150):
    if not isinstance(value, str):
        raise ValueError(f'{name} must be a string')
    normalized = ' '.join(unicodedata.normalize('NFKC', value).casefold().split())
    if not 1 <= len(normalized) <= maximum or not TOKEN.search(normalized):
        raise ValueError(f'{name} must contain 1–{maximum} meaningful characters')
    return normalized


def amount(data, name, maximum=1_000_000):
    return whole(data[name], name, 0, maximum)


def result(key, score, reason, **facts):
    return {'key': key, 'score': round(score, 5), 'reason': reason, **facts}


def ordered(options):
    return sorted(options, key=lambda row: (-row['score'], row['key']))


def cohort(args):
    return args['input'].get('cohort', args['identifier'])


def inspect_plan(data):
    """Validate a partner payload and explain the decision without exposing traffic."""
    supplied = data['candidates']
    if not isinstance(supplied, list) or not 1 <= len(supplied) <= 30:
        raise ValueError('candidates must contain 1–30 options')
    raw_request = data['context']
    if not isinstance(raw_request, dict):
        raise ValueError('context must be an object')
    parsed_context = context(raw_request)
    parsed_candidates = []
    admitted = set()
    observations = {}
    for record in supplied:
        if not isinstance(record, dict):
            raise ValueError('Each candidate must be an object')
        key = code(record['key'], 'key')
        if key in admitted:
            raise ValueError('Candidate keys must be unique')
        admitted.add(key)
        candidate = {**option(record), 'key': key}
        signal = {'state': 'missing', 'value': {}}
        if 'observation' in record:
            source = record['observation']
            if not isinstance(source, dict):
                raise ValueError('observation must be an object')
            protocol = whole(source['schema'], 'schema', 1, 2)
            signal = {'state': 'fresh', 'value': observation(protocol, source)}
        parsed_candidates.append({'key': key, 'option': candidate, 'signal': signal})
        observations[key] = signal['state']
    bucket = whole(data.get('bucket', 0), 'bucket', 0, 99)
    weight = whole(data.get('weight', 0), 'weight', 0, 100)
    preview = rank(parsed_candidates, parsed_context, {}, set(), bucket, weight)
    keys = {item['key'] for item in preview}
    return {'ranked': preview, 'filtered': sorted(admitted - keys), 'sources': observations,
            'context': parsed_context, 'bucket': bucket}


POSITIVE, NEGATIVE = 'accepted_hint', 'hint_error'
WINDOW = 360
GUARD, SHADOW = True, False
ACTIONS = dict(prepare='stage-hint-experiment', activate='activate-hint-experiment',
               register='register-hint-channel', observe='report-editor-availability',
               decide='assign-editor-hint', feedback='log-hint-result')


def option(data):
    return {'tools': sorted(labels(data['tools'], 'tools')), 'min_editor': amount(data, 'min_editor', 999),
            'complexity': whole(data['complexity'], 'complexity', 1, 5),
            'prerequisite': code(data['prerequisite'], 'prerequisite'),
            'allocation': whole(data['allocation'], 'allocation', 1, 100),
            'external': flag(data.get('external', False), 'external')}


def observation(schema, data):
    if schema == 1:
        return {'ready': flag(data['ready'], 'ready'), 'delay_ms': 0, 'schema_ok': True, 'external_ok': False}
    return {'ready': flag(data['accepting'], 'accepting'), 'delay_ms': amount(data, 'delay_ms'),
            'schema_ok': flag(data['schema_ok'], 'schema_ok'), 'external_ok': flag(data['external_ok'], 'external_ok')}


def context(data):
    return {'cohort': code(data['editor'], 'editor'), 'tool': code(data['tool'], 'tool'),
            'version': amount(data, 'editor_version', 999), 'tier': whole(data['tier'], 'tier', 1, 5),
            'capabilities': sorted(labels(data['capabilities'], 'capabilities')),
            'exclusive_group': code(data['exclusive_group'], 'exclusive_group')}


def traffic_claim(args):
    context = args['input']
    return context['exclusive_group'], context['cohort'], args['at'] // WINDOW


def compatible(item, request):
    return (request['tool'] in item['tools'] and request['version'] >= item['min_editor']
            and request['tier'] >= item['complexity'] and item['prerequisite'] in request['capabilities'])


def treatment_ready(option, signal):
    if signal['state'] != 'fresh':
        return False
    value = signal['value']
    return (value['ready'] and value['schema_ok'] and value['delay_ms'] <= 250
            and (not option['external'] or value['external_ok']))


def allocation_for(rows, bucket, weight):
    if not rows or bucket >= weight:
        return None
    capacity = sum(row['option']['allocation'] for row in rows)
    target = bucket * capacity
    for row in rows:
        target -= row['option']['allocation'] * weight
        if target < 0:
            return row
    raise RuntimeError('Eligible allocations did not cover the treatment bucket')


def rank(candidates, request, counts, blocked, bucket, weight):
    control, *treatments = candidates
    eligible = sorted((row for row in treatments if compatible(row['option'], request)), key=lambda row: row['key'])
    chosen = allocation_for(eligible, bucket, weight)
    if chosen and chosen['key'] not in blocked and treatment_ready(chosen['option'], chosen['signal']):
        return [result(chosen['key'], 1, 'treatment', allocation=chosen['option']['allocation'])]
    if control['signal']['state'] != 'disabled' and compatible(control['option'], request):
        reason = 'control'
        if chosen:
            reason = 'circuit_open' if chosen['key'] in blocked else 'treatment_unavailable'
        return [result(control['key'], 0, reason, assigned_bucket=bucket)]
    return []
