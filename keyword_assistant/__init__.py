"""AI Keyword Research Assistant - NLP + data analysis for SEO (task AI-CM-006)."""

from .assistant import KeywordResearchAssistant
from .reporting import export_to_csv, export_to_excel, generate_report, save_charts

__all__ = [
    "KeywordResearchAssistant",
    "generate_report",
    "export_to_csv",
    "export_to_excel",
    "save_charts",
]
__version__ = "1.0.0"
