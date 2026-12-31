# Offline copy of the apps with their Google Fonts, and the default font of the machines the trajectories were recorded on.
# Without this the pages render differently (icon names appear as text, rows are taller), so recorded pixels hit the wrong element.
#   apps/       pilot/dl/inf/apps, with every fonts.googleapis.com stylesheet replaced by a local copy
#   sysfonts/   Noto Sans only (default on Amazon Linux 2023) plus a fontconfig file; mounted into the browser container
import os,re,glob,shutil,hashlib,urllib.request as U
os.chdir(os.path.dirname(os.path.abspath(__file__))); UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36'}
get=lambda u:U.urlopen(U.Request(u,headers=UA),timeout=60).read()
shutil.rmtree('apps',ignore_errors=True); shutil.copytree('../pilot/dl/inf/apps','apps'); n=0
for f in glob.glob('apps/*/**/*',recursive=True):
    if not f.endswith(('.html','.css')): continue
    s=open(f,encoding='utf8').read(); app='/'.join(f.split('/')[:2])
    for u in set(re.findall(r'https://fonts\.googleapis\.com/(?:css2?|icon)\?[^"\')\s]+',s)):
        os.makedirs(app+'/__fonts',exist_ok=True); css=get(u.replace('&amp;','&')).decode()
        for w in set(re.findall(r'https://fonts\.gstatic\.com/[^)]+',css)):
            p=hashlib.sha1(w.encode()).hexdigest()[:12]+'.'+w.rsplit('.',1)[1]; open(f'{app}/__fonts/{p}','wb').write(get(w)); css=css.replace(w,p); n+=1
        c=hashlib.sha1(u.encode()).hexdigest()[:12]+'.css'; open(f'{app}/__fonts/{c}','w').write(css); s=s.replace(u,'/__fonts/'+c)
    open(f,'w',encoding='utf8').write(s)
    if 'fonts.googleapis.com/' in s: print('left over in',f)
os.makedirs('sysfonts',exist_ok=True)
open('sysfonts/NotoSans.ttf','wb').write(get('https://raw.githubusercontent.com/google/fonts/main/ofl/notosans/NotoSans%5Bwdth,wght%5D.ttf'))
open('sysfonts/fonts.conf','w').write('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>/sysfonts</dir><cachedir>/tmp/fontconfig</cachedir>'
 '<alias><family>sans-serif</family><prefer><family>Noto Sans</family></prefer></alias></fontconfig>\n')
print(n,'font files')
