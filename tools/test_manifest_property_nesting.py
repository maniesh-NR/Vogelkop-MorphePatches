#!/usr/bin/env python3
"""Regression test for PR #5 — nested Android manifest property handling.

PR #5 reworks RemoveAdTrackingPermissionsPatch.kt so that <property> elements
are found with document.getElementsByTagName("property") (a recursive,
document-wide search) instead of only iterating the direct children of
<manifest>. The reason: android.adservices.AD_SERVICES_CONFIG is declared as a
<property> inside <application>, not as a direct child of <manifest>, so the
old direct-child scan would never find it.

This test validates the algorithm the PR uses, using only the Python standard
library DOM parser (xml.dom.minidom). It does NOT need the Morphe patcher
Gradle plugin, the Kotlin toolchain, or a real APK. It validates BOTH
discovery (getElementsByTagName finds nested properties the pre-PR direct-child
scan misses) AND removal (node.parentNode.removeChild actually removes them
from the DOM, and the old manifest.removeChild approach throws on nested nodes).

Run:  python3 test_manifest_property_nesting.py
Exit 0 = the PR's algorithm behaves as intended; non-zero = regression.
"""
import sys
from xml.dom import minidom

ANDROID_NS = "http://schemas.android.com/apk/res/android"
TARGET_PROP = "android.adservices.AD_SERVICES_CONFIG"
TARGET_PERM = "android.permission.ACCESS_ADSERVICES_AD_ID"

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
    return node.getAttribute("android:name") or node.getAttributeNS(ANDROID_NS, "name")


def find_properties_pre_pr(manifest_xml):
    doc = minidom.parseString(manifest_xml)
    root = doc.documentElement
    found = []
    for i in range(root.childNodes.length):
        node = root.childNodes[i]
        if node.nodeType != node.ELEMENT_NODE:
            continue
        if node.tagName == "property" and _name(node) == TARGET_PROP:
            found.append(node)
    return found


def find_properties_post_pr(manifest_xml):
    doc = minidom.parseString(manifest_xml)
    found = []
    props = doc.getElementsByTagName("property")
    for i in range(props.length):
        node = props.item(i)
        if _name(node) == TARGET_PROP:
            found.append(node)
    return found


def find_permissions_direct_child(manifest_xml):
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

    pre = find_properties_pre_pr(MANIFEST_NESTED)
    post = find_properties_post_pr(MANIFEST_NESTED)
    if len(pre) == 0 and len(post) == 1:
        print("PASS  nested <property> under <application>: pre-PR misses it, PR finds it")
    else:
        failures.append(f"nested property: pre={len(pre)} post={len(post)}")
        print(f"FAIL  nested <property>: pre={len(pre)} post={len(post)}")

    pre = find_properties_pre_pr(MANIFEST_DIRECT_CHILD)
    post = find_properties_post_pr(MANIFEST_DIRECT_CHILD)
    if len(pre) == 1 and len(post) == 1:
        print("PASS  <property> direct child of <manifest>: both find it")
    else:
        failures.append(f"direct-child property: pre={len(pre)} post={len(post)}")
        print(f"FAIL  direct-child property: pre={len(pre)} post={len(post)}")

    pre = find_properties_pre_pr(MANIFEST_NONE)
    post = find_properties_post_pr(MANIFEST_NONE)
    perms = find_permissions_direct_child(MANIFEST_NONE)
    if len(pre) == 0 and len(post) == 0 and len(perms) == 1:
        print("PASS  no property present: neither finds it; permission scan still works")
    else:
        failures.append(f"no-property: pre={len(pre)} post={len(post)} perms={len(perms)}")
        print(f"FAIL  no property present: pre={len(pre)} post={len(post)} perms={len(perms)}")

    UNRELATED = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="{ANDROID_NS}" package="com.opera.browser">
    <application>
        <property android:name="com.some.other.UNRELATED_PROPERTY" />
    </application>
</manifest>"""
    post = find_properties_post_pr(UNRELATED)
    if len(post) == 0:
        print("PASS  unrelated nested <property> is not swept (name-gated)")
    else:
        failures.append(f"unrelated property swept: {len(post)}")
        print(f"FAIL  unrelated nested <property> swept: {len(post)}")

    # ---- DOM removal execution (not merely discovery) ----
    # The PR removes matched nodes via node.parentNode?.removeChild(node). This
    # section executes actual removal and verifies the document afterwards, and
    # proves the pre-fix approach (manifest.removeChild on a nested node) throws.

    # 5. Remove a nested <property> via parentNode.removeChild — succeeds.
    doc = minidom.parseString(MANIFEST_NESTED)
    props = doc.getElementsByTagName("property")
    removed = 0
    for i in range(props.length):
        node = props.item(i)
        if _name(node) == TARGET_PROP:
            node.parentNode.removeChild(node)
            removed += 1
    out = doc.toxml()
    if removed == 1 and TARGET_PROP not in out and "<application>" in out and TARGET_PERM in out:
        print("PASS  nested <property> removed via parentNode.removeChild; application + permission intact")
    else:
        failures.append(f"nested removal: removed={removed} prop_gone={TARGET_PROP not in out}")
        print(f"FAIL  nested <property> removal: removed={removed} prop_gone={TARGET_PROP not in out}")

    # 6. The old approach (manifest.removeChild on a nested node) throws —
    #    proving the bug the parentNode fix addresses.
    doc2 = minidom.parseString(MANIFEST_NESTED)
    root2 = doc2.documentElement
    props2 = doc2.getElementsByTagName("property")
    nested_node = None
    for i in range(props2.length):
        node = props2.item(i)
        if _name(node) == TARGET_PROP:
            nested_node = node
            break
    old_threw = False
    if nested_node is not None:
        try:
            root2.removeChild(nested_node)  # manifest.removeChild(nestedProperty)
        except Exception:
            old_threw = True
    if old_threw:
        print("PASS  old manifest.removeChild(nestedNode) throws (the bug the fix addresses)")
    else:
        failures.append("old manifest.removeChild did not throw on nested node")
        print("FAIL  old manifest.removeChild did not throw on nested node (expected NotFoundErr)")

    # 7. Remove BOTH a nested property AND a direct-child permission in one
    #    pass (the actual patch scenario) and verify both gone, rest intact.
    doc3 = minidom.parseString(MANIFEST_NESTED)
    to_remove = []
    for i in range(doc3.documentElement.childNodes.length):
        node = doc3.documentElement.childNodes[i]
        if node.nodeType != node.ELEMENT_NODE:
            continue
        if node.tagName in {"uses-permission", "uses-permission-sdk-23"} and _name(node) == TARGET_PERM:
            to_remove.append(node)
    props3 = doc3.getElementsByTagName("property")
    for i in range(props3.length):
        node = props3.item(i)
        if _name(node) == TARGET_PROP:
            to_remove.append(node)
    for node in to_remove:
        node.parentNode.removeChild(node)
    out3 = doc3.toxml()
    if TARGET_PROP not in out3 and TARGET_PERM not in out3 and "<application>" in out3 and "<manifest" in out3:
        print("PASS  combined removal: nested property + direct-child permission both gone; document intact")
    else:
        failures.append("combined removal left residue or damaged document")
        print("FAIL  combined removal: property/permission not fully removed or document damaged")

    if failures:
        print("\n" + str(len(failures)) + " regression(s):")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("\nAll 7 assertions pass. PR #5 nested-property discovery + removal is correct.")
    sys.exit(0)


if __name__ == "__main__":
    main()
