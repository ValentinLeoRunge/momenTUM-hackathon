import re
from pathlib import Path
from urllib.parse import unquote,urlsplit
readme=Path('README.md')
links=re.findall(r'\]\(([^)]+)\)',readme.read_text())
missing=[url for url in links if not urlsplit(url).scheme and not (readme.parent/unquote(urlsplit(url).path)).exists()]
if missing:raise SystemExit('Missing README links: '+', '.join(missing))
print('All relative README links resolve')
