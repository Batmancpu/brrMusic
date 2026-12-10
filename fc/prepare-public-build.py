#!/usr/bin/env python3
"""Keep upstream's documented public blur fallback buildable in this fork."""
from pathlib import Path

SETTINGS = Path("settings.gradle.kts")
OPTIONAL = '''if (file("private/applemusicblur/build.gradle.kts").exists()) {
    include(":applemusicblur")
    project(":applemusicblur").projectDir = file("private/applemusicblur")
}'''
REQUIRED = OPTIONAL + ''' else {
    throw GradleException("Project configuration failed.")
}'''


def public_settings(source: str) -> str:
    if source.count(REQUIRED) == 1:
        return source.replace(REQUIRED, OPTIONAL, 1)
    if source.count(OPTIONAL) == 1 and source.count('include(":applemusicblur")') == 1:
        return source
    if "applemusicblur" not in source:
        return source
    raise SystemExit("Private renderer Gradle configuration changed; review public fallback")


if __name__ == "__main__":
    before = SETTINGS.read_text(encoding="utf-8")
    after = public_settings(before)
    if before != after:
        SETTINGS.write_text(after, encoding="utf-8")
        print("Public build: optional private renderer; ordinary upstream backdrop fallback retained")
    else:
        print("Public build: no private renderer configuration changes required")
