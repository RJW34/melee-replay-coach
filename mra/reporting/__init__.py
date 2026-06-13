"""Report generation for analysis output.

This module provides template-based report generation with support for:
- Markdown reports for human readability
- JSON export for programmatic consumption
- Customizable templates via YAML configuration
"""

from mra.reporting.templates import (
    TemplateEngine,
    format_mistake,
    format_report,
    get_engine,
)
from mra.reporting.markdown import generate_markdown_report
from mra.reporting.json_export import export_to_json, result_to_dict
from mra.reporting.shareable import (
    generate_summary_card,
    generate_text_summary,
    save_shareable_outputs,
)

__all__ = [
    "TemplateEngine",
    "format_mistake",
    "format_report",
    "get_engine",
    "generate_markdown_report",
    "export_to_json",
    "result_to_dict",
    # Shareable outputs
    "generate_summary_card",
    "generate_text_summary",
    "save_shareable_outputs",
]
