# Android SSL Unpinning Helper

This script automates the process of fetching, patching, and reinstalling an Android application from a connected device to bypass SSL pinning.

## Prerequisites

This tool requires [mitmproxy/android-unpinner](https://github.com/mitmproxy/android-unpinner) to be installed and available in your PATH.

## Usage

```bash
./unpin_install.py [options] <package_name>
```

**Example:**

```bash
./unpin_install.py com.example.app
```

### Options

| Option | Description |
|---|---|
| `package` | Android package name (e.g., com.example.app) |
| `--outdir` | Directory to store APKs (default: `./apks/<package>`) |
| `-d`, `--device` | ADB device serial to use if multiple devices are connected |
| `-f`, `--force` | Pass --force to android-unpinner commands |
| `-v`, `--verbose` | Increase verbosity (repeatable) |
| `--uninstall-first` | Uninstall the app before reinstalling (uses `adb uninstall`) |

## How it works

The script performs the following steps:

1.  **Get APKs:** It uses `android-unpinner get-apks` to pull the APK files for the specified package from your connected Android device.
2.  **Patch APKs:** It then uses `android-unpinner patch-apks` to modify the downloaded APKs to disable SSL pinning.
3.  **Install Patched APKs:** Finally, it uses `android-unpinner install` to reinstall the modified APKs onto your device.

This allows you to intercept and inspect the network traffic of the application using a tool like mitmproxy.
