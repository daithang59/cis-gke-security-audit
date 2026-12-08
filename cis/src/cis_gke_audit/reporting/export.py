import json
from pathlib import Path
from tempfile import TemporaryDirectory

from jinja2 import Environment, PackageLoader, select_autoescape


def write_reports(report: dict, output: Path) -> None:
    templates = Environment(
        loader=PackageLoader("cis_gke_audit.reporting", "templates"),
        autoescape=select_autoescape(default=True),
    )
    html = templates.get_template("report.html.j2").render(report=report)
    payload = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"

    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as staging:
        for filename, content in (("report.json", payload), ("report.html", html)):
            (Path(staging) / filename).write_text(content, encoding="utf-8", newline="\n")
        for filename in ("report.json", "report.html"):
            (Path(staging) / filename).replace(output / filename)
