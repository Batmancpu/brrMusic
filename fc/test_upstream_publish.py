#!/usr/bin/env python3
"""Exercise the real publisher against a bare Git remote and a fake release API.
The fake APK never leaves the temporary test directory."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS=Path(__file__).resolve().parent
GH=r"""#!/usr/bin/env python3
import json,os,sys,subprocess
from pathlib import Path
a=sys.argv[1:]
p=Path(os.environ["FAKE_RELEASE_STATE"])
s=json.loads(p.read_text())
def save():
    p.write_text(json.dumps(s))
def emit(x):
    print(json.dumps(x))
def arg(k):
    return a[a.index(k)+1]
method=arg("--method") if "--method" in a else "GET"
url=next(x for x in a if x.startswith("repos/"))
d=s.get("draft")
if url.endswith("/releases/latest"):
    print(s["latest"])
elif "/releases?per_page=100" in url:
    if "--jq" in a:
        if d: print(d["id"])
    else: emit([d] if d else [])
elif url.endswith("/releases") and method=="POST":
    fields=dict(x.split("=",1) for i,x in enumerate(a) if i and a[i-1] in ("-f","-F"))
    s["draft"]={"id":1,"draft":True,"tag_name":fields["tag_name"],"target_commitish":fields["target_commitish"],"assets":[]}
    save();print(1)
elif url.endswith("/releases/1") and method=="GET":
    emit(d)
elif url.endswith("/releases/1") and method=="PATCH":
    if os.getenv("FAIL_PATCH")=="1": sys.exit(1)
    d["draft"]=False
    s["latest"]=d["tag_name"]
    subprocess.run(["git","--git-dir",os.environ["FAKE_REMOTE"],"update-ref","refs/tags/"+d["tag_name"],d["target_commitish"]],check=True)
    save();emit(d)
elif "/releases/tags/" in url:
    emit({"tag_name":s["previous"]})
else:
    raise SystemExit("Unexpected mock request: "+str(a))
