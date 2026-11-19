"""Object storage: put bytes, sign GET URLs. S3-compatible (MinIO locally). PROJECT_SPECS §12."""

from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from django.conf import settings

SIGNED_URL_TTL_SECONDS = 300


def _client(endpoint: str = "") -> Any:
    return boto3.client(
        "s3",
        endpoint_url=endpoint or settings.AWS_S3_ENDPOINT_URL or None,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID or "unset",
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY or "unset",
        region_name="ap-south-1",
        config=Config(signature_version="s3v4"),
    )


def put_object(key: str, data: bytes, content_type: str, *, bucket: str | None = None) -> None:
    """`bucket` overrides the default document bucket — backups keep their own (§12).
    A missing bucket is created on first use so a fresh deployment needs no console step."""
    client = _client()
    name = bucket or settings.AWS_STORAGE_BUCKET_NAME
    params = {"Bucket": name, "Key": key, "Body": data, "ContentType": content_type}
    try:
        client.put_object(**params)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "NoSuchBucket":
            raise
        client.create_bucket(Bucket=name)
        client.put_object(**params)


def get_object(key: str) -> bytes:
    body = _client().get_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=key)["Body"]
    return bytes(body.read())


def signed_get_url(key: str, ttl: int = SIGNED_URL_TTL_SECONDS) -> str:
    """Presigned URL, computed locally — no network call. Signed for the endpoint the
    *browser* uses (S3_PUBLIC_ENDPOINT_URL) when that differs from the API's own."""
    url: str = _client(settings.AWS_S3_PUBLIC_ENDPOINT_URL).generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.AWS_STORAGE_BUCKET_NAME, "Key": key},
        ExpiresIn=ttl,
    )
    return url


def delete_object(key: str) -> None:
    _client().delete_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=key)
