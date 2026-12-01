# ParallelVPN brand source

The transparent variants below are byte-for-byte exports from the user-supplied
`ParallelVPN_Monochrome_Brand_Pack.zip`. The project requester confirmed
permission on 2026-12-01 to import and publish the logo from this archive in the
public `Dimash313/ParallelVPN` repository for Issue #4. This records
project-specific authorization. In the task conversation, the repository
requester answered “Разрешение на публикацию логотипа есть” to the question
about publishing the logo from the archive in the public repository.
The archive supplies no general redistribution license. The whole archive
and task conversation are available to the requester in the originating task;
the public repository contains only the permitted logo exports.

Archive SHA-256: `61c97e4f2f2aef2a1a2867a119ffe3b0026ae9c6909a9c28bb00ac727f3523f3`.
The VIS-04 revision rechecked ZIP integrity and compared all six tracked
exports byte-for-byte with their source members. The SVG element types, view
boxes and absence of external references were checked before the original copy.

From the repository root, with the original attachment:

```sh
python3 design/preview/verify-brand.py /path/to/ParallelVPN_Monochrome_Brand_Pack.zip
```

Run `sha256sum -c SHA256SUMS` from this directory to verify the public exports
alone. An independent reviewer without access to the task needs the original
ZIP and permission record from the repository owner for full provenance review.

| Files | Archive members under `ParallelVPN_Monochrome_Pack/` |
| --- | --- |
| `horizontal-{black,white}.svg` | `02_Vector_SVG/horizontal/horizontal_{black,white}_transparent.svg` |
| `symbol-{black,white}.svg` | `02_Vector_SVG/symbol/symbol_{black,white}_transparent.svg` |
| `symbol-{black,white}-512.png` | `01_Logos_PNG/symbol/transparent/symbol_{black,white}_512.png` |

SVGs retain their original view boxes. The UI uses width with automatic height
and swaps white and black with the resolved theme.
