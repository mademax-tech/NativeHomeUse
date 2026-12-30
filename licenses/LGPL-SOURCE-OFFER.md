# LGPL source and relinking information for Native Home Use 1.0.7

This document is intended to accompany each Windows binary distribution of Native Home Use. Before publishing a release, attach `NativeHomeUse-1.0.7-lgpl-sources.zip` to the same GitHub Release as the installer and keep both available for at least three years after the last distribution of this version.

## Written source offer

NativeHomeUse, published by mademax-tech, offers every recipient of the Native Home Use 1.0.7 Windows x64 binary the complete corresponding machine-readable source for the LGPL components listed in `THIRD_PARTY_NOTICES.md`: Qt 6.12.1 modules included in the application, PySide6 and Shiboken6 6.12.1, and pynput 1.8.2. The source archive is available without charge from the `NativeHomeUse-1.0.7-lgpl-sources.zip` asset attached to the NativeHomeUse 1.0.7 GitHub Release. The archive also contains a manifest of source versions and checksums.

Do not distribute the installer until that source archive has been attached and its download has been checked. If the release tag or asset name changes, update the release asset URL in the release description so recipients can reach the archive.

## Relinking and replacement

NativeHomeUse uses the LGPL Qt/PySide libraries as separate dynamically loaded files in the installed application's `_internal` directory. It does not block or verify replacement of those libraries. A recipient may preserve a backup of the installation, replace an LGPL library with a compatible modified build, and launch `NativeHomeUse.exe` from that directory. Replacement libraries must match the Windows x64 architecture and the application's Qt/PySide ABI. The source archive identifies the exact upstream source versions and includes the corresponding Qt and Qt-for-Python source packages and the pynput source package.

The archive provides the sources and version manifest; it is not a prebuilt replacement binary. Building Qt/PySide from source requires the matching Windows compiler, Qt build tools, and the build instructions included with the source packages.
