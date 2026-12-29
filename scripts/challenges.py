"""Makes src/content/challenges.json from the reference results in tests/fixtures. Run: python scripts/challenges.py"""
import json
r = json.load(open('tests/fixtures/reference.json')); m = json.load(open('tests/fixtures/more.json'))
P = lambda c: {k: c[k] for k in ('gNa', 'gK', 'gL', 'I')}
C = {c['id']: c for c in r['cases']}; v = r['versions']; S = f"SciPy {v['scipy']}"
def hh(i, title, q):
    c = C[i]; o = [{'by': S + ', LSODA, relative tolerance 1e-11', 'spikes': c['spikes']}]
    if c.get('brian2'): o.append({'by': f"Brian2 {v['brian2']}", 'spikes': c['brian2'] if isinstance(c['brian2'], list) else c['brian2']['spikes']})
    if c.get('neuron'): o.append({'by': f"NEURON {v['neuron']}", 'spikes': c['neuron'] if isinstance(c['neuron'], list) else c['neuron']['spikes']})
    return {'id': 'hh-' + i, 'model': 'hh', 'title': title, 'question': q, 'params': P(c), 'reference': o, 'tolerance': 0.01, 'paper': ['Hodgkin and Huxley, 1952', '10.1113/jphysiol.1952.sp004764']}
A = lambda i, title, q: {'id': f'adex-{i}', 'model': 'adex', 'title': title, 'question': q, 'params': m['adex'][i]['p'], 'reference': [{'by': S + ', DOP853, relative tolerance 1e-11', 'spikes': m['adex'][i]['spikes']}], 'tolerance': 0.05, 'paper': ['Brette and Gerstner, 2005', '10.1152/jn.00686.2005']}
X = lambda i, title, q: {'id': f'cortex-{i}', 'model': 'cortex', 'title': title, 'question': q, 'params': m['cortex'][i]['p'], 'reference': [{'by': S + ', LSODA, relative tolerance 1e-10', 'spikes': m['cortex'][i]['spikes']}], 'tolerance': 0.2, 'paper': ['Pospischil and colleagues, 2008', '10.1007/s00422-008-0263-8']}
out = [hh('reference', 'A squid axon under steady current', 'Do four different programs give the same spikes?'), hh('k-down-20', 'The same axon with a fifth less potassium current', 'Does the axon fire faster in every program?'),
       A(0, 'A neuron that slows down', 'Does the pause between spikes grow the same way?'), A(3, 'A neuron with a steady rhythm', 'Its adaptation is fast. Does the even beat come out the same?'),
       X(0, 'A cortical neuron with M-current', 'Is the number of spikes the same?'), X(1, 'The cortical neuron without M-current', 'How many more spikes appear when M-current is gone?')]
json.dump(out, open('src/content/challenges.json', 'w'), separators=(',', ':')); print([(c['id'], [len(q['spikes']) for q in c['reference']]) for c in out])
