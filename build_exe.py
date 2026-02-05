"""Build standalone executable using PyInstaller.

Usage:
    python build_exe.py           # Build using spec file (recommended)
    python build_exe.py --onefile # Build as single .exe file (slower startup)
"""

import subprocess
import sys
import os
import shutil


def main():
    # Ensure we're in the project directory
    project_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(project_dir)

    print("=" * 60)
    print("Investment Portfolio Simulator - Build Script")
    print("=" * 60)

    # Check if PyInstaller is installed
    try:
        import PyInstaller
        print(f"PyInstaller version: {PyInstaller.__version__}")
    except ImportError:
        print("ERROR: PyInstaller is not installed.")
        print("Install it with: pip install pyinstaller")
        sys.exit(1)

    # Check for --onefile argument
    onefile = "--onefile" in sys.argv

    if onefile:
        print("\nBuild mode: Single executable (--onefile)")
        print("Note: This creates one .exe but has slower startup time.\n")

        cmd = [
            sys.executable, "-m", "PyInstaller",
            "--clean",
            "--noconfirm",
            "--onefile",
            "--noconsole",
            "--name", "InvestmentSimulation",
            "--add-data", "data/tickers.json;data",
            "--hidden-import", "yfinance",
            "--hidden-import", "pandas",
            "--hidden-import", "numpy",
            "--hidden-import", "scipy",
            "--hidden-import", "pyqtgraph",
            "--hidden-import", "diskcache",
            "--hidden-import", "requests",
            "main.py"
        ]
    else:
        print("\nBuild mode: Folder distribution (using spec file)")
        print("This creates a folder with all dependencies.\n")

        cmd = [
            sys.executable, "-m", "PyInstaller",
            "--clean",
            "--noconfirm",
            "InvestmentSimulation.spec"
        ]

    print(f"Running: {' '.join(cmd)}\n")
    print("-" * 60)

    result = subprocess.run(cmd)

    print("-" * 60)

    if result.returncode == 0:
        print("\n" + "=" * 60)
        print("BUILD SUCCESSFUL!")
        print("=" * 60)

        if onefile:
            exe_path = os.path.join(project_dir, "dist", "InvestmentSimulation.exe")
            print(f"\nExecutable: {exe_path}")
            if os.path.exists(exe_path):
                size_mb = os.path.getsize(exe_path) / (1024 * 1024)
                print(f"Size: {size_mb:.1f} MB")
        else:
            dist_folder = os.path.join(project_dir, "dist", "InvestmentSimulation")
            exe_path = os.path.join(dist_folder, "InvestmentSimulation.exe")
            print(f"\nOutput folder: {dist_folder}")
            print(f"Run: {exe_path}")

            # Calculate folder size
            total_size = 0
            for dirpath, dirnames, filenames in os.walk(dist_folder):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    total_size += os.path.getsize(fp)
            size_mb = total_size / (1024 * 1024)
            print(f"Total size: {size_mb:.1f} MB")

        print("\n✓ Ready to distribute! Recipients do NOT need Python installed.")
    else:
        print("\n" + "=" * 60)
        print("BUILD FAILED!")
        print("=" * 60)
        print("\nCheck the output above for errors.")
        print("Common issues:")
        print("  - Missing dependencies (install with pip)")
        print("  - Antivirus blocking PyInstaller")
        print("  - Missing data files")
        sys.exit(1)


if __name__ == "__main__":
    main()
