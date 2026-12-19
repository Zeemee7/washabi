# 0030 — Release version in the Playnite DLL file version

## Context

The requirements now state that the Playnite extension's version and its DLL
file version must correspond to the release version. Release versions use the
scheme `YYYYMMDD.HHMMSS.0.0`, validated by `scripts/plugin_release.py`. The
.NET CLR limits each component of `AssemblyVersion` to 16 bits (`<= 65534`),
which a date component such as `20261218` exceeds. `AssemblyFileVersion` is
not subject to the CLR assembly-version constraint, although the C# compiler
emits warning CS7035 when a component exceeds 16 bits.

## Options

- **Derive a separate numeric 16-bit version for `AssemblyVersion` and the DLL
  file version**
  - Pros: no compiler warning; Windows file properties show a well-formed
    16-bit version.
  - Cons: the DLL file version would not correspond to the release version,
    violating the requirement.
- **Set both `AssemblyVersion` and `FileVersion` to the release version**
  - Pros: literal everywhere.
  - Cons: fails to compile (`AssemblyVersion` components cannot exceed
    65534); would force changing the release version scheme.
- **Set `FileVersion` (and `InformationalVersion`) to the release version and
  pin `AssemblyVersion` to `1.0.0.0`**
  - Pros: the release version is recorded verbatim in the DLL file version
    attribute and informational version, matching the extension manifest and
    release tag; `AssemblyVersion` stays valid for the CLR; Playnite does not
    use `AssemblyVersion` for presentation.
  - Cons: requires suppressing warning CS7035; Windows' legacy Win32 fixed
    version resource is still limited to 16-bit fields, so the managed
    `AssemblyFileVersionAttribute` and informational version are the
    authoritative release version values.

## Decision

The release workflow builds the plugin with
`-p:FileVersion="$GITHUB_REF_NAME"` and
`-p:InformationalVersion="$GITHUB_REF_NAME"`, while
`playnite/Washabi.Playnite.csproj` pins `AssemblyVersion` to `1.0.0.0` and
suppresses CS7035. `extension.yaml`'s `Version` continues to be stamped with
the same release version. Local developer builds keep the default file
version; only release artifacts carry the stamped release version.
