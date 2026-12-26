# Check of "what others switched to"

## Written before the first run (26 December 2026)

A pass means one of the accepted packages is among the suggestions shown (at most three). Packages that turn out not to be tracked are left out and named. Not in the list, because they were looked at while testing the idea: appdirs, toml, pytz, python-jose, nose, aioredis, pycrypto, fuzzywuzzy, passlib.

| Dropped | Accepted |
| --- | --- |
| pypdf2 | pypdf |
| slackclient | slack-sdk, slack-bolt |
| retrying | tenacity |
| ujson | orjson |
| chardet | charset-normalizer |
| python-levenshtein | levenshtein, rapidfuzz |
| pynvml | nvidia-ml-py |
| duckduckgo-search | ddgs |
| docopt | click, typer, docopt-ng |
| adal | msal, azure-identity |
| google-generativeai | google-genai |
| psycopg2 | psycopg, psycopg2-binary, asyncpg |
| tensorflow-gpu | tensorflow |
| boto | boto3 |
| pyopenssl | cryptography |
| sklearn | scikit-learn |
| pep8 | pycodestyle |
| pyqt5 | pyqt6, pyside6, pyside2, qtpy |

Controls, where no suggestion should be shown: numpy, six, setuptools, certifi.

The rule, also fixed before the run: a suggestion needs at least 5 different publishers that made the switch, at least 5% of the publishers that dropped the package, and to be added at least 5 times as often as it is added when any other dependency is dropped.

## Result (26 December 2026)

Six names in the list are not among the 2,000 tracked packages and were left out: pynvml, docopt, tensorflow-gpu, sklearn, pep8, pyqt5.

| Run | Known switches found | Controls with a wrong suggestion | Packages with a suggestion |
| --- | --- | --- | --- |
| Rule as fixed above | 11 of 12 | 0 of 4 | 164 |
| Plus: only releases that dropped at most 3 and added at most 3 dependencies | 11 of 12 | 1 of 4 | 146 |

The miss is adal in both runs: too few publishers dropped it.

**The second rule was added after seeing the first result**, so it is not covered by the promise at the top. Reading the full list showed pairs such as "jaraco-classes to pytest" and "s3transfer to setuptools". They come from projects that list their whole environment as dependencies and change dozens at a time. The limit of 3 was the first value tried. It removed those, and let one control through: certifi to pydantic (33 of 171 publishers). That was left in rather than adjusting the numbers until it disappeared.

The rule was not tuned beyond that. The second list still holds some pairs that are not replacements, such as "langchain-community to numpy", so the site says these are counts of what people did, not advice.

## All of PyPI, and two more rules (26 December 2026, later)

| Run | Known switches found | Controls with a wrong suggestion | Packages with a suggestion |
| --- | --- | --- | --- |
| Every dropped package, not only the 2,000 tracked, plus the two rules below | 16 of 18 | 1 of 4 | 292 |

All 18 names from the list at the top could now be tested, because a package no longer has to be tracked. The misses are adal and pep8. The control that still fails is certifi to pydantic.

**The new rules were added after reading the list**, so like the limit of 3 they are not covered by the promise at the top:

- **Only the main direction.** A pair is left out when more publishers went the other way. This removed pypdf to pypdf2 (5 publishers, against 83 who went from pypdf2 to pypdf, and pypdf2 has an unfixed advisory) and typer to click (48 against 112).
- **Not what came along.** A pair is left out when at least 80% of the publishers behind it added a stronger suggestion in the same release. This removed flask to uvicorn, which arrives with fastapi.

Together they removed 27 of 363 pairs. The 80% was the only value tried; no pair fell between 60% and 83%, among the tracked packages.

**Tried and not used:** comparing the descriptions of the two packages. Real switches such as peewee to sqlalchemy scored lower than wrong pairs such as flask to uvicorn, so no cut-off separates them.

What is left still holds some pairs that are not replacements, such as msrest to isodate and langchain-community to numpy.
