# Drive the Sensor with the Open driver

The Dell plugin, the only other driver for the Sensor, corrupted its heap during scans and crashed fprintd in 15 of 80 checks across versions 0.0.6 and 0.0.4; its license forbids reverse engineering. The Open driver passed 40 checks without a crash, so the Sensor runs on it. Until upstream accepts `27c6:530c`, the Driver package is built from a local patch and held back with `IgnorePkg`.
