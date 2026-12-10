"""Run the diagnostic tool and generate readable reports."""

import json                     
from datetime import datetime   
from pathlib import Path        #mengelola loaksi file dan folder

from system_info import collect_system_info
from health_checks import evaluate_system

# __file__   : lokasi file main.py
# resolve()  : mendapatkan absolute path
# parent     : mengambil folder tempat main.py berada
PROJECT_DIR = Path(__file__).resolve().parent


def load_config():# Membuka config.json dari folder project.
    with open(PROJECT_DIR / "config.json", encoding="utf-8") as file: # "with" memastikan file ditutup otomatis setelah digunakan.
        return json.load(file) # Membaca JSON dan mengubahnya menjadi Python dictionary.


def summarize(results):
    # Dictionary untuk menghitung jumlah setiap status.
    # Semua counter dimulai dari 0.
    summary = {"PASS": 0, "FAIL": 0, "WARNING": 0, "UNKNOWN": 0,
               "INFO": 0, "SKIP": 0}
    for result in results:
        status = result["status"]
        summary[status] = summary[status] + 1 # Mengambil status dari result dan menambahkan counter status tersebut sebanyak 1.
    return summary

#format human readable report
def format_report(results):
    # List untuk menyimpan setiap baris laporan.
    # "=" * 60 menghasilkan 60 karakter "=".
    lines = ["SYSTEM HEALTH CHECKER", "=" * 60]

    for result in results:
        # Menggabungkan status, nama pengecekan, dan nilai aktual
        # menggunakan f-string, lalu memasukkannya ke dalam list.
        lines.append(f"[{result['status']}] {result['check']}: {result['actual']}")
        # Jika terdapat recommendation, tambahkan ke laporan.
        # String kosong akan dianggap False.
        if result["recommendation"]:
            lines.append("    -> " + result["recommendation"])
    lines.append("-" * 60)
    # summarize() menghasilkan dictionary berisi jumlah setiap status.
    # items() mengambil key dan value dari dictionary tersebut.
    for status, count in summarize(results).items():
        lines.append(f"{status}: {count}")
    # Menggabungkan seluruh isi list menjadi satu string.
    # "\n" memisahkan setiap elemen dengan baris baru.
    return "\n".join(lines)


def save_reports(info, results, folder):
    # Membuat folder untuk menyimpan laporan.
    # parents=True  : membuat parent directories jika belum ada.
    # exist_ok=True : tidak menghasilkan error jika folder sudah ad
    folder.mkdir(parents=True, exist_ok=True)

    # Dictionary yang menyimpan seluruh informasi laporan.
    report = {"timestamp": datetime.now().astimezone().isoformat(), ## Mengambil waktu saat ini beserta timezone, dan ubah jadi string format ISO 8601.
              "system_info": info, # Informasi hardware dan operating system.
              "checks": results,  # Hasil pengecekan kesehatan sistem.
              "summary": summarize(results)} # Ringkasan jumlah status pengecekan.
    # Membuka atau membuat file JSON dengan write mode ("w").
    # Jika file sudah ada, isi sebelumnya akan ditimpa.
    # Mengubah Python dictionary menjadi JSON dan menulisnya ke file.
        # indent=4          : membuat struktur JSON lebih mudah dibaca.
        # ensure_ascii=False: mempertahankan karakter Unicode asli.
    with open(folder / "diagnostic_report.json", "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

     # Membuat laporan TXT yang mudah dibaca manusia.
    with open(folder / "diagnostic_report.txt", "w", encoding="utf-8") as file:     # Menggunakan kembali fungsi format_report()untuk menghasilkan isi laporan.
        file.write(format_report(results) + "\n")


def main():
    try:
        # Membaca aturan pengecekan dari config.json.
        config = load_config()
        print("Collecting system information...\n")

        # Memanggil fungsi dari system_info.py
        # untuk mengambil informasi aktual komputer.
        info = collect_system_info()

        # Memanggil fungsi dari health_checks.py
        # untuk mengevaluasi informasi berdasarkan konfigurasi.
        results = evaluate_system(info, config)
        print(format_report(results))# Menampilkan hasil pengecekan di terminal.

        # Menyimpan informasi sistem dan hasil pengecekan ke folder reports dalam format JSON dan TXT.
        save_reports(info, results, PROJECT_DIR / "reports")
        print("\nReports saved in the reports folder.")



    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        print(f"Cannot complete diagnostic run: {error}")# Menampilkan informasi error kepada pengguna.
        return 1
    return 0

#PROGRAM ENTRY POINT
# Memastikan main() hanya dijalankan secara otomatis
# ketika main.py dieksekusi langsung, bukan ketika di-import.
if __name__ == "__main__":
    # Menjalankan main() dan meneruskan return value
    # sebagai exit code kepada operating system.
    raise SystemExit(main())
