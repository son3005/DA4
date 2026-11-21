"""Verify every \\cite key in the manuscript resolves in references.bib."""
import re

tex = open('Manuscript_Template.tex', encoding='utf-8').read()
bib = open('references.bib', encoding='utf-8').read()

cited = set()
for m in re.findall(r'\\cite[a-zA-Z]*\{([^}]+)\}', tex):
    for k in m.split(','):
        k = k.strip()
        if k:
            cited.add(k)

keys = set(re.findall(r'@\w+\{([^,]+),', bib))
missing = sorted(cited - keys)
unused = sorted(keys - cited)

print('distinct cite keys in manuscript :', len(cited))
print('entries in references.bib        :', len(keys))
print('MISSING from .bib                :', missing if missing else 'none')
print('unused in .bib                   :', unused if unused else 'none')

# Also flag any leftover fabricated / inconsistent numbers in the manuscript.
CHECKS = {
    '67.32': 'unsourced average speedup',
    '0.0\\%': 'potential unsupported zero-gap claim',
    'synergistic': 'unsupported synergy wording',
    'outperform': 'overclaim wording',
    'statistically significant': 'overclaim wording',
    'preserving': 'unsupported optimality-preservation wording',
    'without objective degradation': 'unsupported quality claim',
}
print('\nResidual wording scan:')
for pat, why in CHECKS.items():
    n = tex.count(pat)
    print(f'  {pat!r:34s} occurrences={n:3d}   ({why})')
