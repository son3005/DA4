"""Final consistency scan of Manuscript_Template.tex after the Tầng-C corrections."""
import re

tex = open('Manuscript_Template.tex', encoding='utf-8').read()

print('=' * 74)
print('1. Numbers that were fabricated or mis-derived in the earlier draft')
print('=' * 74)
FABRICATED = {
    '67.32': 'unsourced mean speedup',
    '47.70': 'unsourced delay MAE',
    '95.79': 'unsourced accuracy',
    '0.76': 'unsourced delay MAE pair',
    '1.55': 'unsourced delay MAE pair',
    '89.62': 'unsourced Task+Res accuracy',
    '770.28': 'timeout ratio presented as speedup',
    '197.8': 'stale runtime total',
    '91.7': 'stale runtime total',
    '50.97': 'unsourced relative improvement',
}
for pat, why in FABRICATED.items():
    n = tex.count(pat)
    flag = 'OK  ' if n == 0 else 'FOUND'
    print(f'  [{flag}] {pat!r:10s} occurrences={n}   ({why})')

print()
print('=' * 74)
print('2. Claims that must now appear (corrective disclosures)')
print('=' * 74)
REQUIRED = {
    '84.83': 'alpha degeneracy: share of activities with Beta-PERT mean == planned duration',
    'skill': 'skill score against constant predictor',
    'objective regret': 'pruned-model quality loss',
    'Holm': 'multiple-comparison correction',
    'fold-isolated': 'fold-isolated pre-training (no leakage)',
    'LP-FT': 'linear-probe then fine-tune schedule',
    'strict subset': 'why pruned optimum is an upper bound',
    'not independent': 'why fold-level tests are invalid',
}
for pat, why in REQUIRED.items():
    n = tex.count(pat)
    flag = 'OK  ' if n > 0 else 'MISS'
    print(f'  [{flag}] {pat!r:18s} occurrences={n}   ({why})')

print()
print('=' * 74)
print('3. Structural check')
print('=' * 74)
for sec in ['INTRODUCTION', 'LITERATURE REVIEW', 'DATA AND METHODS',
            'RESULTS AND DISCUSSION', 'CONCLUSION', 'ETHICAL STATEMENT',
            'DECLARATION OF AI USE', 'CONFLICT OF INTEREST']:
    print(f'  {sec:26s} present={sec in tex}')

print()
print('=' * 74)
print('4. Figures / tables referenced vs present on disk')
print('=' * 74)
import os
for m in re.findall(r'\\input\{([^}]+)\}', tex):
    p = m if m.endswith('.tex') else m + '.tex'
    print(f'  [{"OK  " if os.path.exists(p) else "MISS"}] {p}')
for m in re.findall(r'\\includegraphics\[[^\]]*\]\{([^}]+)\}', tex):
    print(f'  [{"OK  " if os.path.exists(m) else "MISS"}] {m}')
