# IRIDE S3 bucket helper

Use this helper from the Ubuntu WSL environment. It configures MinIO aliases for
the IRIDE bucket environments. The development deployment uses the `int`
environment and alias `iride-int`.

## Credentials

The helper reads credentials from:

```text
~/.config/iride-s3/credentials.env
```

Create the directory and file in WSL, then add the endpoint and available
environment credentials:

```dotenv
IRIDE_S3_ENDPOINT="https://<your-s3-endpoint>"
IRIDE_INT_ACCESS_KEY="<int-access-key>"
IRIDE_INT_SECRET_KEY="<int-secret-key>"
IRIDE_UAT_ACCESS_KEY="<uat-access-key>"
IRIDE_UAT_SECRET_KEY="<uat-secret-key>"
IRIDE_PROD_ACCESS_KEY="<prod-access-key>"
IRIDE_PROD_SECRET_KEY="<prod-secret-key>"
```

Restrict access to the file:

```bash
mkdir -p ~/.config/iride-s3
chmod 600 ~/.config/iride-s3/credentials.env
```

Keep real credentials outside the repository.

## Install MinIO Client

Make sure MinIO's `mc` client is installed in WSL and on your `PATH`:

```bash
mc --version
```

## Configure aliases

From the WSL checkout:

```bash
cd ~/IRIDE/tools
python3 workflows/operations/buckets/iride_buckets.py setup
```

The helper creates `iride-int`, `iride-uat` and `iride-prod` for credentials
that are present in the credentials file.

## List buckets and files

```bash
python3 workflows/operations/buckets/iride_buckets.py list int
python3 workflows/operations/buckets/iride_buckets.py list uat
python3 workflows/operations/buckets/iride_buckets.py list prod
```

To list a bucket or prefix:

```bash
python3 workflows/operations/buckets/iride_buckets.py list int <bucket-name>/<prefix>/
```

## Download or upload

```bash
python3 workflows/operations/buckets/iride_buckets.py download int <bucket>/<path/file> ~/Downloads/
python3 workflows/operations/buckets/iride_buckets.py upload int ./file.zip <bucket>/<path>/
```

Use `prod` for production reads. Upload to production only when authorized.

The helper also supports `sync-down`, `sync-up` and `find`. Run the script with
`--help` to see their arguments. Confirm the bucket name and required access
with your team.
