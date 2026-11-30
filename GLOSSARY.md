## Sensor

The Goodix fingerprint sensor in the power button of the Dell G5 5590, USB ID `27c6:530c`.

Avoid: scanner, reader, device.

## Dell plugin

Dell's closed-source Goodix 53xc driver binary, which TOD libfprint loads to drive the sensor.

Avoid: driver, blob.

## TOD libfprint

The `libfprint-tod` fork of libfprint, which can load vendor driver plugins. It replaces stock libfprint.

Avoid: patched libfprint.