"""
CURL=r"""#!/usr/bin/env python3
import hashlib,json,os,sys
from pathlib import Path
a=sys.argv[1:]
p=Path(os.environ["FAKE_RELEASE_STATE"])
s=json.loads(p.read_text())
if os.getenv("FAIL_UPLOAD")=="1": sys.exit(1)
f=Path(a[a.index("--data-binary")+1][1:])
name=a[-1].split("?name=")[1]
s["draft"]["assets"]=[{"id":2,"name":name,"state":"uploaded","size":f.stat().st_size,"digest":"sha256:"+hashlib.sha256(f.read_bytes()).hexdigest()}]
p.write_text(json.dumps(s))
print("{}")
"""
class Publisher(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        root=Path(self.tmp.name)
        self.p=root/"repo"; self.p.mkdir()
        self.remote=root/"remote.git"
        self.run_dir=root/"runner"; self.run_dir.mkdir()
        self.out=self.run_dir/"fc-candidate"; self.out.mkdir()
        self.state=root/"state.json"
        self.previous="v16.2.9.1"; self.tag="v16.2.9.2"
        self.state.write_text(json.dumps({"latest":self.previous,"previous":self.previous,"draft":None}))
        self.bin=root/"bin"; self.bin.mkdir()
        for name,body in (("gh",GH),("curl",CURL)):
            f=self.bin/name;f.write_text(body);f.chmod(0o755)
        self.git("init","-b","main")
        self.git("config","user.name","test")
        self.git("config","user.email","test@example.invalid")
        (self.p/"fc").mkdir()
        shutil.copy(SCRIPTS/"main-publish.sh",self.p/"fc/main-publish.sh")
        (self.p/"fc/version.properties").write_text("versionCode=98\nversionName=16.2.9.1\n")
        (self.p/"fc/upstream-checkpoint.json").write_text("{}")
        self.git("add",".");self.git("commit","-m","base")
        self.base=self.git("rev-parse","HEAD")
        subprocess.run(["git","init","--bare",str(self.remote)],check=True,capture_output=True)
        self.git("remote","add","origin",str(self.remote))
        self.git("push","origin","main")
        self.git("checkout","-b","fc-candidate")
        (self.p/"fc/version.properties").write_text("versionCode=99\nversionName=16.2.9.2\n")
        (self.p/"fc/upstream-checkpoint.json").write_text(json.dumps({"synced":self.base,"released":self.base}))
        self.git("add",".");self.git("commit","-m","release")
        self.candidate=self.git("rev-parse","HEAD")
        self.tree=self.git("rev-parse","HEAD^{tree}")
        self.git("bundle","create",str(self.out/"candidate.bundle"),"refs/heads/fc-candidate","^"+self.base)
        self.git("checkout","main");self.git("branch","-D","fc-candidate")
        meta={"base":self.base,"candidate":self.candidate,"tree":self.tree,"upstream":self.base,"stable":"v16.2.9","previous":self.previous,"versionName":"16.2.9.2","versionCode":99,"previousCode":98,"release":True}
        (self.out/"candidate.json").write_text(json.dumps(meta))
        (self.out/"previous.json").write_text("{}")
        self.apk=self.out/("brrMusic-"+self.tag+".apk")
        self.apk.write_bytes(b"fake verified signed apk -- never published")
        self.checksums()
    def tearDown(self):
        self.tmp.cleanup()
    def git(self,*a):
        return subprocess.check_output(["git",*a],cwd=self.p,text=True,stderr=subprocess.DEVNULL).strip()
    def checksums(self):
        names=[self.apk.name,"candidate.json","candidate.bundle","previous.json"]
        (self.out/"SHA256SUMS").write_text("".join(hashlib.sha256((self.out/n).read_bytes()).hexdigest()+"  "+n+"\n" for n in names))
    def run_publish(self,**flags):
        env=dict(os.environ,PATH=str(self.bin)+os.pathsep+os.environ["PATH"],RUNNER_TEMP=str(self.run_dir),GITHUB_REPOSITORY="test/test",GITHUB_RUN_ID="123",GH_TOKEN="mock",FAKE_RELEASE_STATE=str(self.state),FAKE_REMOTE=str(self.remote),**flags)
        return subprocess.run(["bash","fc/main-publish.sh"],cwd=self.p,env=env,text=True,capture_output=True)
    def remote_main(self):
        return self.git("ls-remote","origin","refs/heads/main").split()[0]
    def assert_published(self,result):
        self.assertEqual(result.returncode,0,result.stdout+"\n"+result.stderr)
        self.assertEqual(json.loads(self.state.read_text())["latest"],self.tag)
        self.assertEqual(self.remote_main(),self.candidate)
        self.assertEqual(self.git("ls-remote","origin","refs/tags/pending-release/123"),"")
        self.assertEqual(self.git("ls-remote","origin","refs/tags/"+self.tag).split()[0],self.candidate)
    def test_success(self):
        self.assert_published(self.run_publish())
    def test_failed_upload_reuses_exact_candidate(self):
        result=self.run_publish(FAIL_UPLOAD="1")
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(self.remote_main(),self.base)
        self.assertTrue(self.git("ls-remote","origin","refs/tags/pending-release/123"))
        self.assert_published(self.run_publish(PENDING_RUN="123"))
    def test_failed_publication_retries_without_new_version(self):
        result=self.run_publish(FAIL_PATCH="1")
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(self.remote_main(),self.candidate)
        self.assertTrue(json.loads(self.state.read_text())["draft"]["draft"])
        self.assert_published(self.run_publish(PENDING_RUN="123"))
    def test_corrupt_asset_never_promoted(self):
        self.assertNotEqual(self.run_publish(FAIL_UPLOAD="1").returncode,0)
        s=json.loads(self.state.read_text())
        s["draft"]["assets"]=[{"id":2,"name":self.apk.name,"state":"uploaded","size":123,"digest":"sha256:"+"0"*64}]
        self.state.write_text(json.dumps(s))
        self.assertNotEqual(self.run_publish(PENDING_RUN="123").returncode,0)
        self.assertEqual(self.remote_main(),self.base)
        self.assertEqual(json.loads(self.state.read_text())["latest"],self.previous)
    def test_tampered_artifact_never_stages_release(self):
        self.apk.write_bytes(b"tampered")
        self.assertNotEqual(self.run_publish().returncode,0)
        self.assertEqual(self.remote_main(),self.base)
        self.assertIsNone(json.loads(self.state.read_text())["draft"])
if __name__=="__main__":
    unittest.main()
