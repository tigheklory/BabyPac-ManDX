.PHONY: env roms mame-verify mame mame-debug smoke decompile-vidiot \
	semantic-stock semantic-classic-plus semantic-dx semantic-all semantic-test semantic-validate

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
	python3 -m unittest tests/test_semantic_remapper.py -v

semantic-validate: semantic-test
	python3 tools/semantic/rom_remapper.py validate
