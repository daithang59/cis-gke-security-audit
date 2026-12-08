from cis_gke_audit.models import Rule

RULES = (
    Rule(
        "4.1.2",
        "Ensure access to Secrets is minimized and granted only where required",
        1,
        "Manual",
        34,
        implemented=True,
    ),
    Rule(
        "4.1.4",
        "Ensure that default service accounts are not actively used",
        1,
        "Automated",
        40,
        implemented=True,
    ),
    Rule(
        "4.1.5",
        "Ensure service account tokens are mounted only when Pods require Kubernetes API access",
        1,
        "Manual",
        43,
        implemented=True,
    ),
    Rule(
        "4.2.1",
        "Enforce baseline or restricted Pod Security Standards on workload namespaces",
        1,
        "Manual",
        60,
        implemented=True,
    ),
    Rule(
        "4.3.1", "Enable NetworkPolicy enforcement with GKE Dataplane V2 or Calico", 1, "Manual", 64
    ),
    Rule(
        "4.3.2",
        "Define default deny NetworkPolicies for each workload namespace",
        2,
        "Automated",
        67,
    ),
    Rule(
        "4.4.1",
        "Prefer using secrets as files over secrets as environment variables",
        2,
        "Automated",
        72,
    ),
    Rule("4.4.2", "Use Secret Manager for external workload secret storage", 2, "Manual", 76),
    Rule(
        "4.6.3",
        "Require hardened security contexts for all workload Pods and containers",
        2,
        "Manual",
        89,
        implemented=True,
    ),
    Rule("4.6.4", "Avoid deploying workloads in the default namespace", 2, "Manual", 92, True),
    Rule(
        "5.1.1",
        "Enable Artifact Analysis scanning for Artifact Registry container images",
        2,
        "Automated",
        95,
    ),
    Rule(
        "5.9.1",
        "Use CMEK protected StorageClasses for GKE Persistent Disk volumes",
        2,
        "Manual",
        185,
    ),
)
RULES_BY_ID = {rule.cis_id: rule for rule in RULES}
DEFAULT_SERVICE_ACCOUNT = RULES_BY_ID["4.1.4"]
