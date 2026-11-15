"""TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-WRITERS-001: observer regression only."""
import ast
import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest


class WriterObserverTests(unittest.TestCase):
    def test_capture_handles_live_and_empty_stack_suffix_without_zero_length_gdb_read(self):
        path=Path(__file__).resolve().parents[2]/'labs/qemu/x86_64/boot_domain_returned_writers_observer.py'
        spec=importlib.util.spec_from_file_location('writer_observer_regression',path)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        function=next(n for n in ast.parse(module.GDB_EXTENSION).body
            if isinstance(n,ast.FunctionDef) and n.name=='writer_capture')
        code=compile(ast.Module(body=[function],type_ignores=[]),str(path),'exec')
        for size in [0,24]:
            with self.subTest(size=size),tempfile.TemporaryDirectory() as directory:
                end=0x180000;start=end-size;reads=[]
                def memory(address,count):
                    # GDB rejects count=0. Keep that behavior in this test so
                    # a regression fails at the real API boundary.
                    self.assertGreater(count,0)
                    reads.append((address,count))
                    return bytes([0x5a])*count
                class Thread:
                    ptid=(1,1,1)
                class Gdb:
                    @staticmethod
                    def selected_thread():return Thread()
                env=dict(profile=dict(writer_stack_start=0x108000,writer_stack_end=end,
                    returned_region=dict(start=1),controller_region=dict(start=2)),
                    provider_context=lambda:dict(registers=dict(rsp=start)),memory=memory,
                    observation_path=str(Path(directory)/'observations.json'),os=os,hashlib=hashlib,gdb=Gdb,
                    words=lambda p,n:[0]*n,address=lambda name:0,
                    capture_active_owners=lambda label:[],capture_provider_state=lambda label:{})
                exec(code,env)
                row=env['writer_capture']('boundary')
                payload=bytes([0x5a])*size
                self.assertEqual(reads,[(start,size)] if size else [])
                self.assertEqual(row['stack']['bytes'],size)
                self.assertEqual(row['stack']['start'],start)
                self.assertEqual(row['stack']['end'],end)
                self.assertEqual(row['stack']['sha256'],hashlib.sha256(payload).hexdigest())
                self.assertEqual((Path(directory)/row['stack']['file']).read_bytes(),payload)
