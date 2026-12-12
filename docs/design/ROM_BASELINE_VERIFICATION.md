# Original ROM baseline verification report

Date: 2026-12-12 (America/New_York)

Prompt ID: not assigned. Project policy reserves prompt-ID allocation for Tighe.

## Request

Tighe reported that the MAME ROM image had been placed in the project's ROM folder.
The follow-up work was to locate it, validate it without modifying or extracting the
preserved archive, and determine whether it provides a usable original-game baseline.

## Located input

- Project-relative path: `roms/babypac.zip`
- Archive size: 26,386 bytes
- Archive SHA-256: `e9048fce81fb549e6bf9e8d8cedc72619b1f4f48cb5ea93f4b511aa5505cfb09`
- MAME set: `babypac` — Baby Pac-Man set 1
- Archive integrity: all seven members passed `unzip -t`
- Source-control status: ignored by `.gitignore`; the archive is not tracked

The archive was treated as owner-supplied original material. It was read for hashing
and validation only and was not rewritten, renamed, extracted into the repository, or
included in a commit.

## Member verification

| Socket | MAME filename | Size | SHA-256 |
|---|---|---:|---|
| MPU U2 | `891-u2.732` | 4,096 | `18208e4c9a72bd24d5922bb3f7cf1d7330eadb76da9d05b48b66423e1ecae954` |
| MPU U6 | `891-u6.732` | 4,096 | `878a53d418a33d998c75d921c2ca8ab938bd0bb1715743838de0890854df7ac2` |
| Vidiot U9 | `891-16-u09.764` | 8,192 | `b80e79a5661d4cef39d6956d216b47646814a79d0e1aff111033681b91cc9810` |
| Vidiot U10 | `891-11-u10.764` | 8,192 | `ec0986073df17adcb9a38a77a9d5e7a8294def9b0144adaa14942335a145e379` |
| Vidiot U11 | `891-05-u11.764` | 8,192 | `dbf6327e882b3c764225c09fa4ab1f5a783ab7cda87da0eba0f2be8e3d0a9852` |
| Vidiot U12 | `891-06-u12.764` | 8,192 | `3addad9cbcdc90534633bb4c18bd84795d370b4b5451166d448037f0663e04dc` |
| Vidiot U29 | `891-12-u29.764` | 8,192 | `8cc9631dfd97bae0f83dedc64a2b9d68cbc81e121b97ef1ae42de27545602f2d` |

Each member's size, CRC32, and SHA-1 matched the MAME manifest. The complete
machine-readable record is maintained in `analysis/roms/manifest.json`.

## MAME results

MAME 0.276 reported:

```text
romset babypac is good
1 romsets found, 1 were OK.
```

A five-second, headless, unmodified launch also exited successfully. MAME reported an
average speed of 749.26% with video and sound disabled for the smoke test. This proves
that the supplied set is accepted and boots in the current development environment.
It does not prove full gameplay correctness, sound fidelity, pinball simulation
accuracy, or equivalence to Tighe's physical cabinet.

## Revision coverage

Set 1 is now available for baseline capture, disassembly, byte-identical reconstruction,
graphics/VRAM study, sound-ROM analysis, and MPU/Vidiot protocol tracing.

MAME's `babypac2` set differs only at Vidiot U9. Its alternate
`891-13-u09.764` image is not present. Set-2 comparison remains deferred; it does not
block beginning evidence-driven work from set 1.

## Design consequences

The verified set-1 ROMs establish the authoritative software baseline for initial Baby
Pac-Man DX design work. New gameplay behavior should be derived from annotated original
code and measured runtime behavior rather than assumptions. In particular, the next
design-relevant investigation should trace the original MPU/Vidiot transport during one
controlled saucer event and one energizer event before defining wizard-mode qualification.

No gameplay modification, graphics replacement, sound replacement, or protocol value
was introduced as part of this verification.
