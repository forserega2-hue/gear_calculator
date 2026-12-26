[app]
title = Gear Calculator
package.name = gearcalc
package.domain = org.gearcalc
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
source.include_patterns = main.py
version = 1.0
requirements = python3,kivy
orientation = portrait
fullscreen = 0

android.minapi = 26
android.api = 33
android.build_tools_version = 33.0.2
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.sdk_path = /usr/local/lib/android/sdk

[buildozer]
log_level = 2
warn_on_root = 0

