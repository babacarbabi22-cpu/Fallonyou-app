#!/usr/bin/env python3
"""Check the iPhone sound release before signing and inspect a built IPA.

This checks packaged configuration, not delivery or playback on a real iPhone.
It never contacts Apple, sends a notification, or starts a build.
"""

import argparse
import io
import json
import plistlib
from pathlib import Path
import subprocess
import sys
import tempfile
import wave
from zipfile import ZipFile


BUNDLE_ID = "app.fallonyou.twa"
RELEASE_VERSION = "1.0.1"
SOUND = "fallonyou_hi_lo.wav"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_audio(audio):
    with wave.open(io.BytesIO(audio), "rb") as sound:
        require(sound.getcomptype() == "NONE", "Sound must be uncompressed PCM.")
        require(sound.getsampwidth() == 2, "Sound must use 16-bit samples.")
        seconds = sound.getnframes() / sound.getframerate()
        require(2 < seconds < 3, "The selected longer hi-lo sample must be preserved.")


def verify_source(root):
    app = root / "ios/App/App"
    audio = (app / SOUND).read_bytes()
    verify_audio(audio)
    config = json.loads((root / "capacitor.config.json").read_text())
    require(config["appId"] == BUNDLE_ID, "Do not change the existing app identity.")
    require(config.get("android", {}).get("includePlugins") == [],
            "Keep the new native notification plugin disabled on Android.")
    require(set(config["plugins"]["PushNotifications"]["presentationOptions"])
            == {"sound", "banner", "list"}, "Missing native notification presentation options.")
    package = json.loads((root / "package.json").read_text())
    require("@capacitor/push-notifications" in package["dependencies"],
            "Missing push notification dependency.")
    lock = json.loads((root / "package-lock.json").read_text())
    require(lock["packages"][""]["dependencies"]["@capacitor/push-notifications"]
            == package["dependencies"]["@capacitor/push-notifications"],
            "Manifest and lockfile must agree.")
    require("node_modules/@capacitor/push-notifications" in lock["packages"],
            "The notification plugin must be locked for npm ci.")
    project = (root / "ios/App/App.xcodeproj/project.pbxproj").read_text()
    resources = project.split("/* Begin PBXResourcesBuildPhase section */")[1].split(
        "/* End PBXResourcesBuildPhase section */")[0]
    require(f"{SOUND} in Resources" in resources, "Sound is not in Copy Bundle Resources.")
    require(project.count(f"MARKETING_VERSION = {RELEASE_VERSION};") == 2,
            "Both iPhone configurations must use the new release version.")
    require(project.count("CODE_SIGN_ENTITLEMENTS = App/App.entitlements;") == 2,
            "Both configurations must sign the push entitlements.")
    require("APS_ENVIRONMENT = production;" in project, "Release must use production APNs.")
    require("APS_ENVIRONMENT = development;" in project, "Debug APNs configuration is missing.")
    entitlements = plistlib.loads((app / "App.entitlements").read_bytes())
    require(entitlements.get("aps-environment") == "$(APS_ENVIRONMENT)",
            "APNs entitlement must match the build configuration.")
    require("com.apple.developer.usernotifications.critical-alerts" not in entitlements,
            "This release uses ordinary sounds, not critical alerts.")
    info = plistlib.loads((app / "Info.plist").read_bytes())
    require(bool(info.get("NSMicrophoneUsageDescription")), "Preserve the microphone permission.")
    delegate = (app / "AppDelegate.swift").read_text()
    require(".capacitorDidRegisterForRemoteNotifications" in delegate,
            "Missing registration callback.")
    require(".capacitorDidFailToRegisterForRemoteNotifications" in delegate,
            "Missing registration failure callback.")
    require("CapacitorPushNotifications" in (root / "ios/App/Podfile").read_text(),
            "The iOS plugin pod is missing.")
    return audio


def verify_ipa(path, expected_audio):
    with ZipFile(path) as archive:
        infos = [name for name in archive.namelist()
                 if name.startswith("Payload/") and name.endswith(".app/Info.plist")
                 and name.count("/") == 2]
        require(len(infos) == 1, "Expected exactly one app in the IPA.")
        prefix = infos[0].removesuffix("Info.plist")
        info = plistlib.loads(archive.read(infos[0]))
        require(info.get("CFBundleIdentifier") == BUNDLE_ID, "Wrong IPA bundle identifier.")
        require(info.get("CFBundleShortVersionString") == RELEASE_VERSION, "Wrong IPA version.")
        require(info.get("UIDeviceFamily") == [1], "Keep this release iPhone-only.")
        require(bool(info.get("NSMicrophoneUsageDescription")), "IPA lost microphone permission.")
        require(archive.read(prefix + SOUND) == expected_audio, "IPA lost or changed the chosen sound.")
        native = json.loads(archive.read(prefix + "capacitor.config.json"))
        require("PushNotificationsPlugin" in native.get("packageClassList", []),
                "The IPA did not register the native notification plugin.")
        profile = archive.read(prefix + "embedded.mobileprovision")

    # This command runs on the Codemagic Mac. Do not log profile contents.
    with tempfile.TemporaryDirectory(prefix="ios-profile-check-") as directory:
        profile_path = Path(directory) / "profile.mobileprovision"
        profile_path.write_bytes(profile)
        decoded = subprocess.run(
            ["security", "cms", "-D", "-i", str(profile_path)],
            capture_output=True, check=True)
        signed_profile = plistlib.loads(decoded.stdout)
    rights = signed_profile.get("Entitlements", {})
    require(rights.get("aps-environment") == "production",
            "The signing profile needs Push Notifications enabled for App Store distribution.")
    require(rights.get("application-identifier", "").endswith("." + BUNDLE_ID),
            "Signing profile belongs to a different app.")
    require(not signed_profile.get("ProvisionedDevices")
            and not signed_profile.get("ProvisionsAllDevices", False)
            and not rights.get("get-task-allow", False),
            "Expected an App Store distribution profile, not development or ad hoc.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--ipa-directory", type=Path)
    args = parser.parse_args()
    try:
        audio = verify_source(args.root)
        if args.ipa_directory is not None:
            ipas = list(args.ipa_directory.glob("*.ipa"))
            require(len(ipas) == 1, "Expected one freshly built IPA in the output directory.")
            verify_ipa(ipas[0], audio)
        print("iPhone release checks passed. Real-device notification testing is still required.")
    except (ValueError, KeyError, IndexError, OSError, subprocess.CalledProcessError) as error:
        print(f"iPhone release check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
