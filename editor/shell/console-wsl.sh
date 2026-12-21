#!/usr/bin/env bash
# console-wsl.sh: the "wsl" console of the new-window picker (run by new-window.ps1 in the window's folder). An
# interactive bash with the user's own .bashrc, then the picker's look and its way back: the prompt is the folder and
# then the arrow, the tab is named wsl, and Alt+Left or the command "back" ends the shell with code 77, which
# new-window.ps1 reads as "show the picker again". Any other exit closes the window.
exec bash --rcfile <(cat ~/.bashrc 2>/dev/null; cat <<'RC'
PROMPT_COMMAND=
PS1='\[\e]0;wsl\a\]\[\e[38;5;240m\]\w\[\e[0m\]\n\[\e[38;5;179m\]❯\[\e[0m\] '
alias back='exit 77'
bind '"\e[1;3D":"\C-a\C-kexit 77\n"' 2>/dev/null
RC
) -i
