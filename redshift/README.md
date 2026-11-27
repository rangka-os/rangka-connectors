# redshift: Amazon Redshift Data API

**Status: signing is real, actions are still experimental.** `auth.sign` (AWS Signature Version 4, service `redshift-data`)
needs the rangka-os release that carries contract 0077. `actions:` stays empty for one reason: the kernel overwrites every
request's Content-Type with `application/json` (checked in `call.go` on the 0077 branch: still true), while the Data API is an AWS
JSON 1.1 service (`X-Amz-Target` plus `application/x-amz-json-1.1` in the AWS SDKs). The AWS pages read for this connector do
not say whether `application/json` is accepted, and nothing was run against AWS, so no action is promoted.
Do not enter AWS keys yet: nothing runs.

## What it would do
Export Rangka data (sales, invoices, stock moves) into Redshift for BI, and run read queries, over the Data API.

| | Name | Data API operation |
| --- | --- | --- |
| Experimental action | `execute_statement` | ExecuteStatement: one SQL, `Parameters` `[{name, value}]` (string values, `:name` in the SQL), `ClientToken` |
| Experimental action | `describe_statement` | DescribeStatement: `Status` SUBMITTED, PICKED, STARTED, FINISHED, ABORTED, FAILED |
| Experimental action | `get_statement_result` | GetStatementResult: `Records` as typed Field unions, `NextToken` |
| Experimental action | `batch_execute_statement` | BatchExecuteStatement: up to 40 SQLs, one transaction by default |

**Never join input into the SQL text** (SQL injection): use `Parameters`. Money as BIGINT whole rupiah. ExecuteStatement is
asynchronous: poll DescribeStatement until FINISHED, then read GetStatementResult. `WithEvent` sends to EventBridge, not to a webhook.

Provisioned vs Serverless: a cluster uses `ClusterIdentifier`; Serverless uses `WorkgroupName`. Both need `Database` and one of
temporary credentials (`DbUser` for a cluster as database user, derived from the IAM identity otherwise) or `SecretArn` (Secrets Manager).
IAM permissions: `redshift-data:*` plus the credential permission for the set-up: `redshift-serverless:GetCredentials`
(Serverless), `redshift:GetClusterCredentials` (`DbUser`) or `redshift:GetClusterCredentialsWithIAM` (IAM identity).

## Regions
`hosts:` lists `redshift-data.<region>.amazonaws.com` for ap-southeast-1, ap-southeast-3 (Jakarta), ap-southeast-2, ap-south-1,
ap-northeast-1, us-east-1, us-west-2, eu-west-1 and eu-central-1. Another region needs its host added to `hosts:` (no
region-derived hosts in the kernel).

## What 0077 closed, and what is left
- Closed: SigV4 (`auth.sign`, `X-Amz-Target` is a signed header, `session_token` for temporary credentials), regional hosts.
- Left: **Content-Type** (`experimental.content_type`). Either a real account shows that `application/json` is accepted
  (then move the four actions to `actions:`, each with `headers: {X-Amz-Target: RedshiftData.<Operation>}`), or the kernel
  keeps an action's own Content-Type. Contract 0077 notes that SigV4 does not sign Content-Type, so the signature stays valid
  either way.
- `X-Amz-Target: RedshiftData.<Operation>` was not read on a page of the AWS docs; confirm before building.

## Sources
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_ExecuteStatement.html
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_BatchExecuteStatement.html
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_DescribeStatement.html
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_GetStatementResult.html
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_Field.html
