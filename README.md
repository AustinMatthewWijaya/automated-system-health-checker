# Automated System Health Checker

A personal, read-only Windows diagnostic prototype built with Python, PowerShell CIM queries and pytest. The project explores test infrastructure automation; it is not affiliated with NVIDIA.

## Setup (Windows, Python 3.12)

Open the repository folder in VS Code. In the PowerShell terminal:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe -m pytest -v
```

Using the virtual environment's interpreter directly avoids activation-policy issues. Select `.venv\Scripts\python.exe` using VS Code's Python: Select Interpreter command.

## Architecture

- `system_info.py`: collects system information using fixed, read-only OS commands; handles individual command failures.
- `health_checks.py`: compares data with an explicit configuration and produces rule-based recommendations.
- `main.py`: loads configuration, runs collection and validation, writes JSON and text reports.
- `test_health_checker.py`: simulated inputs test pass/fail, missing data, boundaries, parsing and reporting.

## Configuration

`config.json` contains illustrative thresholds (8 GiB RAM, 10 GiB system-drive free space, 85 C GPU temperature) and Python 3.12. Change these to match your own test requirements. `null` disables an exact expected-value comparison; GPU model is a case-insensitive substring. Expected driver refers to the version reported by `nvidia-smi`, not the Windows WMI driver number. An exact version match is not a compatibility assessment.

## Output

`reports/diagnostic_report.txt` and `reports/diagnostic_report.json` are overwritten on each run. The report directory is excluded from Git because it contains local machine information. Review any sample report before sharing it.

- PASS: configured rule satisfied or diagnostic query successful.
- FAIL: configured rule not satisfied.
- WARNING: potential issue; requires investigation.
- UNKNOWN: required information could not be collected.
- INFO: inventory only, no expected value set.
- SKIP: check not applicable based on available inventory.

## Limitations

Windows-only live collection. Some CIM queries or NVIDIA readings may be unavailable. No BIOS changes, driver installation, stress tests, SMART diagnostics, internet connectivity test, remote execution, parallel checks or AI integration. Temperature is a single reading with an illustrative threshold, not a hardware safety assessment. IP-enabled adapters do not establish network reachability. GPU detection does not prove physical hardware health. Recommendations are rules, not confirmed root causes. Unit tests use simulated data; test live collection on Windows separately.

## References

- Microsoft PowerShell: https://learn.microsoft.com/en-us/powershell/scripting/samples/collecting-information-about-computers
- NVIDIA SMI: https://docs.nvidia.com/deploy/nvidia-smi/

## Potential extensions

Linux collector, parallel collection, configuration profiles, remote hosts, CI and AI-assisted log analysis with human review.
