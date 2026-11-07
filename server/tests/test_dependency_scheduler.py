# ============================================================================
# ROBLOXAI | DEPENDENCY SCHEDULER TESTS
# File: server/tests/test_dependency_scheduler.py
# Purpose: Verify readiness, evidence drift and unsupported-operation refusal.
# ============================================================================

from dataclasses import replace
from hashlib import sha256
import unittest

from app.assistant.planner import DevelopmentPlan, PlanStep
from app.services.dependency_scheduler import DependencyScheduler, ScheduleError, ScheduledStep, checked_steps


def plan(kinds=('inspect', 'inspect', 'inspect', 'inspect')):
    deps = ((), ('S1',), ('S1',), ('S2', 'S3'))
    return DevelopmentPlan(1, 'Bounded dependency test', (), (), tuple(
        PlanStep(f'S{i}', f'Step {i}', 'Synthetic step', kind, deps[i - 1]) for i, kind in enumerate(kinds, 1)))


class DependencySchedulerTests(unittest.TestCase):
    def setUp(self):
        self.evidence = {}
        self.schedule = DependencyScheduler(plan(), supported_kinds=frozenset({'inspect'}),
                                            evidence=self.evidence.get)

    def verify(self, step):
        self.schedule.start(step)
        self.evidence[step] = sha256(step.encode()).hexdigest()
        self.schedule.verify(step)

    def test_branch_and_join_require_each_verified_dependency(self):
        self.assertEqual(self.schedule.ready_steps(), ('S1',))
        self.verify('S1')
        self.assertEqual(self.schedule.ready_steps(), ('S2', 'S3'))
        self.verify('S2')
        self.assertEqual(self.schedule.ready_steps(), ('S3',))
        self.verify('S3')
        self.assertEqual(self.schedule.ready_steps(), ('S4',))
        self.verify('S4')
        self.assertIsNone(self.schedule.next_step())

    def test_start_is_not_a_verified_dependency(self):
        self.schedule.start('S1')
        self.assertEqual(self.schedule.ready_steps(), ())
        with self.assertRaisesRegex(ScheduleError, 'step_in_progress'):
            self.schedule.start('S2')

    def test_missing_evidence_does_not_complete_step(self):
        self.schedule.start('S1')
        with self.assertRaisesRegex(ScheduleError, 'step_evidence_unavailable'):
            self.schedule.verify('S1')
        self.assertEqual(self.schedule.snapshot()['steps'][0]['state'], 'running')

    def test_evidence_boolean_is_not_a_receipt_fingerprint(self):
        self.schedule.start('S1')
        for value in (True, False, '', 'approved', 'A' * 64):
            self.evidence['S1'] = value
            with self.subTest(value=value), self.assertRaises(ScheduleError):
                self.schedule.verify('S1')

    def test_changed_verified_evidence_blocks_further_work(self):
        self.verify('S1')
        self.evidence['S1'] = 'b' * 64
        with self.assertRaisesRegex(ScheduleError, 'evidence_changed'):
            self.schedule.start('S2')
        self.assertEqual(self.schedule.snapshot()['steps'][0]['state'], 'stale')

    def test_deleted_evidence_blocks_further_work(self):
        self.verify('S1')
        self.evidence.clear()
        with self.assertRaisesRegex(ScheduleError, 'evidence_changed'):
            self.schedule.next_step()

    def test_recovery_starts_empty_despite_available_historical_digests(self):
        self.verify('S1')
        fresh = DependencyScheduler(plan(), supported_kinds=frozenset({'inspect'}), evidence=self.evidence.get)
        self.assertEqual(fresh.next_step().id, 'S1')
        self.assertEqual(fresh.snapshot()['steps'][0]['state'], 'pending')

    def test_cannot_verify_without_start_or_replay_verified_step(self):
        with self.assertRaises(ScheduleError):
            self.schedule.verify('S1')
        self.verify('S1')
        with self.assertRaises(ScheduleError):
            self.schedule.verify('S1')

    def test_ready_metadata_does_not_allow_reordering_current_serial_adapter(self):
        self.verify('S1')
        self.assertIn('S3', self.schedule.ready_steps())
        with self.assertRaisesRegex(ScheduleError, 'step_not_ready'):
            self.schedule.start('S3')

    def test_model_questions_block_selection(self):
        schedule = DependencyScheduler(replace(plan(), open_questions=('Which scope?',)),
                                       supported_kinds=frozenset({'inspect'}), evidence=self.evidence.get)
        self.assertEqual(schedule.ready_steps(), ())
        with self.assertRaisesRegex(ScheduleError, 'open_questions'):
            schedule.next_step()

    def test_unsupported_kind_is_not_skipped_to_reach_later_reads(self):
        self.schedule = DependencyScheduler(plan(('inspect', 'implement', 'inspect', 'test')),
                                            supported_kinds=frozenset({'inspect'}), evidence=self.evidence.get)
        self.verify('S1')
        with self.assertRaisesRegex(ScheduleError, 'unsupported_step') as caught:
            self.schedule.next_step()
        self.assertEqual(caught.exception.step_id, 'S2')

    def test_generic_graph_can_be_used_with_separately_trusted_supported_kinds(self):
        self.schedule = DependencyScheduler(plan(('inspect', 'design', 'implement', 'test')),
            supported_kinds=frozenset({'inspect', 'design', 'implement', 'test'}), evidence=self.evidence.get)
        for step in ('S1', 'S2', 'S3', 'S4'):
            self.verify(step)
        self.assertIsNone(self.schedule.next_step())
        self.assertFalse(self.schedule.snapshot()['can_authorize_execution'])

    def test_reject_cycles_future_dependencies_gaps_unknown_kinds_and_duplicate_edges(self):
        invalid = [(), (ScheduledStep('S2', 'inspect', ()),),
                   (ScheduledStep('S1', 'inspect', ('S1',)),),
                   (ScheduledStep('S1', 'shell', ()),),
                   (ScheduledStep('S1', 'inspect', ()), ScheduledStep('S2', 'inspect', ('S1', 'S1'))),
                   (ScheduledStep('S1', 'inspect', ('S2',)), ScheduledStep('S2', 'inspect', ('S1',)))]
        for rows in invalid:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                checked_steps(rows)

    def test_bounds_and_explicit_adapter_are_required(self):
        with self.assertRaises(ValueError):
            checked_steps(tuple(ScheduledStep(f'S{i}', 'inspect', ()) for i in range(1, 32)))
        for supported in (set(), frozenset(), frozenset({'shell'})):
            with self.subTest(supported=supported), self.assertRaises(ValueError):
                DependencyScheduler(plan(), supported_kinds=supported, evidence=self.evidence.get)
        with self.assertRaises(TypeError):
            DependencyScheduler(plan(), supported_kinds=frozenset({'inspect'}), evidence=None)

    def test_definition_contains_no_goal_or_generated_descriptions(self):
        definition = self.schedule.definition('a' * 64)
        self.assertEqual(set(definition), {'schema', 'plan_fingerprint', 'steps'})
        self.assertNotIn('Bounded dependency test', str(definition))
        with self.assertRaises(ValueError):
            self.schedule.definition('approved')


if __name__ == '__main__':
    unittest.main()
