"""RAG context extraction from previous reports."""

import logging
from pathlib import Path
from typing import List, Optional, Tuple

import mdtext
from llm import PLACEHOLDER_MARKER, SECTION_HEADINGS
from render import FOOTER
from report_id import ReportId

logger = logging.getLogger(__name__)

# Sections to extract for RAG context
LLM_SECTIONS = list(SECTION_HEADINGS.values())


def extract_section(content: str, section_name: str) -> Optional[str]:
    """Extract a specific section from markdown content."""
    text = mdtext.extract_section(content, section_name)
    if not text:
        return None
    # Skip if it's just a placeholder
    if "TODO" in text or "placeholder" in text.lower() or PLACEHOLDER_MARKER in text:
        return None
    return text


def _reports_for_scope(reports_dir: Path, scope: str) -> List[Tuple[str, Path]]:
    """All (date, path) pairs of the scope's reports, in no particular order."""
    found = []
    for report_path in reports_dir.glob(f"*.{scope}.md"):
        report = ReportId.from_path(report_path)
        if report:
            found.append((report.date, report_path))
    return found


def get_recent_reports(reports_dir: Path, scope: str, current_date: str, k: int = 4) -> List[Path]:
    """Get the K most recent reports for the given scope before current_date."""
    # ISO dates sort chronologically as plain strings
    earlier = [r for r in _reports_for_scope(reports_dir, scope) if r[0] < current_date]
    earlier.sort(key=lambda r: r[0], reverse=True)
    return [path for _, path in earlier[:k]]


def extract_rag_context(reports_dir: Path, scope: str, current_date: str, k: int = 4) -> str:
    """
    Extract LLM-generated sections from the last K reports.
    Returns concatenated context text.
    """
    recent_reports = get_recent_reports(reports_dir, scope, current_date, k)
    
    if not recent_reports:
        logger.info(f"No previous reports found for RAG context ({scope})")
        return ""
    
    context_parts = []
    
    for report_path in recent_reports:
        try:
            # Without the footer, which would otherwise end up in the last section
            content = report_path.read_text(encoding="utf-8").strip().removesuffix(FOOTER.strip())
            date_str = ReportId.from_path(report_path).date
            
            sections_found = []
            for section_name in LLM_SECTIONS:
                section_text = extract_section(content, section_name)
                if section_text:
                    sections_found.append(f"### {section_name}\n{section_text}")
            
            if sections_found:
                context_parts.append(f"## Report {date_str}\n\n" + "\n\n".join(sections_found))
        
        except (OSError, UnicodeDecodeError) as e:
            logger.warning(f"Error reading {report_path}: {e}")
            continue
    
    return "\n\n---\n\n".join(context_parts)
