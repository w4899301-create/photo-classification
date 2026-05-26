import os
import uuid

from app.config import settings


def ensure_bucket():
    if settings.use_local_storage:
        os.makedirs(settings.local_storage_dir, exist_ok=True)
        return
    import boto3
    from botocore.client import Config
    from botocore.exceptions import ClientError

    client = boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4"),
    )
    try:
        client.head_bucket(Bucket=settings.s3_bucket)
    except ClientError:
        client.create_bucket(Bucket=settings.s3_bucket)


def upload_photo(content: bytes, content_type: str, extension: str) -> tuple[str, str]:
    key = f"submissions/{uuid.uuid4().hex}.{extension}"
    if settings.use_local_storage:
        ensure_bucket()
        rel = key.replace("/", os.sep)
        path = os.path.join(settings.local_storage_dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(content)
        url = f"{settings.s3_public_base_url.rstrip('/')}/{key}"
        return key, url

    import boto3
    from botocore.client import Config

    ensure_bucket()
    client = boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4"),
    )
    client.put_object(
        Bucket=settings.s3_bucket,
        Key=key,
        Body=content,
        ContentType=content_type,
    )
    url = f"{settings.s3_public_base_url.rstrip('/')}/{key}"
    return key, url
