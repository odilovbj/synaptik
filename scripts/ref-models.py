"""Reference values for the regression tests, from statsmodels. Run: python scripts/ref-models.py > tests/fixtures/models.json"""
import json, numpy as np, statsmodels.api as sm
rng = np.random.default_rng(7)
out = {}
# multiple linear regression
n = 80
x1 = rng.normal(0, 1, n); x2 = rng.normal(2, 1.5, n); x3 = 0.7 * x1 + rng.normal(0, 0.5, n)
y = 1.2 + 2.0 * x1 - 0.8 * x2 + 0.4 * x3 + rng.normal(0, 1.0, n)
X = sm.add_constant(np.column_stack([x1, x2, x3])); m = sm.OLS(y, X).fit()
vif = []
for j in range(3):
    others = sm.add_constant(np.column_stack([v for q, v in enumerate([x1, x2, x3]) if q != j]))
    vif.append(1 / (1 - sm.OLS([x1, x2, x3][j], others).fit().rsquared))
out['linear'] = {'y': y.tolist(), 'x': [x1.tolist(), x2.tolist(), x3.tolist()],
                 'b': m.params.tolist(), 'se': m.bse.tolist(), 't': m.tvalues.tolist(), 'p': m.pvalues.tolist(),
                 'r2': m.rsquared, 'adj': m.rsquared_adj, 'f': m.fvalue, 'fp': m.f_pvalue, 'sigma': float(np.sqrt(m.mse_resid)),
                 'ci': m.conf_int().tolist(), 'vif': vif}
# logistic regression
n = 200
a = rng.normal(0, 1, n); b = rng.binomial(1, 0.4, n).astype(float)
lin = -0.5 + 1.3 * a - 0.9 * b; pr = 1 / (1 + np.exp(-lin)); yy = rng.binomial(1, pr).astype(float)
Xl = sm.add_constant(np.column_stack([a, b])); g = sm.Logit(yy, Xl).fit(disp=0)
pred = g.predict(Xl)
out['logit'] = {'y': yy.tolist(), 'x': [a.tolist(), b.tolist()], 'b': g.params.tolist(), 'se': g.bse.tolist(),
                'z': g.tvalues.tolist(), 'p': g.pvalues.tolist(), 'll': g.llf, 'll0': g.llnull, 'r2': g.prsquared,
                'lrp': g.llr_pvalue, 'accuracy': float(((pred >= 0.5).astype(float) == yy).mean())}
print(json.dumps(out))
