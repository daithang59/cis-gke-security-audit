import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { execFileSync as __exec } from "node:child_process";
import { Diagram, frame, grid, icon, phantom, renderTree } from "drawio-ai-kit";
import { applyJetBrainsMono } from "./font_helper.mjs";

const d = new Diagram("network");
const GBLUE = "#4285F4";

// 1. External Edge & CI/CD row
const edgeRow = phantom("edge_row", "", { dir: "row", gap: 36, align: "center" }, [
  grid("clients_edge", null, "Truy cập người dùng & Edge TLS", { cols: 2, gap: 24, pad: 12, stroke: "#1B3139" }, [
    icon("users", "users", "Trình duyệt\n(HTTPS)"),
    icon("cf", "cloudflare", "Cloudflare Edge\ntnvhoang.id.vn · Full Strict"),
  ]),
  grid("cicd_edge", null, "CI/CD & Kiểm toán từ xa (OIDC — Không khóa tĩnh)", { cols: 2, gap: 24, pad: 12, stroke: "#545B64" }, [
    icon("gh_build", "github", "GitHub Actions\nbuild-push-vleague.yml"),
    icon("gh_audit", "github", "GitHub Actions\nremote-audit.yml"),
  ]),
]);

// 2. GKE Standard 4-layer cluster
// Addons ordered vertically so Traefik aligns with Web/API, CNPG Operator aligns with PG,
// and ESO sits at the bottom directly above Secret Manager!
const appPods = grid("app_pods", null, "Web & API Workloads (Traefik Ingress :8080)", { cols: 2, gap: 32, pad: 12, stroke: "#147EBA" }, [
  icon("api", "docker", "BE: vleague-api\nNestJS UID 10001 · :8080"),
  icon("web", "docker", "FE: vleague-web\nNginx UID 101 · :8080"),
]);

const dbPods = grid("db_pods", null, "Database & Migration (ClusterIP nội bộ)", { cols: 2, gap: 32, pad: 12, stroke: "#248814" }, [
  icon("pg", "postgres", "CNPG: vleague-postgres\nPG 16 :5432 · pd-cmek"),
  icon("mig", "kubernetes", "Job: vleague-migration\nPrisma 7 + File Secret"),
]);

const vleagueNs = frame(
  "vleague_ns",
  "Tầng 3 & 4 — Namespace: vleague (CIS 4.6.4 · PSS · Default-Deny)",
  { dir: "col", gap: 34, stroke: "#248814" },
  [appPods, dbPods],
);

const gkeCluster = frame(
  "gke",
  "GKE Standard: vleague-gke-standard (asia-southeast1-a · Dataplane V2 + WIF · 2× e2-standard-2)",
  { dir: "row", gap: 30, stroke: "#147EBA", cornerIcon: "gcp_google_kubernetes_engine" },
  [
    grid("addons", null, "Tầng 2 — Helm Addons (CIS 4.1.2)", { cols: 1, gap: 28, pad: 12, stroke: "#5A6B7B" }, [
      icon("traefik", "gcp_cloud_load_balancing", "Traefik LB 43.1.0\nns: traefik · Origin TLS"),
      icon("cnpg_op", "kubernetes", "CNPG Operator 0.29.2\nns: cnpg-system"),
      icon("eso", "kubernetes", "ESO 2.15.0\nns: external-secrets"),
    ]),
    vleagueNs,
  ],
);

// 3. GCP Network Hierarchy (100% textbook accurate):
//    - Subnet vleague-subnet holds GKE Standard + Optional Runner VM
//    - Cloud Router & Cloud NAT sit at Region level (OUTSIDE Subnet, inside Region asia-southeast1)
const subnetBox = frame(
  "subnet",
  "Subnet: vleague-subnet (10.10.0.0/20 · Pods 10.20.0.0/16 · Svcs 10.30.0.0/20 · Private Google Access ON)",
  { dir: "row", gap: 22, stroke: "#B0C7EE" },
  [
    gkeCluster,
    grid("runner_box", null, "Optional CI Runner", { cols: 1, gap: 14, pad: 12, stroke: "#7A869A" }, [
      icon("runner", "gcp_compute_engine", "Runner VM (Optional)\nIAP SSH · --internal-ip"),
    ]),
  ],
);

