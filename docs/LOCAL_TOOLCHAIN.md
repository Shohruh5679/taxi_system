# Local Flutter and Android Toolchain

Installation record: 2026-11-21. This records the actual Windows development environment; it does not mark any taxi application feature as implemented.

## Installed and configured

| Component | Version / path |
|---|---|
| Flutter stable | 3.50.1, revision `ae9b586f34`; `C:\Users\yovbo\develop\flutter` |
| Dart (bundled with Flutter) | 3.14.0 |
| Java | Eclipse Temurin JDK 17.0.21.1+2; `C:\Users\yovbo\develop\java\jdk-17.0.21.1+2` |
| Android SDK | `C:\Users\yovbo\AppData\Local\Android\Sdk` |
| Android platform / build tools | Android API 36 / 36.0.0 |
| Android command-line tools | 23.0, including the Android CLI and sdkmanager compatibility wrapper |
| Android platform tools | 37.0.3 |
| Android NDK | 28.2.13676358 (r28c) |
| Editor support | Existing VS Code Dart/Flutter extensions; workspace SDK path in `.vscode/settings.json` |

Flutter came from the official Flutter Git repository's stable branch. The JDK archive SHA-256 and Android command-line archive SHA-1 matched their official download metadata before extraction. Android packages were installed through Google's Android CLI. No unofficial mirror was used.

User-level PATH contains Flutter, Java, Android platform-tools and command-line tools. `JAVA_HOME`, `ANDROID_HOME` and `ANDROID_SDK_ROOT` point to the locations above. Flutter also has explicit `android-sdk` and `jdk-dir` settings. Previous user environment values were saved in `C:\Users\yovbo\develop\downloads\environment-before-flutter.json` before changes.

Flutter and Dart analytics were disabled. Android CLI installation commands used `--no-metrics`. SDK license handling was completed under the user's express authorization; `flutter doctor -v` confirms all Android licenses accepted.

## Verification

- `flutter --version` and `dart --version`: passed.
- `flutter doctor -v`: Flutter, Android toolchain, Windows host, browser targets and network checks passed.
- `adb devices -l`: works; no Android phone is connected.
- `flutter analyze` on the isolated smoke project: passed, no issues (70.4 seconds on its first run).
- `flutter test`: passed, one generated counter widget test.
- Android ARM64 debug APK: `flutter build apk --debug --target-platform android-arm64` passed on 2026-11-27. Android SDK tools verified the APK Signature Scheme v2 signature and manifest. The APK contains `arm64-v8a`, requires API 24 or later, and targets API 36.

The APK is at `C:\Users\yovbo\develop\checks\flutter_toolchain_smoke\build\app\outputs\flutter-apk\app-debug.apk` (86,439,415 bytes). SHA-256 is `48821e70790af0e7d3e81869095c5667aeff3d4e1b8edb746877894cd5f644bf`. Device execution is unverified because `adb devices -l` reported no connected device.

The isolated SDK smoke project is at `C:\Users\yovbo\develop\checks\flutter_toolchain_smoke`, outside the taxi repository. It is a generated toolchain test, not the Khiva Taxi application. Its Gradle heap is capped at 2 GiB with two workers because this computer has approximately 8 GiB RAM.

Gradle 9.5.0 was downloaded for that generated project. An independently downloaded official archive matched the published SHA-256 `a3c4ba4aca8f0075688b9c5b18939fd28e8cb4357c227da5c1d9f38343791439`.

The regular Gradle download of the ARM64 debug engine stalled. A resumed, segmented download from the official Google Cloud object matched its published MD5 `7bc5a7a851cc2fb65654ae99cc2572a7`. The assembled file has SHA-256 `a1bd1f28b951b2df75f19fea4f01e6c5d8a5a21a8a6ff8640cecfa8dadf431d3`. The smoke project's Android Gradle configuration reads that one module from `C:\Users\yovbo\develop\checks\verified-flutter-maven`. The build passed with Gradle 9.5.0 and emitted a deprecation warning about future Gradle 10 compatibility.

## Using the installation

Reopen VS Code and its terminals when convenient so existing processes inherit the updated PATH. No reboot is needed for the SDK installation. In a new PowerShell terminal:

```powershell
flutter --version
dart --version
flutter doctor -v
adb devices -l
```

For an already-open PowerShell terminal, refresh its process environment without changing persistent settings again:

```powershell
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
$env:JAVA_HOME = [Environment]::GetEnvironmentVariable('JAVA_HOME', 'User')
$env:ANDROID_HOME = [Environment]::GetEnvironmentVariable('ANDROID_HOME', 'User')
$env:ANDROID_SDK_ROOT = [Environment]::GetEnvironmentVariable('ANDROID_SDK_ROOT', 'User')
```

## Remaining platform limits

Visual Studio's C++ desktop workload is absent. Flutter doctor reports this for Windows desktop targets; Android development does not require that workload. It was not installed solely to make an unrelated doctor category green.

No emulator/system image was installed and no phone is connected. WMI reported `VirtualizationFirmwareEnabled=false`, but a subsequent system check reported `HypervisorPresent=true`; the first flag alone therefore does not establish that BIOS virtualization is disabled. Emulator acceleration remains untested. Android runtime testing needs a connected phone with USB debugging authorized, or a configured emulator with working acceleration. No phone authorization or BIOS change was fabricated. iOS build/signing still requires the macOS development environment described in DEPLOYMENT_GUIDE.

## References

Official setup references: [Flutter installation](https://docs.flutter.dev/install/manual), [Flutter Android setup](https://docs.flutter.dev/platform-integration/android/setup), [Android SDK tools](https://developer.android.com/tools/sdkmanager), [Temurin archive installation](https://adoptium.net/installation/archives).
