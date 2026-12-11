import os
import subprocess
from pathlib import Path

import pytest

CHECK = Path(__file__).resolve().parent.parent / "bin" / "fingerprint-check"

FPRINTD_LISTS_SENSOR = (
    "echo 'found 1 devices'\necho 'Device at /net/reactivated/Fprint/Device/0'\n"
)
FPRINTD_LISTS_NOTHING = "echo 'No devices available'\nexit 1\n"

GDM_PACKAGE_FILE = "user-db:user\nfile-db:/usr/share/gdm/greeter-dconf-defaults\n"
GDM_REPLACEMENT_FILE = (
    "user-db:user\nsystem-db:gdm\nfile-db:/usr/share/gdm/greeter-dconf-defaults\n"
)
POLKIT_PACKAGE_FILE = (
    "#%PAM-1.0\n"
    "\n"
    "auth       include      system-auth\n"
    "account    include      system-auth\n"
    "password   include      system-auth\n"
    "session    include      system-auth\n"
)
POLKIT_REPLACEMENT_FILE = (
    "#%PAM-1.0\n"
    "\n"
    "auth       sufficient   pam_fprintd.so timeout=10\n"
    "auth       include      system-auth\n"
    "account    include      system-auth\n"
    "password   include      system-auth\n"
    "session    include      system-auth\n"
)
DRIVER_PACKAGE = "libfprint-goodix53x5-533c-git"
SENSOR_PASS_LINES = [
    "PASS Sensor on USB",
    "PASS Driver package installed",
    "PASS Driver package in IgnorePkg",
    "PASS fprintd sees the sensor",
]
GDM_PASS_LINE = "PASS /etc/dconf/profile/gdm matches gdm"
LINES_BEFORE = {"gdm": SENSOR_PASS_LINES, "polkit": [*SENSOR_PASS_LINES, GDM_PASS_LINE]}
MATCHING_FILES = {
    "usr/share/dconf/profile/gdm": GDM_PACKAGE_FILE,
    "etc/dconf/profile/gdm": GDM_REPLACEMENT_FILE,
    "usr/lib/pam.d/polkit-1": POLKIT_PACKAGE_FILE,
    "etc/pam.d/polkit-1": POLKIT_REPLACEMENT_FILE,
}


def write_stub(stub_dir, name, body):
    stub = stub_dir / name
    stub.write_text("#!/bin/sh\n" + body)
    stub.chmod(0o755)


def write_files(root, files):
    """Write each file under root, skipping a path whose text is None."""
    for path, text in files.items():
        if text is not None:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text)


def run_check(
    tmp_path,
    sensor_present,
    installed,
    fprintd_list,
    files=None,
    ignored=(DRIVER_PACKAGE,),
    switchable="false",
):
    """Run fingerprint-check with stub lsusb, pacman, pacman-conf, fprintd-list and
    gsettings first on PATH.

    pacman-conf lists ignored as IgnorePkg, and gsettings prints switchable as the
    value of enable-switchable-authentication. FINGERPRINT_ROOT is tmp_path, which
    holds MATCHING_FILES updated by files.
    """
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

    ignore_lines = "".join(f"echo '{name}'\n" for name in ignored)
    write_stub(
        tmp_path, "pacman-conf", '[ "$1" = IgnorePkg ] || exit 1\n' + ignore_lines
    )

    write_stub(tmp_path, "fprintd-list", fprintd_list)

    write_stub(
        tmp_path,
        "gsettings",
        '[ "$*" = "get org.gnome.login-screen enable-switchable-authentication" ]'
        f" || exit 1\necho '{switchable}'\n",
    )

    write_files(tmp_path, {**MATCHING_FILES, **(files or {})})

    env = {
        **os.environ,
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "FINGERPRINT_ROOT": str(tmp_path),
    }
    return subprocess.run([CHECK], check=False, env=env, capture_output=True, text=True)


def test_missing_sensor_fails_step_1(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=False,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        "FAIL Sensor on USB: lsusb -d 27c6:530c found no sensor"
    ]


def test_missing_driver_package_fails_step_2(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed=set(),
        fprintd_list=FPRINTD_LISTS_SENSOR,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        "PASS Sensor on USB",
        (
            "FAIL Driver package installed: "
            "pacman -Q libfprint-goodix53x5-533c-git found no package"
        ),
    ]


def test_arch_fprintd_fails_step_2_and_names_it(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={"fprintd"},
        fprintd_list=FPRINTD_LISTS_SENSOR,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        "PASS Sensor on USB",
        "FAIL Driver package installed: Arch's fprintd is installed instead",
    ]


