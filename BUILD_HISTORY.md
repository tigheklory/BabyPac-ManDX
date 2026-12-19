# Build history

Every test ROM set built for Tighe, oldest first. Builds live in the ignored folder
`artifacts/semantic/experiments/` and are never overwritten or deleted. New numbered builds are
named with the local date and time they were made, for example
`maze-artwork-build-03_2026-12-17_0930`, and the builders add a row here.

Rows before 2026-12-17 were added afterwards. Their times are the file times of each build's
`mame-roms/babypac.zip` (America/New_York); those folder names have no stamp and were not renamed.
Hashes are SHA-256 of the combined video image (`video_8000.bin`) and the MAME archive. The
MAME archive hash belongs to the local build; a set made from the patches has the same ROM files
but may zip differently. Each `patches/` folder lists the SHA-256 of every ROM file. See
`patches/README.md`.

| Built (local time) | Build | What it is | Video image SHA-256 | MAME archive SHA-256 | Patches |
|---|---|---|---|---|---|
| 2026-12-15 11:11 | `0019-sat-accessor-swap` | Prompt 0019 relocation experiment | `9a107ec0f255196cc488474ab1b9c6dec551da576fecf4d538539fdf60b4ad6a` | `513a2632694e1a04ad9eba0ea4e926246d7fdc6e2b66fa1fddacd5471455ddfb` | `patches/0019-sat-accessor-swap/` |
| 2026-12-16 11:57 | `0025-variable-setup-dispatch` | Prompt 0025 relocation experiment | `da385ba11c6a085311de3b7d0ec6fa0f0a31e87d90831fad01fb5716b9aa0b7e` | `f1268fa139592689ad0e7b7cf1261a9c93b59b28b821549d6e2a4c266340e867` | `patches/0025-variable-setup-dispatch/` |
| 2026-12-16 13:31 | `0026-individual-ghost-colors` | Prompt 0026 individual ghost colors | `9b83ed49ee06799101c4464f220ed670a9319562e51fb70864eb67846fbc31d5` | `651d0ca7f5ae6287b4af1dc364cf846f0708cd97d4197bef4f806236939dc242` | `patches/0026-individual-ghost-colors/` |
| 2026-12-16 16:17 | `ghost-artwork-build-01` | Tighe's normal ghost art | `7bcdfdf1d44aac378bdd856c02012bbe76e20f2f9875150b60b263e137e864d9` | `cd2411e4fe24b17fcfc097a5ee6829f5c57cc8d9de33e5c702156a6718f6e517` | `patches/ghost-artwork-build-01/` |
| 2026-12-16 17:02 | `frightened-ghosts-build-01` | Prompt 0030, copies of the normal art | `c84b67f29d11bd56f71ca1de1fea86ef7cae7200d05eacf299d627ffeb5013ff` | `adbc75614b63dee84ee6759074341f51252a5e7ffdba2bf877be467d003ac1f4` | `patches/frightened-ghosts-build-01/` |
| 2026-12-16 17:11 | `frightened-ghosts-build-02` | Tighe's frightened art; tested by Tighe; current visual baseline | `80f66a9c84f277e3063087403e85ee002af3808b5881373bdb61bd9f5ed91331` | `3b88d4a52f4aebcb21510b11e1306aecb5d8f6c7b51f8aa259cc7ea46634c11d` | `patches/frightened-ghosts-build-02/` |
| 2026-12-16 21:12 | `maze-artwork-build-01` | Tighe's maze 1, pink doors | `14bb591cfd995149617143f0cabe43924626beafa59bb742f3bc28d160a22d59` | `14f949b364b1c161c89b1d337e5e323d78b721e17dad1c1c3bcead2e79aa9a6c` | `patches/maze-artwork-build-01/` |
| 2026-12-17 08:45 | `maze-artwork-build-02` | Tighe's maze 1, original hidden walls, light yellow dots and doors; current enhanced visual baseline | `978c3096ce572fd9b99f6eb2b43b4a4b4862363d16406973fc7314c37cbf9497` | `4fd219f2e45308c20e47d76e0636c2f02c2eacb9134c88dfa5bb5ce63c8a3cf5` | `patches/maze-artwork-build-02/` |
| 2026-12-17 10:08 | `namco-ai-build-01_2026-12-17_1008` | Namco ghost AI on maze-artwork-build-02 | `ac1828afffcb827c2db790d7f0384e52a98aec9540807a5bc638408766f69a8c` | `abf024c885b67c0c68e9dfc9112a36eeaa51e193c4c8f6d4884f2c530b937e27` | `patches/namco-ai-build-01_2026-12-17_1008/` |
| 2026-12-17 14:01 | `namco-ai-build-02_2026-12-17_1401` | Namco ghost AI, Pac-Man house order (Binky, Pippy, Dinky, Sly), on maze-artwork-build-02 | `0778f8a1f42dd4a3f0c6b22451623f341ee7c7963ddd55faecd67f23adcb5abc` | `532a401d09667607ad2e3e802085fe81ddf9a5e4bb107952751a0691bed88f8d` | `patches/namco-ai-build-02_2026-12-17_1401/` |
| 2026-12-17 14:37 | `maze-artwork-build-03_2026-12-17_1437` | Maze artwork: maze 1, and maze 2 in Ms. Pac-Man-like colors (medium red outer walls, dark yellow inner, white dots) | `cd9362000bd64e164933f763855fd93444fb80083297a5fda30109937e64a169` | `e211323d4635349a0ab58778eb9583546225e8fdaf042f9a5875e21d4999ef05` | `patches/maze-artwork-build-03_2026-12-17_1437/` |
| 2026-12-17 14:38 | `namco-ai-build-03_2026-12-17_1438` | Namco ghost AI, Pac-Man house order, on maze-artwork-build-03 (maze 2 Ms. Pac-Man-like colors) | `e23bf26afd7dd805889427f4e0c646a19d44b812e9bbf3871707e3a02e17610d` | `4ee4285b31b987d7f22c11ddca3fef37ca381d97212ccff9ca9b4f6a46be36f1` | `patches/namco-ai-build-03_2026-12-17_1438/` |
| 2026-12-17 15:25 | `maze-artwork-build-04_2026-12-17_1525` | Maze artwork: maze 1, maze 2 (Ms. Pac-Man-like colors) and maze 3 (original colors) | `0a912ce400a043196731324e55efa38a06f8107b65cbe49cd563f7196fc44c59` | `883e222ef5c5213ef7089360328ddd82c3172505d6035fd0fcfa7b0e2b6dc804` | `patches/maze-artwork-build-04_2026-12-17_1525/` |
| 2026-12-17 15:25 | `namco-ai-build-04_2026-12-17_1525` | Namco ghost AI, Pac-Man house order, on maze-artwork-build-04 (Tighe's mazes 1, 2 and 3) | `a12c2872d42d989f565634e9783927b14669d1bf02d90c655f73b677ce13b73f` | `d77cf6cb826030d61c8f3496a7581e65e6c1912c4086759c9ec54c276375cd34` | `patches/namco-ai-build-04_2026-12-17_1525/` |
| 2026-12-18 11:27 | `maze-pack-build-01_2026-12-18_1127` | Maze walls packed (per-maze cell dictionaries) on namco-ai-build-04; frees ROM, same screens | `4b7037d4d081d2e8bb2c1bfbe753b1da0b366e7055302cb025f6f5d5ebd9fdcc` | `c9528297961bb190c1fccf3f4d49ebc2a1f73f935209ee04ba3a784d3ba40a49` | `patches/maze-pack-build-01_2026-12-18_1127/` |
| 2026-12-18 11:30 | `maze-pack-build-02_2026-12-18_1130` | Maze walls packed (per-maze cell dictionaries) on namco-ai-build-04; frees ROM, same screens | `962f98267ee94c52815965facba69e4b9d9bf4e01903c27aaae7d32710a343a6` | `cfc2c32b9b021ae5ae863440994e62a2ac04535ecdf06a0b810e83f4cac592ea` | `patches/maze-pack-build-02_2026-12-18_1130/` |
| 2026-12-18 11:34 | `maze-pack-build-03_2026-12-18_1134` | Maze walls packed (per-maze cell dictionaries) on namco-ai-build-04; frees ROM, same screens | `57a09bbfaad82d804b854288a7aa772c80db1ddf256e8e16742272695ced7c39` | `9d86d58194e40c0e2ba8070a5f51e4a8ad035b1284a7848597f0ae0cd73de9e3` | `patches/maze-pack-build-03_2026-12-18_1134/` |
| 2026-12-18 11:39 | `directional-eyes-build-01_2026-12-18_1139` | Directional eyes step 1: Tighe's eye art loaded into borrowed slots during games, not displayed; on maze-pack-build-03 | `f6ee7b9842c8e031ffec180e28dbf083b1d4364e994cf6849608ef04c021536a` | `bbd9b1f1a740659aebe799da2ab4a3097c26b348e0a334abf6a37bd3189aba7c` | `patches/directional-eyes-build-01_2026-12-18_1139/` |
| 2026-12-18 21:03 | `directional-eyes-build-02_2026-12-18_2103` | Directional eyes step 2: ghost bodies look the way they are moving (current direction); on maze-pack-build-03 | `7c71a436cad9aecd2c4ec8d092461c80369bba89ca282ffc584a8b60caa1f1ca` | `de325708ad293c17cccb994ff28b90f544b9374c8f83308ec8709c3e3671c454` | `patches/directional-eyes-build-02_2026-12-18_2103/` |
