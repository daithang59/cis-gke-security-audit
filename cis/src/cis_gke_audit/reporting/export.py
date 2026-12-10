import json
from pathlib import Path
from tempfile import TemporaryDirectory

from jinja2 import Environment, PackageLoader, select_autoescape

from cis_gke_audit.reporting.presentation import (
    diagnostics,
    display_change,
    format_timestamp,
    has_method,
    has_remote,
    has_status_change,
    milestone_summary,
    remediation_hint,
    resource_labels,
    status_class,
    visible_agreements,
)


def write_reports(report: dict, output: Path, *, execution: str = "Local CLI") -> None:
    write_bundle(report, output, "report", execution=execution)


def write_comparison(report: dict, output: Path) -> None:
    write_bundle(report, output, "comparison")


def render_html(report: dict, stem: str, **context) -> str:
    templates = Environment(
        loader=PackageLoader("cis_gke_audit.reporting", "templates"),
        autoescape=select_autoescape(default=True),
    )
    templates.filters.update(
        diagnostics=diagnostics,
        display_change=display_change,
        format_timestamp=format_timestamp,
        has_method=has_method,
        has_remote=has_remote,
        has_status_change=has_status_change,
        milestone_summary=milestone_summary,
        remediation_hint=remediation_hint,
        resource_labels=resource_labels,
        status_class=status_class,
        visible_agreements=visible_agreements,
    )
    return templates.get_template(f"{stem}.html.j2").render(report=report, **context)


def write_bundle(report: dict, output: Path, stem: str, **context) -> None:
    html = render_html(report, stem, **context)
    payload = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"

    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as staging:
        for extension, content in (("json", payload), ("html", html)):
            filename = f"{stem}.{extension}"
            (Path(staging) / filename).write_text(content, encoding="utf-8", newline="\n")
        for extension in ("json", "html"):
            filename = f"{stem}.{extension}"
            (Path(staging) / filename).replace(output / filename)
