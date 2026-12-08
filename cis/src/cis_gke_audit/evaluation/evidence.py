import hashlib
import json


def fingerprint(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def cloud_operations(snapshot, *sources):
    return {f"GCP {source}/{name}" for source, name in snapshot.cloud if source in sources}
