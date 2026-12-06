import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { execFileSync as __exec } from "node:child_process";
import { Diagram, frame, grid, icon, box, phantom, renderTree } from "drawio-ai-kit";
import { applyJetBrainsMono } from "./font_helper.mjs";

const d = new Diagram("network");

const baseline = frame(
  "baseline",
  "Trạng thái BASELINE (Before) — Namespace: vleague · Chưa siết 6 CIS Controls",
  { dir: "col", gap: 20, stroke: "#DD344C" },
  [
    grid("base_workloads", null, "Workloads & Identity (FAIL: 4.1.4 · 4.1.5 · 4.4.1)", { cols: 2, gap: 22, pad: 14, stroke: "#DD344C" }, [
      icon("b_web", "docker", "FE: vleague-web\nSA: default · Token ON"),
      icon("b_api", "docker", "BE: vleague-api\nenv secretKeyRef (FAIL)"),
      icon("b_mig", "kubernetes", "Job: vleague-migration\nSA: default · env secret"),
      icon("b_pg", "postgres", "CNPG: vleague-postgres\nPG 16 · pd-cmek (PASS)"),
    ]),
    grid("base_controls", null, "Kiểm soát Pod & Mạng (Chưa bật: 4.2.1 · 4.6.3 · 4.3.2)", { cols: 2, gap: 18, pad: 14, stroke: "#B85450" }, [
      box("b_pss", "Pod Security & Context\n• Chưa bật nhãn PSS enforce\n• Chưa siết securityContext\n• Root FS cho phép ghi", { w: 230, h: 92 }),
      box("b_net", "Network Segmentation\n• Chưa có NetworkPolicy\n• Mọi Pod gọi tự do tới DB :5432\n• Chưa chặn truy cập trái phép", { w: 230, h: 92 }),
    ]),
    box(
      "base_group_a",
      "6 CIS Controls đạt chuẩn ngay từ Baseline (Nhóm A):\n4.1.2 (RBAC) · 4.3.1 (Dataplane V2) · 4.4.2 (ESO+WIF) · 4.6.4 (ns vleague) · 5.1.1 (AR Scan) · 5.9.1 (CMEK)",
      { w: 488, h: 56 },
    ),
  ],
);

const hardened = frame(
  "hardened",
  "Trạng thái HARDENED (After) — Áp dụng cuốn chiếu 3 Đợt (Test chức năng sau mỗi đợt)",
  { dir: "col", gap: 38, stroke: "#248814" },
  [
    grid("h_w1", null, "Đợt 1 (Wave 1) — Identity & File Secret (PASS: 4.1.4 · 4.1.5 · 4.4.1)", { cols: 3, gap: 18, pad: 14, stroke: "#248814" }, [
      icon("h_web", "docker", "FE: vleague-web-sa\nautomount: false"),
      icon("h_api", "docker", "BE: vleague-api-sa\n/run/secrets/vleague:ro"),
      icon("h_mig", "kubernetes", "Job: vleague-migration-sa\nload-secrets.cjs · fsGroup 10001"),
    ]),
    grid("h_w2", null, "Đợt 2 (Wave 2) — Pod Hardening & PSS (PASS: 4.6.3 · 4.2.1)", { cols: 2, gap: 22, pad: 14, stroke: "#147EBA" }, [
      icon("h_sec", "shield", "Full securityContext\nnonRoot · drop ALL · RO rootfs"),
      icon("h_pss", "gcp_security", "PSS enforce=baseline\nKiểm thử --dry-run=server"),
    ]),
    grid("h_w3", null, "Đợt 3 (Wave 3) — NetworkPolicy Default-Deny (PASS: 4.3.2)", { cols: 2, gap: 22, pad: 14, stroke: "#248814" }, [
      icon("h_fw", "generic_firewall", "default-deny-all (2 chiều)\n+ 4 file Allow (5 luồng mạng)"),
      icon("h_pg", "postgres", "CNPG: vleague-postgres\nChỉ API/Job :5432 · Chặn probe"),
    ]),
  ],
);

// Generous 150px gap so the BASELINE -> HARDENED arrow shaft + arrowhead are unmistakably visible!
const compareRow = phantom("compare_row", "", { dir: "row", gap: 150, align: "center" }, [baseline, hardened]);
const invariantNote = box(
  "invariant",
  "Kỷ luật thực nghiệm Before → After: Giữ nguyên Commit SHA 94a2bb7, cùng 1 Image Digest @sha256 (FE & BE nhờ load-secrets.cjs), cùng volume CMEK pd-cmek và dữ liệu tổng hợp.",
  { w: 1120, h: 46 },
);

const tree = phantom("root", "", { dir: "col", gap: 22, align: "center" }, [compareRow, invariantNote]);
renderTree(d, tree, [40, 90]);
d.title("So sánh Cấu hình Baseline (Before) và Hardened 3 Đợt (After) trên Namespace vleague");

// Crisp transition & staged wave arrows
d.link("baseline", "hardened", "Hardening cuốn chiếu\nWave 1 → 2 → 3");
d.link("h_w1", "h_w2", "Test chức năng OK → Wave 2");
d.link("h_w2", "h_w3", "Test chức năng OK → Wave 3");

const res = d.validate();
console.log("VALIDATE:", JSON.stringify({ ok: res.ok, errors: res.errors, warnings: res.warnings, advice: res.audit.advice }));
const outUrl = new URL("./vleague-baseline-vs-hardened.drawio", import.meta.url);
writeFileSync(outUrl, applyJetBrainsMono(d.mxfile("VLeague Baseline vs Hardened")));

const __cli = (a) => process.env.DRAWIO_AI_CLI
  ? __exec(process.execPath, [process.env.DRAWIO_AI_CLI, ...a], { encoding: "utf8" })
  : __exec("drawio-ai", a, { encoding: "utf8" });
const __f = fileURLToPath(outUrl);
try {
  console.log(__cli(["render", __f, "--check", "-o", __f + ".png"]).trim());
} catch (e) { console.error("RENDER-SKIPPED:", String(e.message).split("\n")[0]); }