def test_driver_package_missing_from_ignorepkg_fails_step_3(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
        ignored=("linux",),
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        "PASS Sensor on USB",
        "PASS Driver package installed",
        (
            "FAIL Driver package in IgnorePkg: "
            "/etc/pacman.conf does not hold back libfprint-goodix53x5-533c-git"
        ),
    ]


def test_no_fprintd_device_fails_step_4(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_NOTHING,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        "PASS Sensor on USB",
        "PASS Driver package installed",
        "PASS Driver package in IgnorePkg",
        "FAIL fprintd sees the sensor: fprintd-list lists no sensor",
    ]


def test_all_steps_pass(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
    )

    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "PASS Sensor on USB",
        "PASS Driver package installed",
        "PASS Driver package in IgnorePkg",
        "PASS fprintd sees the sensor",
        "PASS /etc/dconf/profile/gdm matches gdm",
        "PASS /etc/pam.d/polkit-1 matches polkit",
        "PASS /etc/pam.d/sudo has no pacnew",
        "PASS Switchable authentication off",
    ]


def test_switchable_authentication_on_fails_step_8(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
        switchable="true",
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        *SENSOR_PASS_LINES,
        GDM_PASS_LINE,
        "PASS /etc/pam.d/polkit-1 matches polkit",
        "PASS /etc/pam.d/sudo has no pacnew",
        "FAIL Switchable authentication off: enable-switchable-authentication is not false",
    ]
    assert "true" in result.stderr


def test_sudo_pacnew_fails_step_7(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
        files={"etc/pam.d/sudo.pacnew": "#%PAM-1.0\n"},
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        *SENSOR_PASS_LINES,
        GDM_PASS_LINE,
        "PASS /etc/pam.d/polkit-1 matches polkit",
        "FAIL /etc/pam.d/sudo has no pacnew: /etc/pam.d/sudo.pacnew exists",
    ]


def test_fprintd_list_error_reaches_stderr(tmp_path):
    error = (
        "ListEnrolledFingers failed: GDBus.Error:"
        "net.reactivated.Fprint.Error.AlreadyInUse: Device was already claimed"
    )
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=f"echo '{error}' >&2\nexit 1\n",
    )

    assert result.returncode != 0
    assert error in result.stderr
    assert result.stdout.splitlines()[-1] == (
        "FAIL fprintd sees the sensor: fprintd-list lists no sensor"
    )


@pytest.mark.parametrize(
    ("package", "files", "changed_line", "fail_line"),
    [
        (
            "gdm",
            {"usr/share/dconf/profile/gdm": "user-db:user\nfile-db:/usr/share/gdm/x\n"},
            "file-db:/usr/share/gdm/x",
            (
                "FAIL /etc/dconf/profile/gdm matches gdm: "
                "/usr/share/dconf/profile/gdm changed"
            ),
        ),
        (
            "polkit",
            {
                "usr/lib/pam.d/polkit-1": POLKIT_PACKAGE_FILE.replace(
                    "session    include      system-auth",
                    "session    include      system-login",
                )
            },
            "session    include      system-login",
            "FAIL /etc/pam.d/polkit-1 matches polkit: /usr/lib/pam.d/polkit-1 changed",
        ),
    ],
    ids=["gdm", "polkit"],
)
def test_changed_package_file_fails_and_shows_the_diff(
    tmp_path, package, files, changed_line, fail_line
):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
        files=files,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [*LINES_BEFORE[package], fail_line]
    assert changed_line in result.stderr


@pytest.mark.parametrize(
    ("package", "missing_file", "fail_line"),
    [
        (
            "gdm",
            "usr/share/dconf/profile/gdm",
            (
                "FAIL /etc/dconf/profile/gdm matches gdm: "
                "/usr/share/dconf/profile/gdm is missing"
            ),
        ),
        (
            "polkit",
            "usr/lib/pam.d/polkit-1",
            (
                "FAIL /etc/pam.d/polkit-1 matches polkit: "
                "/usr/lib/pam.d/polkit-1 is missing"
            ),
        ),
    ],
    ids=["gdm", "polkit"],
)
def test_missing_package_file_fails(tmp_path, package, missing_file, fail_line):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
        files={missing_file: None},
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [*LINES_BEFORE[package], fail_line]


