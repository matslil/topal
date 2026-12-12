"""TOPAL-SYSTEMS-BOOT-DOMAIN-DOUBLE-FAULT-NATIVE-001 synthetic publication cases."""
from copy import deepcopy
import hashlib
import struct
import unittest

from boot_domain_double_terminal import inspect_publication
from test_boot_domain_double_view import changed, sample


def fixture(ip=0x456789):
    before, prepared, layout = sample()
    pool = layout['pool']
    first = (2 << 32) + 4104
    controls = [0x80010011, 0x900000, 0x620, 0xd01]
    prior = [1, 0, 1, 2, 3, 0, 0, 0, 100000000, 0, 0, 0, 1,
             0x810000, 0x811000, pool, 0x812000, 0, 0xfed00000, layout['vectors'],
             2, 0, controls[1], 0x906000, 1] + [0] * 231
    ptids = [[1, 1, 0], [1, 2, 0]]
    args = dict(before=before, prepared=prepared, layout=layout,
                prior=prior, ptids=ptids, user_controls=controls)
    points, files = [], {}
    data = bytearray(prepared)
    j = prior.copy()
    j[:2] = [257, first]

    def observe(slot, **fields):
        name = f'pool-{len(points)}'
        files[name] = bytes(data)
        region = dict(file=name, start=pool, bytes=len(data),
                      sha256=hashlib.sha256(data).hexdigest())
        state = dict(backing=dict(regions=dict(slots=region)), journal=j.copy(),
                     clock=dict(counter=100 + len(points), config=1),
                     entry=[8590131460, 4104, 2, 1])
        points.append(dict(state=state, slot=slot, ptid=ptids[slot].copy(), **fields))

    for slot, top, bank in [(1, 65536, 224), (0, 36864, 64)]:
        if slot:
            frame = [8, 0, ip, 16, 2, pool + 40000, 24]
            local = [0x80010011, layout['root'], 32, 0xd00, pool + 49152, pool + 73728,
                     32, 63, 4095, 16, 0, 6, 2]
        else:
            j[5], j[9], j[11] = 1, 103, 2
            frame = [2, 0, 0x400020, 43, 514, 0x7ffff0, 35]
            local = controls + [pool + 12288, pool + 20480, 48, 63, 4095, 16, 0, 6, 3]
        struct.pack_into('<7Q', data, top - 184, *frame)
        struct.pack_into('<13Q', data, top - 400, *local)
        address = pool + top - 184
        observe(slot, vector=frame[0], first=first, frame_address=address,
                frame_words=frame, context_address=pool + top - 400, context_words=local)
        j[bank:bank + 9] = [2, frame[0], 0, address, *frame[2:]]
        j[bank + 15:bank + 17] = [slot, first]
        for field, value in zip([9, 10, 11, 12, 13, 14, 17, 18, 19, 20, 21, 22, 23], local):
            j[bank + field] = value
        observe(slot, kind=2)
        j[7] |= 1 << slot
        observe(slot, kind=3)
    j[0], j[6] = 259, 1
    observe(1, kind=4)
    return args, points, files


def replace_pool(row, files, data):
    region = row['state']['backing']['regions']['slots']
    files[region['file']] = data
    region['sha256'] = hashlib.sha256(data).hexdigest()


