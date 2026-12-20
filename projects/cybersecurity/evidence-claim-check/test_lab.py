import json
import unittest
from lab import run


def c(cid, key, path, expected):
    return {"claim_id":cid,"row_id":key,"path":path,"equals":expected}

def bundle(records, claims):
    return {"text":json.dumps({"records":records,"claims":claims}),"files":[],"options":{}}


class Evidence(unittest.TestCase):
    def test_nested_escape_array_and_exact_types(self):
        out = run(bundle([{"id":"A","source":{"x/y":[{"~": True}]}}],[
            c("1","A","/source/x~1y/0/~0",True), c("2","A","/source/x~1y/0/~0",1),
            c("3","A","/source/x~1y/00",True), c("4","Q","/source",None)]))
        self.assertEqual([r["status"] for r in out["claims"]], ["supported","contradicted","missing_path","missing_row"])
        self.assertEqual(out["claims"][0]["source_record"],1)
        self.assertIsNone(out["claims"][3]["source_record"])

    def test_csv_types_and_null_exists(self):
        out = run({"text": 'name,count,active,empty\na,15,true,\n',"files":[],
                   "options":{"format":"csv","key_field":"name","csv_types":{"count":"integer","active":"boolean","empty":"null"},
                              "claims":[c("1","a","/count",15),c("2","a","/active","true"),
                                        {"claim_id":"3","row_id":"a","path":"/empty","op":"exists"}]}})
        self.assertEqual([r["status"] for r in out["claims"]], ["supported","contradicted","supported"])

    def test_duplicate_source_and_invalid_path(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            run(bundle([{"id":"A"},{"id":"A"}],[]))
        with self.assertRaisesRegex(ValueError, "~0"):
            run(bundle([{"id":"A"}],[c("1","A","/broken~2",True)]))

    def test_recursive_types_and_no_raw_value_leak(self):
        out = run(bundle([{"id":"A","data":{"a":[1,"do-not-echo"]}}],[c("1","A","/data",{"a":[True,"do-not-echo"]})]))
        self.assertEqual(out["claims"][0]["status"], "contradicted")
        self.assertNotIn("do-not-echo", json.dumps(out))
