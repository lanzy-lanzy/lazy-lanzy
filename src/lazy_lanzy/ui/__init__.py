"""Reusable CLI presentation layer for Lazy-Lanzy."""

from lazy_lanzy.ui.branding import print_header, print_welcome
from lazy_lanzy.ui.console import UIContext, make_ui
from lazy_lanzy.ui.errors import print_abort, print_error, redact_secrets
from lazy_lanzy.ui.progress import TaskTracker
from lazy_lanzy.ui.prompts import (
    GO_BACK,
    SelectChoice,
    confirm_action,
    print_step_answer,
    prompt_text,
    select_option,
)
from lazy_lanzy.ui.summaries import (
    print_check_report,
    print_configuration,
    print_crud_summary,
    print_diff,
    print_docs_report,
    print_next_steps,
    print_path_list,
    print_rule,
    print_section,
    print_success,
    print_summary,
    print_templates,
    print_upgrade_summary,
    print_warning,
)

__all__ = [
    "GO_BACK",
    "SelectChoice",
    "TaskTracker",
    "UIContext",
    "confirm_action",
    "make_ui",
    "print_abort",
    "print_check_report",
    "print_configuration",
    "print_crud_summary",
    "print_diff",
    "print_docs_report",
    "print_error",
    "print_header",
    "print_next_steps",
    "print_path_list",
    "print_rule",
    "print_section",
    "print_step_answer",
    "print_success",
    "print_summary",
    "print_templates",
    "print_upgrade_summary",
    "print_warning",
    "print_welcome",
    "prompt_text",
    "redact_secrets",
    "select_option",
]
