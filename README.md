# Fingerprint login on the Dell G5 5590

This repository sets up the Sensor of the Dell G5 5590 on Arch Linux with GNOME. The Lock screen, sudo and the Admin dialog accept a finger. The Login screen asks only for the password. It covers the Dell G5 5590 only.

## Install

Run `bin/fingerprint-install` by hand, from a terminal. It uses sudo and compiles libfprint and fprintd, so it cannot run unattended.

The script does these things:

1. It installs usbutils, then builds the Driver package from `packaging/goodix53x5-530c` with `makepkg -sri --needed` and installs it. Pacman asks to remove Arch's fprintd, which the Driver package replaces. `-r` removes the build tools after the build.
2. It installs the dconf profile `/etc/dconf/profile/gdm` and the key file `/etc/dconf/db/gdm.d/00-fingerprint`, which turn the finger off on the Login screen.
3. It installs the dconf profile `/etc/dconf/profile/user` and the key file `/etc/dconf/db/local.d/00-lock-screen`, which turn Switchable authentication off (see Lock screen loop).
4. It installs `/etc/pam.d/sudo` and `/etc/pam.d/polkit-1`, which let sudo and the Admin dialog try the finger for 10 seconds before asking for the password.
5. It runs `dconf update` to compile the dconf files.

After the first install, hold the Driver package back from upgrades, so that `yay -Syu --devel` cannot replace it with the AUR build, which lacks `27c6:530c`. Set this line in `/etc/pacman.conf`, or add the package to an `IgnorePkg` line that is already there:

```
IgnorePkg   = libfprint-goodix53x5-533c-git
```

The reasons for this setup:

- The Lock screen, sudo and the Admin dialog accept a finger. The Login screen, text consoles and `su` accept only the password, because only the password unlocks the GNOME keyring.
- Automatic login must be off (Settings, then Users, then Automatic Login). Automatic login skips the Login screen and leaves the keyring locked.
- Every place that accepts a finger also accepts the password.

Before you test sudo after an install, open a root shell in a second terminal and keep it open. If the new `/etc/pam.d/sudo` breaks sudo, use that shell to repair it.

### Lock screen loop

GNOME Shell 51 turns Switchable authentication on by default. When it is on and fprintd is already running at a session's first lock, the Lock screen opens a new GDM reauthentication channel every 30 to 50 ms. GDM keeps every worker it starts, so after about 11 seconds the session's GDM worker reaches its limit of 1024 open files, and the Lock screen refuses both the finger and the password. The Driver package's udev rule `99-goodix53x5-milan-persist.rules` starts fprintd at boot, so every session hits the loop on its first lock. Turning Switchable authentication off stops the loop. This machine does not use it: it serves only SSSD smartcards, passkeys and web login, and Arch's gdm ships no `gdm-switchable-auth` PAM file.

If the Lock screen refuses you, press Ctrl+Alt+F3, log in, and run `loginctl unlock-sessions`. Then log out and back in before you lock again, because the session's GDM worker stays out of files.

### Files after a package update

When a sudo update changes its PAM file, pacman writes `/etc/pam.d/sudo.pacnew`. Step 7 of `bin/fingerprint-check` FAILs while that file exists. Merge it into `/etc/pam.d/sudo`, keep the `pam_fprintd` rule, then delete `/etc/pam.d/sudo.pacnew`.

`/etc/dconf/profile/gdm` and `/etc/pam.d/polkit-1` are Replacement files. Each is a copy of its package's file plus one added line: `system-db:gdm` for gdm's `/usr/share/dconf/profile/gdm`, and the `pam_fprintd` rule for polkit's `/usr/lib/pam.d/polkit-1`. Pacman neither updates a Replacement file nor warns when the package's file changes. Steps 5 and 6 of `bin/fingerprint-check` compare each Replacement file with its package file (see Check).

When step 5 or 6 FAILs, rebuild the repository's Replacement file, `etc/dconf/profile/gdm` or `etc/pam.d/polkit-1`, from the new package file:

1. Copy the new package file over the repository's Replacement file.
2. Put the added line back: `system-db:gdm` after `user-db:user` for gdm, or `auth       sufficient   pam_fprintd.so timeout=10` before `auth       include      system-auth` for polkit.
3. Run `bin/fingerprint-install`, then `bin/fingerprint-check`.

Fix the repository's file, not only the file in `/etc`, because the install command copies from the repository and the next install undoes a fix made to `/etc` alone.

## Driver package

`packaging/goodix53x5-530c` builds the Driver package. Its `PKGBUILD` is the AUR package `libfprint-goodix53x5-533c-git` with two changes: the driver source is pinned to commit `52584a5`, and `530c.patch` adds `27c6:530c` to the Open driver. `docs/adr/0001-open-driver.md` records why the Sensor runs on the Open driver.

Run `bin/fingerprint-install` again when the Driver package must be rebuilt, such as when a library it links against changes after a system update and fprintd stops starting.