class DoubleTerminal(unittest.TestCase):
    def setUp(self):
        self.args, self.points, self.files = fixture()

    def check(self, points, files=None):
        return inspect_publication(points=points, read=(files or self.files).__getitem__, **self.args)

    def test_two_inputs_before_ack_and_undefined_ip_preserved_without_authority(self):
        for ip in (0, 0x456789, (1 << 64) - 1):
            args, points, files = fixture(ip)
            for omitted in ((), (2,), (5,), (2, 5)):
                rows = [p for i, p in enumerate(points) if i not in omitted]
                result = inspect_publication(points=rows, read=files.__getitem__, **args)
                self.assertEqual(result, dict(records=2, first_reason=4104, ack_mask=3,
                                              native_qualified=False, owner_authority=False,
                                              halt_observed=False))

    def test_delivery_or_ack_cannot_replace_input_record_or_completion(self):
        for index in (0, 1, 3, 4, 6):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.check(self.points[:index] + self.points[index + 1:])
        for index in range(len(self.points)):
            rows = deepcopy(self.points)
            rows[index]['ptid'][1] ^= 3
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.check(rows)
        for index, mask in [(0, 2), (1, 2), (2, 0), (3, 0), (4, 3), (5, 2), (6, 2)]:
            rows = deepcopy(self.points)
            rows[index]['state']['journal'][7] = mask
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.check(rows)

    def test_all_record_fields_and_unused_banks_are_immutable(self):
        for bank in (64, 224):
            for field in range(32):
                rows = deepcopy(self.points)
                rows[-1]['state']['journal'][bank + field] ^= 1
                with self.subTest(bank=bank, field=field), self.assertRaisesRegex(ValueError, 'record'):
                    self.check(rows)
        for index, field in [(0, 224), (1, 224), (3, 64), (4, 64), (6, 96), (6, 128),
                             (6, 160), (6, 192)]:
            rows = deepcopy(self.points)
            rows[index]['state']['journal'][field] ^= 1
            with self.subTest(index=index, field=field), self.assertRaisesRegex(ValueError, 'record'):
                self.check(rows)

    def test_rehashed_frames_contexts_and_original_storage_cannot_drift(self):
        for index, offset in [(0, 65536 - 184), (3, 36864 - 184), (6, 65536 - 184 + 16),
                              (0, 65536 - 400), (3, 36864 - 400), (1, 8192), (2, 20480),
                              (4, 57344), (5, 73728), (6, 77824), (6, 81920)]:
            files, rows = self.files.copy(), deepcopy(self.points)
            replace_pool(rows[index], files, changed(files[f'pool-{index}'], offset))
            with self.subTest(index=index, offset=offset), self.assertRaises(ValueError):
                self.check(rows, files)

    def test_consistent_wrong_context_cannot_supply_a_new_base_or_purpose(self):
        for index, bank in [(0, 224), (3, 64)]:
            for field, column in enumerate([9, 10, 11, 12, 13, 14, 17, 18, 19, 20, 21, 22, 23]):
                files, rows = self.files.copy(), deepcopy(self.points)
                row = rows[index]
                row['context_words'][field] ^= 512 if field == 11 else 1
                data = bytearray(files[f'pool-{index}'])
                at = row['context_address'] - self.args['layout']['pool']
                struct.pack_into('<13Q', data, at, *row['context_words'])
                replace_pool(row, files, bytes(data))
                for later in rows[index + 1:]:
                    later['state']['journal'][bank + column] = row['context_words'][field]
                with self.subTest(index=index, field=field), self.assertRaisesRegex(ValueError, 'controls'):
                    self.check(rows, files)

    def test_reject_ordinary_frame_locations_and_malformed_inputs(self):
        for index in (0, 3):
            frame = self.points[index]['frame_address']
            for key, value in [('frame_address', frame + 128), ('context_address', frame - 96),
                               ('context_address', frame - 4096), ('first', 4104), ('vector', 6),
                               ('slot', bool(self.points[index]['slot']))]:
                rows = deepcopy(self.points)
                rows[index][key] = value
                with self.subTest(index=index, key=key), self.assertRaises(ValueError):
                    self.check(rows)

    def test_coordinator_must_finish_within_the_original_deadline(self):
        rows = deepcopy(self.points)
        for row in rows[3:]:
            row['state']['journal'][9] = 1
        with self.assertRaisesRegex(ValueError, 'started before'):
            self.check(rows)
        for index, field, value in [(0, 1, 4104), (1, 11, 2), (3, 5, 0), (4, 0, 259),
                                    (4, 9, 104), (5, 22, 0), (6, 0, 257), (6, 6, 0),
                                    (6, 8, 100000001), (6, 10, 1), (6, 11, 1)]:
            rows = deepcopy(self.points)
            rows[index]['state']['journal'][field] = value
            with self.subTest(index=index, field=field), self.assertRaises(ValueError):
                self.check(rows)
        for counter in (104, 100000103):
            rows = deepcopy(self.points)
            rows[-1]['state']['clock']['counter'] = counter
            with self.subTest(counter=counter), self.assertRaises(ValueError):
                self.check(rows)


if __name__ == '__main__':
    unittest.main()
