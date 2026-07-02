# Dad Joke API

A free, no-auth, serverless API for dad jokes. Single Lambda behind API Gateway, deployable in one command via AWS SAM. 1,100+ curated jokes bundled in the deploy artifact, stable content-hash IDs, gateway-level rate limiting, no database.


## Where is it hosted?

Feel free to access and play with a publicly hosted version at <https://dadjokes.bamboozledaardvark.com/> or fork this repo to create your own. 


## Endpoints

| Method | Path                  | Description                                                                                |
|--------|-----------------------|--------------------------------------------------------------------------------------------|
| GET    | `/`                   | HTML landing/docs page                                                                     |
| GET    | `/healthz`            | `{ ok, count, version }`                                                                   |
| GET    | `/api/jokes`          | Paginated list. Query: `limit` (1-200, default 50), `cursor` (id of last seen)             |
| GET    | `/api/jokes/random`   | A random joke                                                                              |
| GET    | `/api/jokes/{id}`     | Specific joke. IDs are stable 8-char content hashes (immutable, long cache-control)        |
| GET    | `/api/attribution`    | Source URLs and the no-ownership notice                                                    |

CORS is open (`*`) and only `GET`/`OPTIONS` are accepted.

## Project layout

```
dad-joke-api/
  template.yaml         SAM template (the whole stack)
  Makefile              convenience targets
  src/
    app.py              Lambda handler + landing-page HTML
    jokes.json          curated joke data (committed)
    requirements.txt    empty -- handler is stdlib-only
  scripts/
    seed_jokes.py       regenerates src/jokes.json from a curated master list
    curated_extra_jokes.json
                        source-attributed curated joke additions
    build_jokes.py      parses cached source threads into raw candidate JSON
    sources.json        attribution metadata
  tests/
    test_app.py         handler unit tests (no AWS required)
```

## Local development

You don't need AWS or SAM installed for development -- the handler is plain Python and exercised against synthetic API Gateway events.

```bash
make venv     # creates .venv and installs pytest
make test     # runs the test suite
make seed     # regenerate src/jokes.json
```

## Deploying

You'll need:

- An AWS account
- The [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html)
- The [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html)
- An IAM user (or SSO role) with permissions to deploy this stack -- see [IAM permissions](#iam-permissions) below

Configure a named local profile so this project's credentials stay isolated:

```bash
aws configure --profile dad-jokes
# region: us-east-1 (or your preferred)
```

Then:

```bash
make build           # sam build
make deploy-guided   # first-time deploy: prompts for stack name, region, etc.
make deploy          # subsequent deploys
```

`deploy-guided` writes `samconfig.toml` (gitignored). After that, `make deploy` is a one-shot.

The deploy outputs include `ApiUrl` -- the public HTTPS endpoint, e.g. `https://abc123.execute-api.us-east-1.amazonaws.com`.

### IAM permissions

The deploying identity needs:

- `cloudformation:*` (to manage the stack)
- `lambda:*`, `apigateway:*`, `logs:*`
- `iam:CreateRole`/`PassRole`/etc. scoped to roles named `dad-joke-api-*`
- `s3:*` scoped to the SAM-managed artifact bucket (`aws-sam-cli-managed-*`)

A starter inline policy is documented in the issue tracker / chat history; tighten as you see fit.

## Configuration

`template.yaml` exposes a few parameters you can override at deploy time:

| Parameter             | Default | Notes                                      |
|-----------------------|---------|--------------------------------------------|
| `StageName`           | `prod`  | API Gateway stage name                     |
| `ThrottleBurstLimit`  | `50`    | Burst rate limit (req)                     |
| `ThrottleRateLimit`   | `20`    | Sustained rate limit (req/s)               |
| `LogRetentionDays`    | `7`     | CloudWatch log retention                   |
| `LogLevel`            | `INFO`  | DEBUG / INFO / WARNING / ERROR             |

Override via `sam deploy --parameter-overrides ThrottleRateLimit=5` or in `samconfig.toml`.

## Cost

At hobby traffic levels (under ~1M requests/month) this should run **$0/month**:

- Lambda free tier (permanent): 1M requests + 400k GB-seconds/month
- API Gateway HTTP API: free for first 12 months up to 1M requests, then ~$1/M
- CloudWatch Logs: pennies at 7-day retention

The throttle defaults cap absolute worst-case spend even if someone hammers the API.

## Refreshing the joke list

If you want to expand the curated list:

1. Pull the body of a public r/dadjokes thread into `scripts/cache/<id>.txt` (Reddit's public endpoints now require OAuth, so this is manual), or collect candidates from a public API / permissively licensed joke dataset.
2. Run `python scripts/build_jokes.py scripts/cache/<id>.txt --out scripts/cache/<id>.candidates.json` to extract Reddit-thread candidates with content-hash IDs.
3. Hand-pick winners, lightly normalize them for distinctness, and add short one-off entries to `CURATED_JOKES` in `scripts/seed_jokes.py` or larger source-attributed batches to `scripts/curated_extra_jokes.json`.
4. Re-run `make seed` and `make test`.

## Attribution

These jokes were found on the interwebs -- specifically, public dad-joke APIs, permissively licensed joke datasets, and public threads on r/dadjokes -- then curated and lightly normalized for distinctness. **I do not claim authorship** of the underlying gags. Most are widely-circulated dad jokes shared by the community over the years.

If you authored one and want it removed or credited differently, please open an issue.
