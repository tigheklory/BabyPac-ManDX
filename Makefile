.PHONY: env roms mame-verify mame mame-debug smoke decompile-vidiot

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
