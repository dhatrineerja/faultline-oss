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
