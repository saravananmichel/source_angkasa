import base64
import collections
import gzip
import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("demo_seed", pathlib.Path(__file__).parent/"deploy/seed-demo.py")
seed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed)

class SeedTests(unittest.TestCase):
    def test_variation_and_integrity(self):
        for n in (100,150,200):
            rows=seed.generate(n)
            self.assertEqual(len({r["payload"]["reg"] for r in rows}),n)
            self.assertEqual(len({r["payload"]["state"] for r in rows}),17)
            self.assertEqual(len({r["workflow"] for r in rows}),4)
            self.assertEqual(len({r["payload"]["source"] for r in rows}),2)
            self.assertEqual(len({r["payload"]["category"] for r in rows}),3)
            for r in rows:
                p=r["payload"]
                self.assertTrue(p["name"].startswith("[DEMO]"))
                self.assertEqual(p["synthetic"],seed.MARKER)
                self.assertTrue(p["email"].endswith("@example.invalid"))
                self.assertEqual(p["bm"]+p["bf"],len(p["board"])-2)
                self.assertTrue(all(not b["identity"] for b in p["board"]))
                self.assertGreaterEqual(p["assets"],p["shares"])
                for k,t in [("sectors","sector"),("functions","function"),("activities","activity"),("groups","target_group")]:
                    self.assertTrue(set(p[k])<=set(v for c,v in seed.MASTER.items() if c.startswith(t+"_")))
            payload=base64.b64encode(gzip.compress(seed.sql_for(rows).encode())).decode()
            self.assertEqual(gzip.decompress(base64.b64decode(payload)).decode(),seed.sql_for(rows))
    def test_stable_ids(self):
        self.assertEqual([r["payload"]["reg"] for r in seed.generate(100)],
                         [r["payload"]["reg"] for r in seed.generate(200)[:100]])
