# AI Document Processing API with FastAPI

Upload a text PDF, get a job ID immediately, and poll for the summary. This is a local demo intended for a trusted local operator and synthetic documents.

## Run it

From this folder, start Docker Desktop and run:

```bash
docker compose up --build -d
docker compose logs -f api worker
```

Open http://127.0.0.1:8000/docs and use POST /documents. Use the included synthetic PDF to try the full flow.

```bash
curl -i -F 'file=@examples/sample.pdf' http://127.0.0.1:8000/documents
curl http://127.0.0.1:8000/jobs/REPLACE_WITH_JOB_ID
python3 smoke.py examples/sample.pdf
```

The smoke test expects a 202 and a nonempty completed result. Default demo mode returns a labeled text excerpt. For real summarization, create a local .env with SUMMARY_MODE=gemini and GEMINI_API_KEY set, then recreate the worker with docker compose up -d worker. GEMINI_MODEL can override the default. Gemini receives extracted document text, so use synthetic data. Stop services with docker compose down. The database volume persists.

Run the unit and API tests with `docker compose run --rm --no-deps -v "$PWD/test_app.py:/app/test_app.py:ro" api python -m unittest -v`. These exercise validation, the HTTP contract, and demo mode with a mocked database. The smoke test checks the actual database and worker.

## Follow one request through the code

1. **Submit.** FastAPI accepts multipart PDF bytes, checks the size and signature, and creates a UUID. Locally the bytes and queue row commit together in PostgreSQL. AWS mode uploads to S3 before creating the row. HTTP 202 and Location tell the caller where to poll.
2. **Claim.** The separate worker atomically selects an available row and updates its state with an attempt number and five-minute lease. PostgreSQL skips rows another worker is locking. The transaction commits before PDF extraction or the provider call.
3. **Process.** pypdf extracts text. Corrupt, encrypted, oversized-by-page-count, and textless PDFs fail with a client-readable reason. The Gemini path sends the text with an instruction to summarize it and returns a bounded response.
4. **Finish.** Success saves the summary. Other processing errors have up to three attempts. If a worker exits mid-job, another worker can reclaim it after the lease expires. The attempt number prevents stale writes after a newer claim. Local PDF bytes are removed on terminal states.
5. **Investigate.** Use the job ID in the API and worker logs to follow transitions. The app logs error types and attempts without logging the PDF, summary, or key. A 202 confirms queue acceptance. A job failure is represented in the job response.

## Optional AWS infrastructure

The Terraform in infra/ creates an EC2 host in a supplied existing subnet, a private S3 bucket, a bucket-prefix-scoped instance role, and SSM access. It does not install Docker or deploy the app. Use a subnet with outbound HTTPS access to AWS services, the image registry, and Gemini if enabled. Verify the plan with your sandbox account before applying. Running infrastructure can incur charges.

```bash
terraform -chdir=infra init
terraform -chdir=infra validate
terraform -chdir=infra plan -var region=us-east-1 -var subnet_id=subnet-REPLACE -var bucket_name=REPLACE_WITH_UNIQUE_NAME
```

After provisioning, stage the project and install Docker with Compose on the EC2 host through your approved setup. Set DOCUMENT_BUCKET to the Terraform output and AWS_DEFAULT_REGION to your region. Use SSM port forwarding to localhost:8000. Both containers use the instance role, so both inherit read and write access to the upload prefix. The bucket expires uploads after seven days. Empty it before destroying the infrastructure.

## Boundaries worth discussing

- A lease gives at-least-once execution. If a worker calls Gemini then loses its lease before saving, another worker can call Gemini again. Client retries can also create duplicate jobs. A production API would use client idempotency keys and track duplicate provider calls.
- S3 and PostgreSQL have no shared transaction. An upload can exist without a job if the insert fails. Lifecycle expiry bounds retention. A production reconciler could remove orphans sooner.
- The 5 MiB application check happens after the multipart parser receives the upload. A public service needs a body limit at ingress, authentication, per-tenant authorization, quotas, and isolation for PDF parsing.
- Scanned PDFs need OCR. An 80,000-character cap is a simple bound, separate from token counting. The model can hallucinate or follow document instructions despite the prompt. Treat summaries as untrusted output.
- The demo stores summaries until the database is cleaned up. Production needs explicit retention, tenant isolation, migrations, metrics, and alerts.
