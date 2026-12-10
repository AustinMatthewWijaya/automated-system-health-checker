"""Evaluate collected information using explicit, configurable rules."""

GIB = 1024 ** 3


def make_result(name, status, actual, recommendation=""):
    return {"check": name, "status": status, "actual": actual,
            "recommendation": recommendation}


def check_minimum(name, actual, minimum, unit, recommendation):
    if actual is None:
        return make_result(name, "UNKNOWN", "Unavailable", "Check the data source.")
    if actual >= minimum:
        return make_result(name, "PASS", f"{actual:.1f} {unit}")
    return make_result(name, "FAIL", f"{actual:.1f} {unit}", recommendation)


def check_expected(name, actual, expected, recommendation):
    if not actual:
        return make_result(name, "UNKNOWN", "Unavailable", "Check the data source.")
    if expected is None:
        return make_result(name, "INFO", actual, "No expected value configured.")
    if actual.casefold() == expected.casefold():
        return make_result(name, "PASS", actual)
    return make_result(name, "FAIL", actual, recommendation)


def check_gpu_temperature(name, temperature, maximum):
    if temperature is None:
        return make_result(name, "UNKNOWN", "Unavailable", "Temperature reading is not available.")
    if temperature > maximum:
        return make_result(name, "WARNING", f"{temperature:g} C",
                           "Review cooling, workload and the GPU-specific temperature limits.")
    return make_result(name, "PASS", f"{temperature:g} C")


def first_value(info, section, field):
    rows = info.get(section, [])
    if rows:
        return rows[0].get(field)
    return None


def evaluate_system(info, config):
    """Return diagnostic checks. Never change the system."""
    results = []
    errors = info.get("errors", {})

    cpu = first_value(info, "cpu", "Name")
    results.append(check_expected("CPU model", cpu, config["expected_cpu"],
                                  "Compare the installed CPU with the expected model."))

    memory = first_value(info, "memory", "TotalPhysicalMemory")
    results.append(check_minimum("Installed RAM", memory / GIB if memory is not None else None,
                                 config["min_ram_gib"], "GiB", "Check RAM configuration."))

    gpu_names = [gpu["Name"] for gpu in info.get("gpu", []) if gpu.get("Name")]
    expected_gpu = config["expected_gpu_contains"]
    if not gpu_names:
        results.append(make_result("GPU inventory", "UNKNOWN" if "gpu" in errors else "FAIL",
                                   "No GPU reported", "Check Device Manager, hardware and drivers."))
    elif expected_gpu is None:
        results.append(make_result("GPU inventory", "INFO", "; ".join(gpu_names),
                                   "No expected GPU configured."))
    else:
        matches = any(expected_gpu.casefold() in name.casefold() for name in gpu_names)
        results.append(make_result("GPU inventory", "PASS" if matches else "FAIL",
                                   "; ".join(gpu_names), "" if matches else
                                   "Check expected GPU, Device Manager and hardware installation."))

    for gpu in info.get("gpu", []):
        results.append(check_expected("Windows driver: " + str(gpu.get("Name", "GPU")),
                                      gpu.get("DriverVersion"), None, ""))

    results.append(check_expected("BIOS version", first_value(info, "bios", "SMBIOSBIOSVersion"),
                                  config["expected_bios_version"],
                                  "Compare firmware with the approved system configuration."))
    results.append(check_expected("Motherboard", first_value(info, "motherboard", "Product"),
                                  None, ""))
    results.append(check_expected("Operating system", first_value(info, "os", "Caption"),
                                  config["expected_os"], "Check the operating system profile."))
    results.append(check_expected("OS version", first_value(info, "os", "Version"), None, ""))

    python_version = info.get("python", "")
    major_minor = ".".join(python_version.split(".")[:2])
    results.append(check_expected("Python major.minor", major_minor,
                                  config["expected_python_major_minor"],
                                  "Select the correct Python interpreter."))

    system_drive = info.get("system_drive", "C:")
    drives = info.get("storage", [])
    system_disk = next((disk for disk in drives if disk.get("DeviceID") == system_drive), {})
    free = system_disk.get("FreeSpace")
    results.append(check_minimum("System drive free space", free / GIB if free is not None else None,
                                 config["min_free_disk_gib"], "GiB", "Free up disk space safely."))

    adapters = info.get("network", [])
    if "network" in errors:
        results.append(make_result("IP-enabled adapters", "UNKNOWN", "Query failed", "Check the network query."))
    elif adapters:
        results.append(make_result("IP-enabled adapters", "PASS", str(len(adapters)),
                                   "This does not prove internet connectivity."))
    else:
        results.append(make_result("IP-enabled adapters", "WARNING", "None reported", "Check network configuration."))

    nvidia_expected = bool(expected_gpu and "nvidia" in expected_gpu.casefold())
    nvidia_seen = any("nvidia" in name.casefold() for name in gpu_names)
    nvidia_gpus = info.get("nvidia", [])
    if nvidia_gpus:
        results.append(make_result("NVIDIA driver communication", "PASS", "nvidia-smi returned GPU data"))
        for gpu in nvidia_gpus:
            results.append(check_expected("NVIDIA driver: " + gpu["name"], gpu["driver"],
                                          config["expected_nvidia_driver"],
                                          "Compare the driver with the approved version; do not update automatically."))
            results.append(check_gpu_temperature("GPU temperature: " + gpu["name"],
                                                  gpu["temperature_c"], config["max_gpu_temp_c"]))
    elif nvidia_seen or nvidia_expected:
        results.append(make_result("NVIDIA driver communication", "UNKNOWN", "No nvidia-smi data",
                                   "Check nvidia-smi installation/PATH, driver and Device Manager."))
    elif not gpu_names or "gpu" in errors:
        results.append(make_result("NVIDIA driver communication", "UNKNOWN", "GPU inventory unavailable",
                                   "Verify GPU inventory and nvidia-smi availability."))
    else:
        results.append(make_result("NVIDIA driver communication", "SKIP", "No NVIDIA GPU identified"))
    return results
