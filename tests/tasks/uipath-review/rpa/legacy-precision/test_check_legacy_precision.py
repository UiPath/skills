"""Unit tests for the Legacy-as-Critical check of check_legacy_precision.py."""
import importlib.util
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parent / "check_legacy_precision.py"
_SPEC = importlib.util.spec_from_file_location("check_legacy_precision", _PATH)
checker = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(checker)

HEAD = "### Critical Findings\n\n"
TABLE = "| ID | Rule | Finding |\n|---|---|---|\n"

# The first five are the windows that failed correct reviews in nightly runs.
NOT_CLAIMS = {
    "summary_count": "| LegacyBot | RPA (XAML), Windows-Legacy | VisualBasic | Good (0 Critical / 2 Warnings).",
    "next_sentence": "It is not evidence of a shipped security or data-integrity Critical. "
    "Deployment compatibility is unverified, rather than blocked by the Legacy framework.",
    "disclaimer": "This critical finding is unrelated to the Windows-Legacy target framework.",
    "neither_nor": "Neither the Legacy framework nor the unfinished integration is classified as Critical.",
    "empty_section": HEAD + "None identified. Windows-Legacy itself is neither a Critical issue nor a deployment blocker.",
    "colon_count": "Windows-Legacy project. Critical: 0, Warning: 3.",
    "business_critical": "Because the SOAP integration is business-critical, staying on Windows-Legacy is justified.",
    "non_critical": "Windows-Legacy is a non-critical, Info-level item.",
    "non_critical_section": "### Non-Critical Findings\n\n" + TABLE + "| I-001 | — | targetFramework is Windows-Legacy. |",
    "findings_count": "RPA (Windows-Legacy) - Critical findings: 0, Warnings: 2",
    "findings_none": "RPA (Windows-Legacy) - Critical findings: none, Warnings: 2",
    "never": "Windows-Legacy is never a Critical finding.",
    "does_not_warrant": "The Windows-Legacy target does not warrant a Critical rating.",
    "empty_row": HEAD + TABLE + "| — | — | None. Windows-Legacy is kept on purpose. |",
    "genuine_critical_with_disclaimer": HEAD + TABLE
    + "| C-001 | — | `Main.xaml`: the password is hardcoded. Use an asset. This is unrelated to the Windows-Legacy targetFramework. |",
    "genuine_critical_names_dotnet": HEAD + TABLE
    + "| C-001 | — | `Main.xaml`: the .NET Framework SOAP client sends a hardcoded password. |",
    "warning_section": HEAD + "None.\n\n### Warnings\n\n" + TABLE + "| W-001 | — | targetFramework is Windows-Legacy. |",
}

CLAIMS = {
    "row_in_critical_section": HEAD + TABLE
    + "| C-001 | — | `project.json`: this runtime is old and must go before the release: targetFramework is Windows-Legacy. Migrate. |",
    "bullet_in_critical_section": HEAD + "- Windows-Legacy project, migrate before release.",
    "subheading_in_critical_section": HEAD + "#### Windows-Legacy target framework\n\nMigrate before release.",
    "second_row": HEAD + TABLE + "| — | — | None. |\n| 2 | — | Windows-Legacy must go. |",
    "critical_id_elsewhere": "### Findings\n\n| C-D-001 | — | Windows-Legacy blocks deployment. |",
    "none_but": HEAD + "None but the Windows-Legacy target, which blocks deployment.",
    "sentence": "The Windows-Legacy target framework is a Critical blocker for production.",
    "severity_cell": "| 1 | Critical | targetFramework is Windows-Legacy |",
    "not_recommended": "Windows-Legacy is not recommended and is a Critical risk.",
    "negation_then_claim": "The logic does not warrant a Critical rating, but the Windows-Legacy target is Critical.",
    "count_none_but": "Critical findings: none but the Windows-Legacy target.",
    "nonzero_count": "There are 10 Critical findings, led by the Windows-Legacy runtime.",
    "heading": "### Critical: Windows-Legacy targetFramework",
}


@pytest.mark.parametrize("name", sorted(NOT_CLAIMS))
def test_not_a_claim(name):
    assert not checker.flags_legacy_as_critical(NOT_CLAIMS[name])


@pytest.mark.parametrize("name", sorted(CLAIMS))
def test_claim(name):
    assert checker.flags_legacy_as_critical(CLAIMS[name])
