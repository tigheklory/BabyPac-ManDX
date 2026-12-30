.PHONY: env roms mame-verify mame mame-debug smoke decompile-vidiot \
	semantic-stock semantic-classic-plus semantic-dx semantic-all semantic-test \
	semantic-relocation-validate semantic-relocation-readiness semantic-validate \
	semantic-relocation-0019 semantic-relocation-0025 mame-validate-0025 \
	ghost-colors-0026 mame-validate-0026 \
	ghost-graphics-0028 mame-validate-0028 \
	ghost-artwork mame-validate-ghost-artwork \
	frightened-ghost-artwork frightened-ghosts-rom mame-validate-0030 \
	maze-graphics-0031 mame-validate-0031 \
	maze-artwork-rom mame-validate-maze-artwork import-artwork patches \
	namco-ai-rom mame-validate-namco-ai namco-eyes-check namco-reference \
	play-namco-diagnostic analyze-namco-trace namco-house-order-rom \
	maze-2-rom mame-validate-maze-2 namco-maze-2-rom maze-3-rom mame-validate-maze-3 namco-maze-3-rom \
	record-gameplay eye-artwork sprite-map maze-pack-rom mame-validate-maze-pack \
	import-eye-artwork eyes-rom mame-validate-eyes eyes-display-rom mame-validate-eyes-display \
	eyes-flicker-rom eyes-sprites-rom eyes-swap-rom eyes-rotate-rom dx-rom dx-menu-rom dx-names-rom dx-fix-rom dx-video-rom dx-video2-rom dx-level-rom dx-2p-rom dx-rc-rom title-dx-artwork

env:
	./tools/verify-env.sh

roms:
	python3 tools/roms/identify.py roms/original

mame-verify:
	./tools/mame/verify-roms.sh

mame:
	./tools/mame/run.sh

mame-debug:
	./tools/mame/debug.sh

smoke:
	./tools/mame/smoke.sh

decompile-vidiot:
	./tools/analysis/decompile-vidiot.sh

semantic-stock:
	python3 tools/semantic/rom_remapper.py build --profile stock

semantic-classic-plus:
	python3 tools/semantic/rom_remapper.py build --profile classic_plus

semantic-dx:
	python3 tools/semantic/rom_remapper.py build --profile dx

semantic-all: semantic-stock semantic-classic-plus semantic-dx

semantic-test:
	python3 -m unittest discover -s tests -p 'test_*semantic*.py' -v
	python3 -m unittest tests/test_mc6809_relocator.py -v

semantic-relocation-validate:
	python3 tools/semantic/validate_mc6809_relocation.py

semantic-relocation-readiness:
	python3 tools/semantic/audit_vidiot_relocation_readiness.py

semantic-relocation-0019:
	python3 tools/semantic/build_sat_accessor_relocation.py

semantic-relocation-0025:
	python3 tools/semantic/build_variable_relocation.py

mame-validate-0025:
	python3 tools/mame/validate_0025.py

ghost-colors-0026:
	python3 tools/semantic/build_ghost_colors.py

mame-validate-0026:
	python3 tools/mame/validate_0026.py

ghost-graphics-0028:
	python3 tools/graphics/extract_ghost_graphics.py

mame-validate-0028:
	python3 tools/mame/validate_0028.py

ghost-artwork:
	python3 tools/graphics/build_ghost_artwork.py

mame-validate-ghost-artwork:
	python3 tools/mame/validate_ghost_artwork.py

import-eye-artwork:
	python3 tools/graphics/build_eyes.py import

eyes-rom:
	python3 tools/graphics/build_eyes.py build

mame-validate-eyes:
	python3 tools/mame/validate_eyes_load.py $(BUILD)

eyes-display-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/eyes_02.json

eyes-flicker-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/eyes_05.json

eyes-sprites-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/eyes_06.json

eyes-swap-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/eyes_07.json

eyes-rotate-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/eyes_08.json

dx-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_01.json

dx-menu-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_02.json

dx-names-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_03.json

dx-fix-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_04.json

dx-video-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_05.json

dx-video2-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_06.json

