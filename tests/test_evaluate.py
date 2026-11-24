"""Synthetic numerical/file fixtures only, never human annotations or experiments."""

from contextlib import redirect_stderr
from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np
import plots

import evaluate
import main
from prepare_data import LOG_FIELDS, MANIFEST_FIELDS
from result_io import EVENT_FIELDS, PREDICTION_FIELDS, ResultWriter, make_run_metadata
from video_io import VideoIOError, open_writer


def row(index, state='STILL', **changes):
    lost = state == 'LOST'
    result = dict(frame_idx=index, timestamp_s=index / 10, tracker_ok=None if index == 0 else int(not lost),
                  bbox_valid=int(not lost), x=None if lost else 4, y=None if lost else 4,
                  w=None if lost else 20, h=None if lost else 20,
                  feature=None if state in ('UNKNOWN', 'LOST') else 0.0,
                  state=state, control_value=.5, processing_ms=None if index == 0 else 10.0)
    result.update(changes)
    return result


def labels_for(values, clean_id='synthetic'):
    return [dict(clean_id=clean_id, start_frame=i, end_frame=i+1, label=v) for i, v in enumerate(values)]


def write_csv(path, fields, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class EvaluateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='httsic synthetic evaluation ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.rows = [row(0, 'UNKNOWN'), row(1, 'LEFT'), row(2, 'RIGHT'), row(3, 'LOST'), row(4)]
        self.labels = labels_for(['STILL', 'LEFT', 'LEFT', 'LEFT', 'UNSCORABLE'])

    def calculate(self, **changes):
        args = dict(task='kcf', clean_id='synthetic', fps=10, warmup_s=.1)
        args.update(changes)
        return evaluate.calculate_metrics(self.rows, self.labels, **args)

    def fixture(self, name='run', task='kcf', variant='improved'):
        source = self.root / 'synthetic.avi'
        frame = np.zeros((48, 64, 3), dtype=np.uint8)
        writer = open_writer(source, 'MJPG', 10, (64, 48))
        try:
            for _ in self.rows:
                writer.write(frame)
        finally:
            writer.release()
        config = main.load_config(task, variant=variant)
        config.update(resize_width=64, video_codec='MJPG', video_extension='.avi')
        metadata = make_run_metadata(student='lilei' if task == 'kcf' else 'xuwenjie',
                                     task=task, config=config, video=source)
        metadata.update(variant=variant, source_fps=10, initial_roi=[4, 4, 20, 20],
                        purpose='synthetic_evaluator_contract_test')
        run_dir = self.root / name
        with ResultWriter(run_dir, metadata) as result:
            result.open_video((64, 48), 10)
            for original in self.rows:
                item = dict(original)
                if task == 'csrt':
                    item['state'] = {'LEFT': 'APPROACH', 'RIGHT': 'AWAY'}.get(item['state'], item['state'])
                    item['control_value'] = 45
                result.write_frame(item, frame)
            result.finish('completed', 'eof')
        labels = deepcopy(self.labels)
        if task == 'csrt':
            for item in labels:
                item['label'] = {'LEFT': 'APPROACH'}.get(item['label'], item['label'])
        label_path = self.root / f'{name}_labels.csv'
        write_csv(label_path, evaluate.LABEL_FIELDS, labels)
        return run_dir, label_path

    def test_cli_plots_match_validated_counts_features_and_task_thresholds(self):
        self.rows.extend([row(5, 'LEFT'), row(6, 'RIGHT'), row(7, 'LOST')])
        self.labels.extend(labels_for(['LEFT'] * 3)[i] | {'start_frame': i + 5,
                           'end_frame': i + 6} for i in range(3))
        for task in ('kcf', 'csrt'):
            with self.subTest(task=task):
                directory, labels = self.fixture(task, task)
                expected = evaluate.evaluate_run(directory, labels)
                self.assertEqual(expected['confusion']['matrix'][0], [1, 1, 0, 0, 1])
                with patch('plots.save_confusion', wraps=plots.save_confusion) as confusion, \
                        patch('plots.save_feature_curve', wraps=plots.save_feature_curve) as curve:
                    self.assertEqual(evaluate.main(['--run', str(directory), '--labels', str(labels)]), 0)
                self.assertEqual(evaluate.read_json(directory / 'summary.json'), expected)
                self.assertEqual(confusion.call_args.args[:3], (
                    expected['confusion']['matrix'], expected['confusion']['true_labels'],
                    expected['confusion']['pred_labels']))
                self.assertEqual(curve.call_args.args[0], [r['timestamp_s'] for r in self.rows])
                self.assertEqual(curve.call_args.args[1], [r['feature'] for r in self.rows])
                key = 'dx_threshold' if task == 'kcf' else 'area_ratio_threshold'
                self.assertEqual(curve.call_args.args[2], expected['config'][key])
                self.assertEqual(curve.call_args.kwargs['task'], task)
                for name in ('confusion.png', 'feature_curve.png'):
                    image = cv2.imread(str(directory / name))
                    self.assertIsNotNone(image)
                    self.assertGreater(image.shape[0], 100)

    def test_plot_failure_leaves_no_partial_evaluation_and_can_retry(self):
        directory, labels = self.fixture()
        before = {p.name: p.read_bytes() for p in directory.iterdir()}
        with patch('plots.save_feature_curve', side_effect=OSError('plot write failed')), \
                redirect_stderr(io.StringIO()):
            self.assertEqual(evaluate.main(['--run', str(directory), '--labels', str(labels)]), 1)
        self.assertEqual({p.name: p.read_bytes() for p in directory.iterdir()}, before)
        self.assertEqual(evaluate.main(['--run', str(directory), '--labels', str(labels)]), 0)

    def test_existing_plot_is_preserved_without_creating_summary(self):
        for name in ('confusion.png', 'feature_curve.png'):
            with self.subTest(name=name):
                directory, labels = self.fixture(name)
                (directory / name).write_bytes(b'existing plot')
                before = {p.name: p.read_bytes() for p in directory.iterdir()}
                with redirect_stderr(io.StringIO()):
                    self.assertEqual(evaluate.main(['--run', str(directory), '--labels', str(labels)]), 1)
                self.assertEqual({p.name: p.read_bytes() for p in directory.iterdir()}, before)

    def test_hand_calculated_denominators_failure_columns_and_fps(self):
        result = self.calculate()
        self.assertEqual(result['metrics']['accuracy'], evaluate.ratio(1, 3))
        self.assertEqual(result['metrics']['api_failure_rate'], evaluate.ratio(1, 4))
        self.assertEqual(result['metrics']['invalid_bbox_rate'], evaluate.ratio(1, 5))
        self.assertEqual(result['metrics']['unscorable_rate'], evaluate.ratio(1, 5))
        self.assertEqual(result['metrics']['algorithm_fps']['value'], 100)
        self.assertEqual(result['metrics']['macro_recall'], evaluate.ratio(1/3, 1))
        self.assertIsNone(result['metrics']['recall']['RIGHT']['value'])
        self.assertEqual(result['confusion']['matrix'][0], [1, 1, 0, 0, 1])
        self.assertEqual(result['counts']['warmup_frames'], 1)

    def test_post_warmup_unknown_is_error_and_exclusion_overlap_counted_once(self):
        self.rows[2] = row(2, 'UNKNOWN')
        self.labels[0]['label'] = 'UNSCORABLE'
        result = self.calculate()
        self.assertEqual(result['metrics']['accuracy'], evaluate.ratio(1, 3))
        self.assertEqual(result['confusion']['matrix'][0][3:], [1, 1])
        self.assertEqual(result['counts']['unscorable_frames'], 2)
        self.assertEqual(result['counts']['unscorable_after_warmup'], 1)
        empty = self.calculate(warmup_s=1)
        self.assertIsNone(empty['metrics']['accuracy']['value'])
        self.assertIsNone(empty['metrics']['macro_recall']['value'])
        for item in self.rows[1:]:
            item['processing_ms'] = 0
        self.assertIsNone(self.calculate()['metrics']['algorithm_fps']['value'])
        json.dumps(empty, allow_nan=False)

    def test_iou_exact_disjoint_failure_and_invisible(self):
        self.assertEqual(evaluate.iou((0, 0, 10, 10), (0, 0, 10, 10)), 1)
        self.assertEqual(evaluate.iou((0, 0, 10, 10), (10, 0, 10, 10)), 0)
        self.assertAlmostEqual(evaluate.iou((0, 0, 10, 10), (5, 0, 10, 10)), 1/3)
        boxes = [dict(clean_id='synthetic', frame_idx=i, x=4, y=4, w=20, h=20, visible=1)
                 for i in (1, 2, 3)]
        boxes[1]['x'] = 100
        boxes.append(dict(clean_id='synthetic', frame_idx=4, x='', y='', w='', h='', visible=0))
        result = self.calculate(bbox_gt=boxes)
        self.assertEqual(result['metrics']['mean_iou'], evaluate.ratio(1, 3))
        self.assertEqual(result['metrics']['iou_ge_05_rate'], evaluate.ratio(1, 3))
        self.assertEqual(result['counts']['invisible_boxes'], 1)
        with self.assertRaises(ValueError):
            self.calculate(bbox_gt=boxes + [boxes[0]])
        boxes[-1]['x'] = 0
        with self.assertRaises(ValueError):
            self.calculate(bbox_gt=boxes)

    def test_missing_duplicate_and_nonfinite_predictions_rejected(self):
        cases = [self.rows[:2] + self.rows[3:], self.rows[:2] + self.rows[1:],
                 [dict(r, timestamp_s=99) if r['frame_idx'] == 2 else r for r in self.rows],
                 [dict(r, processing_ms=float('nan')) if r['frame_idx'] == 2 else r for r in self.rows],
                 [dict(r, tracker_ok=None) if r['frame_idx'] == 2 else r for r in self.rows]]
        for rows in cases:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                evaluate.calculate_metrics(rows, self.labels, task='kcf', clean_id='synthetic', fps=10, warmup_s=.1)

    def test_label_gaps_overlaps_wrong_id_task_and_incomplete_coverage_rejected(self):
        for changes in ({'start_frame': 2}, {'start_frame': 0}, {'clean_id': 'other'},
                        {'label': 'APPROACH'}, {'end_frame': 9}):
            labels = deepcopy(self.labels)
            labels[1].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                evaluate.expand_labels(labels, 'synthetic', 'kcf', 5)
        with self.assertRaises(ValueError):
            evaluate.expand_labels(self.labels[:-1], 'synthetic', 'kcf', 5)

    def test_actual_video_validation_for_both_tasks(self):
        for task in ('kcf', 'csrt'):
            directory, labels = self.fixture(task, task)
            summary = evaluate.evaluate_run(directory, labels, root=self.root)
            self.assertEqual(summary['counts']['total_frames'], 5)
            self.assertIsNone(summary['condition'])
            self.assertIsNone(summary['split'])
            self.assertTrue(summary['warnings'])
            self.assertEqual(len(summary['confusion']['matrix'][0]), 5)

    def test_incomplete_diagnostic_wrong_owner_and_variant_rejected(self):
        directory, labels = self.fixture()
        path = directory / 'run.json'
        original = evaluate.read_json(path)
        for changes in ({'status': 'interrupted'}, {'stop_reason': 'quit'},
                        {'output_profile': 'motion_diagnostic'}, {'evaluation_eligible': False},
                        {'control_available': False}, {'student': 'xuwenjie'}, {'variant': None},
                        {'variant': 'baseline'}, {'clean_id': 'other'}, {'processed_frames': 4}):
            path.write_text(json.dumps(dict(original, **changes)), encoding='utf-8')
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                evaluate.evaluate_run(directory, labels, root=self.root)
        path.write_text(json.dumps(original), encoding='utf-8')
        rows = deepcopy(self.rows)
        rows[1]['control_value'] = None
        write_csv(directory / 'predictions.csv', PREDICTION_FIELDS, rows)
        with self.assertRaises(ValueError):
            evaluate.evaluate_run(directory, labels, root=self.root)

    def test_reset_and_cancelled_reset_rejected(self):
        directory, labels = self.fixture()
        for event in ('reset', 'reset_cancelled', 'quit'):
            write_csv(directory / 'events.csv', EVENT_FIELDS,
                      [dict(frame_idx=1, timestamp_s=.1, event=event)])
            with self.subTest(event=event), self.assertRaises(ValueError):
                evaluate.evaluate_run(directory, labels, root=self.root)

    def test_actual_output_and_source_count_mismatch_rejected(self):
        directory, labels = self.fixture()
        frame = np.zeros((48, 64, 3), dtype=np.uint8)
        for path in (directory / 'annotated.avi', self.root / 'synthetic.avi'):
            # Source count is checked before annotated count in the second case.
            writer = open_writer(path, 'MJPG', 10, (64, 48))
            writer.write(frame)
            writer.release()
            with self.subTest(path=path), self.assertRaises((ValueError, VideoIOError)):
                evaluate.evaluate_run(directory, labels, root=self.root)

    def test_manifest_association_and_conflicts(self):
        directory, labels = self.fixture()
        personal = self.root / 'data/lilei'
        personal.mkdir(parents=True)
        clean = dict.fromkeys(LOG_FIELDS, '')
        clean.update(raw_id='raw1', clean_id='synthetic', operator='lilei',
                     output_path='synthetic.avi', status='completed')
        raw = dict.fromkeys(MANIFEST_FIELDS, '')
        raw.update(raw_id='raw1', owner='lilei', condition='challenge', split='test')
        write_csv(personal / 'cleaning_log.csv', LOG_FIELDS, [clean])
        write_csv(personal / 'manifest.csv', MANIFEST_FIELDS, [raw])
        summary = evaluate.evaluate_run(directory, labels, root=self.root)
        self.assertEqual((summary['condition'], summary['split']), ('challenge', 'test'))
        self.assertEqual(summary['warnings'], [])
        clean['output_path'] = 'wrong.avi'
        write_csv(personal / 'cleaning_log.csv', LOG_FIELDS, [clean])
        with self.assertRaises(ValueError):
            evaluate.evaluate_run(directory, labels, root=self.root)

    def test_aggregate_pools_counts_and_separates_variants_scenes(self):
        # Hand fixture summaries use the same schema; remain in a temporary synthetic folder.
        a = self.calculate()
        self.rows = [row(0, 'UNKNOWN'), row(1, 'LEFT', processing_ms=30)]
        self.labels = labels_for(['STILL', 'LEFT'])
        b = self.calculate()
        for name, result, variant, condition in [('a', a, 'improved', 'simple'),
                                                 ('b', b, 'improved', 'challenge'),
                                                 ('c', b, 'baseline', None)]:
            path = self.root / name
            path.mkdir()
            summary = dict(schema_version=1, evaluation_kind='validated_run', student='lilei',
                           task='kcf', variant=variant, clean_id=name, condition=condition, split='test', **result)
            evaluate.write_json(path / 'summary.json', summary)
        result = evaluate.aggregate(self.root)
        overall = [g for g in result['groups'] if g['scope'] == 'overall']
        improved = next(g for g in overall if g['variant'] == 'improved')
        self.assertEqual(improved['metrics']['accuracy'], evaluate.ratio(2, 4))
        self.assertNotEqual(improved['metrics']['accuracy']['value'], (1/3 + 1)/2)
        self.assertAlmostEqual(improved['metrics']['algorithm_fps']['value'], 5000/70)
        self.assertEqual(len(result['groups']), 5)
        self.assertEqual(len(result['videos']), 3)
        duplicate = self.root / 'duplicate'
        duplicate.mkdir()
        (duplicate / 'summary.json').write_bytes((self.root / 'a/summary.json').read_bytes())
        with self.assertRaises(ValueError):
            evaluate.aggregate(self.root)

    def test_batch_missing_or_inconsistent_summary_rejected(self):
        directory, labels = self.fixture()
        with self.assertRaises(OSError):
            evaluate.aggregate(self.root)
        summary = evaluate.evaluate_run(directory, labels, root=self.root)
        summary['counts']['scored_frames'] += 1
        evaluate.write_json(directory / 'summary.json', summary)
        with self.assertRaises(ValueError):
            evaluate.aggregate(self.root)

    def test_cli_help_errors_numeric_output_and_no_overwrite(self):
        directory, labels = self.fixture()
        with self.assertRaises(SystemExit) as caught:
            evaluate.main(['--help'])
        self.assertEqual(caught.exception.code, 0)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            evaluate.main(['--run', str(directory)])
        self.assertEqual(evaluate.main(['--run', str(directory), '--labels', str(labels)]), 0)
        snapshot = (directory / 'summary.json').read_bytes()
        with redirect_stderr(io.StringIO()):
            self.assertEqual(evaluate.main(['--run', str(directory), '--labels', str(labels)]), 1)
        self.assertEqual((directory / 'summary.json').read_bytes(), snapshot)
        self.assertEqual(evaluate.main(['--aggregate', str(self.root)]), 0)
        self.assertTrue((self.root / 'aggregate.json').is_file())
        self.assertTrue((directory / 'confusion.png').is_file())
        self.assertTrue((directory / 'feature_curve.png').is_file())

    def test_variant_changes_only_two_parameters_and_diagnostics_remain_ineligible(self):
        for task in ('kcf', 'csrt'):
            improved = main.load_config(task)
            baseline = main.load_config(task, variant='baseline')
            self.assertEqual({key for key in improved if improved[key] != baseline[key]},
                             {'ema_alpha', 'confirm_s'})
            self.assertEqual(baseline['eval_warmup_s'], improved['eval_warmup_s'])
        directory, _ = self.fixture()
        args = main.parse_args(['--task', 'kcf', '--student', 'lilei', '--video',
                               str(self.root / 'synthetic.avi'), '--out', str(self.root / 'diagnostic'),
                               '--variant', 'baseline', '--roi', '40', '40', '200', '200', '--no-display'])
        report = main.run(args)
        self.assertEqual(report['variant'], 'baseline')
        self.assertEqual(report['config']['ema_alpha'], 1)
        self.assertEqual(report['config']['confirm_s'], 0)
        self.assertTrue(report['evaluation_eligible'])
        # --eval is accepted for video runs and stays rejected for cameras.
        main.parse_args(['--task', 'kcf', '--student', 'lilei', '--video', 'x.avi',
                         '--out', 'out', '--eval'])
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main.parse_args(['--task', 'kcf', '--student', 'lilei', '--camera', '0',
                             '--out', 'out', '--eval'])

    def audit_fixture(self):
        self.rows = [row(0, 'UNKNOWN')] + [row(i, 'LEFT') for i in range(1, 8)]
        self.labels = labels_for(['STILL'] + ['LEFT'] * 7)
        personal = self.root / 'data/lilei'
        personal.mkdir(parents=True)
        raw = dict.fromkeys(MANIFEST_FIELDS, '')
        raw.update(raw_id='raw1', owner='lilei', path='synthetic.avi',
                   condition='simple', split='test')
        clean = dict.fromkeys(LOG_FIELDS, '')
        clean.update(raw_id='raw1', clean_id='synthetic', operator='lilei', operation='copy',
                     output_path='synthetic.avi', status='completed')
        write_csv(personal / 'manifest.csv', MANIFEST_FIELDS, [raw])
        write_csv(personal / 'cleaning_log.csv', LOG_FIELDS, [clean])
        for variant in ('baseline', 'improved'):
            directory, labels = self.fixture(variant, variant=variant)
            summary = evaluate.evaluate_run(directory, labels, root=self.root)
            evaluate.write_json(directory / 'summary.json', summary)
        frozen = self.root / 'frozen.json'
        frozen.write_text(json.dumps(summary['config']), encoding='utf-8')
        return frozen

    def audit(self, frozen):
        return evaluate.audit_batch(self.root, 'lilei', frozen, root=self.root)

    def refresh_summary(self, variant):
        directory = self.root / variant
        summary = evaluate.evaluate_run(directory, self.root / f'{variant}_labels.csv', root=self.root)
        (directory / 'summary.json').write_text(json.dumps(summary), encoding='utf-8')

    def test_audit_recomputes_pairs_and_reports_exact_scoring_frames(self):
        result = self.audit(self.audit_fixture())
        self.assertTrue(result['automatic_checks_passed'])
        self.assertFalse(result['planned_test_count_met'])
        self.assertEqual(result['pairs'][0]['scored_frame_indices'], [4, 5, 6, 7])
        overall = [g for g in result['groups'] if g['scope'] == 'overall']
        self.assertEqual(len(overall), 2)
        for group in overall:
            self.assertEqual(group['metrics']['accuracy'], evaluate.ratio(4, 4))
        self.assertTrue(result['limitations'])

    def test_audit_rejects_stale_metrics_and_missing_variant(self):
        frozen = self.audit_fixture()
        path = self.root / 'baseline/summary.json'
        original = path.read_text(encoding='utf-8')
        summary = json.loads(original)
        summary['metrics']['accuracy']['value'] = .25
        path.write_text(json.dumps(summary), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Stored summary'):
            self.audit(frozen)
        path.write_text(original, encoding='utf-8')
        (self.root / 'baseline').rename(self.root / 'hidden_baseline')
        # Move outside batch rather than silently ignoring a directory with a run.
        batch = self.root / 'batch'
        batch.mkdir()
        (self.root / 'improved').rename(batch / 'improved')
        self.refresh_summary_at_batch(batch)
        with self.assertRaisesRegex(ValueError, 'Missing baseline/improved'):
            evaluate.audit_batch(batch, 'lilei', frozen, root=self.root)

    def refresh_summary_at_batch(self, batch):
        summary = evaluate.evaluate_run(batch / 'improved', self.root / 'improved_labels.csv', root=self.root)
        (batch / 'improved/summary.json').write_text(json.dumps(summary), encoding='utf-8')

    def test_audit_rejects_equal_count_different_scoring_sets_and_truth(self):
        frozen = self.audit_fixture()
        for variant, index in (('baseline', 5), ('improved', 6)):
            labels = deepcopy(self.labels)
            labels[index]['label'] = 'UNSCORABLE'
            write_csv(self.root / f'{variant}_labels.csv', evaluate.LABEL_FIELDS, labels)
            self.refresh_summary(variant)
        with self.assertRaisesRegex(ValueError, 'Pair differs'):
            self.audit(frozen)
        write_csv(self.root / 'improved_labels.csv', evaluate.LABEL_FIELDS, self.labels)
        self.refresh_summary('improved')
        for index, label in ((5, 'UNSCORABLE'), (5, 'RIGHT')):
            labels = deepcopy(self.labels)
            labels[index]['label'] = label
            write_csv(self.root / 'baseline_labels.csv', evaluate.LABEL_FIELDS, labels)
            self.refresh_summary('baseline')
            with self.assertRaisesRegex(ValueError, 'Pair differs'):
                self.audit(frozen)

    def test_audit_rejects_roi_and_frozen_config_drift(self):
        frozen = self.audit_fixture()
        path = self.root / 'baseline/run.json'
        original = evaluate.read_json(path)
        changed = deepcopy(original)
        changed['config']['dx_threshold'] = .03
        path.write_text(json.dumps(changed), encoding='utf-8')
        self.refresh_summary('baseline')
        with self.assertRaisesRegex(ValueError, 'frozen'):
            self.audit(frozen)
        changed = deepcopy(original)
        changed['initial_roi'][0] = 5
        path.write_text(json.dumps(changed), encoding='utf-8')
        rows = deepcopy(self.rows)
        rows[0]['x'] = 5
        write_csv(self.root / 'baseline/predictions.csv', PREDICTION_FIELDS, rows)
        self.refresh_summary('baseline')
        with self.assertRaisesRegex(ValueError, 'Pair differs'):
            self.audit(frozen)

    def test_audit_detects_raw_content_leakage_and_missing_test_video(self):
        frozen = self.audit_fixture()
        personal = self.root / 'data/lilei'
        manifest = evaluate.read_csv(personal / 'manifest.csv', MANIFEST_FIELDS)
        (self.root / 'alias.avi').write_bytes((self.root / 'synthetic.avi').read_bytes())
        write_csv(personal / 'manifest.csv', MANIFEST_FIELDS,
                  manifest + [dict(manifest[0], raw_id='raw2', path='alias.avi', split='tune')])
        with self.assertRaisesRegex(ValueError, 'leakage'):
            self.audit(frozen)
        write_csv(personal / 'manifest.csv', MANIFEST_FIELDS, manifest)
        logs = evaluate.read_csv(personal / 'cleaning_log.csv', LOG_FIELDS)
        write_csv(personal / 'cleaning_log.csv', LOG_FIELDS,
                  logs + [dict(logs[0], clean_id='missing_test', output_path='missing_test.avi')])
        with self.assertRaisesRegex(ValueError, 'every completed test'):
            self.audit(frozen)

    def test_variant_custom_freeze_preserves_shared_warmup_and_input(self):
        for task in ('kcf', 'csrt'):
            config = main.load_config(task)
            config.update(window_s=.6, confirm_s=.2, eval_warmup_s=.8, ema_alpha=.3)
            original = deepcopy(config)
            baseline = main.variant_config(config, 'baseline')
            self.assertEqual(config, original)
            self.assertEqual(baseline, dict(original, ema_alpha=1.0, confirm_s=0.0))
            config['eval_warmup_s'] = .6
            with self.assertRaises(ValueError):
                main.variant_config(config, 'baseline')

    def test_audit_cli_requirements_and_refuses_overwrite(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            evaluate.main(['--audit', str(self.root)])
        frozen = self.audit_fixture()
        # CLI uses the real repository root; refuse an existing report before any work.
        report = self.root / 'audit.json'
        report.write_text('preserved', encoding='utf-8')
        with redirect_stderr(io.StringIO()):
            self.assertEqual(evaluate.main(['--audit', str(self.root), '--student', 'lilei',
                                           '--frozen-config', str(frozen)]), 1)
        self.assertEqual(report.read_text(encoding='utf-8'), 'preserved')

    def test_audit_checks_existing_pooled_report(self):
        frozen = self.audit_fixture()
        batch = evaluate.aggregate(self.root)
        evaluate.write_json(self.root / 'aggregate.json', batch)
        self.assertTrue(self.audit(frozen)['automatic_checks_passed'])
        batch['groups'][0]['metrics']['accuracy']['value'] = .125
        (self.root / 'aggregate.json').write_text(json.dumps(batch), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Stored aggregate'):
            self.audit(frozen)


if __name__ == '__main__':
    unittest.main()
