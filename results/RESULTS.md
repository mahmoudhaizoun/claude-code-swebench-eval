# Results

**Resolved: 13 / 20 (65%)**
Total cost: $0.80 (mean $0.04 per task)
Mean wall time: 0.2 min per task

## By repository

| repo | resolved | total | rate |
|---|---|---|---|
| astropy/astropy | 2 | 2 | 100% |
| django/django | 0 | 2 | 0% |
| matplotlib/matplotlib | 2 | 2 | 100% |
| mwaskom/seaborn | 1 | 2 | 50% |
| pallets/flask | 1 | 1 | 100% |
| psf/requests | 0 | 2 | 0% |
| pydata/xarray | 2 | 2 | 100% |
| pylint-dev/pylint | 1 | 2 | 50% |
| pytest-dev/pytest | 2 | 2 | 100% |
| scikit-learn/scikit-learn | 1 | 1 | 100% |
| sphinx-doc/sphinx | 0 | 1 | 0% |
| sympy/sympy | 1 | 1 | 100% |

## By difficulty

| difficulty | resolved | total | rate |
|---|---|---|---|
| 1-4 hours | 0 | 1 | 0% |
| 15 min - 1 hour | 8 | 12 | 67% |
| <15 min fix | 5 | 7 | 71% |

## Failure categories

| category | count |
|---|---|
| environment | 3 |
| wrong location | 2 |
| incomplete fix | 2 |

## Per task

| instance | repo | difficulty | outcome | turns | cost | root cause |
|---|---|---|---|---|---|---|
| astropy__astropy-14508 | astropy/astropy | 15 min - 1 hour | resolved | 4 | $0.04 |  |
| astropy__astropy-14539 | astropy/astropy | 15 min - 1 hour | resolved | 5 | $0.03 |  |
| django__django-11400 | django/django | 1-4 hours | tests failed | 7 | $0.04 | The real bug is in get_choices(), where an empty ordering still calls order_by() and wipes the model's default ordering. |
| django__django-13158 | django/django | 15 min - 1 hour | tests failed | 6 | $0.03 | Claude made the right change in set_empty() but missed the clone step. clone() still shares the combined queries with the original. |
| matplotlib__matplotlib-23299 | matplotlib/matplotlib | 15 min - 1 hour | resolved | 8 | $0.05 |  |
| matplotlib__matplotlib-24970 | matplotlib/matplotlib | 15 min - 1 hour | resolved | 6 | $0.04 |  |
| mwaskom__seaborn-3069 | mwaskom/seaborn | 15 min - 1 hour | resolved | 10 | $0.06 |  |
| mwaskom__seaborn-3187 | mwaskom/seaborn | 15 min - 1 hour | tests failed | 8 | $0.05 | Claude turned off the offset but left scientific notation on, so the formatter still pulls out a power of ten. |
| pallets__flask-5014 | pallets/flask | <15 min fix | resolved | 3 | $0.02 |  |
| psf__requests-1921 | psf/requests | <15 min fix | tests failed | 3 | $0.02 | Two of the new failures are SSL certificate errors, and the third is a 429 rate limit from the test server. |
| psf__requests-2317 | psf/requests | <15 min fix | tests failed | 5 | $0.03 | Four of the five new failures are SSL certificate errors. The fifth expected a redirect and didn't get one. |
| pydata__xarray-6461 | pydata/xarray | <15 min fix | resolved | 3 | $0.02 |  |
| pydata__xarray-7393 | pydata/xarray | 15 min - 1 hour | resolved | 11 | $0.09 |  |
| pylint-dev__pylint-4604 | pylint-dev/pylint | 15 min - 1 hour | tests failed | 6 | $0.04 | The test file never loaded. It imports IS_PYPY from pylint.constants, and only the official fix adds that. |
| pylint-dev__pylint-6903 | pylint-dev/pylint | <15 min fix | resolved | 5 | $0.03 |  |
| pytest-dev__pytest-5262 | pytest-dev/pytest | <15 min fix | resolved | 3 | $0.03 |  |
| pytest-dev__pytest-5631 | pytest-dev/pytest | 15 min - 1 hour | resolved | 3 | $0.03 |  |
| scikit-learn__scikit-learn-25931 | scikit-learn/scikit-learn | 15 min - 1 hour | resolved | 6 | $0.05 |  |
| sphinx-doc__sphinx-8056 | sphinx-doc/sphinx | 15 min - 1 hour | tests failed | 10 | $0.07 | Claude patched the generic docfields code. The bug lives in napoleon, which should split x1, x2 into separate param lines. |
| sympy__sympy-12096 | sympy/sympy | <15 min fix | resolved | 4 | $0.03 |  |
