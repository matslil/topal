"""TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001: model conformance only."""
from dataclasses import replace
from itertools import permutations
import unittest

from boot_domain_returned_phase import Binding, FrameRetirement, Phase, Refused, ReturnedPhase


BINDING = Binding('retained-image', 7, 13, 'process-entry', 1)
FRAME = FrameRetirement(1, 'root-call', 104, (0x17ff98, 0x180000))


def fresh():
    return ReturnedPhase(BINDING, FRAME)


def active():
    return fresh().begin_provider(BINDING).native_return(BINDING).admit_result(
        BINDING).retire_frame(BINDING, FRAME)


class ReturnedPhaseModel(unittest.TestCase):
    def test_actual_order_opens_only_after_result_and_frame_retirement(self):
        model = fresh()
        for step, expected in [
            (lambda: model.begin_provider(BINDING), Phase.IN_PROVIDER),
            (lambda: model.native_return(BINDING), Phase.NATIVE_RETURNED),
            (lambda: model.admit_result(BINDING), Phase.RESULT_ADMITTED),
        ]:
            step()
            self.assertIs(model.phase, expected)
            with self.assertRaises(Refused):
                model.select_terminal(BINDING)
        model.retire_frame(BINDING, FRAME)
        self.assertIs(model.phase, Phase.ACTIVE)
        self.assertFalse(model.live_authority)
        self.assertFalse(model.entry_acknowledged)

    def test_state2_cleanup_cannot_substitute_for_a_native_return(self):
        model = fresh().begin_provider(BINDING)
        # The native image writes state2 before its cleanup. This model has no
        # API accepting that marker as return, admission or frame retirement.
        for event in [lambda: model.admit_result(BINDING),
                      lambda: model.retire_frame(BINDING, FRAME),
                      lambda: model.select_terminal(BINDING)]:
            with self.assertRaises(Refused):
                event()
        self.assertIs(model.phase, Phase.IN_PROVIDER)

    def test_native_return_alone_leaves_source_result_unadmitted(self):
        model = fresh().begin_provider(BINDING).native_return(BINDING)
        with self.assertRaises(Refused):
            model.retire_frame(BINDING, FRAME)
        self.assertIs(model.phase, Phase.NATIVE_RETURNED)

    def test_every_permutation_requires_the_exact_five_event_order(self):
        accepted = []
        for order in permutations('brats'):
            model = fresh()
            events = dict(b=lambda: model.begin_provider(BINDING),
                          r=lambda: model.native_return(BINDING),
                          a=lambda: model.admit_result(BINDING),
                          t=lambda: model.retire_frame(BINDING, FRAME),
                          s=lambda: model.select_terminal(BINDING))
            try:
                for event in order:
                    events[event]()
            except Refused:
                continue
            accepted.append(''.join(order))
        self.assertEqual(accepted, ['brats'])

    def test_effect_in_any_six_event_permutation_prevents_complete_selection(self):
        accepted = 0
        for order in permutations('bratse'):
            model = fresh()
            events = dict(b=lambda: model.begin_provider(BINDING),
                          r=lambda: model.native_return(BINDING),
                          a=lambda: model.admit_result(BINDING),
                          t=lambda: model.retire_frame(BINDING, FRAME),
                          s=lambda: model.select_terminal(BINDING),
                          e=lambda: model.before_effect(BINDING))
            try:
                for event in order:
                    events[event]()
            except Refused:
                continue
            accepted += 1
        self.assertEqual(accepted, 0)

    def test_expiration_precedes_effect_and_survives_its_failed_result(self):
        model = active()
        model.before_effect(BINDING)
        self.assertIs(model.phase, Phase.EXPIRED)
        # A failed opaque effect can leave the compiler enum unchanged;
        # none of its later callbacks may revive the expired phase.
        for event in [lambda: model.native_return(BINDING, success=False),
                      lambda: model.admit_result(BINDING),
                      lambda: model.retire_frame(BINDING, FRAME),
                      lambda: model.select_terminal(BINDING)]:
            with self.assertRaises(Refused):
                event()

    def test_expiration_is_visible_to_aliases_and_stale_callbacks(self):
        model = active()
        callback = model
        model.before_effect(BINDING)
        with self.assertRaises(Refused):
            callback.select_terminal(BINDING)
        with self.assertRaises(Refused):
            callback.begin_provider(BINDING)

    def test_unknown_effect_closes_each_intermediate_phase(self):
        for prefix in ['', 'b', 'br', 'bra', 'brat']:
            model = fresh()
            for event in prefix:
                {'b': lambda: model.begin_provider(BINDING),
                 'r': lambda: model.native_return(BINDING),
                 'a': lambda: model.admit_result(BINDING),
                 't': lambda: model.retire_frame(BINDING, FRAME)}[event]()
            model.before_effect(BINDING)
            self.assertIs(model.phase, Phase.EXPIRED)
            model.before_effect(BINDING)
            self.assertIs(model.phase, Phase.EXPIRED)
            with self.assertRaises(Refused):
                model.select_terminal(BINDING)

    def test_failed_process_return_has_only_the_closed_ordinary_path(self):
        model = fresh().begin_provider(BINDING).native_return(BINDING, success=False)
        self.assertIs(model.phase, Phase.EXPIRED)
        self.assertFalse(model.entry_acknowledged)
        with self.assertRaises(Refused):
            model.select_terminal(BINDING)

    def test_foreign_identity_is_rejected_at_every_transition(self):
        for field, value in [('image', 'foreign-image'), ('session', 8), ('epoch', 14),
                             ('producer', 'other-entry'), ('invocation', 2)]:
            foreign = replace(BINDING, **{field: value})
            for prefix, event in [('', 'begin_provider'), ('b', 'native_return'),
                                  ('br', 'admit_result'), ('bra', 'retire_frame'),
                                  ('brat', 'select_terminal'), ('brat', 'before_effect')]:
                model = fresh()
                for step in prefix:
                    {'b': lambda: model.begin_provider(BINDING),
                     'r': lambda: model.native_return(BINDING),
                     'a': lambda: model.admit_result(BINDING),
                     't': lambda: model.retire_frame(BINDING, FRAME)}[step]()
                with self.subTest(field=field, event=event), self.assertRaises(Refused):
                    if event == 'retire_frame':
                        model.retire_frame(foreign, FRAME)
                    else:
                        getattr(model, event)(foreign)

    def test_partial_foreign_or_misbound_frame_cannot_open_phase(self):
        for field, value in [('invocation', 2), ('frame', 'other-call'),
                             ('argument_bytes', 96), ('native_boundary', (0x17ffa0, 0x180000))]:
            model = fresh().begin_provider(BINDING).native_return(BINDING).admit_result(BINDING)
            with self.subTest(field=field), self.assertRaises(Refused):
                model.retire_frame(BINDING, replace(FRAME, **{field: value}))
            self.assertIs(model.phase, Phase.RESULT_ADMITTED)

    def test_terminal_selection_is_once_only_and_does_not_acknowledge_entry(self):
        model = active().select_terminal(BINDING)
        self.assertIs(model.phase, Phase.SELECTED)
        self.assertFalse(model.live_authority)
        self.assertFalse(model.entry_acknowledged)
        for event in [lambda: model.select_terminal(BINDING),
                      lambda: model.before_effect(BINDING),
                      lambda: model.begin_provider(BINDING)]:
            with self.assertRaises(Refused):
                event()

    def test_repeated_or_out_of_order_callbacks_do_not_advance(self):
        model = fresh().begin_provider(BINDING)
        with self.assertRaises(Refused):
            model.begin_provider(BINDING)
        model.native_return(BINDING)
        with self.assertRaises(Refused):
            model.native_return(BINDING)
        model.admit_result(BINDING)
        with self.assertRaises(Refused):
            model.admit_result(BINDING)
        model.retire_frame(BINDING, FRAME)
        with self.assertRaises(Refused):
            model.retire_frame(BINDING, FRAME)

    def test_provider_frame_description_does_not_assume_x86_stack_arguments(self):
        frame = FrameRetirement(1, 'register-argument-call', 0, (0x9000, 0x9000))
        model = ReturnedPhase(BINDING, frame)
        model.begin_provider(BINDING).native_return(BINDING).admit_result(BINDING).retire_frame(BINDING, frame)
        self.assertIs(model.phase, Phase.ACTIVE)
        self.assertFalse(model.live_authority)

    def test_model_contracts_refuse_invalid_types_and_mixed_invocations(self):
        for field, value in [('image', ''), ('session', True), ('epoch', 0),
                             ('producer', ''), ('invocation', -1)]:
            with self.subTest(field=field), self.assertRaises(Refused):
                replace(BINDING, **{field: value})
        with self.assertRaises(Refused):
            ReturnedPhase(BINDING, replace(FRAME, invocation=2))
        with self.assertRaises(TypeError):
            ReturnedPhase(BINDING, FRAME, phase=Phase.ACTIVE)
        with self.assertRaises(Refused):
            fresh().begin_provider(BINDING).native_return(BINDING, success=1)


if __name__ == '__main__':
    unittest.main()