The patch is upstream as `nikicat/goodix53x5-libfprint#1`, on top of `seaweeduk/goodix53x5-libfprint#334`. Once both are merged and the AUR package lists `27c6:530c`, install the AUR package instead, delete `packaging/goodix53x5-530c`, and remove the Driver package from `IgnorePkg` and step 3 from the check.

## Enroll

Enroll a finger in GNOME Settings (Users, then Fingerprint Login) or with `fprintd-enroll`. The project does not script enrollment, because it needs several physical touches.

## Check

Run `bin/fingerprint-check`. It prints one PASS or FAIL line per step and stops at the first failure. When a step fails, it prints that step's command output on stderr.

The steps, in order:

1. The Sensor is on USB (`lsusb -d 27c6:530c`).
2. The Driver package is installed, not Arch's fprintd (`pacman -Q libfprint-goodix53x5-533c-git`). Installing Arch's fprintd removes the Driver package.
3. `/etc/pacman.conf` holds the Driver package back (`pacman-conf IgnorePkg` lists `libfprint-goodix53x5-533c-git`). See Install.
4. fprintd sees the Sensor (`fprintd-list "$USER"`).
5. `/etc/dconf/profile/gdm` matches gdm: it has the line `system-db:gdm` once, directly after `user-db:user`, and without that line it equals `/usr/share/dconf/profile/gdm`. Without that line the Login screen accepts a finger again, so the step also FAILs when the line is missing. The step also FAILs when the line is doubled or out of place.
6. `/etc/pam.d/polkit-1` matches polkit: it has the line `auth       sufficient   pam_fprintd.so timeout=10` once, directly before `auth       include      system-auth`, and without that line it equals `/usr/lib/pam.d/polkit-1`. The step also FAILs when the line is doubled or out of place.
7. `/etc/pam.d/sudo.pacnew` does not exist.
8. Switchable authentication is off: `gsettings get org.gnome.login-screen enable-switchable-authentication` prints `false`. See Lock screen loop.

Run the check after each system update, because an update can change the package file behind a Replacement file.

### Check the password fallback

Sudo, the Admin dialog and the Lock screen must accept the password when fprintd cannot run or the Sensor does not respond. Check this by hand, in this order:

1. Run `sudo systemctl mask --runtime --now fprintd`. A plain `systemctl stop` does not stop fprintd for long: D-Bus starts it again on the next request, because `/usr/share/dbus-1/system-services/net.reactivated.Fprint.service` has `SystemdService=fprintd.service`. The `--runtime` mask ends at reboot.
2. Run `sudo -k; sudo true` and confirm that sudo asks for the password and accepts it.
3. Run `pkexec true` and confirm that the Admin dialog accepts the password. Lock the session and confirm that the Lock screen accepts the password.
4. Run `sudo systemctl unmask --runtime fprintd`.
5. Run `sudo -k; sudo true`, do not touch the Sensor, and confirm that the password prompt appears after 10 seconds. This covers a Sensor that does not respond, such as during its overheating lockout.

### Check the Open driver under load

After a rebuild of the Driver package, run `tools/fingerprint-crash-loop` and touch the Sensor with an enrolled finger at each prompt. It runs 40 checks through fprintd, which take 6 to 13 minutes depending on how many wait out their 15-second timeout, and prints after each check whether fprintd crashed. Half of the checks release the Sensor as pam_fprintd does; the other half end without releasing it. The Open driver passed 40 checks without a crash (`docs/adr/0001-open-driver.md`), so any crash is new.

## Undo

Run these steps in order, from an open root shell:

1. Remove the fingerprint rule from sudo:

   ```sh
   sed -i '/pam_fprintd/d' /etc/pam.d/sudo
   ```

   Never delete `/etc/pam.d/sudo`. Without it, sudo falls back to `/etc/pam.d/other`, whose `pam_deny.so` refuses everyone.

2. Delete `/etc/pam.d/polkit-1`, so that polkit uses `/usr/lib/pam.d/polkit-1` again:

   ```sh
   rm /etc/pam.d/polkit-1
   ```

3. Delete the dconf profiles and key files, then compile dconf again:

   ```sh
   rm /etc/dconf/profile/gdm /etc/dconf/db/gdm.d/00-fingerprint \
     /etc/dconf/profile/user /etc/dconf/db/local.d/00-lock-screen
   dconf update
   ```

4. Install Arch's fprintd. Pacman asks to remove the Driver package, which it replaces. Then delete the Driver package from the `IgnorePkg` line in `/etc/pacman.conf`:

   ```sh
   pacman -S fprintd
   ```

## Known quirks of the Sensor

- Press and hold about a second for each enrollment stage.
- The Sensor locks itself out after repeated touches to protect against overheating. Use the password until it accepts touches again.
- When fprintd reports `AlreadyInUse`, run `sudo systemctl restart fprintd` to clear it.
