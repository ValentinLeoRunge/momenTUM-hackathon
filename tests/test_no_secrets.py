"""Scan repository content for configured credentials without printing their values."""
import subprocess
from pathlib import Path
from dotenv import dotenv_values
from backend.config import ROOT

def test_private_config_stays_private():
    assert subprocess.run(["git","check-ignore","-q",".env"],cwd=ROOT).returncode==0
    assert not subprocess.check_output(["git","ls-files","--",".env"],cwd=ROOT)
    cfg=dotenv_values(ROOT/".env")
    secrets=[v.encode() for k,v in cfg.items() if v and k in {"PANGEAI_TOKEN","ANTHROPIC_API_KEY","OPENAI_API_KEY"}]
    if not secrets:return
    def clean(stream):
        # Preserve enough bytes from each chunk to find matches split across reads.
        keep=max(map(len,secrets))-1
        tail=b""
        while chunk:=stream.read(1024*1024):
            buf=tail+chunk
            if any(secret in buf for secret in secrets):return False
            tail=buf[-keep:] if keep else b""
        return True
    for p in (ROOT/"twin/dist").rglob("*"):
        if p.is_file():
            with p.open("rb") as f:
                if not clean(f):raise AssertionError("Built asset contains a configured credential")
    # git grep receives needles through stdin, never via argv or stdout.
    grep=subprocess.run(["git","grep","--cached","-q","-F","-f","-"],cwd=ROOT,input=b"\n".join(secrets)+b"\n",stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if grep.returncode!=1:raise AssertionError("The staged credential scan did not pass")
    with subprocess.Popen(["git","log","--all","--no-ext-diff","-p","--format=","--"],cwd=ROOT,stdout=subprocess.PIPE) as proc:
        if not clean(proc.stdout):raise AssertionError("Git history contains a configured credential")
        assert proc.wait()==0
