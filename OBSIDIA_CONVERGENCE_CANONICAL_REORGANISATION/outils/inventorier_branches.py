"""Inventaire des branches et étiquettes : lecture seule. Usage : python -I inventorier_branches.py [commit de réunion]"""
import subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
def g(*a): return subprocess.run(["git", *a], capture_output=True, text=True, encoding="utf-8").stdout.strip()
ref = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
publies = set(g("rev-list", "--remotes=origin").split())
connus = set(g("rev-list", ref).split())
lignes = {}
for l in g("for-each-ref", "--format=%(refname)|%(objectname)|%(*objectname)|%(committerdate:short)|%(contents:subject)", "refs/heads", "refs/remotes/origin", "refs/tags").splitlines():
    n, s, p, d, t = l.split("|", 4); s = p or s
    if n.endswith("/HEAD"): continue
    genre, court = ("GitHub", n[20:]) if n.startswith("refs/remotes/") else ("poste", n[11:]) if n.startswith("refs/heads/") else ("étiquette", n[10:])
    lignes.setdefault((court, s), [d, t.replace("|", "/")[:90], set()])[2].add(genre)
print("| Branche ou étiquette | Commit | Date | Où | Sur GitHub | Contenue dans la réunion | Objet |\n|---|---|---|---|---|---|---|")
for (n, s), (d, t, w) in sorted(lignes.items(), key=lambda x: (x[1][0], x[0][0])):
    print(f"| `{n}` | `{s[:7]}` | {d} | {' + '.join(sorted(w))} | {'oui' if s in publies else 'NON'} | {'oui' if s in connus else 'NON'} | {t} |")
