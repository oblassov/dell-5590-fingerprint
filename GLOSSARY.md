## Sensor

The Goodix fingerprint sensor in the power button of the Dell G5 5590, USB ID `27c6:530c`.

Avoid: scanner, reader, device.

## Open driver

The open-source goodix53x5 libfprint driver from `seaweeduk/goodix53x5-libfprint`, with the GM168SEC family of its pull request #334 and the `27c6:530c` support of `nikicat/goodix53x5-libfprint#1`, which drives the Sensor.

Avoid: new driver, Milan driver, goodix53x5.

## Driver package

The pacman package `libfprint-goodix53x5-533c-git` that ships the Open driver with its own libfprint and fprintd and replaces Arch's fprintd.

Avoid: AUR package.

## Dell plugin

Dell's closed-source Goodix 53xc driver binary, loaded by the `libfprint-tod` fork of libfprint. It drove the Sensor before the Open driver.

Avoid: driver, blob.

## Login screen

The GDM screen that starts a new GNOME session: after boot, after logging out, and when switching user.

Avoid: greeter, first login.

## Lock screen

The GNOME Shell screen that unlocks a running session after it locks.

Avoid: unlock dialog.

## Admin dialog

The GNOME Shell dialog that asks for authentication when an app requests administrator rights through polkit.

Avoid: polkit prompt, password popup.

## Replacement file

A file the install command puts in `/etc` that replaces a package's file completely, so pacman neither updates it nor warns when the package's file changes: `/etc/dconf/profile/gdm` and `/etc/pam.d/polkit-1`.

Avoid: copy, override, shadow file.

## Switchable authentication

The GNOME login-screen option `enable-switchable-authentication`, on by default, that adds a second set of unlock methods served by the `gdm-switchable-auth` PAM service for SSSD smartcards, passkeys and web login. With fprintd running, it makes the Lock screen loop until it refuses every login.

Avoid: SSSD mode, switchable auth.
