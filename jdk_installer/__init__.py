"""jdk_installer package

Expose a small public surface for `python -m jdk_installer` if desired.
"""
__version__ = "0.1.0"

__all__ = [
	"installer",
	"installer_core",
	"envutils",
	"msi",
	"winget",
	"validator",
	"logger",
	"__version__",
]
