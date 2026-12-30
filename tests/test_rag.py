from llm import generate_llm_sections
from metrics import calculate_metrics
from rag import extract_rag_context, extract_section, get_recent_reports
from render import render_report


def write_report(reports_dir, date, scope="global", summary="Summary of the week."):
    path = reports_dir / f"{date}.{scope}.md"
    path.write_text(
        f"# Title\n\n## Executive Summary\n\n{summary}\n\n## Ranking\n\ntable\n",
        encoding="utf-8",
    )
    return path


def test_extract_section_returns_its_text():
    assert extract_section("## Implications\n\nbody\n\n## Next\n", "Implications") == "body"


def test_extract_section_ignores_todo_and_missing_sections():
    assert extract_section("## Implications\n\nTODO\n", "Implications") is None
    assert extract_section("## Other\n\nbody\n", "Implications") is None


def test_recent_reports_are_earlier_ones_newest_first(tmp_path):
    for date in ["2025-12-10", "2025-12-17", "2025-12-24", "2025-12-31"]:
        write_report(tmp_path, date)
    write_report(tmp_path, "2025-12-24", scope="software")

    recent = get_recent_reports(tmp_path, "global", "2025-12-31", k=2)

    assert [p.name for p in recent] == ["2025-12-24.global.md", "2025-12-17.global.md"]


def test_rag_context_quotes_previous_reports(tmp_path):
    write_report(tmp_path, "2025-12-24", summary="Old news.")
    write_report(tmp_path, "2025-12-31", summary="Current news.")

    context = extract_rag_context(tmp_path, "global", "2025-12-31")

    assert context == "## Report 2025-12-24\n\n### Executive Summary\nOld news."


def test_rag_context_is_empty_without_previous_reports(tmp_path):
    assert extract_rag_context(tmp_path, "global", "2025-12-31") == ""


def test_placeholder_sections_stay_out_of_the_rag_context(tmp_path, ranked):
    metrics = calculate_metrics(ranked)
    placeholders = generate_llm_sections(
        {"assets": [a.to_dict() for a in ranked], "metrics": metrics}, "", "global", api_key=None
    )
    report = render_report("2025-12-24", "global", ranked, metrics, ([], [], []), placeholders)
    (tmp_path / "2025-12-24.global.md").write_text(report, encoding="utf-8")

    assert extract_rag_context(tmp_path, "global", "2025-12-31") == ""


def test_rag_context_holds_the_commentary_without_the_report_footer(tmp_path, ranked, llm_sections):
    metrics = calculate_metrics(ranked)
    report = render_report("2025-12-24", "global", ranked, metrics, ([], [], []), llm_sections)
    (tmp_path / "2025-12-24.global.md").write_text(report, encoding="utf-8")

    assert extract_rag_context(tmp_path, "global", "2025-12-31") == (
        "## Report 2025-12-24\n\n"
        "### Executive Summary\nSummary text.\n\n"
        "### Strategic Reflection\nReflection text.\n\n"
        "### Implications\nImplications text."
    )
