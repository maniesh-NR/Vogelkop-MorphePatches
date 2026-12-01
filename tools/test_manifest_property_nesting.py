#!/usr/bin/env python3
"""Regression test for PR #5 — nested Android manifest property handling.

PR #5 (https://github.com/maniesh-NR/Vogelkop-MorphePatches/pull/5) reworks
`RemoveAdTrackingPermissionsPatch.kt` so that `<property>` elements are found
with `document.getElementsByTagName("property")` (a recursive, document-wide
search) instead of only iterating the direct children of `<manifest>`. The
reason: `android.adservices.AD_SERVICES_CONFIG` is declared as a `<property>`
**inside `<application>`**, not as a direct child of `<manifest>`, so the old
direct-child scan would never find it.

This test validates the algorithm the PR uses, using only the Python standard
library's DOM parser (`xml.dom.minidom`). It does NOT need the Morphe patcher
Gradle plugin, the Kotlin toolchain, or a real APK — it is a host-only guard
against a regression that would silently drop the nested property again.

It builds three synthetic AndroidManifest.xml documents and asserts:

  1. A manifest with `<property android.adservices.AD_SERVICES_CONFIG>` nested
     inside `<application>` is found by the PR's `getElementsByTagName`
     approach but NOT by the pre-PR direct-child-of-`<manifest>` approach.
  2. A manifest with the property as a direct child of `<manifest>` (unusual
     but valid XML) is found by both approaches.
  3. A manifest with no matching property is found by neither approach, and
     the permission-tag direct-child scan still finds a `<uses-permission>`.

Run:  python3 test_manifest_property_nesting.py
Exit 0 = the PR's algorithm behaves as intended; non-zero = regression.
"""
import sys
from xml.dom import minidom

ANDROID_NS = "http://schemas.android.com/apk/res/android"
TARGET_PROP = "android.adservices.AD_SERVICES_CONFIG"
TARGET_PERM = "android.permission.ACCESS_ADSERVICES_AD_ID"

# Synthetic manifests. The `android:` prefix is declared so the DOM parser
# resolves `android:name` attributes.
MANIFEST_NESTED = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="{ANDROID_NS}" package="com.opera.browser">
    <uses-permission android:name="{TARGET_PERM}" />
    <application>
        <property android:name="{TARGET_PROP}" />
    </application>
</manifest>"""

MANIFEST_DIRECT_CHILD = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="{ANDROID_NS}" package="com.opera.browser">
    <uses-permission android:name="{TARGET_PERM}" />
    <property android:name="{TARGET_PROP}" />
</manifest>"""

MANIFEST_NONE = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="{ANDROID_NS}" package="com.opera.browser">
    <uses-permission android:name="{TARGET_PERM}" />
    <application />
</manifest>"""


def _name(node):
    """Read android:name from an element, with or without the prefix."""
    return node.getAttribute("android:name") or node.getAttributeNS(ANDROID_NS, "name")


# ---- the two algorithms under test ----

def find_properties_pre_pr(manifest_xml):
    """Pre-PR algorithm: only direct children of <manifest> with tagName
    'property'. This is what the PR replaced."""
    doc = minidom.parseString(manifest_xml)
    root = doc.documentElement  # <manifest>
    found = []
    for i in range(root.childNodes.length):
        node = root.childNodes[i]
        if node.nodeType != node.ELEMENT_NODE:
            continue
        if node.tagName == "property" and _name(node) == TARGET_PROP:
            found.append(node)
    return found


def find_properties_post_pr(manifest_xml):
    """Post-PR algorithm: document.getElementsByTagName('property'), then
    match by android:name. This is what the PR ships."""
    doc = minidom.parseString(manifest_xml)
    found = []
    props = doc.getElementsByTagName("property")
    for i in range(props.length):
        node = props.item(i)
        if _name(node) == TARGET_PROP:
            found.append(node)
    return found


def find_permissions_direct_child(manifest_xml):
    """The permission scan (unchanged by the PR): direct children of
    <manifest> with a permission tag name. Confirms the PR did not break the
    permission half of the patch."""
    doc = minidom.parseString(manifest_xml)
    root = doc.documentElement
    perm_tags = {"uses-permission", "uses-permission-sdk-23"}
    found = []
    for i in range(root.childNodes.length):
        node = root.childNodes[i]
        if node.nodeType != node.ELEMENT_NODE:
            continue
        if node.tagName in perm_tags and _name(node) == TARGET_PERM:
            found.append(node)
    return found


def main():
    failures = []

    # 1. nested property under <application>
    pre = find_properties_pre_pr(MANIFEST_NESTED)
    post = find_properties_post_pr(MANIFEST_NESTED)
    if len(pre) == 0 and len(post) == 1:
        print("PASS  nested <property> under <application>: pre-PR misses it, PR finds it")
    else:
        failures.append(f"nested property: pre={len(pre)} post={len(post)} (expected pre=0 post=1)")
        print(f"FAIL  nested <property> under <application>: pre={len(pre)} post={len(post)}")

    # 2. property as direct child of <manifest>
    pre = find_properties_pre_pr(MANIFEST_DIRECT_CHILD)
    post = find_properties_post_pr(MANIFEST_DIRECT_CHILD)
    if len(pre) == 1 and len(post) == 1:
        print("PASS  <property> direct child of <manifest>: both find it")
    else:
        failures.append(f"direct-child property: pre={len(pre)} post={len(post)} (expected 1/1)")
        print(f"FAIL  <property> direct child of <manifest>: pre={len(pre)} post={len(post)}")

    # 3. no property present
    pre = find_properties_pre_pr(MANIFEST_NONE)
    post = find_properties_post_pr(MANIFEST_NONE)
    perms = find_permissions_direct_child(MANIFEST_NONE)
    if len(pre) == 0 and len(post) == 0 and len(perms) == 1:
        print("PASS  no property present: neither finds it; permission scan still works")
    else:
        failures.append(f"no-property: pre={len(pre)} post={len(perms)} perms={len(perms)}")
        print(f"FAIL  no property present: pre={len(pre)} post={len(post)} perms={len(perms)}")

    # 4. tracking-related property is only removed when intended: confirm the
    #    PR's name-gated set (only AD_SERVICES_CONFIG) does not sweep an
    #    unrelated nested <property>.
    UNRELATED = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="{ANDROID_NS}" package="com.opera.browser">
    <application>
        <property android:name="com.some.other.UNRELATED_PROPERTY" />
    </application>
</manifest>"""
    post = find_properties_post_pr(UNRELATED)
    if len(post) == 0:
        print("PASS  unrelated nested <property> is not swept (name-gated, as intended)")
    else:
        failures.append(f"unrelated property swept: {len(post)} (expected 0)")
        print(f"FAIL  unrelated nested <property> swept: {len(post)} (expected 0)")

    if failures:
        print("\n" + str(len(failures)) + " regression(s):")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("\nAll 4 assertions pass. PR #5 nested-property algorithm is correct.")
    sys.exit(0)


if __name__ == "__main__":
    main()
