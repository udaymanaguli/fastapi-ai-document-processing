"""Exercise HTTP, PostgreSQL, and the worker using an explicitly supplied text PDF."""
import argparse
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

parser = argparse.ArgumentParser()
parser.add_argument("pdf", type=Path)
args = parser.parse_args()
base = "http://127.0.0.1:8000"
boundary = "document-smoke-test-boundary"
prefix = (
    f"--{boundary}\r\n"
    'Content-Disposition: form-data; name="file"; filename="sample.pdf"\r\n'
    "Content-Type: application/pdf\r\n\r\n"
)
data = prefix.encode() + args.pdf.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
request = Request(base + "/documents", data=data, headers={
    "Content-Type": f"multipart/form-data; boundary={boundary}",
})
with urlopen(request, timeout=15) as response:
    assert response.status == 202
    location = response.headers["Location"]

deadline = time.monotonic() + 90
while time.monotonic() < deadline:
    with urlopen(base + location, timeout=10) as response:
        job = json.load(response)
    if job["state"] == "completed" and job["summary"]:
        print(f"PASS: {job['id']} completed with a summary")
        break
    if job["state"] == "failed":
        raise SystemExit(job["error"])
    time.sleep(1)
else:
    raise SystemExit("Job did not finish within 90 seconds")