@pytest.mark.parametrize(
    ("package", "missing_file", "fail_line"),
    [
        (
            "gdm",
            "etc/dconf/profile/gdm",
            "FAIL /etc/dconf/profile/gdm matches gdm: /etc/dconf/profile/gdm is missing",
        ),
        (
            "polkit",
            "etc/pam.d/polkit-1",
            "FAIL /etc/pam.d/polkit-1 matches polkit: /etc/pam.d/polkit-1 is missing",
        ),
    ],
    ids=["gdm", "polkit"],
)
def test_missing_replacement_file_fails(tmp_path, package, missing_file, fail_line):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
        files={missing_file: None},
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [*LINES_BEFORE[package], fail_line]


@pytest.mark.parametrize(
    ("package", "files", "fail_line"),
    [
        (
            "gdm",
            {"etc/dconf/profile/gdm": GDM_PACKAGE_FILE},
            (
                "FAIL /etc/dconf/profile/gdm matches gdm: "
                "/etc/dconf/profile/gdm lacks the line system-db:gdm"
            ),
        ),
        (
            "polkit",
            {"etc/pam.d/polkit-1": POLKIT_PACKAGE_FILE},
            (
                "FAIL /etc/pam.d/polkit-1 matches polkit: /etc/pam.d/polkit-1 lacks the line "
                "auth       sufficient   pam_fprintd.so timeout=10"
            ),
        ),
    ],
    ids=["gdm", "polkit"],
)
def test_replacement_file_without_added_line_fails(tmp_path, package, files, fail_line):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
        files=files,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [*LINES_BEFORE[package], fail_line]


def test_polkit_added_line_with_single_spaces_fails(tmp_path):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
        files={
            "etc/pam.d/polkit-1": POLKIT_REPLACEMENT_FILE.replace(
                "auth       sufficient   pam_fprintd.so",
                "auth sufficient pam_fprintd.so",
            )
        },
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [
        *LINES_BEFORE["polkit"],
        (
            "FAIL /etc/pam.d/polkit-1 matches polkit: /etc/pam.d/polkit-1 lacks the line "
            "auth       sufficient   pam_fprintd.so timeout=10"
        ),
    ]


GDM_FAIL_OUT_OF_PLACE = (
    "FAIL /etc/dconf/profile/gdm matches gdm: "
    "/etc/dconf/profile/gdm has the line system-db:gdm out of place"
)
POLKIT_FAIL_OUT_OF_PLACE = (
    "FAIL /etc/pam.d/polkit-1 matches polkit: /etc/pam.d/polkit-1 has the line "
    "auth       sufficient   pam_fprintd.so timeout=10 out of place"
)


@pytest.mark.parametrize(
    ("package", "files", "fail_line"),
    [
        (
            "gdm",
            {
                "etc/dconf/profile/gdm": (
                    "system-db:gdm\n"
                    "user-db:user\n"
                    "file-db:/usr/share/gdm/greeter-dconf-defaults\n"
                )
            },
            GDM_FAIL_OUT_OF_PLACE,
        ),
        (
            "gdm",
            {
                "etc/dconf/profile/gdm": (
                    "user-db:user\n"
                    "system-db:gdm\n"
                    "system-db:gdm\n"
                    "file-db:/usr/share/gdm/greeter-dconf-defaults\n"
                )
            },
            GDM_FAIL_OUT_OF_PLACE,
        ),
        (
            "polkit",
            {
                "etc/pam.d/polkit-1": (
                    "#%PAM-1.0\n"
                    "\n"
                    "auth       include      system-auth\n"
                    "auth       sufficient   pam_fprintd.so timeout=10\n"
                    "account    include      system-auth\n"
                    "password   include      system-auth\n"
                    "session    include      system-auth\n"
                )
            },
            POLKIT_FAIL_OUT_OF_PLACE,
        ),
        (
            "polkit",
            {
                "etc/pam.d/polkit-1": (
                    "#%PAM-1.0\n"
                    "\n"
                    "auth       sufficient   pam_fprintd.so timeout=10\n"
                    "auth       sufficient   pam_fprintd.so timeout=10\n"
                    "auth       include      system-auth\n"
                    "account    include      system-auth\n"
                    "password   include      system-auth\n"
                    "session    include      system-auth\n"
                )
            },
            POLKIT_FAIL_OUT_OF_PLACE,
        ),
    ],
    ids=["gdm-moved", "gdm-twice", "polkit-moved", "polkit-twice"],
)
def test_added_line_out_of_place_or_twice_fails(tmp_path, package, files, fail_line):
    result = run_check(
        tmp_path,
        sensor_present=True,
        installed={DRIVER_PACKAGE},
        fprintd_list=FPRINTD_LISTS_SENSOR,
        files=files,
    )

    assert result.returncode != 0
    assert result.stdout.splitlines() == [*LINES_BEFORE[package], fail_line]
