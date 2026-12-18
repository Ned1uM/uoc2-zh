"""Suggest Chinese soft breaks at punctuation, preserving line counts. Never rewrite the source batches."""
import re
def layout(en,t):
 if (t.count('\n'),t.endswith('\n'))==(en.count('\n'),en.endswith('\n')):return t
 if '\n\n' in en or '\n\n' in t or '//' in en or '\n' in t.strip('\n') or t.startswith('\n'):return t
 s=t.rstrip('\n');count=len(en.splitlines())
 if count<1 or len(s)<count*4:return t
 target=len(s)/count
 cuts=[0]
 for j in range(1,len(s)):
  if s[j-1] in '。！？；，、：”）…' and s[j] not in '。；，、：”）…':cuts.append(j)
  elif s[j] in '而但并或却就再又在为从将向把让若当如须这只仍且其该也可到与及和对使以已后需' and s[j-1] not in '（“第0123456789':cuts.append(j)
 cuts.append(len(s))
 dp={0:(0,[])}
 for i in range(count):
  nd={}
  for b in cuts[1:]:
   if (i==count-1)!=(b==len(s)):continue
   options=[(v+(b-a-target)**2+(0 if s[b-1] in '。！？；，：”）…' else target*1.7),path+[s[a:b]]) for a,(v,path) in dp.items() if max(3,target*.28)<=b-a<=target*1.8]
   if options:nd[b]=min(options)
  dp=nd
 if len(s) not in dp:return t
 out='\n'.join(dp[len(s)][1])+('\n' if en.endswith('\n') else '')
 assert out.replace('\n','')==t.replace('\n','')
 return out
