"""Read-only system information collection for Windows."""
 
import csv # Memproses output CSV dari nvidia-smi. karena query nvidia-smi menyediakan opsi output CSV yang mudah diproses
import json # Memproses output JSON dari PowerShell, karena powershell menyediakan "ConvertTo-Json" untuk mengubah output menjadi JSON
import os # Mengakses environment variables
import platform # Mengetahui OS dan versi Python
import shutil # Mencari lokasi executable
import subprocess # Menjalankan program atau command eksternal

# Menjalankan external command
def run_command(command):
    """Return command output, or raise an error if execution fails."""
    result = subprocess.run(command, 
                            capture_output=True,  # Menangkap stdout dan stderr dari command. Supaya Python bisa mengambil hasil command
                            text=True, # Menghasilkan output berupa string, bukan bytes.
                            encoding="utf-8",  # Menggunakan UTF-8 untuk decoding output
                            errors="replace",  # Mengganti karakter yang tidak bisa di-decode agar tidak menyebabkan decoding error.
                            timeout=25,
                            check=True)  # Menghasilkan exception jika exit code bukan 0.
    return result.stdout.strip()    # Mengambil output normal command dan menghapus whitespace di awal dan akhir string.

# Mengambil dan memproses output PowerShell (dipanggil 8x)
def powershell_json(command):
    """Execute a fixed PowerShell query and parse its JSON output."""
    # Membuat PowerShell script dari command yang diterima
    script = ("$ErrorActionPreference = 'Stop'; "
              "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
              + command + " | ConvertTo-Json -Compress -Depth 4") #tanpa convert ke json, outputnya akan berupa string yang sulit diproses komputer krn itu outputnya utk manusia. ConvertTo-Json mengubah output menjadi JSON string yang bisa di-deserialize menjadi Python object.
    # Menjalankan PowerShell menggunakan fungsi run_command().
    output = run_command(["powershell.exe", 
                          "-NoProfile", # Tidak memuat konfigurasi profil pengguna
                          "-NonInteractive", # Tidak meminta input pengguna secara interaktif
                          "-Command", script]) # Menjalankan script yang sudah dibuat
    if not output:
        return []
    data = json.loads(output) # Deserialization: mengubah JSON string menjadi Python object.
    # PowerShell returns an object for one device and a list for several.
    if isinstance(data, dict):
        return [data]
    if data is None:
        return []
    if not isinstance(data, list):
        raise ValueError("Unexpected PowerShell output")
    return data

# Mengambil informasi GPU NVIDIA (dipanggil 1x)
def collect_nvidia_gpus():
    """Read NVIDIA GPU name, driver version and temperature using nvidia-smi."""
    executable = shutil.which("nvidia-smi")
    if executable is None:
        raise FileNotFoundError("nvidia-smi was not found on PATH")
    output = run_command([executable,
                          "--query-gpu=name,driver_version,temperature.gpu",
                          "--format=csv,noheader,nounits"])
    gpus = []
    for row in csv.reader(output.splitlines(), skipinitialspace=True):
        if len(row) != 3:
            raise ValueError("Unexpected nvidia-smi CSV output")
        name, driver, temperature = [value.strip() for value in row]
        try:
            temperature = float(temperature)
        except ValueError:
            temperature = None  # e.g. N/A on unsupported devices
        gpus.append({"name": name, "driver": driver,
                     "temperature_c": temperature})
    return gpus

# Mengumpulkan semua informasi sistem
def collect_system_info():
    """Collect each section independently so one failed command is not fatal."""
    if platform.system() != "Windows":
        raise RuntimeError("Live collection currently supports Windows only.")

    queries = {
        "cpu": "Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores",
        "memory": "Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory",
        "gpu": "Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion",
        "bios": "Get-CimInstance Win32_BIOS | Select-Object Manufacturer,SMBIOSBIOSVersion",
        "motherboard": "Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer,Product",
        "os": "Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version",
        "storage": "Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Select-Object DeviceID,Size,FreeSpace",
        "network": "Get-CimInstance Win32_NetworkAdapterConfiguration -Filter 'IPEnabled=True' | Select-Object Description",
    }
    info = {"python": platform.python_version(),
            "system_drive": os.environ.get("SystemDrive", "C:"),
            "errors": {}} #nested dictionary untuk menyimpan error dari setiap section. Jika ada error, section tersebut akan diisi dengan list kosong, dan error message akan disimpan di info["errors"][section].
    for section, query in queries.items(): # jalankan command PowerShell untuk setiap section, dan simpan hasilnya ke dictionary info.
        try:
            info[section] = powershell_json(query)
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            info[section] = []
            info["errors"][section] = str(error) #Menyimpan alasan gagal mengambil data GPU
    try:
        info["nvidia"] = collect_nvidia_gpus()#kalau berhasil, simpan list of dictionary di info["nvidia"], dan tidak perlu menyimpan error message.
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        info["nvidia"] = [] #kalau gagal, simpan list kosong di info["nvidia"] dan simpan error message di info["errors"]["nvidia"]
        info["errors"]["nvidia"] = str(error) #Menyimpan alasan gagal mengambil data GPU
    return info