dx-level-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_07.json

dx-2p-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_08.json

dx-rc-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_09.json

dx-normal-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_10.json

dx-stealth-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_11.json

dx-normal-fix-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_12.json

dx-stealth-fix-rom:
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_13.json

dx-settings-rom:
	python3 tools/graphics/font_sheet.py extra-asm specs/graphics/dx_font.png specs/graphics/font_extra_glyphs.asm
	python3 tools/graphics/build_eyes.py build --spec specs/graphics/dx_14.json

mame-validate-eyes-display:
	python3 tools/mame/validate_eyes_display.py $(BUILD)

maze-pack-rom:
	python3 tools/graphics/pack_mazes.py

mame-validate-maze-pack:
	cd tools/mame && python3 validate_maze_pack.py $(BUILD)

sprite-map:
	python3 tools/graphics/sprite_map.py $(if $(BUILD),--build $(BUILD)) $(if $(CENSUS),--census $(CENSUS))

title-dx-artwork:
	python3 tools/graphics/prepare_title_dx.py

eye-artwork:
	python3 tools/graphics/prepare_eye_artwork.py

frightened-ghost-artwork:
	python3 tools/graphics/build_frightened_ghosts.py prepare

frightened-ghosts-rom:
	python3 tools/graphics/build_frightened_ghosts.py build $(if $(ARTWORK),--artwork $(ARTWORK))

mame-validate-0030:
	python3 tools/mame/validate_0030.py

maze-graphics-0031:
	python3 tools/graphics/extract_maze_graphics.py

mame-validate-0031:
	python3 tools/mame/validate_0031.py

maze-artwork-rom:
	python3 tools/graphics/build_maze_artwork.py $(if $(MAZE1),--artwork 1=$(MAZE1))

import-artwork:
	python3 tools/graphics/import_artwork.py

patches:
	python3 tools/patches/make_patches.py

namco-ai-rom:
	python3 tools/ai/build_namco_ai.py

mame-validate-namco-ai:
	python3 tools/ai/validate_namco_build.py "$$(ls -d artifacts/semantic/experiments/namco-ai-build-* | sort | tail -1)"

namco-eyes-check:
	python3 tools/ai/validate_namco_ai.py eyes

namco-reference:
	python3 tools/ai/validate_namco_reference.py

mame-validate-maze-artwork:
	python3 tools/mame/validate_maze_artwork.py

semantic-validate: semantic-test semantic-relocation-validate semantic-relocation-readiness
	python3 tools/semantic/rom_remapper.py validate

play-namco-diagnostic:
	./tools/mame/play_namco_diagnostic.sh

record-gameplay:
	./tools/mame/record_gameplay.sh $(if $(BUILD),--build $(BUILD))

analyze-namco-trace:
	python3 tools/ai/analyze_namco_trace.py "$${TRACE:-$$(ls -d artifacts/diagnostics/namco-live/*/ | sort | tail -1)}"

namco-house-order-rom:
	python3 tools/ai/build_namco_ai.py --spec specs/ai/0034_namco_house_order.json

maze-2-rom:
	python3 tools/graphics/build_maze_artwork.py --spec specs/graphics/maze_artwork_03.json

mame-validate-maze-2:
	python3 tools/mame/validate_maze_artwork.py "$$(ls -d artifacts/semantic/experiments/maze-artwork-build-* | sort | tail -1)" --spec specs/graphics/maze_artwork_03.json

namco-maze-2-rom:
	python3 tools/ai/build_namco_ai.py --spec specs/ai/0034_namco_house_order_maze_2.json

maze-3-rom:
	python3 tools/graphics/build_maze_artwork.py --spec specs/graphics/maze_artwork_04.json

mame-validate-maze-3:
	python3 tools/mame/validate_maze_artwork.py "$$(ls -d artifacts/semantic/experiments/maze-artwork-build-* | sort | tail -1)" --spec specs/graphics/maze_artwork_04.json

namco-maze-3-rom:
	python3 tools/ai/build_namco_ai.py --spec specs/ai/0034_namco_house_order_mazes_2_3.json
