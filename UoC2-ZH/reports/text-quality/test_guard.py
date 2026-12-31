"""Exercise write protection via synthetic audit events only, with no file operations."""
import os
import sys
from baseline import ZH,HERE,WORK,STATUS,require

for target in (ZH/"reviews/R_adjudicate.jsonl",WORK,STATUS,HERE/"../.."/"reviews"/"sample.jsonl"):
    for event,args in (("open",(str(target),"w",os.O_CREAT | os.O_TRUNC | os.O_WRONLY)),
                       ("os.remove",(str(target),-1)),("os.rename",(str(HERE/"test"),str(target),-1,-1))):
        try:
            sys.audit(event,*args)
        except PermissionError as error:
            require(str(target.resolve()) in str(error),"拦截目标错误")
        else:
            raise AssertionError((target,event))

sys.audit("open",str(WORK),"r",os.O_RDONLY)
sys.audit("open",str(HERE/"t3/proposals.csv"),"w",os.O_WRONLY)
require(not ({p.stem for p in HERE.rglob("*.py")} & {p.stem for p in (ZH/"tools").glob("*.py")}),
        "专项脚本名与 tools 下同名模块冲突")
print("Protecting review inputs. No test files opened.")
