"""Unit tests using simulated data; no real hardware access required."""

import json
from unittest.mock import patch

import pytest

from health_checks import (check_expected, check_minimum, check_gpu_temperature,
                           evaluate_system, GIB)
from main import load_config, save_reports, summarize
from system_info import powershell_json, collect_nvidia_gpus, run_command


@pytest.mark.parametrize("actual,expected", [(16, "PASS"), (8, "PASS"),
                                               (4, "FAIL"), (None, "UNKNOWN")])
def test_minimum(actual, expected):
    assert check_minimum("RAM", actual, 8, "GiB", "Check RAM")["status"] == expected


@pytest.mark.parametrize("actual,expected,status", [("3.12", "3.12", "PASS"),
    ("3.11", "3.12", "FAIL"), ("3.12", None, "INFO"), (None, "3.12", "UNKNOWN")])
def test_expected(actual, expected, status):
    assert check_expected("Python", actual, expected, "Check version")["status"] == status


@pytest.mark.parametrize("temperature,status", [(70, "PASS"), (85, "PASS"),
                                                (90, "WARNING"), (None, "UNKNOWN")])
def test_temperature(temperature, status):
    assert check_gpu_temperature("GPU", temperature, 85)["status"] == status


def test_powershell_single_object():
    with patch("system_info.run_command", return_value='{"Name":"CPU"}'):
        assert powershell_json("example") == [{"Name": "CPU"}]


def test_nvidia_parser():
    with patch("system_info.shutil.which", return_value="nvidia-smi"), \
         patch("system_info.run_command", return_value="RTX 4090, 555.10, 70\nRTX 4080, 555.10, N/A"):
        assert collect_nvidia_gpus() == [
            {"name": "RTX 4090", "driver": "555.10", "temperature_c": 70.0},
            {"name": "RTX 4080", "driver": "555.10", "temperature_c": None}]


def test_missing_nvidia_tool():
    with patch("system_info.shutil.which", return_value=None):
        with pytest.raises(FileNotFoundError):
            collect_nvidia_gpus()


def test_full_report_with_simulated_failure(tmp_path):
    info = {"cpu": [{"Name": "Test CPU"}], "memory": [{"TotalPhysicalMemory": 16 * GIB}],
            "gpu": [{"Name": "NVIDIA RTX Test", "DriverVersion": "31.0"}],
            "bios": [{"SMBIOSBIOSVersion": "1.0"}],
            "motherboard": [{"Product": "Test Board"}],
            "os": [{"Caption": "Windows 11", "Version": "10.0"}],
            "python": "3.11.0", "system_drive": "C:",
            "storage": [{"DeviceID": "C:", "FreeSpace": 5 * GIB}],
            "network": [{"Description": "Ethernet"}],
            "nvidia": [{"name": "RTX Test", "driver": "555.10", "temperature_c": 90}],
            "errors": {}}
    config = load_config()
    config["expected_python_major_minor"] = "3.12"
    config["min_free_disk_gib"] = 10
    config["max_gpu_temp_c"] = 85
    config["expected_gpu_contains"] = "NVIDIA"
    results = evaluate_system(info, config)
    counts = summarize(results)
    assert counts["FAIL"] >= 2
    assert counts["WARNING"] == 1
    assert sum(counts.values()) == len(results)
    save_reports(info, results, tmp_path)
    report = json.loads((tmp_path / "diagnostic_report.json").read_text(encoding="utf-8"))
    assert report["summary"] == counts
    assert "[FAIL]" in (tmp_path / "diagnostic_report.txt").read_text(encoding="utf-8")


def test_missing_data_is_not_a_pass():
    results = evaluate_system({"errors": {"gpu": "query failed", "network": "query failed"}}, load_config())
    assert all(result["status"] != "PASS" for result in results)
