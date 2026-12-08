import re

ARTIFACT = re.compile(
    r"(?P<location>[a-z0-9-]+)-docker\.pkg\.dev/(?P<project>[a-z0-9-]+)/"
    r"(?P<repo>[a-z0-9_.-]+)(?:/(?P<image>[a-z0-9_./-]+)"
    r"(?::[\w.-]+)?(?:@(?P<digest>sha256:[a-f0-9]{64}))?)?"
)
DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
DISK = re.compile(r"projects/[a-z0-9-]+/(zones|regions)/[a-z0-9-]+/disks/[a-z0-9-]+")
KMS_KEY = re.compile(
    r"(projects/[a-z0-9-]+/locations/[a-z0-9-]+/keyRings/[\w-]+/cryptoKeys/[\w-]+)"
    r"(?:/cryptoKeyVersions/\d+)?"
)


def repository(reference):
    match = ARTIFACT.fullmatch(reference or "")
    if match:
        return "projects/{project}/locations/{location}/repositories/{repo}".format(
            **match.groupdict()
        )
    return None


def artifact_image(reference, runtime_id):
    match = ARTIFACT.fullmatch(reference or "")
    if not match or not match["image"]:
        return None
    digest = match["digest"]
    if runtime_id:
        actual = runtime_id.split("://", 1)[-1]
        actual_match = ARTIFACT.fullmatch(actual)
        if actual_match:
            fields = ("project", "location", "repo", "image")
            if any(match[field] != actual_match[field] for field in fields):
                return None
            digest = actual_match["digest"]
        elif DIGEST.fullmatch(actual):
            digest = actual
        else:
            return None
    if digest:
        return f"{match['image']}@{digest}"
    return None


def kms_key(value):
    match = KMS_KEY.fullmatch(value or "")
    return match[1] if match else None
