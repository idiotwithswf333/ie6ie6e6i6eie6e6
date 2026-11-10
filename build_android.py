#!/usr/bin/env python3
"""Local Android build driver for sm64coopdx (mirrors the CI 'build-android' job).

Requirements (Linux / WSL2): JDK 17, Android SDK (platform 33, build-tools 33.0.2, NDK),
build-essential, python3, apksigner, and your own US baserom at ./baserom.us.z64

Usage:  python3 build_android.py [--lto] [--abi arm64-v8a] [--jobs N]
Output: build/us_pc/sm64coopdx.apk  (same applicationId + signing key as the old port,
        versionCode 43 > 42, so it installs over the old build as an update)
"""
import argparse, os, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def run(cmd, **kw):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(cmd, check=True, cwd=kw.pop("cwd", ROOT), **kw)

def find_sdk():
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(var) and Path(os.environ[var]).is_dir():
            return Path(os.environ[var])
    guess = Path.home() / "android-sdk"
    if guess.is_dir():
        return guess
    sys.exit("Android SDK not found. Set ANDROID_HOME (needs platform 33 + build-tools 33.0.2 + NDK).")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lto", action="store_true", help="enable ThinLTO (faster, slower build)")
    ap.add_argument("--abi", default="", help="build one ABI only, e.g. arm64-v8a")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    a = ap.parse_args()

    if not (ROOT / "baserom.us.z64").is_file():
        sys.exit("Put your own US SM64 ROM at ./baserom.us.z64 first (it is not bundled).")
    for tool in ("make", "java", "apksigner"):
        if not shutil.which(tool):
            sys.exit(f"Missing required tool: {tool}")

    sdk = find_sdk()
    (ROOT / "platform" / "local.properties").write_text(f"sdk.dir={sdk}\n")
    env = dict(os.environ, ANDROID_HOME=str(sdk))

    # 1) extract assets / generate sources
    run(["make", f"-j{a.jobs}", "TOUCH_CONTROLS=1"], env=env)

    # 2) native + apk
    gradle = [str(ROOT / "platform" / "gradlew"), "assembleRelease"]
    if a.lto:
        gradle += ["-Pandroid.injected.ndk.args=ENABLE_LTO=1"]
    os.chmod(ROOT / "platform" / "gradlew", 0o755)
    run(gradle, env=env, cwd=ROOT / "platform" if False else ROOT)

    # 3) sign with the bundled key so it upgrades the old install
    out = ROOT / "platform/app/build/outputs/apk/release/app-release-unsigned.apk"
    run(["apksigner", "sign", "--key", "platform/android/key.pk8",
         "--cert", "platform/android/certificate.pem", str(out)], env=env)
    dest = ROOT / "build" / "us_pc"; dest.mkdir(parents=True, exist_ok=True)
    shutil.move(str(out), dest / "sm64coopdx.apk")
    print("\nDone ->", dest / "sm64coopdx.apk")

if __name__ == "__main__":
    main()
