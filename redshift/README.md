# redshift: Amazon Redshift Data API

**Status: research-grade Spec. `actions:` is empty: every call needs AWS SigV4 signing, which the kernel does not have (Task 18.1).**
Everything is under `experimental:` in `connector.rk`. Checked against nothing live (no AWS account).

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

## Needs from the kernel
- **AWS Signature Version 4** (service `redshift-data`, per-region): `experimental.sigv4`. Task 18.1.
- A regional host `redshift-data.<region>.amazonaws.com`.
- The endpoint host `redshift-data.<region>.amazonaws.com` is confirmed in the AWS endpoints reference. To verify before
  building: the `X-Amz-Target: RedshiftData.<Operation>` / `application/x-amz-json-1.1` headers follow the AWS JSON 1.1
  convention (AWS SDK service model) but were not on a page read for this note.

## Sources
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_ExecuteStatement.html
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_BatchExecuteStatement.html
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_DescribeStatement.html
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_GetStatementResult.html
- https://docs.aws.amazon.com/redshift-data/latest/APIReference/API_Field.html
