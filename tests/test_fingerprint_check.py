import os
import subprocess
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "bin" / "fingerprint-check"

FPRINTD_LISTS_SENSOR = (
    "echo 'found 1 devices'\necho 'Device at /net/reactivated/Fprint/Device/0'\n"
)
FPRINTD_LISTS_NOTHING = "echo 'No devices available'\nexit 1\n"


def write_stub(stub_dir, name, body):
    stub = stub_dir / name
    stub.write_text("#!/bin/sh\n" + body)
    stub.chmod(0o755)


def run_check(tmp_path, sensor_present, installed, fprintd_list):
    """Run fingerprint-check with stub lsusb, pacman and fprintd-list first on PATH."""
    if sensor_present:
        write_stub(
            tmp_path,
            "lsusb",
            "echo 'Bus 001 Device 004: ID 27c6:530c Shenzhen Goodix Technology Co.,Ltd.'\n",
        )
    else:
        write_stub(tmp_path, "lsusb", "exit 1\n")

    cases = "".join(f"  {name}) echo '{name} 1.0-1' ;;\n" for name in installed)
    write_stub(
        tmp_path,
        "pacman",
        'case "$2" in\n'
        + cases
        + "  *) echo \"error: package '$2' was not found\" >&2; exit 1 ;;\n"
        + "esac\n",
    )

    write_stub(tmp_path, "fprintd-list", fprintd_list)

    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
    return subprocess.run([CHECK], check=False, env=env, capture_output=True, text=True)


def test_missing_sensor_fails_step_1(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=False,
        installed={"libfprint-tod", "libfprint-goodix-53xc"},
        fprintd_list=FPRINTD_LISTS_SENSOR,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        "FAIL Sensor on USB: lsusb -d 27c6:530c found no sensor"
    ]


def test_stock_libfprint_fails_step_2_and_names_it(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={"libfprint"},
        fprintd_list=FPRINTD_LISTS_SENSOR,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        "PASS Sensor on USB",
        "FAIL TOD libfprint installed: stock libfprint is installed instead",
    ]


def test_missing_dell_plugin_fails_step_3(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={"libfprint-tod"},
        fprintd_list=FPRINTD_LISTS_SENSOR,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        "PASS Sensor on USB",
        "PASS TOD libfprint installed",
        "FAIL Dell plugin installed: pacman -Q libfprint-goodix-53xc found no package",
    ]


def test_no_fprintd_device_fails_step_4(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={"libfprint-tod", "libfprint-goodix-53xc"},
        fprintd_list=FPRINTD_LISTS_NOTHING,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        "PASS Sensor on USB",
        "PASS TOD libfprint installed",
        "PASS Dell plugin installed",
        "FAIL fprintd sees the sensor: fprintd-list lists no sensor",
    ]


def test_all_steps_pass(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={"libfprint-tod", "libfprint-goodix-53xc"},
        fprintd_list=FPRINTD_LISTS_SENSOR,
    )

    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "PASS Sensor on USB",
        "PASS TOD libfprint installed",
        "PASS Dell plugin installed",
        "PASS fprintd sees the sensor",
    ]


def test_fprintd_list_error_reaches_stderr(tmp_path):
    error = (
        "ListEnrolledFingers failed: GDBus.Error:"
        "net.reactivated.Fprint.Error.AlreadyInUse: Device was already claimed"
    )
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={"libfprint-tod", "libfprint-goodix-53xc"},
        fprintd_list=f"echo '{error}' >&2\nexit 1\n",
    )

    assert result.returncode != 0
    assert error in result.stderr
    assert result.stdout.splitlines()[-1] == (
        "FAIL fprintd sees the sensor: fprintd-list lists no sensor"
    )
