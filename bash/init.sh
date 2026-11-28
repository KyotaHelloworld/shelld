#!/bin/bash
function bash_init() {
	if [ -n "$BASH_VERSION" ]; then
		local this_source="${BASH_SOURCE[0]}"
	else
		local this_source="${funcsourcetrace[1]%:*}"
	fi
	local this_dir
	this_dir=$(dirname "$this_source")

	load_dirs_init "$this_dir"
}
bash_init
unset -f bash_init
