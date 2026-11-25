"""M5.1 numeric evaluation; synthetic fixtures are not personal experiments.

The single-run CLI also saves plots. All rates retain counts; aggregation pools sufficient
statistics instead of averaging per-video rates. Paths are repository-relative
unless absolute. The CLI refuses diagnostic/incomplete runs.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import shutil
import tempfile

from main import load_config, variant_config
from prepare_data import LOG_FIELDS, MANIFEST_FIELDS, read_csv
from result_io import EVENT_FIELDS, PREDICTION_FIELDS
from tracking import validate_roi
from video_io import VideoIOError, VideoSource, resize_frame, verify_video

ROOT = Path(__file__).resolve().parent
LABEL_FIELDS = ['clean_id', 'start_frame', 'end_frame', 'label']
BOX_FIELDS = ['clean_id', 'frame_idx', 'x', 'y', 'w', 'h', 'visible']
ACTIONS = {'kcf': ['LEFT', 'RIGHT', 'STILL'], 'csrt': ['APPROACH', 'AWAY', 'STILL']}
COUNT_FIELDS = set(('total_frames warmup_frames unscorable_frames unscorable_after_warmup '
                    'scored_frames api_failures api_observations invalid_bboxes processing_count '
                    'processing_ms_sum visible_boxes invisible_boxes iou_sum iou_ge_05').split())


def number(value, name):
    if isinstance(value, bool) or value is None or value == '':
        raise ValueError(f'{name}: finite number required')
    try:
        result = float(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f'{name}: finite number required') from exc
    if not math.isfinite(result):
        raise ValueError(f'{name}: finite number required')
    return result


def integer(value, name):
    result = number(value, name)
    if result < 0 or not result.is_integer():
        raise ValueError(f'{name}: nonnegative integer required')
    return int(result)


def optional(value, name):
    return None if value is None or value == '' else number(value, name)


def ratio(numerator, denominator):
    return dict(numerator=numerator, denominator=denominator,
                value=numerator / denominator if denominator else None)


def read_json(path):
    def invalid(value):
        raise ValueError(f'Non-finite JSON constant: {value}')
    with Path(path).open(encoding='utf-8') as stream:
        return json.load(stream, parse_constant=invalid)


def write_json(path, payload):
    # Refuse overwrites; serialize before opening so a serialization error is harmless.
    text = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)
    with Path(path).open('x', encoding='utf-8') as stream:
        stream.write(text + '\n')


def predictions(rows, task, fps):
    """Normalize and validate every row, including rows excluded from scoring."""
    fps = number(fps, 'fps')
    if task not in ACTIONS or fps <= 0 or not rows:
        raise ValueError('Known task, positive FPS and nonempty predictions required')
    result = []
    for index, raw in enumerate(rows):
        if set(raw) != set(PREDICTION_FIELDS):
            raise ValueError('Prediction fields must match schema')
        row = dict(raw)
        row['frame_idx'] = integer(raw['frame_idx'], 'frame_idx')
        if row['frame_idx'] != index:
            raise ValueError('Prediction indices must be continuous from zero (no gaps/duplicates)')
        row['timestamp_s'] = number(raw['timestamp_s'], 'timestamp_s')
        if not math.isclose(row['timestamp_s'], index / fps, rel_tol=0, abs_tol=1e-7):
            raise ValueError('Timestamp does not match frame_idx/source_fps')
        for key in ('tracker_ok', 'bbox_valid', 'x', 'y', 'w', 'h', 'feature',
                    'control_value', 'processing_ms'):
            row[key] = optional(raw[key], key)
        if row['bbox_valid'] not in (0, 1) or row['tracker_ok'] not in (None, 0, 1):
            raise ValueError('Invalid tracker/bbox flags')
        if row['state'] not in ACTIONS[task] + ['UNKNOWN', 'LOST']:
            raise ValueError('Invalid prediction state')
        if index == 0:
            if (row['tracker_ok'] is not None or row['bbox_valid'] != 1
                    or row['state'] != 'UNKNOWN' or row['processing_ms'] is not None):
                raise ValueError('Invalid initialization row')
        elif row['tracker_ok'] is None or row['processing_ms'] is None or row['processing_ms'] < 0:
            raise ValueError('Missing tracker flag or invalid processing time')
        lost = row['tracker_ok'] == 0 or row['bbox_valid'] == 0
        box = [row[k] for k in ('x', 'y', 'w', 'h')]
        if lost:
            if row['state'] != 'LOST' or any(v is not None for v in box):
                raise ValueError('Failed observation must be LOST with empty bbox')
        elif row['state'] == 'LOST' or any(v is None for v in box) or min(box[2:]) <= 0:
            raise ValueError('Valid observation requires a positive bbox')
        if (row['state'] in ('UNKNOWN', 'LOST')) != (row['feature'] is None):
            raise ValueError('Feature must be empty exactly for UNKNOWN/LOST')
        result.append(row)
    return result


def expand_labels(rows, clean_id, task, count):
    truth = []
    ordered = sorted(rows, key=lambda row: integer(row['start_frame'], 'start_frame'))
    for row in ordered:
        start = integer(row['start_frame'], 'start_frame')
        end = integer(row['end_frame'], 'end_frame')
        if (row['clean_id'] != clean_id or start != len(truth) or end <= start
                or end > count or row['label'] not in ACTIONS[task] + ['UNSCORABLE']):
            raise ValueError('Labels must match clean_id/task and cover frames without gaps/overlaps')
        truth.extend([row['label']] * (end - start))
    if len(truth) != count:
        raise ValueError('Labels must cover the entire video')
    return truth


def iou(first, second):
    """Intersection over union of two (x,y,w,h) boxes; no pixel +1 convention."""
    for box in (first, second):
        if len(box) != 4 or any(not math.isfinite(v) for v in box) or min(box[2:]) <= 0:
            raise ValueError('IoU requires finite positive boxes')
    ax, ay, aw, ah = first
    bx, by, bw, bh = second
    intersection = max(0, min(ax + aw, bx + bw) - max(ax, bx)) * max(
        0, min(ay + ah, by + bh) - max(ay, by))
    return intersection / (aw * ah + bw * bh - intersection)


def metrics_from_counts(task, counts, matrix):
    """Shared derivation for single videos and pooled groups."""
    recalls = {label: ratio(matrix[i][i], sum(matrix[i]))
               for i, label in enumerate(ACTIONS[task])}
    present = [r['value'] for r in recalls.values() if r['denominator']]
    measured = counts['processing_count']
    total_ms = counts['processing_ms_sum']
    return dict(
        accuracy=ratio(sum(matrix[i][i] for i in range(3)), counts['scored_frames']),
        recall=recalls, macro_recall=ratio(sum(present), len(present)),
        api_failure_rate=ratio(counts['api_failures'], counts['api_observations']),
        invalid_bbox_rate=ratio(counts['invalid_bboxes'], counts['total_frames']),
        unscorable_rate=ratio(counts['unscorable_frames'], counts['total_frames']),
        mean_iou=ratio(counts['iou_sum'], counts['visible_boxes']),
        iou_ge_05_rate=ratio(counts['iou_ge_05'], counts['visible_boxes']),
        mean_processing_ms=ratio(total_ms, measured),
        algorithm_fps=ratio(1000 * measured, total_ms),
    )


def calculate_metrics(rows, labels, *, task, clean_id, fps, warmup_s, bbox_gt=()):
    """Pure software calculation, also used for explicitly synthetic fixtures.

    API/bbox rates cover all rows; timing excludes initialization. IoU covers all
    visible spot checks, independently of action warmup/UNSCORABLE exclusions.
    """
    rows = predictions(rows, task, fps)
    warmup_s = number(warmup_s, 'eval_warmup_s')
    if warmup_s < 0:
        raise ValueError('Warmup must be nonnegative')
    truth = expand_labels(labels, clean_id, task, len(rows))
    pred_labels = ACTIONS[task] + ['UNKNOWN', 'LOST']
    matrix = [[0] * 5 for _ in range(3)]
    counts = dict(total_frames=len(rows), warmup_frames=0, unscorable_frames=0,
                  unscorable_after_warmup=0, scored_frames=0, api_failures=0,
                  api_observations=0, invalid_bboxes=0, processing_count=0,
                  processing_ms_sum=0.0, visible_boxes=0, invisible_boxes=0,
                  iou_sum=0.0, iou_ge_05=0)
    for row, label in zip(rows, truth):
        warm = row['timestamp_s'] < warmup_s
        unscorable = label == 'UNSCORABLE'
        counts['warmup_frames'] += int(warm)
        counts['unscorable_frames'] += int(unscorable)
        counts['unscorable_after_warmup'] += int(unscorable and not warm)
        if not warm and not unscorable:
            counts['scored_frames'] += 1
            matrix[ACTIONS[task].index(label)][pred_labels.index(row['state'])] += 1
        counts['api_observations'] += int(row['tracker_ok'] is not None)
        counts['api_failures'] += int(row['tracker_ok'] == 0)
        counts['invalid_bboxes'] += int(row['bbox_valid'] == 0)
        if row['processing_ms'] is not None:
            counts['processing_count'] += 1
            counts['processing_ms_sum'] += row['processing_ms']
    seen = set()
    for box in bbox_gt:
        index = integer(box['frame_idx'], 'bbox frame_idx')
        visible = integer(box['visible'], 'visible')
        if box['clean_id'] != clean_id or index >= len(rows) or index in seen or visible not in (0, 1):
            raise ValueError('Invalid, duplicate or mismatched bbox ground truth')
        seen.add(index)
        coords = [optional(box[k], k) for k in ('x', 'y', 'w', 'h')]
        if not visible:
            if any(v is not None for v in coords):
                raise ValueError('Invisible ground truth must leave coordinates empty')
            counts['invisible_boxes'] += 1
            continue
        if any(v is None for v in coords) or min(coords[2:]) <= 0:
            raise ValueError('Visible ground truth requires a positive bbox')
        row = rows[index]
        value = 0.0 if row['state'] == 'LOST' else iou(coords, [row[k] for k in ('x', 'y', 'w', 'h')])
        counts['visible_boxes'] += 1
        counts['iou_sum'] += value
        counts['iou_ge_05'] += int(value >= .5)
    return dict(counts=counts, confusion=dict(true_labels=ACTIONS[task], pred_labels=pred_labels,
                                            matrix=matrix),
                metrics=metrics_from_counts(task, counts, matrix))


def resolve_input(path, root):
    path = Path(path)
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def provenance(run, root):
    """Missing association is explicit null; contradictory association is an error."""
    personal = root / 'data' / run['student']
    log, manifest = personal / 'cleaning_log.csv', personal / 'manifest.csv'
    missing = dict(raw_id=None, condition=None, split=None,
                   warnings=['No manifest/cleaning_log association; condition and split are unknown'])
    if not log.exists() or not manifest.exists():
        return missing
    matches = [r for r in read_csv(log, LOG_FIELDS) if r['clean_id'] == run['clean_id']]
    if not matches:
        return missing
    if len(matches) != 1:
        raise ValueError('Ambiguous clean_id in cleaning_log')
    clean = matches[0]
    if (clean['status'] != 'completed' or clean['operator'] != run['student']
            or resolve_input(clean['output_path'], root) != resolve_input(run['input_path'], root)):
        raise ValueError('Cleaning log does not match completed input/owner')
    sources = [r for r in read_csv(manifest, MANIFEST_FIELDS) if r['raw_id'] == clean['raw_id']]
    if not sources:
        return missing
    if len(sources) != 1 or sources[0]['owner'] != run['student']:
        raise ValueError('Ambiguous raw_id or wrong owner in manifest')
    raw = sources[0]
    if raw['condition'] not in ('simple', 'clutter', 'challenge') or raw['split'] not in ('tune', 'test'):
        raise ValueError('Invalid manifest condition/split')
    return dict(raw_id=raw['raw_id'], condition=raw['condition'], split=raw['split'], warnings=[])


def evaluate_run(directory, labels_path, bbox_path=None, *, root=ROOT):
    """Validate actual files before returning a summary; caller chooses persistence."""
    directory, root = Path(directory).resolve(), Path(root).resolve()
    run = read_json(directory / 'run.json')
    if not isinstance(run, dict):
        raise ValueError('run.json must be an object')
    if (run.get('schema_version') != 1 or run.get('status') != 'completed'
            or run.get('stop_reason') != 'eof' or not run.get('input_path')
            or run.get('camera_index') is not None):
        raise ValueError('Formal evaluation requires a completed video at natural EOF')
    if (run.get('output_profile') == 'motion_diagnostic'
            or run.get('evaluation_eligible') is False or run.get('control_available') is False):
        raise ValueError('Diagnostic runs cannot be formally evaluated')
    task, student, variant = run.get('task'), run.get('student'), run.get('variant')
    if (student, task) not in (('lilei', 'kcf'), ('xuwenjie', 'csrt')):
        raise ValueError('Formal student/task pairing mismatch')
    if variant not in ('baseline', 'improved'):
        raise ValueError('Explicit baseline/improved variant required; legacy runs are not guessed')
    config = run.get('config', {})
    if not isinstance(config, dict):
        raise ValueError('Run configuration must be an object')
    variant_config(config, variant)
    if config.get('mirror') is not False:
        raise ValueError('Only non-mirrored coordinates supported')
    if variant == 'baseline' and (config['ema_alpha'] != 1 or config['confirm_s'] != 0):
        raise ValueError('Baseline must use ema_alpha=1 and confirm_s=0')
    source_path = resolve_input(run['input_path'], root)
    if run.get('clean_id') != source_path.stem:
        raise ValueError('Input filename/clean_id mismatch')
    size = run.get('output_size')
    if not isinstance(size, list) or len(size) != 2 or any(type(v) is not int or v < 2 or v % 2 for v in size):
        raise ValueError('Invalid output size')
    if not isinstance(run.get('initial_roi'), list):
        raise ValueError('Initial ROI required')
    validate_roi(run['initial_roi'], (size[1], size[0], 3))
    fps = number(run.get('source_fps'), 'source_fps')
    rows = predictions(read_csv(directory / 'predictions.csv', list(PREDICTION_FIELDS)), task, fps)
    count = len(rows)
    if [rows[0][k] for k in ('x', 'y', 'w', 'h')] != run['initial_roi']:
        raise ValueError('Initialization bbox differs from saved ROI')
    if integer(run.get('processed_frames'), 'processed_frames') != count:
        raise ValueError('run.json/prediction frame count mismatch')
    if run.get('decoded_output_frames') is not None and run['decoded_output_frames'] != count:
        raise ValueError('Recorded decoded frame count mismatch')
    for row in rows:
        control = row['control_value']
        lower, upper = (0, 1) if task == 'kcf' else (20, 90)
        if control is None or not lower <= control <= upper:
            raise ValueError('Formal evaluation requires actual bounded control values')
    for event in read_csv(directory / 'events.csv', list(EVENT_FIELDS)):
        if event['event'] in ('reset', 'reset_cancelled'):
            raise ValueError('Formal evaluation forbids reset and reset_cancelled events')
        # A quit event cannot belong to a natural-EOF formal run either.
        raise ValueError('Natural-EOF formal runs must have no interactive events')
    source = VideoSource(video=source_path, fps=fps)
    try:
        if not math.isclose(source.fps, fps, rel_tol=0, abs_tol=1e-7):
            raise ValueError('Source FPS differs from run.json')
        source_count = 0
        while (item := source.read()) is not None:
            frame = resize_frame(item[2], config.get('resize_width'))
            if [frame.shape[1], frame.shape[0]] != size:
                raise ValueError('Source resized coordinates differ from output size')
            source_count += 1
        if source_count != count:
            raise ValueError('Source video/prediction frame count mismatch')
    finally:
        source.release()
    if (config.get('video_codec'), config.get('video_extension')) not in (('mp4v', '.mp4'), ('MJPG', '.avi')):
        raise ValueError('Invalid annotated codec/extension')
    if number(run.get('write_fps'), 'write_fps') != fps:
        raise ValueError('Video output FPS must equal source FPS')
    verify_video(directory / ('annotated' + config['video_extension']), count, tuple(size), fps)
    labels = read_csv(labels_path, LABEL_FIELDS)
    boxes = read_csv(bbox_path, BOX_FIELDS) if bbox_path else []
    result = calculate_metrics(rows, labels, task=task, clean_id=run['clean_id'], fps=fps,
                               warmup_s=config['eval_warmup_s'], bbox_gt=boxes)
    return dict(schema_version=1, evaluation_kind='validated_run', student=student, task=task,
                variant=variant, clean_id=run['clean_id'], run_path=str(directory),
                labels_path=str(Path(labels_path).resolve()),
                bbox_gt_path=str(Path(bbox_path).resolve()) if bbox_path else None,
                config=config, initial_roi=run['initial_roi'], source_fps=fps,
                purpose=run.get('purpose'),
                **provenance(run, root), **result)


def aggregate(directory):
    """Read summaries from immediate run subdirectories; reject missing summaries.

    Separates student/task/variant, then condition AND split so tuning data cannot
    silently enter a test-only scene total. Unknown associations remain null.
    """
    directory = Path(directory)
    runs = sorted(p for p in directory.iterdir() if p.is_dir() and (
        (p / 'run.json').exists() or (p / 'summary.json').exists()))
    if not runs:
        raise ValueError('No run directories found in batch')
    groups, videos, seen = {}, [], set()
    for path in runs:
        summary = read_json(path / 'summary.json')
        task = summary.get('task')
        key = (summary.get('student'), task, summary.get('variant'))
        if (summary.get('schema_version') != 1 or summary.get('evaluation_kind') != 'validated_run'
                or key[:2] not in (('lilei', 'kcf'), ('xuwenjie', 'csrt'))
                or key[2] not in ('baseline', 'improved')):
            raise ValueError(f'Unsupported summary: {path}')
        identity = (*key, summary['clean_id'])
        if identity in seen:
            raise ValueError('Duplicate video for the same student/task/variant')
        seen.add(identity)
        matrix, counts = summary['confusion']['matrix'], summary['counts']
        if set(counts) != COUNT_FIELDS:
            raise ValueError('Unexpected summary count fields')
        if (summary.get('condition') not in (None, 'simple', 'clutter', 'challenge')
                or summary.get('split') not in (None, 'tune', 'test')):
            raise ValueError('Invalid summary condition/split')
        if (summary['confusion']['true_labels'] != ACTIONS[task]
                or summary['confusion']['pred_labels'] != ACTIONS[task] + ['UNKNOWN', 'LOST']
                or len(matrix) != 3 or any(len(row) != 5 for row in matrix)):
            raise ValueError('Invalid summary confusion axes')
        for row in matrix:
            for value in row:
                integer(value, 'confusion count')
        for name, value in counts.items():
            if name in ('processing_ms_sum', 'iou_sum'):
                if number(value, name) < 0:
                    raise ValueError('Negative sum in summary')
            else:
                integer(value, name)
        if (sum(map(sum, matrix)) != counts['scored_frames']
                or counts['scored_frames'] + counts['warmup_frames'] + counts['unscorable_after_warmup'] != counts['total_frames']):
            raise ValueError('Inconsistent summary frame counts')
        if (counts['total_frames'] < 1
                or counts['api_observations'] != counts['total_frames'] - 1
                or counts['processing_count'] != counts['api_observations']
                or counts['api_failures'] > counts['api_observations']
                or counts['invalid_bboxes'] > counts['total_frames']
                or counts['unscorable_frames'] > counts['total_frames']
                or not 0 <= counts['unscorable_frames'] - counts['unscorable_after_warmup'] <= counts['warmup_frames']
                or counts['visible_boxes'] + counts['invisible_boxes'] > counts['total_frames']
                or counts['iou_sum'] > counts['visible_boxes']
                or counts['iou_ge_05'] > counts['visible_boxes']):
            raise ValueError('Inconsistent summary metric denominators')
        # Recompute all rates from counts, never average serialized rates.
        videos.append(dict(summary_path=str(path / 'summary.json'), **summary))
        for scope, condition, split in (('overall', None, None),
                                       ('scene_split', summary['condition'], summary['split'])):
            group_key = (*key, scope, condition, split)
            if group_key not in groups:
                groups[group_key] = dict(student=key[0], task=task, variant=key[2], scope=scope,
                                         condition=condition, split=split, video_count=0,
                                         unknown_provenance_videos=0,
                                         counts={name: 0 for name in counts}, matrix=[[0]*5 for _ in range(3)])
            group = groups[group_key]
            group['video_count'] += 1
            group['unknown_provenance_videos'] += int(summary['condition'] is None or summary['split'] is None)
            for name, value in counts.items():
                group['counts'][name] += value
            for i in range(3):
                for j in range(5):
                    group['matrix'][i][j] += matrix[i][j]
    for group in groups.values():
        matrix = group.pop('matrix')
        group['confusion'] = dict(true_labels=ACTIONS[group['task']],
                                  pred_labels=ACTIONS[group['task']] + ['UNKNOWN', 'LOST'], matrix=matrix)
        group['metrics'] = metrics_from_counts(group['task'], group['counts'], matrix)
    return dict(schema_version=1, videos=videos, groups=list(groups.values()),
                warnings=['Overall groups include all supplied splits; use scene_split for test-only results. '
                          'Use --audit with a frozen config for pairwise and split-leakage checks.'])


def file_hash(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def audit_dataset(root, student):
    """Check the whole personal manifest, not only videos selected for a batch."""
    personal = Path(root) / 'data' / student
    manifest = read_csv(personal / 'manifest.csv', MANIFEST_FIELDS)
    logs = read_csv(personal / 'cleaning_log.csv', LOG_FIELDS)
    raw_by_id, identities = {}, {}
    for raw in manifest:
        if (not raw['raw_id'] or raw['raw_id'] in raw_by_id or raw['owner'] != student
                or raw['split'] not in ('tune', 'test')
                or raw['condition'] not in ('simple', 'clutter', 'challenge') or not raw['path']):
            raise ValueError('Invalid/duplicate raw identity, owner, condition or split')
        path = resolve_input(raw['path'], root)
        digest = file_hash(path)  # Missing original material cannot pass the audit.
        for identity in (('path', str(path).casefold()), ('sha256', digest)):
            previous = identities.setdefault(identity, raw['split'])
            if previous != raw['split']:
                raise ValueError('Tune/test leakage: same raw path or content in both splits')
        raw_by_id[raw['raw_id']] = raw
    clean_by_id = {}
    for clean in logs:
        if clean['operator'] != student or clean['raw_id'] not in raw_by_id:
            raise ValueError('Cleaning log has unknown raw_id or wrong operator')
        if clean['operation'] == 'exclude':
            continue
        if not clean['clean_id'] or clean['clean_id'] in clean_by_id:
            raise ValueError('Missing/duplicate clean_id in cleaning log')
        if clean['status'] != 'completed' or clean['operation'] not in ('copy', 'trim_resize'):
            raise ValueError('Unresolved failed/incomplete cleaning operation')
        clean_by_id[clean['clean_id']] = clean
    expected = {cid for cid, clean in clean_by_id.items()
                if raw_by_id[clean['raw_id']]['split'] == 'test'}
    if not expected:
        raise ValueError('No completed test videos in cleaning log')
    return expected, dict(raw_count=len(manifest), test_clean_ids=sorted(expected),
                         manifest_sha256=file_hash(personal / 'manifest.csv'),
                         cleaning_log_sha256=file_hash(personal / 'cleaning_log.csv'))


def audit_batch(directory, student, frozen_config, *, root=ROOT):
    """Re-evaluate every run, compare paired scoring identities, and pool counts.

    This verifies supplied artifacts, not when a human tuned parameters. The
    frozen improved JSON must be retained separately before test experiments.
    """
    if student not in ('lilei', 'xuwenjie'):
        raise ValueError('Known student required')
    task = 'kcf' if student == 'lilei' else 'csrt'
    frozen = load_config(task, frozen_config)
    expected, dataset = audit_dataset(root, student)
    batch = aggregate(directory)
    aggregate_path = Path(directory) / 'aggregate.json'
    if aggregate_path.exists() and read_json(aggregate_path) != batch:
        raise ValueError('Stored aggregate differs from recomputed pooled counts/metrics')
    pairs = {}
    for saved in batch['videos']:
        if saved['student'] != student or saved['task'] != task or saved['split'] != 'test':
            raise ValueError('Audit batch must contain only this student/task test runs')
        path = Path(saved['summary_path']).parent.resolve()
        if not saved.get('labels_path'):
            raise ValueError('Summary must identify its annotation files')
        fresh = evaluate_run(path, saved['labels_path'], saved.get('bbox_gt_path'), root=root)
        # Includes provenance, denominators AND derived metrics; stale/tampered
        # summaries must not enter the already computed pooled totals.
        stored = {key: value for key, value in saved.items() if key != 'summary_path'}
        if fresh != stored:
            raise ValueError('Stored summary differs from re-evaluated run/annotations/provenance')
        variant, cid = fresh['variant'], fresh['clean_id']
        if fresh['config'] != variant_config(frozen, variant):
            raise ValueError('Run differs from frozen baseline/improved configuration')
        run = read_json(path / 'run.json')
        truth = expand_labels(read_csv(fresh['labels_path'], LABEL_FIELDS), cid, task,
                              fresh['counts']['total_frames'])
        rows = predictions(read_csv(path / 'predictions.csv', list(PREDICTION_FIELDS)),
                           task, fresh['source_fps'])
        scored = [r['frame_idx'] for r, label in zip(rows, truth)
                  if r['timestamp_s'] >= frozen['eval_warmup_s'] and label != 'UNSCORABLE']
        signature = dict(input_path=str(resolve_input(run['input_path'], root)),
                         initial_roi=run['initial_roi'], output_size=run['output_size'],
                         source_fps=fresh['source_fps'], truth=truth, scored_frames=scored,
                         bbox_gt=read_csv(fresh['bbox_gt_path'], BOX_FIELDS)
                         if fresh['bbox_gt_path'] else [])
        pairs.setdefault(cid, {})[variant] = (signature, path)
    if set(pairs) != expected:
        raise ValueError('Batch must cover every completed test clean_id exactly once per variant')
    reports = []
    for cid, pair in sorted(pairs.items()):
        if set(pair) != {'baseline', 'improved'}:
            raise ValueError(f'Missing baseline/improved pair: {cid}')
        base, improved = pair['baseline'][0], pair['improved'][0]
        if base != improved:
            raise ValueError(f'Pair differs in input/ROI/coordinates/truth/scoring set: {cid}')
        reports.append(dict(clean_id=cid, scored_frame_indices=base['scored_frames'],
                            total_frames=len(base['truth']), initial_roi=base['initial_roi']))
    return dict(schema_version=1, audit_kind='artifact_checks', student=student, task=task,
                automatic_checks_passed=True, frozen_config=frozen,
                frozen_config_sha256=file_hash(frozen_config), dataset=dataset,
                pair_count=len(reports), planned_test_pair_count=7,
                planned_test_count_met=len(reports) == 7, pairs=reports, groups=batch['groups'],
                limitations=['Artifact checks cannot prove parameters were tuned only on tune data '
                             'or that the frozen config predates testing; retain human tuning records.',
                             'Raw hashes detect identical files, not re-encoded/copied excerpts of '
                             'the same recording; independent collection requires human review.',
                             'Passing checks does not establish real-hand accuracy or personal acceptance.'])


def save_run_evaluation(directory, labels_path, bbox_path=None):
    """Validate and stage all three outputs before publishing without overwrites.

    summary.json is published last. On an exception, remove only files created
    by this call, leaving input artifacts and pre-existing outputs untouched.
    """
    import plots

    directory = Path(directory)
    names = ('confusion.png', 'feature_curve.png', 'summary.json')
    for name in names:
        if (directory / name).exists():
            raise ValueError(f'Refusing to overwrite: {directory / name}')
    summary = evaluate_run(directory, labels_path, bbox_path)
    rows = predictions(read_csv(directory / 'predictions.csv', list(PREDICTION_FIELDS)),
                       summary['task'], summary['source_fps'])
    matrix = summary['confusion']
    threshold_key = 'dx_threshold' if summary['task'] == 'kcf' else 'area_ratio_threshold'
    with tempfile.TemporaryDirectory(prefix='.evaluation-', dir=directory) as temporary:
        staging = Path(temporary)
        plots.save_confusion(matrix['matrix'], matrix['true_labels'], matrix['pred_labels'],
                             staging / names[0], task=summary['task'])
        plots.save_feature_curve([r['timestamp_s'] for r in rows], [r['feature'] for r in rows],
                                 summary['config'][threshold_key], staging / names[1],
                                 task=summary['task'])
        write_json(staging / names[2], summary)
        created = []
        try:
            for name in names:
                target = directory / name
                with target.open('xb') as destination:
                    created.append(target)
                    with (staging / name).open('rb') as source:
                        shutil.copyfileobj(source, destination)
        except BaseException:
            for target in reversed(created):
                target.unlink()
            raise
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description='Validate runs, save metrics and single-run plots.')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--run', type=Path)
    mode.add_argument('--aggregate', type=Path, help='Batch with immediate run subdirectories')
    mode.add_argument('--audit', type=Path, help='Recheck all paired test runs and write audit.json')
    parser.add_argument('--student', choices=('lilei', 'xuwenjie'))
    parser.add_argument('--frozen-config', type=Path, help='Retained improved JSON used for both variants')
    parser.add_argument('--labels', type=Path)
    parser.add_argument('--bbox-gt', type=Path)
    args = parser.parse_args(argv)
    if args.run and args.labels is None:
        parser.error('--run requires --labels')
    if not args.run and (args.labels or args.bbox_gt):
        parser.error('--aggregate/--audit do not accept annotation arguments')
    if args.audit and (not args.student or not args.frozen_config):
        parser.error('--audit requires --student and --frozen-config')
    if not args.audit and (args.student or args.frozen_config):
        parser.error('--student/--frozen-config require --audit')
    output = (args.run / 'summary.json' if args.run else args.aggregate / 'aggregate.json'
              if args.aggregate else args.audit / 'audit.json')
    try:
        if output.exists():
            raise ValueError(f'Refusing to overwrite: {output}')
        if args.run:
            save_run_evaluation(args.run, args.labels, args.bbox_gt)
        else:
            result = (aggregate(args.aggregate) if args.aggregate else
                      audit_batch(args.audit, args.student, args.frozen_config))
            write_json(output, result)
    except (OSError, ValueError, VideoIOError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1
    print(str(output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