const regEgress = grid("reg_egress", null, "Regional Egress (asia-southeast1)", { cols: 1, gap: 22, pad: 12, stroke: "#5A6B7B" }, [
  icon("router", "gcp_cloud_router", "Cloud Router\nvleague-vpc-router"),
  icon("nat", "gcp_cloud_nat", "Cloud NAT\nPrivate Nodes Egress"),
]);

const vpc = frame(
  "vpc",
  "VPC (Global): vleague-vpc · Region: asia-southeast1",
  { dir: "row", gap: 22, stroke: GBLUE, cornerIcon: "gcp_virtual_private_cloud" },
  [subnetBox, regEgress],
);

// 4. Managed GCP services outside VPC — ordered to align vertically with GKE consumers:
//    SM under ESO, KMS under PostgreSQL, AR beside WIF (so WIF -> AR never crosses SM/KMS!)
const managed = grid(
  "managed",
  null,
  "Dịch vụ GCP quản lý (Ngoài VPC — Truy cập qua Private Google Access & OIDC/WIF)",
  { cols: 5, gap: 24, pad: 14, stroke: "#545B64" },
  [
    icon("sm", "gcp_secret_manager", "Secret Manager\n4 secrets · CIS 4.4.2"),
    icon("kms", "gcp_key_management_service", "Cloud KMS\nvleague-pd-cmek · CIS 5.9.1"),
    icon("ar", "gcp_artifact_registry", "Artifact Registry\nvleague-images · CIS 5.1.1"),
    icon("wif", "gcp_workload_identity_pool", "GitHub OIDC WIF\nsa-ci-builder / sa-cis-auditor"),
    icon("gcs", "gcp_cloud_storage", "Cloud Storage\nTerraform tfstate"),
  ],
);

const project = frame("proj", "GCP Project — CIS GKE Security Audit (Terraform: bootstrap / shared / standard)", { dir: "col", gap: 28, stroke: "#333333", cornerIcon: "gcp_project" }, [
  vpc,
  managed,
]);

const tree = phantom("root", "", { dir: "col", gap: 30, align: "center" }, [edgeRow, project]);
renderTree(d, tree, [40, 100]);
d.title("Kiến trúc Tổng thể Hạ tầng GCP & Ứng dụng VLeague 4 Tầng trên GKE Standard");

// Primary data flows (crisp SOLID lines)
d.link("users", "cf", "HTTPS");
d.link("cf", "traefik", "Origin TLS :443", { route: { es: "B", en: "T" } });
d.link("traefik", "app_pods", "/ & /api :8080");
d.link("api", "pg", "SQL :5432");
d.link("mig", "pg", "Migrate");

// Control / Security / Sync / Egress flows (DASHED lines)
d.link("eso", "sm", "ESO GKE WIF", { dash: true });
d.link("pg", "kms", "CMEK pd-cmek", { dash: true });
d.link("gke", "ar", "Pull @sha256", { dash: true });
d.link("cicd_edge", "wif", "OIDC Token", { dash: true });
d.link("wif", "ar", "Push digest", { dash: true });
d.link("subnet", "reg_egress", "Egress NAT", { dash: true });

const res = d.validate();
console.log("VALIDATE:", JSON.stringify({ ok: res.ok, errors: res.errors, warnings: res.warnings, advice: res.audit.advice }));
const outUrl = new URL("./vleague-gcp-gke-architecture.drawio", import.meta.url);
writeFileSync(outUrl, applyJetBrainsMono(d.mxfile("VLeague GCP GKE Architecture")));

const __cli = (a) => process.env.DRAWIO_AI_CLI
  ? __exec(process.execPath, [process.env.DRAWIO_AI_CLI, ...a], { encoding: "utf8" })
  : __exec("drawio-ai", a, { encoding: "utf8" });
const __f = fileURLToPath(outUrl);
try {
  console.log(__cli(["render", __f, "--check", "-o", __f + ".png"]).trim());
} catch (e) { console.error("RENDER-SKIPPED:", String(e.message).split("\n")[0]); }
