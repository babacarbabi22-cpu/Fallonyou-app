# iPhone notification-sound update

## Scope

- Prepare a separate `ios-notification-sound-update` GitHub branch from
  `ios-microphone-permission-fix`; leave `main` and the Android workflow unchanged.
- Public App Store lookup confirmed version **1.0** on 2026-12-19.
  Prepare **1.0.1** without changing the bundle identifier `app.fallonyou.twa`.
- The supplied TestFlight screenshot shows **1.0 (5)**. It does not establish the
  newest build or pending version in App Store Connect.
- Preserve the existing microphone permission and remote-site/session architecture.
- Include the selected longer `fallonyou_hi_lo.wav`, ordinary notification
  presentation, the Capacitor push plugin and production APNs signing entitlement.
- No critical-alert entitlement, Android activation, signing key, certificate,
  APNs key, build launch, Apple submission or public release is included.

## Checks before starting a build

1. In App Store Connect, check whether a 1.0.1 version/build already exists.
   Do not reuse a submitted version/build pair. Codemagic assigns the build
   number through its existing `BUILD_NUMBER` workflow setting.
2. Confirm that the Apple App ID has **Push Notifications** enabled and that
   Codemagic's App Store distribution profile includes that capability.
   This is the ordinary push capability, not special permission for a custom tone.
3. In Codemagic, select `ios-notification-sound-update` and
   **iOS App Store Connect** (`ios-workflow`), not the Android workflow.
4. Start a signed build only after the owner authorizes that separate step.
   The workflow uploads to App Store Connect; it must not automatically submit
   review, distribute to testers or release the app publicly.

## Automated checks

The release branch runs `python3 script/verify_ios_notification_release.py`
after Capacitor synchronization and again against the signed IPA.
It checks the chosen audio, native plugin, preserved microphone declaration,
iPhone-only version/identity and the embedded App Store push profile.
It does not prove notification delivery, actual playback, or Apple approval.

## After upload

- Wait for Apple processing and resolve any build-specific compliance prompt
  based on the actual app and SDKs, not guesses.
- Select the new build in TestFlight. Confirm its displayed version/build,
  not merely that TestFlight opens.
- On a real iPhone, test microphone recording and cancellation, explicit
  notification opt-in, receiving a message with the app in the background,
  the chosen sound, opening the notification and opting out again.
  Use fictitious accounts; do not send test notices to real users.
- Respect sound settings, Focus and silent mode; this is not a critical alert.
- The remotely loaded website/backend is released separately. The IPA alone
  cannot publish the web integration or establish that it is live.
- Keep the existing manual App Store release setting. Obtain approval before
  submitting review or releasing the update.
