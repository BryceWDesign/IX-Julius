"""Assessment integrity, scoring and reproducibility tests."""
import json,tempfile,unittest,zipfile
from pathlib import Path
from hashlib import sha256
from run import arc_tasks, classify, summarize, verify_root, worker
from cases import fresh
from transfer import generate

class AssessmentTests(unittest.TestCase):
    def test_exact_grid(self):
        self.assertEqual(classify({"predictions":[[[1]],[[2]],None]},{"expected":[[[1]],[[3]],[[4]]]}),
                         ["correct","wrong","abstain"])
    def test_no_partial_task_credit(self):
        r=[{"id":"fresh/x/0","arms":{"a":{"predictions":[1,None]}}}]
        s=summarize(r,{"fresh/x/0":{"family":"x","expected":[1,2]}})["fresh"]["a"]
        self.assertEqual((s["correct"],s["abstain"],s["exact_tasks"],s["targets"]),(1,1,0,2))
    def test_failures_are_not_abstentions_or_passes(self):
        for v in ("unsupported","timeout","error"):
            self.assertEqual(classify({"status":v},{"expected":[1,2]}),[v,v])
        self.assertEqual(classify({"predictions":[1]},{"expected":[1,2]}),["error","error"])
    def test_dialogue_status_rule(self):
        self.assertEqual(classify({"turns":[{"status":"ambiguous","text":"Which?"}]},{"states":["ambiguous"],"pattern":None}),["correct"])
        self.assertEqual(classify({"turns":[{"status":"unknown","text":"I don't know."}]},{"states":[],"pattern":"23"}),["abstain"])
    def test_seed_and_disjoint_targets(self):
        first=fresh(712);self.assertEqual(first,fresh(712));self.assertNotEqual(first,fresh(713))
        pub,keys=first;self.assertEqual(len(pub),108);self.assertEqual(len(keys),108)
        for item in pub:
            self.assertFalse(set(item)&{"expected","answer","pattern","states"})
            if item["kind"]!="dialogue":
                xs={json.dumps(r[0]) for r in item["train"]};ys={json.dumps(x) for x in item["targets"]}
                self.assertFalse(xs&ys);self.assertEqual(len(ys),len(item["targets"]))
    def test_targeted_transfer_reproducibility(self):
        a,b=generate(4);self.assertEqual((a,b),generate(4));self.assertEqual(len(a),32)
        self.assertEqual(sum(len(k["expected"]) for k in b.values()),192)
    def test_unindexed_and_mutated_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);p=r/"x";p.write_bytes(b"exact");(r/"SHA256SUMS").write_text(f"{sha256(b'exact').hexdigest()}  x\n")
            self.assertEqual(verify_root(r)["verified_files"],1)
            (r/"extra").touch()
            with self.assertRaises(ValueError):verify_root(r)
            (r/"extra").unlink();p.write_bytes(b"wrong")
            with self.assertRaises(ValueError):verify_root(r)
    def test_manifest_accepts_noncanonical_root_alias(self):
        # A path containing .. represents the same kind of lexical/physical
        # mismatch as Windows short-name temporary directory aliases.
        with tempfile.TemporaryDirectory() as d:
            r=Path(d)/"root";r.mkdir()
            (r/"nested").mkdir()
            (r/"x").write_bytes(b"exact")
            (r/"SHA256SUMS").write_bytes(f"{sha256(b'exact').hexdigest()}  x\n".encode("ascii"))
            alias=r/"nested"/".."
            self.assertEqual(alias.resolve(),r.resolve())
            self.assertEqual(verify_root(alias)["verified_files"],1)
            self.assertEqual(verify_root(alias),verify_root(r))
    def test_manifest_rejects_escape_from_resolved_root(self):
        with tempfile.TemporaryDirectory() as d:
            parent=Path(d);r=parent/"root";r.mkdir()
            (r/"nested").mkdir()
            (parent/"outside").write_bytes(b"outside")
            (r/"SHA256SUMS").write_bytes(f"{sha256(b'outside').hexdigest()}  ../outside\n".encode("ascii"))
            with self.assertRaisesRegex(ValueError,"manifest mismatch"):
                verify_root(r/"nested"/"..")
    def test_arc_rejects_partial_dataset(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"arc.zip"
            with zipfile.ZipFile(p,"w") as z:z.writestr("data/evaluation/a.json","{}")
            for v in ("arc1","arc2"):
                with self.assertRaises(ValueError):arc_tasks(p,v)
    def test_arc_strip_all_test_labels(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"arc.zip"
            sample={"train":[{"input":[[1]],"output":[[2]]}],"test":[{"input":[[3]],"output":[[9]]}]}
            with zipfile.ZipFile(p,"w") as z:
                for i in range(120):z.writestr(f"data/evaluation/{i}.json",json.dumps(sample))
            pub,keys=arc_tasks(p,"arc2")
            self.assertEqual(len(pub),120)
            self.assertEqual(pub[0]["targets"],[[[3]]]);self.assertEqual(keys[pub[0]["id"]]["expected"],[[[9]]])
            self.assertNotIn("output",json.dumps(pub));self.assertNotIn("expected",json.dumps(pub))
    def test_worker_rejects_grader_fields(self):
        r=worker({"id":"fresh/x/0","kind":"numeric","train":[[[1],2]],"targets":[[3]],"expected":[42]},
                 Path.cwd(),Path.cwd()/"nonexistent",2)
        self.assertEqual(r["exitcode"],1);self.assertTrue(all(a["status"]=="error" for k,a in r["arms"].items() if k!="control"))
        self.assertIn("unexpected input fields",r["stderr"])

if __name__=="__main__":unittest.main()
